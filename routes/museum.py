# =============================================================================
# RETRODB - Museum Blueprint
# =============================================================================
# Gaming system encyclopedia — AI-generated history, specs, top games,
# and controller gallery for each system.
# =============================================================================

from flask import Blueprint, render_template, jsonify, request
from flask_babel import gettext as _
from services.api_helpers import job_reply
import json
import os
import re
import secrets
import logging
import requests


import config
from services.database import get_request_db, query
from services.i18n_labels import N_
from services.image_utils import ALLOWED_IMAGE_FORMATS
from services.auth import login_required, editor_required
from services.jobs.base import _commit_with_retry
from services.system_catalog import SYSTEM_SPECS
from services import hardware_models, museum_versions, museum_views, trademark_owners

logger = logging.getLogger(__name__)

bp = Blueprint('museum', __name__)

# =============================================================================
# GENERATION ORDER — Timeline grouping for landing page
# =============================================================================

GENERATION_ORDER = [
    '1st Generation',
    '1st/2nd Generation (Handheld)',
    '2nd Generation',
    '3rd Generation',
    '4th Generation',
    '4th Generation (Handheld)',
    '5th Generation',
    '5th Generation (Handheld)',
    '6th Generation',
    '6th Generation (Handheld)',
    '7th Generation',
    '7th Generation (Handheld)',
    '8th Generation',
    '8th Generation (Handheld)',
    '8th/9th Generation (Hybrid)',
    '9th Generation',
    'Computers',
    'Arcade',
    'Other',
]

# Friendly display names for generation groups
GENERATION_DISPLAY = {
    '1st Generation': N_('1st Generation'),
    '1st/2nd Generation (Handheld)': N_('1st/2nd Generation Handhelds'),
    '2nd Generation': N_('2nd Generation'),
    '3rd Generation': N_('3rd Generation'),
    '4th Generation': N_('4th Generation'),
    '4th Generation (Handheld)': N_('4th Generation Handhelds'),
    '5th Generation': N_('5th Generation'),
    '5th Generation (Handheld)': N_('5th Generation Handhelds'),
    '6th Generation': N_('6th Generation'),
    '6th Generation (Handheld)': N_('6th Generation Handhelds'),
    '7th Generation': N_('7th Generation'),
    '7th Generation (Handheld)': N_('7th Generation Handhelds'),
    '8th Generation': N_('8th Generation'),
    '8th Generation (Handheld)': N_('8th Generation Handhelds'),
    '8th/9th Generation (Hybrid)': N_('8th/9th Generation Hybrid'),
    '9th Generation': N_('9th Generation'),
    'Computers': N_('Computers'),
    'Arcade': N_('Arcade'),
    'Other': N_('Other'),
}

# Era descriptions for timeline context
GENERATION_ERAS = {
    '1st Generation': '1972–1980',
    '1st/2nd Generation (Handheld)': '1980–1991',
    '2nd Generation': '1976–1992',
    '3rd Generation': '1983–1992',
    '4th Generation': '1987–1996',
    '4th Generation (Handheld)': '1989–1998',
    '5th Generation': '1993–2002',
    '5th Generation (Handheld)': '1998–2003',
    '6th Generation': '1998–2006',
    '6th Generation (Handheld)': '2001–2005',
    '7th Generation': '2005–2012',
    '7th Generation (Handheld)': '2004–2013',
    '8th Generation': '2012–2020',
    '8th Generation (Handheld)': '2011–2019',
    '8th/9th Generation (Hybrid)': N_('2017–Present'),
    '9th Generation': N_('2020–Present'),
    'Computers': N_('Various'),
    'Arcade': N_('Various'),
    'Other': N_('Various'),
}


# =============================================================================
# HELPERS
# =============================================================================

def _controller_dirs():
    """Where controller pictures live: the user folder an update keeps
    (IMAGE_PATH) first, then the pictures shipped in the bundle. A source
    install has one folder for both (PASS-59-249)."""
    return (os.path.join(config.IMAGE_PATH, 'controllers'),
            os.path.join(config.STATIC_PATH, 'images', 'controllers'))


def _controller_image_file(name):
    """The file for controller picture `name`, or None when neither folder has it."""
    for folder in _controller_dirs():
        path = os.path.join(folder, name)
        if os.path.isfile(path):
            return path
    return None


def _find_hardware_image(folder):
    """Find a hardware image for the given system folder."""
    # Hardware pictures are named in lower case; the user folder comes first,
    # as in the route that serves /static/images.
    name = folder.lower()
    for root in (config.IMAGE_PATH, os.path.join(config.STATIC_PATH, 'images')):
        for ext in ('.webp', '.png', '.jpg', '.jpeg'):
            if os.path.isfile(os.path.join(root, 'hardware', name + ext)):
                return f"images/hardware/{name}{ext}"
    return None


def _get_top_games(system_id, museum_data):
    """Get top 10 games combining DB critic scores and AI-cached data."""
    db = get_request_db()

    from services.jobs.museum import top_games_db
    db_games = top_games_db(db, system_id)

    top_games = []
    seen_titles = set()

    for i, g in enumerate(db_games):
        top_games.append({
            'rank': i + 1,
            'title': g['title'],
            'score': g['critic_score'],
            'boxart': g['boxart'],
            'game_id': g['id'],
            'source': 'db',
        })
        seen_titles.add(g['title'])

    # Supplement with AI suggestions if < 10
    if len(top_games) < 10 and museum_data and museum_data['top_games']:
        try:
            ai_games = json.loads(museum_data['top_games'])
            for ag in ai_games:
                if len(top_games) >= 10:
                    break
                # A stored 'db' entry is a copy of the query above, which
                # decides what of the library's own is listed now.
                if isinstance(ag, dict) and ag.get('source') == 'db':
                    continue
                title = ag.get('title', '') if isinstance(ag, dict) else str(ag)
                if title and title not in seen_titles:
                    top_games.append({
                        'rank': len(top_games) + 1,
                        'title': title,
                        'score': ag.get('score') if isinstance(ag, dict) else None,
                        'boxart': None,
                        'game_id': None,
                        'source': 'ai',
                    })
                    seen_titles.add(title)
        except (json.JSONDecodeError, TypeError) as exc:
            # Pass 41.11.A — log the decode failure at WARNING so an operator
            # can prompt the next museum generation (the LLM occasionally
            # returns truncated JSON). Previously a bare `pass` left the
            # admin with an empty top-games list and no breadcrumb.
            logger.warning(
                "Museum top_games JSON decode failed for system_id=%s: %s",
                system_id,
                exc,
            )

    return top_games


