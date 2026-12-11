# =============================================================================
# RETRODB - Museum Content Generation Job
# =============================================================================
# Background job for bulk AI generation of system museum content
# (history, summary, top games). Follows BulkScrapeJob pattern.
# =============================================================================

import threading
import time
import json
import logging
from datetime import datetime, timezone

from services.jobs.base import (
    _get_conn, persist_job_start, persist_job_progress, persist_job_complete,
    resolve_terminal_status, shutdown_requested,
    acquire_job_singleton_lock, release_singleton_fd,
)
from services.system_catalog import SYSTEM_SPECS

logger = logging.getLogger(__name__)


class MuseumGenerateJob:
    """Manages bulk museum content generation via AI providers."""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._singleton_fd = None
        self.reset()

    def reset(self):
        """Reset job state."""
        self.running = False
        self.cancelled = False
        self.completed = False
        self.current_index = 0
        self.total_systems = 0
        self.current_system_name = ""
        self.success_count = 0
        self.failed_count = 0
        self.skipped_count = 0
        self.start_time = None
        self.end_time = None
        self.error_message = None
        self.overwrite = False
        self.persist_id = None
        self._resume_index = 0

    def start(self, system_ids=None, overwrite=False):
        """Start bulk museum generation.

        Args:
            system_ids: Optional list of system IDs. If None, generates for all systems.
            overwrite: If True, regenerate even if content already exists.
        Returns:
            dict with status info.
        """
        with self._lock:
            if self.running:
                return {'success': False, 'error': 'Generation already in progress'}

            singleton_fd = acquire_job_singleton_lock('museum_generate')
            if singleton_fd is None:
                return {
                    'success': False,
                    'error': 'Museum generation is already running on another worker process.',
                }

            self.reset()
            self._singleton_fd = singleton_fd
            self.running = True
            self.overwrite = overwrite
            self.start_time = datetime.now(timezone.utc).isoformat()

            self._thread = threading.Thread(
                target=self._worker,
                args=(system_ids,),
                daemon=True
            )
            self._thread.start()

        return {'success': True, 'message': 'Museum generation started'}

    def cancel(self):
        """Cancel running generation."""
        with self._lock:
            if not self.running:
                return {'success': False, 'error': 'No generation running'}
            self.cancelled = True
        return {'success': True, 'message': 'Cancellation requested'}

    def get_status(self):
        """Return current job status."""
        with self._lock:
            total = self.total_systems
            processed = self.success_count + self.failed_count + self.skipped_count
            return {
                'running': self.running,
                'cancelled': self.cancelled,
                'completed': self.completed,
                # The jobs.md §7/§9 contract names; the old names below
                # stay for static/js/museum.js.
                'current': self.current_index,
                'total': total,
                'percent': int(processed / total * 100) if total else 0,
                'processed': processed,
                'processing': min(processed + 1, total) if total else 0,
                'success': self.success_count,
                'failed': self.failed_count,
                'skipped': self.skipped_count,
                'current_index': self.current_index,
                'total_systems': self.total_systems,
                'current_system_name': self.current_system_name,
                'success_count': self.success_count,
                'failed_count': self.failed_count,
                'skipped_count': self.skipped_count,
                'start_time': self.start_time,
                'end_time': self.end_time,
                'error_message': self.error_message,
            }

    def resume_from_params(self, params, progress=None):
        """Resume museum generation from persisted params after a server restart.

        Mirrors the bulk_scrape / ra_sync pattern: pick up at the last persisted
        `current` index and continue with the remaining systems.
        """
        system_ids = params.get('system_ids')
        overwrite = bool(params.get('overwrite', False))
        resume_index = int(progress.get('current', 0)) if progress else 0

        with self._lock:
            if self.running:
                return False
            singleton_fd = acquire_job_singleton_lock('museum_generate')
            if singleton_fd is None:
                logger.warning(
                    "Museum resume refused: lock held by another worker process"
                )
                return False
            self.reset()
            self._singleton_fd = singleton_fd
            self.running = True
            self.overwrite = overwrite
            self.start_time = datetime.now(timezone.utc).isoformat()
            self._resume_index = resume_index
            self.success_count = int(progress.get('success', 0)) if progress else 0
            self.failed_count = int(progress.get('failed', 0)) if progress else 0
            self.skipped_count = int(progress.get('skipped', 0)) if progress else 0

            self._thread = threading.Thread(
                target=self._worker,
                args=(system_ids,),
                daemon=True
            )
            self._thread.start()

        logger.info(
            f"Resumed museum generation from index {resume_index} "
            f"({self.success_count}ok/{self.failed_count}fail/{self.skipped_count}skip)"
        )
        return True

    def _worker(self, system_ids=None):
        """Background worker — loops systems and generates AI content."""
        from scraper.scrape_ai import (
            _get_active_provider, _call_gemini, _call_openai, _call_claude,
        )

        conn = None
        persist_id = None
        last_persist_time = time.time()
        try:
            conn = _get_conn()
            c = conn.cursor()

            # Get list of systems to process
            if system_ids:
                placeholders = ','.join('?' * len(system_ids))
                c.execute(
                    f"SELECT id, name, folder FROM systems WHERE id IN ({placeholders}) ORDER BY name",
                    system_ids
                )
            else:
                c.execute("SELECT id, name, folder FROM systems ORDER BY name")

            systems = c.fetchall()
            with self._lock:
                self.total_systems = len(systems)
                resolved_ids = [int(s['id']) for s in systems]

            persist_id = persist_job_start('museum_generate', {
                'system_ids': resolved_ids,
                'overwrite': self.overwrite,
            })
            with self._lock:
                self.persist_id = persist_id

            if self.total_systems == 0:
                with self._lock:
                    self.running = False
                    self.completed = True
                    self.end_time = datetime.now(timezone.utc).isoformat()
                release_singleton_fd(self)
                if persist_id:
                    persist_job_complete(persist_id, status='completed')
                conn.close()
                return

            # Check AI provider availability
            provider_config = _get_active_provider()
            if not provider_config:
                with self._lock:
                    self.running = False
                    self.error_message = 'No AI provider configured. Set up an AI provider in Settings.'
                    self.end_time = datetime.now(timezone.utc).isoformat()
                release_singleton_fd(self)
                if persist_id:
                    persist_job_complete(persist_id, status='failed', error=self.error_message)
                    # Pass 40.8 — clear so the finally block doesn't run a
                    # second persist_job_complete that overwrites 'failed'
                    # with 'completed'.  Same pattern as the except branch.
                    persist_id = None
                conn.close()
                return

            provider = provider_config['provider']
            api_key = provider_config['api_key']
            model = provider_config['model']

            call_kwargs = {}
            if provider == 'gemini' and provider_config.get('project_id'):
                call_kwargs['project_id'] = provider_config['project_id']

            call_fn = {
                'gemini': _call_gemini,
                'openai': _call_openai,
                'claude': _call_claude,
            }.get(provider)

            if not call_fn:
                with self._lock:
                    self.running = False
                    self.error_message = f'Unknown AI provider: {provider}'
                    self.end_time = datetime.now(timezone.utc).isoformat()
                release_singleton_fd(self)
                if persist_id:
                    persist_job_complete(persist_id, status='failed', error=self.error_message)
                    # Pass 40.8 — clear so the finally block doesn't
                    # double-persist and overwrite 'failed' with 'completed'.
                    persist_id = None
                conn.close()
                return

            for i, system in enumerate(systems):
                # Skip already-processed indices on resume
                if i < self._resume_index:
                    continue

                with self._lock:
                    if self.cancelled:
                        break

                system_id = system['id']
                system_name = system['name']
                folder = system['folder']
                with self._lock:
                    self.current_index = i + 1
                    self.current_system_name = system_name

                # Persist progress every 5 items or 30 seconds (museum gens are slow)
                _now = time.time()
                if persist_id and ((i % 5 == 0 or _now - last_persist_time >= 30) and i > 0):
                    with self._lock:
                        _progress = {
                            'current': i,
                            'total': self.total_systems,
                            'success': self.success_count,
                            'failed': self.failed_count,
                            'skipped': self.skipped_count,
                            'current_item': system_name,
                        }
                    persist_job_progress(persist_id, _progress)
                    last_persist_time = _now

                # Check if already generated (skip unless overwrite)
                if not self.overwrite:
                    existing = c.execute(
                        "SELECT id FROM system_museum WHERE system_id = ? AND history IS NOT NULL AND history != ''",
                        (system_id,)
                    ).fetchone()
                    if existing:
                        # PASS-59-181 — a history written before the console
                        # facts existed gets them alone; its text is kept.
                        try:
                            filled = fill_missing_facts(
                                conn, system_id, system_name, SYSTEM_SPECS.get(folder, {}),
                                call_fn, api_key, model, call_kwargs)
                        except Exception as e:
                            logger.warning(f"Museum: facts for {system_name} failed: {e}")
                            filled = False
                        if filled:
                            conn.commit()
                            with self._lock:
                                self.success_count += 1
                        elif filled is None:
                            with self._lock:
                                self.skipped_count += 1
                            continue
                        else:
                            # PASS-59-441 — asked and got nothing (or the
                            # call failed): a failure, and the rate-limit
                            # wait still applies.
                            with self._lock:
                                self.failed_count += 1
                        shutdown_requested.wait(1.5)
                        continue

                # Get specs for prompt context
                specs = SYSTEM_SPECS.get(folder, {})

                # Build prompt for history + summary
                prompt = _build_museum_prompt(system_name, specs)

                try:
                    raw_text, top_games = with_top_games(
                        conn, system_id, system_name, call_fn, api_key, model, call_kwargs,
                        lambda p=prompt: call_fn(p, api_key, model, **call_kwargs))
                    if not raw_text:
                        logger.warning(f"Museum: Empty AI response for {system_name}")
                        with self._lock:
                            self.failed_count += 1
                        # Pass 40.10 — shutdown-aware rate-limit sleep.
                        shutdown_requested.wait(1.5)
                        continue

                    data = _parse_museum_response(raw_text)
                    history = data.get('history', '')
                    summary = data.get('summary', '')

                    if not history and not summary:
                        logger.warning(f"Museum: No usable content for {system_name}")
                        with self._lock:
                            self.failed_count += 1
                        # Pass 40.10 — shutdown-aware rate-limit sleep.
                        shutdown_requested.wait(1.5)
                        continue

                    save_museum_content(conn, system_id, history, summary, top_games,
                                        provider, clean_museum_facts(data))
                    conn.commit()

                    with self._lock:
                        self.success_count += 1
                    logger.info(f"Museum: Generated content for {system_name}")

                except Exception as e:
                    logger.error(f"Museum: Error generating for {system_name}: {e}")
                    with self._lock:
                        self.failed_count += 1

                # Rate limiting between systems — Pass 40.10:
                # shutdown-aware sleep so SIGTERM collapses the wait.
                shutdown_requested.wait(1.5)

        except Exception as e:
            logger.error(f"Museum generation worker error: {e}")
            with self._lock:
                self.error_message = str(e)
            if persist_id:
                persist_job_complete(persist_id, status='failed', error=str(e))
                persist_id = None
        finally:
            with self._lock:
                self.running = False
                self.completed = True
                self.end_time = datetime.now(timezone.utc).isoformat()
                final_status = resolve_terminal_status(self.cancelled)
            release_singleton_fd(self)
            if persist_id:
                persist_job_complete(persist_id, status=final_status)
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass


def top_games_db(conn, system_id):
    """The system's ten best critic-scored games."""
    return conn.execute("""
        SELECT title, critic_score FROM games
        WHERE system_id = ? AND critic_score IS NOT NULL AND critic_score > 0
        ORDER BY critic_score DESC
        LIMIT 10
    """, (system_id,)).fetchall()


def top_games_json(db_games, system_name, call_fn, api_key, model, call_kwargs=None):
    """The top-ten list as JSON: the DB's games, then the AI's to fill it.
    Touches no database, so it can run in a thread."""
    existing_titles = [g['title'] for g in db_games]

    if len(existing_titles) >= 10:
        # Already have 10 scored games — use DB data
        top_games = [
            {'title': g['title'], 'rank': i + 1, 'source': 'db', 'score': g['critic_score']}
            for i, g in enumerate(db_games)
        ]
        return json.dumps(top_games)

    # Need AI to fill remaining spots
    prompt = _build_top_games_prompt(system_name, existing_titles)

    try:
        raw_text = call_fn(prompt, api_key, model, **(call_kwargs or {}))
        if raw_text:
            ai_data = _parse_museum_response(raw_text)
            ai_games = ai_data.get('top_games', [])

            # Combine: DB games first, then AI suggestions
            top_games = [
                {'title': g['title'], 'rank': i + 1, 'source': 'db', 'score': g['critic_score']}
                for i, g in enumerate(db_games)
            ]

            rank = len(top_games) + 1
            for ag in ai_games:
                if rank > 10:
                    break
                title = ag.get('title', '') if isinstance(ag, dict) else str(ag)
                if title and title not in existing_titles:
                    top_games.append({'title': title, 'rank': rank, 'source': 'ai'})
                    existing_titles.append(title)
                    rank += 1

            return json.dumps(top_games)
    except Exception as e:
        logger.warning(f"Museum: Top games AI error for {system_name}: {e}")

    # Fallback: just return DB games
    top_games = [
        {'title': g['title'], 'rank': i + 1, 'source': 'db', 'score': g['critic_score']}
        for i, g in enumerate(db_games)
    ]
    return json.dumps(top_games) if top_games else '[]'