# SYSTEM_TYPE_MAP calls this Arcade, but a folder named only after Sega may
# hold anything.
_NOT_ARCADE_BOARDS = frozenset({'sega'})


def _map_type(folder):
    """SYSTEM_TYPE_MAP's kind for a folder as the museum reads it, or None."""
    from services.game_utils import SYSTEM_TYPE_MAP
    return None if folder in _NOT_ARCADE_BOARDS else SYSTEM_TYPE_MAP.get(folder)


def _get_system_type(folder):
    """The museum's kind for a folder: the shared map's, unless that is Console
    or missing; then a guess from the folder name and catalogue generation."""
    mapped = _map_type(folder)
    if mapped in ('Computer', 'Engine', 'Handheld', 'Arcade'):
        return mapped
    if 'arcade' in folder.lower():
        return 'Arcade'
    gen = SYSTEM_SPECS.get(folder, {}).get('generation', '')
    if 'Handheld' in gen or 'Hybrid' in gen:
        return 'Handheld'
    return 'Console'


# =============================================================================
# PAGE ROUTES
# =============================================================================

def _museum_view():
    """The view to show (PASS-59-181): ?view= first, then the person's saved
    choice, then the hall."""
    from flask import g
    from services.settings_validators import MUSEUM_VIEWS
    asked = request.args.get('view')
    if asked in MUSEUM_VIEWS:
        return asked
    saved = (g.get('user_settings') or {}).get('museum_view')
    return saved if saved in MUSEUM_VIEWS else MUSEUM_VIEWS[0]


def _generation_of(folder):
    """The catalogue generation, or a bucket for systems it has none for."""
    gen = SYSTEM_SPECS.get(folder, {}).get('generation', '')
    if gen:
        return gen
    buckets = {'Computer': 'Computers', 'Arcade': 'Arcade'}
    return buckets.get(_map_type(folder), 'Other')


def _museum_entries(db):
    """Every system in the library with what the museum knows about it."""
    systems = db.execute("""
        SELECT s.id, s.name, s.folder, COUNT(g.id) as game_count
        FROM systems s
        LEFT JOIN games g ON g.system_id = s.id
        GROUP BY s.id
        ORDER BY s.name
    """).fetchall()
    museum_data = {row['system_id']: row for row in db.execute(
        "SELECT system_id, summary, history, discontinued, units_sold, launch_price, rival "
        "FROM system_museum").fetchall()}

    entries = []
    for system in systems:
        folder = system['folder']
        specs = SYSTEM_SPECS.get(folder, {})
        info = museum_data.get(system['id'])
        year = museum_views.first_year(specs.get('released'))
        entries.append({
            'id': system['id'],
            'name': system['name'],
            'folder': folder,
            'game_count': system['game_count'],
            'hw_image': _find_hardware_image(folder),
            'manufacturer': specs.get('manufacturer', ''),
            'released': specs.get('released', ''),
            'first_year': year,
            'sort_year': year or 9999,   # undated last; Jinja's sort cannot order None
            'generation': _generation_of(folder),
            'cpu_mhz': museum_views.cpu_mhz(specs.get('cpu')),
            'ram_kb': museum_views.ram_kb(specs.get('ram')),
            'summary': (info['summary'] if info else '') or '',
            'has_content': bool(info and info['history']),
            'discontinued': info['discontinued'] if info else None,
            'units_sold': info['units_sold'] if info else None,
            'launch_price': info['launch_price'] if info else None,
            'rival': info['rival'] if info else None,
            'system_type': _get_system_type(folder),
        })
    return museum_views.add_maker_tones(entries)


@bp.route('/museum')
@login_required
def museum():
    """Museum landing page in the person's view: hall, gallery or encyclopedia."""
    entries = _museum_entries(get_request_db())

    generations = {}
    for entry in entries:
        generations.setdefault(entry['generation'], []).append(entry)

    # Sort into ordered list of (gen_name, display_name, era, systems)
    sorted_generations = []
    for gen_key in GENERATION_ORDER:
        if gen_key in generations:
            sorted_generations.append((
                gen_key,
                _(GENERATION_DISPLAY[gen_key]),
                _(GENERATION_ERAS[gen_key]) if gen_key in GENERATION_ERAS else '',
                generations[gen_key],
            ))
    # Add any unlisted generations at the end
    for gen_key, sys_list in generations.items():
        if gen_key not in GENERATION_ORDER:
            sorted_generations.append((gen_key, gen_key, '', sys_list))

    # The gallery's wings, in order: one for each kind _get_system_type gives.
    wings = [('Console', _('Home consoles')), ('Handheld', _('Handhelds')),
             ('Computer', _('Computers')), ('Arcade', _('Arcade')), ('Engine', _('Game engines'))]

    view = _museum_view()
    return render_template(f'museum/{view}.html',
                           museum_view=view,
                           wings=wings,
                           entries=entries,
                           generations=sorted_generations,
                           chart=museum_views.lifespan_chart(entries),
                           letters=museum_views.letter_groups(entries),
                           families=museum_views.family_lines(entries),
                           trademark_owners=trademark_owners.owners(e['manufacturer'] for e in entries),
                           spotlight=_spotlight(entries),
                           total_systems=len(entries),
                           content_count=sum(1 for e in entries if e['has_content']))


def _photo_credit(stored):
    """A shipped photo's {author, licence, page}, or None (PASS-59-350)."""
    try:
        credit = json.loads(stored) if stored else None
    except ValueError:
        return None
    return credit if isinstance(credit, dict) else None


def _spotlight(entries):
    """The gallery's exhibit in the spotlight: a different one each visit,
    from those with a photo and a summary where there are any."""
    import random
    shown = [e for e in entries if e['hw_image'] and e['summary']] or entries
    return random.choice(shown) if shown else None


def _library_stats(db, system_id, top_games):
    """The person's own games for one system: how many, how many played,
    how many of the top 10 they own, and the year most of them came out."""
    from flask import g
    user_id = g.user['id'] if g.get('user') else None
    games = db.execute("SELECT COUNT(*) FROM games WHERE system_id = ?", (system_id,)).fetchone()[0]
    played = db.execute("""
        SELECT COUNT(*) FROM user_game_status ugs JOIN games g ON g.id = ugs.game_id
        WHERE g.system_id = ? AND ugs.user_id = ? AND ugs.status != 'not_started'
    """, (system_id, user_id)).fetchone()[0]
    busiest = db.execute("""
        SELECT substr(release_date, 1, 4) AS year FROM games
        WHERE system_id = ? AND release_date GLOB '[0-9][0-9][0-9][0-9]*'
        GROUP BY year ORDER BY COUNT(*) DESC, year LIMIT 1
    """, (system_id,)).fetchone()
    return {
        'games': games,
        'played': played,
        'top_owned': sum(1 for t in top_games if t.get('game_id')),
        'top_total': len(top_games),
        'busiest_year': busiest[0] if busiest else None,
    }


@bp.route('/museum/<int:system_id>')
@login_required
def museum_system(system_id):
    """Per-system museum page."""
    db = get_request_db()

    system = db.execute(
        "SELECT id, name, folder FROM systems WHERE id = ?", (system_id,)
    ).fetchone()
    if not system:
        return render_template(f'museum/{_museum_view()}_system.html', system=None,
                               error=_('System not found')), 404

    folder = system['folder']
    specs = SYSTEM_SPECS.get(folder, {})
    hw_image = _find_hardware_image(folder)

    # Museum content
    museum_data = db.execute(
        "SELECT * FROM system_museum WHERE system_id = ?", (system_id,)
    ).fetchone()

    # Top games
    top_games = _get_top_games(system_id, museum_data)

    # Controllers for this system (validate images exist on disk)
    controllers_raw = db.execute(
        """SELECT c.* FROM controllers c
           JOIN system_controllers sc ON c.id = sc.controller_id
           WHERE sc.system_id = ?
           ORDER BY c.sort_order, c.name""",
        (system_id,)
    ).fetchall()

    controllers = []
    # Pass 41.11.B — a GET handler must not mutate shared DB state (RFC 7231
    # GET-idempotency). The previous shape ran `UPDATE controllers SET
    # image = NULL` from inside this view, meaning one user's page load
    # rewrote globally-visible state. Clear stale refs in the in-memory
    # render dict only; persistent cleanup runs from POST
    # /api/museum/cleanup-controller-images (admins and editors) below.
    for ctrl in controllers_raw:
        ctrl = dict(ctrl)
        if ctrl.get('image') and not _controller_image_file(ctrl['image']):
            ctrl['image'] = None
        ctrl['model'] = trademark_owners.with_owner(
            hardware_models.for_controller(ctrl['name']),
            ctrl.get('manufacturer') or specs.get('manufacturer'))
        ctrl['credit'] = _photo_credit(ctrl.get('photo_credit')) if ctrl['image'] else None
        controllers.append(ctrl)
    # PASS-59-350 — light guns sit with the controllers; everything else that
    # plugs in (memory cards, adapters, modems...) has its own tab.
    peripherals = [c for c in controllers if c.get('kind') == 'peripheral']
    controllers = [c for c in controllers if c.get('kind') != 'peripheral']

    # Turnable 3D models (PASS-59-345); each one's credit is written once.
    hw_model = trademark_owners.with_owner(hardware_models.for_system(folder), specs.get('manufacturer'))
    page_models = [m for m in [hw_model] + [c['model'] for c in controllers + peripherals] if m]

    # PASS-59-181 — what the views add: the console's life, its place in its
    # maker's line, its rival, and the person's own games for it.
    entries = _museum_entries(db)
    entry = next(e for e in entries if e['id'] == system_id)
    before, after = museum_views.neighbours(entries, entry)
    library = _library_stats(db, system_id, top_games)
    game_count = library['games']

    view = _museum_view()
    return render_template(f'museum/{view}_system.html',
                           museum_view=view,
                           entry=entry,
                           entries=entries,
                           life=museum_views.life_events(specs.get('released'), entry['discontinued']),
                           family=museum_views.family_line(entries, entry),
                           before=before,
                           after=after,
                           rival=museum_views.find_rival(entry['rival'], entries),
                           library=library,
                           system=system,
                           specs=specs,
                           hw_image=hw_image,
                           hw_model=hw_model,
                           page_models=list({m['key']: m for m in page_models}.values()),
                           museum_data=museum_data,
                           top_games=top_games,
                           controllers=controllers,
                           peripherals=peripherals,
                           version_count=len(museum_versions.for_system(folder)),
                           trademark_owners=trademark_owners.owners(
                               [specs.get('manufacturer')]
                               + [c.get('manufacturer') for c in controllers + peripherals]),
                           game_count=game_count)