def with_top_games(conn, system_id, system_name, call_fn, api_key, model, call_kwargs, main):
    """(main(), top-games JSON). When the list needs the AI, that call runs
    beside `main` (the history call) instead of after it (PASS-59-393)."""
    from concurrent.futures import ThreadPoolExecutor
    db_games = top_games_db(conn, system_id)
    if len(db_games) >= 10:
        return main(), top_games_json(db_games, system_name, call_fn, api_key, model,
                                      call_kwargs)
    with ThreadPoolExecutor(max_workers=1) as pool:
        top = pool.submit(top_games_json, db_games, system_name, call_fn, api_key,
                          model, call_kwargs)
        return main(), top.result()


# PASS-59-181 — the console facts, asked for in the full prompt and alone.
_FACT_FIELDS_PROMPT = """\
- "discontinued": The year the system stopped being made, as a number, or null if it is still made or you are not sure.
- "units_sold": Units sold worldwide, as a whole number, or null if you are not sure.
- "launch_price": The launch price in its main market with the currency, such as "US$199", or null if you are not sure.
- "rival": The name of its main competitor at the time, or null if it had none.
"""


def _build_facts_prompt(system_name, specs):
    """Ask for the console facts alone, for a console whose history exists."""
    specs_context = "".join(f"\n  {key}: {val}" for key, val in specs.items())
    if specs_context:
        specs_context = "\nKnown specifications:" + specs_context
    return f"""You are a gaming history expert. Give facts about the "{system_name}" gaming system.
{specs_context}

Return a JSON object with exactly these fields:
{_FACT_FIELDS_PROMPT}
Rules:
- Return ONLY valid JSON. No markdown, no code fences.
- Be factually accurate. Use null rather than guess.
"""