@bp.route('/museum/<int:system_id>/versions')
@login_required
def museum_system_versions(system_id):
    """How one console evolved (PASS-59-876): ?v= picks a version, ?a= and ?b=
    compare two. An unknown version falls back to the first, an unknown ?b= to
    the last."""
    system = get_request_db().execute(
        "SELECT id, name, folder FROM systems WHERE id = ?", (system_id,)).fetchone()
    versions = museum_versions.for_system(system['folder']) if system else ()
    if not versions:
        return render_template('museum/versions.html', system=None), 404

    sizes = [v['size'] for v in versions if v.get('size')]
    page = {'system': system, 'versions': versions, 'photos': museum_versions.PHOTOS,
            'photo_dir': museum_versions.PHOTO_DIR,
            'trademark_owners': trademark_owners.owners(
                [SYSTEM_SPECS.get(system['folder'], {}).get('manufacturer')]),
            'widest': max((s[0] for s in sizes), default=0),
            'tallest': max((s[1] for s in sizes), default=0)}
    if 'a' in request.args or 'b' in request.args:
        a = museum_versions.position(versions, request.args.get('a'))
        b = museum_versions.position(versions, request.args.get('b'), default=len(versions) - 1)
        return render_template('museum/versions.html', **page, a=a, b=b,
                               rows=museum_versions.compare_rows(versions[a], versions[b]),
                               outside=museum_versions.changes_between(versions, a, b, 'outside'),
                               inside=museum_versions.changes_between(versions, a, b, 'inside'))
    n = museum_versions.position(versions, request.args.get('v'))
    shot = request.args.get('photo')
    if shot not in versions[n]['photos']:
        shot = next(iter(versions[n]['photos']), None)
    return render_template('museum/versions.html', **page, n=n, shot=shot,
                           features=museum_versions.FEATURES)


# =============================================================================
# API ROUTES — AI Generation
# =============================================================================

@bp.route('/api/museum/generate/<int:system_id>', methods=['POST'])
@editor_required
def generate_system(system_id):
    """Generate AI content for a single system."""
    from scraper.scrape_ai import get_active_provider, provider_call
    from services.jobs.museum import (
        _build_museum_prompt, _parse_museum_response, clean_museum_facts, save_museum_content,
    )

    db = get_request_db()
    system = db.execute(
        "SELECT id, name, folder FROM systems WHERE id = ?", (system_id,)
    ).fetchone()
    if not system:
        return jsonify({'success': False, 'error': _('System not found')}), 404

    provider_config = get_active_provider()
    if not provider_config:
        return jsonify({'success': False, 'error': _('No AI provider configured')}), 400

    provider = provider_config['provider']
    api_key = provider_config['api_key']
    model = provider_config['model']

    call_fn, kwargs = provider_call(provider_config)

    if not call_fn:
        return jsonify({'success': False, 'error': _('Unknown provider: %(provider)s') % {'provider': provider}}), 400

    specs = SYSTEM_SPECS.get(system['folder'], {})
    prompt = _build_museum_prompt(system['name'], specs)

    # PASS-59-63 — the bulk job's top-games logic, shared rather than copied:
    # stores the DB's ten when it has them, keeps critic scores, passes
    # call kwargs, and falls back to the DB games instead of '[]'. Its AI
    # call runs beside the history call (PASS-59-393).
    from services.jobs.museum import with_top_games
    raw_text, top_games_json = with_top_games(
        db, system_id, system['name'], call_fn, api_key, model, kwargs,
        lambda: call_fn(prompt, api_key, model, **kwargs))
    if not raw_text:
        return jsonify({'success': False, 'error': _('Empty AI response')}), 500

    data = _parse_museum_response(raw_text)
    history = data.get('history', '')
    summary = data.get('summary', '')

    if not history and not summary:
        return jsonify({'success': False, 'error': _('No usable content in AI response')}), 500

    now = save_museum_content(db, system_id, history, summary, top_games_json,
                              provider, clean_museum_facts(data))
    db.commit()

    return jsonify({
        'success': True,
        'history': history,
        'summary': summary,
        'generated_by': provider,
        'generated_at': now,
    })


@bp.route('/api/museum/facts/<int:system_id>', methods=['POST'])
@editor_required
def save_facts(system_id):
    """An editor's correction of one console's facts (PASS-59-181).

    The body is the whole set: a fact left out or empty is cleared. Once
    saved, facts_manual keeps the AI history writer from replacing them.
    """
    from services.api_helpers import error
    from services.jobs.museum import FACT_TEXT_MAX, FACT_YEARS, UNITS_SOLD_MAX

    db = get_request_db()
    if not db.execute("SELECT 1 FROM systems WHERE id = ?", (system_id,)).fetchone():
        return error(_('System not found'), 404)

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    year = data.get('discontinued')
    if year is not None and (not isinstance(year, int) or isinstance(year, bool)
                             or not FACT_YEARS[0] <= year <= FACT_YEARS[1]):
        return error(_('The year must be between %(low)d and %(high)d.')
                     % {'low': FACT_YEARS[0], 'high': FACT_YEARS[1]}, code=422, field='discontinued')
    sold = data.get('units_sold')
    if sold is not None and (not isinstance(sold, int) or isinstance(sold, bool) or sold < 0):
        return error(_('Units sold must be a whole number.'), code=422, field='units_sold')
    if sold is not None and sold > UNITS_SOLD_MAX:
        return error(_('Units sold is too large.'), code=422, field='units_sold')
    texts = {}
    for key, limit in FACT_TEXT_MAX.items():
        value = data.get(key) or ''
        if not isinstance(value, str) or len(value.strip()) > limit:
            return error(_('Keep this to %(limit)d characters.') % {'limit': limit},
                         code=422, field=key)
        texts[key] = value.strip() or None

    db.execute("""
        INSERT INTO system_museum (system_id, discontinued, units_sold, launch_price, rival, facts_manual)
        VALUES (?, ?, ?, ?, ?, 1)
        ON CONFLICT(system_id) DO UPDATE SET
            discontinued = excluded.discontinued,
            units_sold = excluded.units_sold,
            launch_price = excluded.launch_price,
            rival = excluded.rival,
            facts_manual = 1
    """, (system_id, year, sold, texts['launch_price'], texts['rival']))
    db.commit()
    return jsonify({'success': True})


@bp.route('/api/museum/generate-all', methods=['POST'])
@editor_required
def generate_all():
    """Start bulk AI generation for all systems."""
    from services.jobs import museum_generate_job

    from services.api_helpers import error

    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return error(_('Request body must be a JSON object'), 400)
    overwrite = data.get('overwrite', False)
    result = museum_generate_job.start(overwrite=overwrite)
    return job_reply(result)


@bp.route('/api/museum/generate-status')
@login_required
def generate_status():
    """Poll bulk generation progress."""
    from services.jobs import museum_generate_job
    return jsonify(museum_generate_job.get_status())


@bp.route('/api/museum/cancel-generate', methods=['POST'])
@editor_required
def cancel_generate():
    """Cancel running bulk generation."""
    from services.jobs import museum_generate_job
    result = museum_generate_job.cancel()
    return job_reply(result)


@bp.route('/api/museum/cleanup-controller-images', methods=['POST'])
@editor_required
def cleanup_controller_images():
    """Pass 41.11.B — admin- or editor-triggered persistent cleanup of stale controller
    image references. The per-system museum page no longer mutates DB state
    inside its GET handler (it just nulls the in-memory render dict for
    missing files). Operators can invoke this endpoint to do the persistent
    sweep when they notice broken thumbnails.
    """
    db = get_request_db()
    rows = db.execute(
        "SELECT id, image FROM controllers WHERE image IS NOT NULL AND image != ''"
    ).fetchall()
    cleared = 0
    for row in rows:
        if not _controller_image_file(row['image']):
            db.execute(
                "UPDATE controllers SET image = NULL WHERE id = ? AND image = ?",
                (row['id'], row['image']),
            )
            cleared += 1
    db.commit()
    logger.info("Museum: cleanup-controller-images cleared %d stale refs", cleared)
    return jsonify({'success': True, 'cleared': cleared, 'scanned': len(rows)})


# =============================================================================
# API ROUTES — Controller Images
# =============================================================================

def own_photo_name(controller_id):
    """`<id>.webp`, or a new name while a controller of another name shows that
    file: one renamed after sharing it keeps its picture."""
    name = f"{controller_id}.webp"
    shared = query(
        "SELECT 1 FROM controllers WHERE image = ? AND name != "
        "(SELECT name FROM controllers WHERE id = ?)", (name, controller_id), one=True)
    return f"{controller_id}-{secrets.token_hex(4)}.webp" if shared else name


def _persist_controller_image(controller_id, image_data, filename=None, cut_out=False):
    """Save image_data as ``controllers/<controller_id>.webp`` (RGBA, cropped, standardized).

    The caller writes the row with ``_store_controller_photo``
    (``_fetch_and_process_image`` returns the filename to its caller, which
    does so).

    ``filename`` saves under another name (the bulk fetch's own, moved into
    place only when it fills the row).

    ``cut_out``: its background was just removed, so a small one is enlarged
    with Lanczos and the upscale helper is not loaded beside the
    background-removal helper (PASS-59-394).

    Returns the saved filename on success, None on failure.
    """
    from PIL import Image
    import io
    try:
        img = Image.open(io.BytesIO(bytes(image_data)), formats=ALLOWED_IMAGE_FORMATS)
        from services.image_utils import _upright
        img = _upright(img).convert('RGBA')
        img = _crop_to_content(img)

        controllers_dir = _controller_dirs()[0]
        os.makedirs(controllers_dir, exist_ok=True)

        filename = filename or own_photo_name(controller_id)
        filepath = os.path.join(controllers_dir, filename)
        # Written beside it and moved into place, so a full disk or a crash
        # never leaves a broken picture where the old one was (PASS-59-372).
        partial = os.path.join(controllers_dir, f".{controller_id}-{secrets.token_hex(4)}.webp")
        try:
            img.save(partial, 'WEBP', quality=85)

            from services.image_utils import plain_upscale, standardize_downloaded_image
            token = plain_upscale.set(cut_out)
            try:
                standardize_downloaded_image(partial, 'controllers')
            except Exception as e:
                logger.warning(f"Museum: Picture clean-up failed for controller {controller_id}: {e}")
            finally:
                plain_upscale.reset(token)

            os.replace(partial, filepath)
        finally:
            if os.path.exists(partial):
                os.remove(partial)
        return filename
    except Exception as e:
        logger.error(f"Museum: Failed to persist controller image for {controller_id}: {e}")
        return None


def _store_controller_photo(db, controller_id, filename, keep_credit=False,
                            only_empty=False, place=None):
    """Write a controller's new photo and share it with its same-named siblings.

    The row is marked edited, so a release never replaces the photo.
    keep_credit: it is the same photo (a cut-out), so the credit stays;
    otherwise the old photo's credit goes. only_empty: a row or sibling that
    has a photo keeps it. place() moves the file into place, once the row is
    known to take it and before the commit. Returns whether the row took it.
    """
    credit = '' if keep_credit else ', photo_credit = NULL'
    empty = " AND COALESCE(image, '') = ''" if only_empty else ''
    try:
        filled = db.execute(
            f"UPDATE controllers SET image = ?, edited = 1{credit} WHERE id = ?{empty}",
            (filename, controller_id)).rowcount
        if filled and place:
            place()
        _commit_with_retry(db)
    except Exception:
        db.rollback()
        raise
    if filled:
        _propagate_controller_image(db, controller_id, filename, only_empty)
    return bool(filled)