def _build_museum_prompt(system_name, specs):
    """Build AI prompt for system history and summary."""
    specs_context = ""
    if specs:
        specs_lines = []
        for key, val in specs.items():
            specs_lines.append(f"  {key}: {val}")
        specs_context = "\nKnown specifications:\n" + "\n".join(specs_lines)

    return f"""You are a gaming history expert. Write about the "{system_name}" gaming system.
{specs_context}

Return a JSON object with exactly these fields:
- "history": A detailed 3-5 paragraph history of the system. Cover its development, launch, notable features, market reception, legacy, and impact on the gaming industry. Write in an engaging, encyclopedic style. Use plain text paragraphs separated by newlines.
- "summary": A concise 1-2 sentence summary of the system suitable for a card/preview.
{_FACT_FIELDS_PROMPT}
Rules:
- Return ONLY valid JSON. No markdown, no code fences.
- Be factually accurate. If unsure about details, focus on what is well-known.
- Do not include specs in the history — those are displayed separately.
"""


def _build_top_games_prompt(system_name, existing_titles):
    """Build AI prompt for top games suggestions."""
    exclude = ""
    if existing_titles:
        exclude = f"\nAlready have these titles (do NOT repeat them): {', '.join(existing_titles[:10])}"

    need = 10 - len(existing_titles)

    return f"""You are a gaming expert. List the top {need} most acclaimed/beloved games for the "{system_name}".
{exclude}

Return a JSON object with exactly this field:
- "top_games": An array of objects, each with "title" (string, game name only — no platform suffixes).

Rules:
- Return ONLY valid JSON. No markdown, no code fences.
- Order by how universally acclaimed/important the game is for this platform.
- Use the most common English title for each game.
"""


def _parse_museum_response(raw_text):
    """Parse AI response JSON for museum content."""
    import re

    if not raw_text:
        return {}

    text = raw_text.strip()

    # Strip markdown code fences
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*\n?', '', text)
        text = re.sub(r'\n?```\s*$', '', text)
        text = text.strip()

    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    # Try to find JSON object in text
    match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass

    # Try more aggressive extraction for nested JSON
    brace_start = text.find('{')
    if brace_start >= 0:
        depth = 0
        for i in range(brace_start, len(text)):
            if text[i] == '{':
                depth += 1
            elif text[i] == '}':
                depth -= 1
                if depth == 0:
                    try:
                        data = json.loads(text[brace_start:i + 1])
                        if isinstance(data, dict):
                            return data
                    except json.JSONDecodeError:
                        break

    logger.warning(f"Museum: Failed to parse AI response: {text[:200]}")
    return {}