def _propagate_controller_image(db, controller_id, image_filename, only_empty=False):
    """Share a controller image with all sibling controllers (same name,
    different systems), with the credit the source row holds for it.
    only_empty (the bulk fetch) leaves a sibling that has a photo alone."""
    controller = db.execute(
        "SELECT name FROM controllers WHERE id = ?", (controller_id,)
    ).fetchone()
    if not controller:
        return
    siblings = db.execute(
        "SELECT id FROM controllers WHERE name = ? AND id != ?"
        + (" AND COALESCE(image, '') = ''" if only_empty else ""),
        (controller['name'], controller_id)
    ).fetchall()
    for sib in siblings:
        db.execute("UPDATE controllers SET image = ?, edited = 1, photo_credit = "
                   "(SELECT photo_credit FROM controllers WHERE id = ?) WHERE id = ?",
                   (image_filename, controller_id, sib['id']))
    if siblings:
        db.commit()
        logger.info(f"Museum: Propagated image to {len(siblings)} sibling controller(s) for '{controller['name']}'")


@bp.route('/api/museum/controller-image/<int:controller_id>', methods=['POST'])
@editor_required
def fetch_controller_image(controller_id):
    """Fetch and process a single controller image."""
    db = get_request_db()
    controller = db.execute(
        "SELECT id, name, manufacturer FROM controllers WHERE id = ?",
        (controller_id,)
    ).fetchone()
    if not controller:
        return jsonify({'success': False, 'error': _('Controller not found')}), 404

    # Get system name for search context
    system = db.execute(
        """SELECT s.name FROM systems s
           JOIN system_controllers sc ON s.id = sc.system_id
           WHERE sc.controller_id = ? LIMIT 1""",
        (controller_id,)
    ).fetchone()
    system_name = system['name'] if system else ''

    removebg_key = _get_removebg_key()
    result = _fetch_and_process_image(
        controller['id'], controller['name'], controller['manufacturer'] or '',
        system_name, removebg_key
    )

    if result:
        _store_controller_photo(db, controller_id, result)
        return jsonify({'success': True, 'image': result})

    return jsonify({'success': False, 'error': _('Could not find a suitable image for this controller')}), 404


@bp.route('/api/museum/controller-images-bulk/<int:system_id>', methods=['POST'])
@editor_required
def fetch_controller_images_bulk(system_id):
    """Start the background fetch of a system's missing controller images.

    PASS-59-116 — the search, download and background-removal loop runs in
    `museum_images_job`; the page polls the status route below.
    """
    from services.jobs import museum_images_job
    db = get_request_db()
    has_any = db.execute(
        "SELECT 1 FROM system_controllers WHERE system_id = ? LIMIT 1", (system_id,)
    ).fetchone()
    if not has_any:
        return jsonify({'success': False, 'error': _('No controllers found')}), 404
    result = museum_images_job.start(system_id)
    if not result['success']:
        return jsonify({'success': False, 'error': _('An image fetch is already running')}), 409
    return jsonify(result)


@bp.route('/api/museum/controller-images-bulk/status')
@login_required
def fetch_controller_images_bulk_status():
    """Status of the background controller-image fetch."""
    from services.jobs import museum_images_job
    return jsonify({'success': True, **museum_images_job.get_status()})


@bp.route('/api/museum/controller-images-bulk/cancel', methods=['POST'])
@editor_required
def fetch_controller_images_bulk_cancel():
    """Cancel the background controller-image fetch."""
    from services.jobs import museum_images_job
    return jsonify(museum_images_job.cancel())


@bp.route('/api/museum/controller-image-upload/<int:controller_id>', methods=['POST'])
@editor_required
def upload_controller_image(controller_id):
    """Upload a custom controller image, optionally remove background, save as webp."""
    from PIL import Image
    import io

    db = get_request_db()
    controller = db.execute(
        "SELECT id, name FROM controllers WHERE id = ?",
        (controller_id,)
    ).fetchone()
    if not controller:
        return jsonify({'success': False, 'error': _('Controller not found')}), 404

    if 'image' not in request.files:
        return jsonify({'success': False, 'error': _('No image file provided')}), 400

    file = request.files['image']
    if not file.filename:
        return jsonify({'success': False, 'error': _('No file selected')}), 400

    # Pass 25.4 — reject oversize uploads before reading the whole payload.
    # Werkzeug's MAX_CONTENT_LENGTH covers the full request body, but a single
    # /controller-image-upload with a 2 GB file still OOMs this process on
    # file.read(). Use the declared per-part Content-Length when present,
    # fall back to a byte budget on the stream read.
    max_upload = getattr(config, 'MUSEUM_UPLOAD_MAX_BYTES', 10 * 1024 * 1024)
    declared = getattr(file, 'content_length', 0) or 0
    if declared and declared > max_upload:
        return jsonify({
            'success': False,
            'error': _('File too large (%(size)s MB). Maximum is %(max)s MB.') % {
                'size': declared // (1024*1024),
                'max': max_upload // (1024*1024),
            },
        }), 413

    image_data = file.stream.read(max_upload + 1)
    if len(image_data) > max_upload:
        return jsonify({
            'success': False,
            'error': _('File too large (> %(max)s MB).') % {'max': max_upload // (1024*1024)},
        }), 413
    if len(image_data) < 100:
        return jsonify({'success': False, 'error': _('File is too small')}), 422

    # Validate it's actually an image
    try:
        img_check = Image.open(io.BytesIO(image_data), formats=ALLOWED_IMAGE_FORMATS)
        img_check.verify()
    except Exception:
        return jsonify({'success': False, 'error': _('Invalid image file')}), 422

    # Optionally remove background
    remove_bg = request.form.get('remove_bg', 'false') == 'true'
    warning = None
    if remove_bg:
        removebg_key = _get_removebg_key()
        processed = _remove_background(image_data, removebg_key)
        if processed is None:
            remove_bg = False   # saved as uploaded, background and all
            warning = _('Uploaded, but the background could not be removed.')
        else:
            image_data = processed

    # Save as webp
    filename = _persist_controller_image(controller_id, image_data, cut_out=remove_bg)
    if not filename:
        return jsonify({'success': False, 'error': _('Failed to process image')}), 500

    _store_controller_photo(db, controller_id, filename)

    logger.info(f"Museum: Uploaded image for {controller['name']}")
    reply = {'success': True, 'image': filename}
    if warning:
        reply['warning'] = warning
    return jsonify(reply)


@bp.route('/api/museum/controller-image-removebg/<int:controller_id>', methods=['POST'])
@editor_required
def remove_controller_bg(controller_id):
    """Re-process an existing controller image to remove its background."""
    db = get_request_db()
    controller = db.execute(
        "SELECT id, name, image FROM controllers WHERE id = ?",
        (controller_id,)
    ).fetchone()
    if not controller:
        return jsonify({'success': False, 'error': _('Controller not found')}), 404

    if not controller['image']:
        return jsonify({'success': False, 'error': _('No image to process')}), 409

    filepath = _controller_image_file(controller['image'])
    if not filepath:
        return jsonify({'success': False, 'error': _('Image file not found')}), 404

    try:
        with open(filepath, 'rb') as f:
            image_data = f.read()

        removebg_key = _get_removebg_key()
        processed = _remove_background(image_data, removebg_key)
    except Exception as e:
        logger.error(f"Museum: Failed to remove background for {controller['name']}: {e}")
        return jsonify({'success': False, 'error': _('Background removal failed')}), 500
    if processed is None:
        # Nothing was removed: the photo and its edited mark stay as they were.
        return jsonify({'success': False, 'error': _('Background removal failed')}), 502

    filename = _persist_controller_image(controller_id, processed, cut_out=True)
    if not filename:
        return jsonify({'success': False, 'error': _('Background removal failed')}), 500

    # The same photo with its background cut out, so its credit still applies.
    _store_controller_photo(db, controller_id, filename, keep_credit=True)

    logger.info(f"Museum: Removed background for {controller['name']}")
    return jsonify({'success': True, 'image': filename})


def _get_removebg_key():
    """Get remove.bg API key from scraper settings."""
    # `removebg_api_key` is added to scraper_settings.json by hand: the Settings
    # save does not take it, and merges into `api_keys` so it is kept.
    from scraper.scraper_manager import load_scraper_settings
    try:
        return load_scraper_settings().get('api_keys', {}).get('removebg_api_key', '')
    except Exception:
        return ''


def _crop_to_content(img):
    """Crop an RGBA image to its non-transparent content, removing blank space."""
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    return img


def _bing_image_search(query, max_results=10):
    """Search Bing Images and return a list of source image URLs.

    Parses image metadata from Bing's HTML search results — no API key needed.
    """
    import html as html_mod

    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml',
    }

    try:
        resp = requests.get(
            'https://www.bing.com/images/search',
            params={
                'q': query,
                'form': 'HDRSC2',
                'first': '1',
                'qft': '+filterui:imagesize-large+filterui:photo-photo',
            },
            headers=headers,
            timeout=10,
        )
        if resp.status_code != 200:
            logger.warning(f"Museum: Bing image search returned {resp.status_code}")
            return []

        # Bing embeds image metadata as JSON in 'iusc' class elements
        m_matches = re.findall(r'class="iusc"[^>]*m="([^"]*)"', resp.text)
        urls = []
        for m in m_matches[:max_results]:
            decoded = html_mod.unescape(m)
            try:
                data = json.loads(decoded)
                murl = data.get('murl', '')
                if murl and murl.startswith('http'):
                    urls.append(murl)
            except (json.JSONDecodeError, AttributeError):
                continue
        return urls

    except Exception as e:
        logger.warning(f"Museum: Bing image search failed: {e}")
        return []


def _remove_background(image_data, removebg_key=None):
    """Remove image background. Uses rembg (local AI) or remove.bg API.

    Returns:
        Processed image bytes (PNG with transparency), or None when no
        remover is available or every remover failed.
    """
    # Prefer remove.bg API if key is configured
    if removebg_key:
        try:
            rbg_resp = requests.post(
                'https://api.remove.bg/v1.0/removebg',
                files={'image_file': ('image.png', image_data)},
                data={'size': 'auto', 'format': 'png'},
                headers={'X-Api-Key': removebg_key},
                timeout=30,
            )
            if rbg_resp.status_code == 200:
                logger.info("Museum: Background removed via remove.bg API")
                return rbg_resp.content
            logger.warning(f"Museum: remove.bg returned {rbg_resp.status_code}, falling back to rembg")
        except Exception as e:
            logger.warning(f"Museum: remove.bg error ({e}), falling back to rembg")

    # Fall back to rembg (local AI background removal), in its own helper
    # process, which takes one photo at a time and exits when idle
    # (services/rembg_worker.py, PASS-59-273).
    from services import rembg_worker
    remover = rembg_worker.get()
    if remover is None:
        logger.info("Museum: rembg not installed, skipping background removal")
        return None
    try:
        from PIL import Image
        import io

        # Downscale large images before rembg to avoid GPU memory exhaustion.
        # birefnet-general internally resizes to 1024x1024 anyway, so feeding
        # a 2048px image just wastes VRAM and can cause GPU hangs on AMD/ROCm.
        MAX_REMBG_DIM = 1024
        try:
            img = Image.open(io.BytesIO(image_data), formats=ALLOWED_IMAGE_FORMATS)
            w, h = img.size
            if max(w, h) > MAX_REMBG_DIM:
                scale = MAX_REMBG_DIM / max(w, h)
                new_w, new_h = int(w * scale), int(h * scale)
                img = img.resize((new_w, new_h), Image.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, format='PNG')
                image_data = buf.getvalue()
                logger.info(f"Museum: Downscaled {w}x{h} -> {new_w}x{new_h} for rembg")
        except Exception as e:
            logger.warning(f"Museum: Pre-rembg downscale failed ({e}), using original size")

        result = remover.remove(image_data)
        if result is not None:
            logger.info("Museum: Background removed via rembg birefnet-general (local)")
            return result
    except Exception as e:
        logger.warning(f"Museum: rembg error: {e}")

    return None