# PASS-59-181 — the console facts the museum views show. The limits hold for
# the AI's answers and an editor's corrections alike.
FACT_YEARS = (1950, 2100)
FACT_TEXT_MAX = {'launch_price': 40, 'rival': 120}
# More than any console has sold, and well inside SQLite's 64-bit integer.
UNITS_SOLD_MAX = 10 ** 10


def clean_museum_facts(data):
    """The facts an AI answer gives that fit their columns; the rest dropped.

    A year written with a region ("1995 (NA)") keeps the year; a sales figure
    in words goes through the game scraper's parse_units_sold.
    """
    import re
    from scraper.scrape_ai import parse_units_sold

    facts = {}
    year = data.get('discontinued')
    if isinstance(year, str):
        m = re.match(r'\s*(\d{4})\b', year)
        year = int(m.group(1)) if m else None
    if isinstance(year, int) and not isinstance(year, bool) \
            and FACT_YEARS[0] <= year <= FACT_YEARS[1]:
        facts['discontinued'] = year
    sold = parse_units_sold(data.get('units_sold'))
    if sold and sold <= UNITS_SOLD_MAX:
        facts['units_sold'] = sold
    for key, limit in FACT_TEXT_MAX.items():
        text = data.get(key)
        if isinstance(text, str) and text.strip() and len(text.strip()) <= limit:
            facts[key] = text.strip()
    return facts


def save_museum_content(conn, system_id, history, summary, top_games_json, provider, facts):
    """Store one console's AI-written museum content; the caller commits.

    The facts are written only while no editor has corrected them
    (facts_manual = 0); a fact the AI did not give is stored empty. A history,
    summary or top games list the AI did not give keeps the stored one.
    """
    now = datetime.now(timezone.utc).isoformat()
    conn.execute("""
        INSERT INTO system_museum (system_id, history, summary, top_games, generated_at,
                                   generated_by, discontinued, units_sold, launch_price, rival)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(system_id) DO UPDATE SET
            history = COALESCE(NULLIF(excluded.history, ''), history),
            summary = COALESCE(NULLIF(excluded.summary, ''), summary),
            top_games = COALESCE(NULLIF(NULLIF(excluded.top_games, ''), '[]'), top_games),
            generated_at = excluded.generated_at,
            generated_by = excluded.generated_by,
            discontinued = CASE WHEN facts_manual = 1 THEN discontinued ELSE excluded.discontinued END,
            units_sold = CASE WHEN facts_manual = 1 THEN units_sold ELSE excluded.units_sold END,
            launch_price = CASE WHEN facts_manual = 1 THEN launch_price ELSE excluded.launch_price END,
            rival = CASE WHEN facts_manual = 1 THEN rival ELSE excluded.rival END
    """, (system_id, history, summary, top_games_json, now, provider,
          facts.get('discontinued'), facts.get('units_sold'),
          facts.get('launch_price'), facts.get('rival')))
    return now


def fill_missing_facts(conn, system_id, system_name, specs, call_fn, api_key, model, call_kwargs):
    """Ask the AI for the facts of a console written before they existed.

    Only where none is stored and no editor has corrected them; the history
    is left as it is. True when facts were stored; the caller commits.
    None when nothing was asked (facts there or corrected), False when the
    AI was asked and gave none (PASS-59-441: the caller waits on that).
    """
    row = conn.execute("""
        SELECT 1 FROM system_museum WHERE system_id = ? AND facts_manual = 0
          AND discontinued IS NULL AND units_sold IS NULL
          AND launch_price IS NULL AND rival IS NULL
    """, (system_id,)).fetchone()
    if not row:
        return None
    facts = clean_museum_facts(_parse_museum_response(
        call_fn(_build_facts_prompt(system_name, specs), api_key, model, **call_kwargs)))
    if not facts:
        return False
    conn.execute("""
        UPDATE system_museum SET discontinued = ?, units_sold = ?, launch_price = ?, rival = ?
        WHERE system_id = ? AND facts_manual = 0
    """, (facts.get('discontinued'), facts.get('units_sold'),
          facts.get('launch_price'), facts.get('rival'), system_id))
    return True