def _build_controller_search_queries(controller_name, manufacturer, system_name):
    """Build a ranked list of Bing search queries for a controller image.

    Returns multiple query strings to try in order — the first one that
    yields usable image results wins.
    """
    # Strip parenthesized model numbers from the name
    clean_name = re.sub(r'\s*\([^)]*\)', '', controller_name).strip()

    # Build a short system label for context (e.g. "PS3", "SNES", "Nintendo 64")
    # Use the system name as-is — it already contains the console identity
    sys_ctx = f" {system_name}" if system_name else ""

    # Peripheral type detection — these need "video game" context to avoid
    # returning real instruments, webcams, etc.
    peripheral_keywords = {
        'guitar': 'video game guitar controller',
        'drum': 'video game drum controller',
        'keyboard': 'video game keyboard controller',
        'microphone': 'video game USB microphone',
        'mic ': 'video game USB microphone',
        'wheel': 'racing wheel',
        'eye': 'camera peripheral',
        'camera': 'camera peripheral',
        'gun': 'light gun',
        'shooter': 'gun peripheral',
        'keypad': 'keypad attachment',
        'dance': 'dance pad',
        'mat': 'dance mat',
        'turntable': 'DJ turntable controller',
        'fishing': 'fishing controller',
        'maracas': 'maraca controller',
    }

    # Determine the best descriptor for this peripheral type
    name_lower = clean_name.lower()
    descriptor = 'controller'
    for kw, desc in peripheral_keywords.items():
        if kw in name_lower:
            descriptor = desc
            break

    mfr = f" {manufacturer}" if manufacturer else ""

    queries = []

    # Primary: clean name + system + descriptor + product photo
    queries.append(f"{clean_name}{sys_ctx}{mfr} {descriptor} product photo")

    # Fallback 1: without manufacturer (sometimes manufacturer name conflicts)
    queries.append(f"{clean_name}{sys_ctx} {descriptor} product photo")

    # Fallback 2: simplified — just name + system + "official"
    queries.append(f"{clean_name}{sys_ctx} official product image")

    return queries


def _download_image_bytes(url, max_bytes):
    """The body of the image at `url`, or None when the reply is not usable.

    pinned_get checks every redirect hop and connects to the address it
    checked; it raises BlockedURL for a refused one. The body is streamed
    under a byte budget so a giant one never fills memory.
    """
    from services.ssrf import pinned_get
    headers = {
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    with pinned_get(requests, url, timeout=15, headers=headers) as resp:
        if resp.status_code != 200:
            return None
        if not resp.headers.get('Content-Type', '').startswith('image/'):
            return None

        declared = int(resp.headers.get('Content-Length', 0) or 0)
        if declared and declared > max_bytes:
            logger.warning(f"Museum: response too large ({declared} > {max_bytes}): {url}")
            return None

        body = bytearray()
        for chunk in resp.iter_content(chunk_size=64 * 1024):
            if not chunk:
                continue
            body.extend(chunk)
            if len(body) > max_bytes:
                logger.warning(f"Museum: streaming size exceeded {max_bytes}: {url}")
                return None
        return bytes(body)


def _download_first_usable_image(image_urls, controller_name):
    """The bytes of the first candidate that is a real image, 200x200 or larger.

    Every candidate goes through the SSRF guard (_download_image_bytes).
    Returns None when no candidate is usable.
    """
    from PIL import Image
    import io
    from services.ssrf import BlockedURL

    max_bytes = getattr(config, 'MAX_MEDIA_DOWNLOAD_BYTES', 50 * 1024 * 1024)
    for image_url in image_urls:
        try:
            data_bytes = _download_image_bytes(image_url, max_bytes)
            if data_bytes is None or len(data_bytes) < 5000:
                continue
            # Check actual image dimensions
            try:
                w, h = Image.open(io.BytesIO(data_bytes), formats=ALLOWED_IMAGE_FORMATS).size
            except Exception:
                continue
            if w < 200 or h < 200:
                continue
            logger.info(f"Museum: Downloaded {w}x{h} image for {controller_name}")
            return data_bytes
        except BlockedURL as e:
            logger.warning(f"Museum: rejected SSRF candidate {image_url}: {e}")
        except Exception as e:
            logger.warning(f"Museum: could not download {image_url}: {e}")
    return None


def _fetch_and_process_image(controller_id, controller_name, manufacturer,
                             system_name, removebg_key, filename=None):
    """Search for a controller image, remove background, save as webp.

    Uses Bing Image Search to find real image URLs, downloads the best one,
    removes the background via rembg or remove.bg, and saves as webp.

    Returns:
        Filename on success, None on failure.
    """
    queries = _build_controller_search_queries(controller_name, manufacturer, system_name)

    # Try each query variant until we get results
    image_urls = []
    for query in queries:
        image_urls = _bing_image_search(query)
        if image_urls:
            logger.info(f"Museum: Search hit with query: {query}")
            break

    if not image_urls:
        logger.warning(f"Museum: No image search results for {controller_name}")
        return None

    image_data = _download_first_usable_image(image_urls, controller_name)
    if not image_data:
        logger.warning(f"Museum: All image downloads failed for {controller_name}")
        return None

    # Remove background (rembg local AI, or remove.bg API if key configured)
    processed = _remove_background(image_data, removebg_key)
    if processed is None:   # saved with its background
        return _persist_controller_image(controller_id, image_data, filename)
    return _persist_controller_image(controller_id, processed, filename, cut_out=True)
