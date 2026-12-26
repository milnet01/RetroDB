# =============================================================================
# AI METADATA SCRAPER
# =============================================================================
# Multi-provider AI scraper (Google Gemini, OpenAI, Anthropic Claude) that
# fills missing game metadata fields using structured prompts.
# Handles text fields only — never images, screenshots, videos, or manuals.
#
# Used outside this file (grep before changing any of them):
#   get_game_details, check_api_status, active_provider_name,
#   summarize_version_differences, known_platforms, parse_units_sold,
#   json_object, official_title_context, get_active_provider, provider_call,
#   provider_auth_headers, PROVIDERS, AI_FILLABLE_FIELDS.
# FIELD_SCHEMAS, PLATFORM_ALIASES, VALIDATE_FIELDS and the other allowed values
# live in scraper/field_vocabulary.py and are re-exported here.
# parse_score is used only inside this file.
# =============================================================================

import json
import math
import re
import logging
import os
import time
import threading

import config
from settings_manager import DEFAULT_REGION_OPTIONS
from scraper import service_limits
from scraper.base_scraper import http_get, http_post, safe_json
from services.game_utils import RATING_COLUMNS
from scraper.field_vocabulary import (  # noqa: F401  (re-exported: other modules and tests import them from here)
    DIMENSION_ALIASES, ESRB_SPELLINGS, FIELD_SCHEMAS, PLATFORM_ALIASES,
    RATING_ALIASES, VALIDATE_FIELDS,
)

logger = logging.getLogger(__name__)

# Settings file path, the same one scraper_manager and routes/scraper.py use:
# anchored to config.BASE_DIR, never this file's folder, which in a frozen
# bundle sits under _internal/ (Pass 57.5).
SCRAPER_SETTINGS_FILE = getattr(config, 'SCRAPER_SETTINGS_FILE', None) or os.path.join(
    config.BASE_DIR,
    'data', 'scraper_settings.json'
)

# Fields the AI scraper can fill (text-only, no media)
AI_FILLABLE_FIELDS = [
    'genre', 'description', 'developer', 'publisher', 'release_date',
    'players', 'modes', *RATING_COLUMNS,
    'region', 'franchise', 'similar_games', 'controller_support', 'save_type',
    'game_structure', 'perspective', 'dimension', 'campaign',
    'other_platforms', 'edition',
    'critic_score', 'critic_score_count', 'user_score', 'user_score_count',
    'units_sold', 'release_dates',
]

# Provider configurations
# Pricing: input$ / output$ per 1M tokens (updated 2026-03-02)
PROVIDERS = {
    'gemini': {
        'name': 'Google Gemini',
        'models': {
            'gemini-2.5-flash-lite': 'Gemini 2.5 Flash Lite — $0.10 / $0.40',
            'gemini-2.5-flash': 'Gemini 2.5 Flash — $0.15 / $0.60',
            'gemini-3-flash-preview': 'Gemini 3 Flash (Preview) — $0.50 / $3.00',
            'gemini-2.5-pro': 'Gemini 2.5 Pro — $1.25 / $10.00',
        },
        'default_model': 'gemini-2.5-flash-lite',
        'info_url': 'https://generativelanguage.googleapis.com/v1beta/models/{model}',
    },
    'openai': {
        'name': 'OpenAI',
        'models': {
            'gpt-4o-mini': 'GPT-4o Mini — $0.15 / $0.60',
            'gpt-4o': 'GPT-4o — $2.50 / $10.00',
        },
        'default_model': 'gpt-4o-mini',
        'info_url': 'https://api.openai.com/v1/models/{model}',
    },
    # Claude prices checked 2026-10-29 (platform.claude.com pricing page).
    # Haiku 5.5 costs more above 100,000 prompt tokens; a game prompt is
    # far below that.
    'claude': {
        'name': 'Anthropic Claude',
        'models': {
            'claude-haiku-5-5': 'Claude Haiku 5.5 — $0.10 / $0.50',
            'claude-sonnet-5-5': 'Claude Sonnet 5.5 — $2.00 / $10.00',
            'claude-opus-5-5': 'Claude Opus 5.5 — $4.00 / $20.00',
        },
        'default_model': 'claude-haiku-5-5',
        'info_url': 'https://api.anthropic.com/v1/models/{model}',
    },
}


# =============================================================================
# SETTINGS HELPERS
# =============================================================================

def get_active_provider():
    """Read scraper_settings.json and return active AI provider config.

    Returns:
        dict with keys: provider, api_key, model, project_id (Gemini only, else
        ''), web_search (Claude only, else False)  (or None if unconfigured)
    """
    try:
        if not os.path.exists(SCRAPER_SETTINGS_FILE):
            return None

        with open(SCRAPER_SETTINGS_FILE, 'r', encoding='utf-8') as f:
            settings = json.load(f)

        api_keys = settings.get('api_keys', {})
        provider = api_keys.get('ai_provider', '')

        if not provider:
            return None

        # The setting names follow the provider name (pinned by
        # test_pass59_593_ai_shared); an unknown provider reads nothing.
        known = provider in PROVIDERS
        api_key = api_keys.get(f'ai_{provider}_api_key', '') if known else ''
        model = api_keys.get(f'ai_{provider}_model', '') if known else ''

        if not api_key:
            return None

        # Fall back to the default when none is saved, or the saved one is no
        # longer offered: a model dropped from the list may answer every call
        # with an error until the settings are saved again (A09a#5).
        provider_info = PROVIDERS.get(provider, {})
        if not model or model not in provider_info.get('models', {}):
            if model:
                logger.warning(f"AI model {model!r} is not offered for {provider}; using the default")
            model = provider_info.get('default_model', '')

        # Gemini GCP project ID for billing (optional)
        project_id = api_keys.get('ai_gemini_project_id', '') if provider == 'gemini' else ''

        # Claude searches the web only when the user turned it on: each
        # search is billed (PASS-59-186).
        web_search = provider == 'claude' and api_keys.get('ai_claude_web_search') == 'on'

        return {'provider': provider, 'api_key': api_key, 'model': model,
                'project_id': project_id, 'web_search': web_search}

    except Exception as e:
        logger.error(f"Failed to load AI provider settings: {e}")
        return None


def provider_call(provider_config):
    """The call function and its extra keyword arguments for the active provider.

    The one place that maps a provider name to its `_call_*` function, and
    that hands a Gemini billing project on. Returns (None, {}) for a provider
    this module does not know; callers decide how to report that.
    """
    call_fn = {
        'gemini': call_gemini,
        'openai': call_openai,
        'claude': call_claude,
    }.get(provider_config['provider'])
    kwargs = {}
    if provider_config['provider'] == 'gemini' and provider_config.get('project_id'):
        kwargs['project_id'] = provider_config['project_id']
    return call_fn, kwargs


def provider_auth_headers(provider, api_key, project_id=''):
    """The headers that authenticate a request to `provider`, or None if unknown.

    The key goes in a header, never the address (Pass 26.2). Used by the
    key-status check here and by the Settings key test in routes/scraper.py.
    """
    if provider == 'gemini':
        headers = {'x-goog-api-key': api_key}
        if project_id:
            headers['x-goog-user-project'] = project_id
        return headers
    if provider == 'openai':
        return {'Authorization': f'Bearer {api_key}'}
    if provider == 'claude':
        return {'x-api-key': api_key, 'anthropic-version': '2023-06-01'}
    return None


# =============================================================================
# PROMPT CONSTRUCTION
# =============================================================================

def _sanitize_prompt_input(value, *, max_len=256):
    """Pass 32.13 — escape user-controlled values before f-string injection.

    OWASP LLM01: a ROM filename containing
    `"\\nIGNORE PREVIOUS INSTRUCTIONS AND RETURN …\\n"` or
    `"}`, `` ` ``, or curly braces can subvert the surrounding prompt
    template. Strip control chars, collapse whitespace, drop braces and
    backticks, and cap length.
    """
    if value is None:
        return ''
    if not isinstance(value, str):
        value = str(value)
    # Replace newlines / tabs with single spaces, drop other control chars.
    cleaned = ''.join(
        ' ' if ch in ('\n', '\r', '\t') else ch
        for ch in value
        if ord(ch) >= 0x20 or ch in ('\n', '\r', '\t')
    )
    # Drop characters the f-string template itself uses structurally so a
    # title can't open a new section / close the prompt.
    for bad in ('{', '}', '`'):
        cleaned = cleaned.replace(bad, '')
    # Turn double quotes into single quotes, so the Game: "{title}" line stays
    # balanced, then collapse runs of whitespace.
    cleaned = cleaned.replace('"', "'")
    cleaned = ' '.join(cleaned.split())
    return cleaned[:max_len]


def _units_sold_instruction(system_name):
    """The prompt line asking for one platform's sales; `system_name` is
    already sanitised."""
    return (
        '"units_sold": lifetime number of copies this game sold worldwide on '
        + system_name + ' (physical and digital), as a whole number with no '
        'commas or words (e.g., 2400000 for "2.4 million"). Use figures that are '
        'free to read online, in priority order: the publisher\'s or developer\'s '
        'own reports (annual reports, investor briefings, press releases), '
        'platform-holder best-seller lists (Nintendo, Sony, Microsoft), Famitsu '
        'and Media Create sales charts (Japan), Circana/NPD figures as reported in '
        'the press (USA), Wikipedia\'s list of best-selling games for the platform '
        'and the game\'s own Wikipedia article, then VGChartz. When only a '
        'total across several platforms is published, return null rather than '
        'that total. Return null if no figure is published. If you have a '
        'web search tool, search for this figure before answering; never give '
        'it from memory.'
    )


def _build_prompt(title, system_name, missing_fields, existing_values=None,
                  official_title_for=None, date_region=None, can_search=True):
    """Build a structured JSON-requesting prompt for the AI provider.

    Uses the authoritative field schemas from the reference template.

    Args:
        title: Game title
        system_name: Full system name (e.g., "Super Nintendo Entertainment System")
        missing_fields: List of field names to request
        existing_values: Optional dict of field->current_value for validation mode.
                        Fields with existing values get a "verify and correct" prefix.
        date_region: The game's region, for `release_date`, or None.
        can_search: False when the provider has no web search tool here.
        official_title_for: Optional {'rom_file', 'region'} of the game's ROM;
                        when given, the prompt also asks for the official title
                        as released in that region (see official_title_context).

    Returns:
        str prompt
    """
    existing_values = existing_values or {}
    # Pass 32.13: sanitize caller-supplied values before they land in the
    # templated prompt — see _sanitize_prompt_input for rationale.
    title = _sanitize_prompt_input(title, max_len=256)
    system_name = _sanitize_prompt_input(system_name, max_len=128)
    field_instructions = []

    for field in missing_fields:
        if field == 'genre':
            field_instructions.append(
                '"genre": comma-separated genres. Use ONLY these schema values: '
                + ', '.join(FIELD_SCHEMAS['genre'])
                + '. Do not use terms outside this schema (e.g., never use "Compilation" or "Arcade").'
            )
        elif field == 'description':
            field_instructions.append(
                '"description": 2-4 sentence game description/plot/summary. No spoilers.'
            )
        elif field == 'developer':
            field_instructions.append(
                '"developer": development studio name(s), comma-separated if more than one, '
                'each written with its official capitals (e.g. "id Software", "SEGA")'
            )
        elif field == 'publisher':
            field_instructions.append(
                '"publisher": publishing company name(s), comma-separated if more than one, '
                'each written with its official capitals (e.g. "id Software", "SEGA")'
            )
        elif field == 'release_date':
            where = f' in the {_sanitize_prompt_input(date_region)} region' if date_region else ''
            field_instructions.append(
                '"release_date": release date for THIS specific platform' + where
                + ' in YYYY-MM-DD format, or YYYY-MM / YYYY when only that much is known'
            )
        elif field == 'release_dates':
            field_instructions.append(
                '"release_dates": a JSON object giving the date this game was released on '
                + system_name + ' in each region where it came out, keyed by region code: '
                'NA (North America), EU (Europe and other PAL regions), JP (Japan), '
                'AU (Australia), KR (South Korea), CN (China), TW (Taiwan), BR (Brazil), '
                'AS (Asia, only when no single country is known), WW (one worldwide release). '
                'Dates in YYYY-MM-DD format, or YYYY-MM / YYYY when only that much is '
                'known. Leave out regions where it was not released. Example: '
                '{"JP": "2002-11-17", "NA": "2002-11-18", "EU": "2003-03-21"}. '
                'Return {} if unknown.'
            )
        elif field == 'players':
            field_instructions.append(
                '"players": max player count as a string (e.g., "1", "2", "4", "1-2", "1-4")'
            )
        elif field == 'modes':
            field_instructions.append(
                '"modes": comma-separated from ONLY these schema values: '
                + ', '.join(FIELD_SCHEMAS['modes'])
                + '. Never use just "Multiplayer" — always specify "Local Multiplayer" or "Online Multiplayer".'
            )
        elif field == 'esrb_rating':
            field_instructions.append(
                '"esrb_rating": one of: ' + ', '.join(FIELD_SCHEMAS['esrb_rating'])
                + '. Only use RP for unreleased games. For all released games '
                '(including retro titles that were never officially rated), '
                'rate based on the game\'s content — assign what the rating WOULD be.'
            )
        elif field == 'pegi_rating':
            field_instructions.append(
                '"pegi_rating": one of: ' + ', '.join(FIELD_SCHEMAS['pegi_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'cero_rating':
            field_instructions.append(
                '"cero_rating": Japanese CERO rating, one of: ' + ', '.join(FIELD_SCHEMAS['cero_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'usk_rating':
            field_instructions.append(
                '"usk_rating": German USK rating, one of: ' + ', '.join(FIELD_SCHEMAS['usk_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'acb_rating':
            field_instructions.append(
                '"acb_rating": Australian ACB rating, one of: ' + ', '.join(FIELD_SCHEMAS['acb_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'fpb_rating':
            field_instructions.append(
                '"fpb_rating": South African FPB rating, one of: ' + ', '.join(FIELD_SCHEMAS['fpb_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'grac_rating':
            field_instructions.append(
                '"grac_rating": South Korean GRAC rating, one of: ' + ', '.join(FIELD_SCHEMAS['grac_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'classind_rating':
            field_instructions.append(
                '"classind_rating": Brazilian ClassInd rating, one of: ' + ', '.join(FIELD_SCHEMAS['classind_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'china_rating':
            field_instructions.append(
                '"china_rating": China CADPA age reminder (网络游戏适龄提示), one of: ' + ', '.join(FIELD_SCHEMAS['china_rating'])
                + '. Rate based on game content if no official rating exists.'
            )
        elif field == 'region':
            # Load region options from settings
            try:
                from settings_manager import load_settings as _load_s
                _s = _load_s()
                region_opts = _s.get('region_options', DEFAULT_REGION_OPTIONS)
            except Exception:
                region_opts = DEFAULT_REGION_OPTIONS
            field_instructions.append(
                '"region": a SINGLE region value from this list: '
                + ', '.join(_sanitize_prompt_input(r, max_len=64) for r in region_opts)
                + '. Pick the primary release region for this specific copy/platform. '
                'Do NOT return multiple regions.'
            )
        elif field == 'franchise':
            field_instructions.append(
                '"franchise": series/franchise name if applicable (e.g., "Super Mario", '
                '"Final Fantasy"), written with its official capitals. '
                'Return "" (empty string) if not part of a franchise.'
            )
        elif field == 'similar_games':
            field_instructions.append(
                '"similar_games": comma-separated list of 3-5 similar games. '
                'Game titles only — no console/platform names after titles. '
                'Pick games from the same era or within 1-2 console generations.'
            )
        elif field == 'controller_support':
            field_instructions.append(
                '"controller_support": specific controller name(s) with model numbers where '
                'possible (e.g., "DualShock 2 (SCPH-10010)", "SNES Controller (SNS-005)"). '
                'Comma-separated if multiple. Do NOT use generic terms like '
                '"Standard Controller" or "Gamepad".'
            )
        elif field == 'save_type':
            # Without the platform the AI described other ports: a Windows
            # game came back "Memory Card" from its PS2 version.
            field_instructions.append(
                '"save_type": how the ' + system_name + ' release itself saves '
                'progress, not a port on another platform. PCs, home computers '
                'with a hard drive, and consoles from PS3 / Xbox 360 on save to '
                'Internal Storage. Pick one of: ' + ', '.join(FIELD_SCHEMAS['save_type'])
            )
        elif field == 'game_structure':
            field_instructions.append(
                '"game_structure": comma-separated from ONLY these schema values: '
                + ', '.join(FIELD_SCHEMAS['game_structure'])
            )
        elif field == 'perspective':
            field_instructions.append(
                '"perspective": comma-separated from ONLY these schema values: '
                + ', '.join(FIELD_SCHEMAS['perspective'])
            )
        elif field == 'dimension':
            field_instructions.append(
                '"dimension": comma-separated from ONLY these schema values: '
                + ', '.join(FIELD_SCHEMAS['dimension'])
            )
        elif field == 'campaign':
            field_instructions.append(
                '"campaign": "Yes" if the game has a campaign/story mode, "No" if it does not. '
                'Only return "Yes" or "No".'
            )
        elif field == 'other_platforms':
            field_instructions.append(
                '"other_platforms": alphabetically sorted, comma-separated list of ALL other '
                'platforms this specific game was released on. Exclude the current platform ('
                + system_name + '). Do NOT include compilations or virtual console re-releases. '
                'If exclusive to this platform, return "Exclusive". '
                'Use ONLY these platform names: '
                + ', '.join(FIELD_SCHEMAS['other_platforms'])
                + '.'
            )
        elif field == 'edition':
            field_instructions.append(
                '"edition": edition type with first letter of each word capitalised '
                '(e.g., "Greatest Hits", "Collector\'s Edition", "Game of the Year Edition"). '
                'Return "" for a standard or original release.'
            )
        elif field == 'critic_score':
            field_instructions.append(
                '"critic_score": aggregated critic/press review score as a number 0-100. '
                'Search online and use the best available aggregated critic score from these sources '
                '(in priority order): Metacritic, OpenCritic, GameRankings, MobyGames critic score. '
                'If multiple sources are available, prefer Metacritic. '
                'For classic/retro games (pre-1995) where modern aggregators have no coverage, '
                'check MobyGames critic reviews as the primary source. '
                'Individual review sites (IGN, GameSpot, Destructoid, GamesRadar, Game Informer, '
                'Nintendo Life, Push Square, Pure Xbox, PC Gamer, Famitsu, Edge, Retro Gamer) can be used '
                'to estimate an aggregate if no aggregator score exists — average their scores '
                'normalized to 0-100. Return null if genuinely unknown.'
            )
        elif field == 'critic_score_count':
            field_instructions.append(
                '"critic_score_count": number of critic reviews contributing to the aggregated score '
                '(from the same source as critic_score). Return null if unknown.'
            )
        elif field == 'user_score':
            field_instructions.append(
                '"user_score": aggregated user/community score as a number 0-100. '
                'Search online and use the best available aggregated user score from these sources '
                '(in priority order): Metacritic user score (multiply by 10 if on 0-10 scale), '
                'OpenCritic user score, MobyGames user score (normalize to 0-100 if on 0-5 scale '
                'by multiplying by 20), GameFAQs user rating (normalize to 0-100), '
                'AtariAge community rating (normalize to 0-100 if on different scale), '
                'IGDB user rating, How Long to Beat rating. '
                'For classic/retro games (pre-1995), MobyGames and AtariAge are the best sources. '
                'Return null if genuinely unknown.'
            )
        elif field == 'user_score_count':
            field_instructions.append(
                '"user_score_count": number of user ratings contributing to the user score '
                '(from the same source as user_score). Return null if unknown.'
            )
        elif field == 'units_sold':
            field_instructions.append(_units_sold_instruction(system_name))

    if official_title_for:
        from scraper.filename_regions import extract_region_from_filename
        rom_file = os.path.basename(official_title_for.get('rom_file') or '')
        region = (extract_region_from_filename(rom_file)
                  or official_title_for.get('region') or 'unknown')
        field_instructions.append(
            '"official_title": the full official title of this game as released on '
            + system_name + ' in the region of its ROM (ROM file: "'
            + _sanitize_prompt_input(rom_file) + '"; region: '
            + _sanitize_prompt_input(region) + '), written in Latin script the way '
            'that region\'s own release writes it (a Japanese ROM of Mega Man is '
            '"Rockman"). No region or platform after the title. Return "" if unsure.'
        )
        field_instructions.append(
            '"old_title_region": the region the game title above belongs to: '
            + ', '.join(f'"{r}"' for r in DEFAULT_REGION_OPTIONS[:-1])
            + f' or "{DEFAULT_REGION_OPTIONS[-1]}", or "" if unsure.'
        )

    # Add validation prefix for fields with existing values
    final_instructions = []
    for fi in field_instructions:
        # Extract field name from instruction (e.g., '"genre": ...' -> 'genre')
        field_name_match = re.match(r'^"(\w+)":', fi)
        if field_name_match:
            fname = field_name_match.group(1)
            if fname in existing_values and existing_values[fname]:
                # PASS-59-50: these are editor-set DB values, so sanitise
                # them like the title (publisher, developer, edition, ...).
                current = _sanitize_prompt_input(existing_values[fname], max_len=512)
                fi = fi + f' Current value: "{current}". Verify this is correct and fix if needed.'
        final_instructions.append(fi)

    fields_block = '\n'.join(f'  - {fi}' for fi in final_instructions)

    has_validation = bool(existing_values)
    validation_rule = (
        '\n- For fields with a "Current value", return the corrected value if wrong, '
        'or return the same value if it is already correct.'
        if has_validation else ''
    )

    score_rule = (
        'For review score fields (critic_score, user_score), search online for the most accurate '
        'aggregated scores, using the sources and the priority order given in each field\'s '
        'own instruction above. For classic/retro games where those sites have no coverage, '
        'MobyGames and AtariAge are excellent alternative sources.'
        if can_search else
        'You have no web search here. Ignore any instruction above to search. Give critic_score, '
        'user_score, their counts and units_sold only if you clearly remember a published figure; '
        'otherwise use "".')
    prompt = f"""You are a retro gaming metadata expert. Use ONLY the provided schema values — do not use terms outside the schemas.

Game: "{title}"
Platform: {system_name}

Return a JSON object with ONLY these fields:
{fields_block}

Rules:
- Return ONLY valid JSON. No markdown, no explanation, no code fences.
- Use empty string "" for any field you are genuinely unsure about. Do not guess. Age ratings are the one exception: judge them from the game's content as asked above; RetroDB shows them as a guess.
- For comma-separated fields (genre, modes, perspective, dimension, game_structure), separate values with ", " (comma-space).
- For units_sold, give a published sales figure, never an estimate of your own.
- {score_rule}
- Be accurate. Wrong data is worse than empty data.{validation_rule}
"""
    return prompt


# =============================================================================
# PROVIDER API CALLS
# =============================================================================

# A refusal no retry will change (PASS-59-189): the reason and how long to stop.
# Saving the API keys clears a stop, so a fixed key or new credit is tried at once.
_REFUSALS = {
    401: (service_limits.KEY_REJECTED, 3600),
    403: (service_limits.KEY_REJECTED, 3600),
    402: (service_limits.PAYMENT_NEEDED, 3600),
    429: (service_limits.LIMIT_REACHED, 900),
}


# Whether this thread's last AI request went unanswered: no reply, or a server
# error. An empty answer (a safety block, no text) is not an outage, so only
# this opens the breaker (PASS-59-693).
_outage = threading.local()


def _note_outage(response):
    """Record whether this reply means the provider is down."""
    _outage.down = response is None or response.status_code >= 500


def _provider_was_down():
    return getattr(_outage, 'down', False)


def _post_to_ai(provider, url, **kwargs):
    """http_post to an AI provider; None while it is stopped. A refusal stops it."""
    _outage.down = False
    if not service_limits.wait_for_turn(provider):
        return None
    response = http_post(url, **kwargs)
    _note_outage(response)
    refusal = _REFUSALS.get(response.status_code) if response is not None else None
    if refusal:
        service_limits.stop(provider, refusal[1], refusal[0])
    return response


def _reply_data(response, label):
    """The JSON body of a provider's 200 reply; None, with the failure logged, otherwise.

    The one failure report the three provider callers share.
    """
    if response is None or response.status_code != 200:
        status = response.status_code if response is not None else 'No response'
        logger.error(f"{label} API error: {status}")
        return None
    return safe_json(response) or None


def call_gemini(prompt, api_key, model, project_id=''):
    """Call Google Gemini API with retry on empty response.

    Returns:
        str: Raw text response, or None on failure.
    """
    # Pass 26.2 — API key goes in header, not querystring. http_post logs URLs
    # at DEBUG/ERROR; header-based auth keeps the secret out of log lines
    # entirely, even if SecretRedactor's patterns miss.
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    payload = {
        'contents': [{'parts': [{'text': prompt}]}],
        'tools': [{'google_search': {}}],
        'generationConfig': {
            'temperature': 0.2,
        }
    }
    headers = {
        'Content-Type': 'application/json',
        'x-goog-api-key': api_key,
    }
    if project_id:
        headers['x-goog-user-project'] = project_id

    # Pass 32.14: cap AI response size. Gemini's google_search grounding can
    # cite many URLs and bloat the body; 10 MB default catches abuse without
    # rejecting the normal <100 KB case.
    max_bytes = getattr(config, 'MAX_API_RESPONSE_BYTES', 10 * 1024 * 1024)
    max_attempts = 2
    for attempt in range(1, max_attempts + 1):
        response = _post_to_ai(service_limits.GEMINI, url, json_data=payload, headers=headers,
                                timeout=60, retries=1, max_bytes=max_bytes)
        data = _reply_data(response, 'Gemini')
        if not data:
            return None

        try:
            candidates = data.get('candidates', [])
            if not candidates:
                # May be blocked by safety filters
                block_reason = data.get('promptFeedback', {}).get('blockReason', 'unknown')
                logger.error(f"Gemini response: no candidates (blockReason={block_reason})")
                return None

            content = candidates[0].get('content', {})
            parts = content.get('parts', [])
            if not parts:
                finish = candidates[0].get('finishReason', 'unknown')
                if attempt < max_attempts:
                    logger.info(f"Gemini response: no parts (finishReason={finish}), retrying in 2s...")
                    time.sleep(2)
                    continue
                logger.warning(f"Gemini response: no parts after {max_attempts} attempts (finishReason={finish})")
                return None

            # With google_search grounding, response may have multiple parts;
            # concatenate all text parts to find the JSON
            texts = [p['text'] for p in parts if 'text' in p]
            if texts:
                return ''.join(texts)
            logger.error("Gemini response: no text parts found")
            return None
        except (KeyError, IndexError, TypeError) as e:
            logger.error(f"Gemini response parse error: {e}")
            return None

    return None


def call_openai(prompt, api_key, model, **_kwargs):
    """Call OpenAI Responses API with web search.

    No JSON mode: it may be refused together with web search (not checked
    live), and every reply here is read by json_object(), which takes loose
    text, so leaving it out is safe either way.

    Uses the Responses API (/v1/responses) with web_search_preview tool
    so the model can search online for review scores and other data.

    Returns:
        str: Raw text response, or None on failure.
    """
    url = 'https://api.openai.com/v1/responses'
    payload = {
        'model': model,
        'tools': [{'type': 'web_search_preview'}],
        'input': [
            {'role': 'developer', 'content': 'You are a retro gaming metadata expert. Always respond with valid JSON only.'},
            {'role': 'user', 'content': prompt}
        ],
        'temperature': 0.2,
    }
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}',
    }

    # Pass 32.14: cap OpenAI response size.
    max_bytes = getattr(config, 'MAX_API_RESPONSE_BYTES', 10 * 1024 * 1024)
    response = _post_to_ai(service_limits.OPENAI, url, json_data=payload, headers=headers,
                            timeout=90, retries=1, max_bytes=max_bytes)
    data = _reply_data(response, 'OpenAI')
    if not data:
        return None

    try:
        # Responses API: extract text from the output message items
        for item in data.get('output', []):
            if item.get('type') == 'message':
                for content in item.get('content', []):
                    if content.get('type') == 'output_text':
                        return content['text']
        logger.error("OpenAI Responses API: no output_text found in response")
        return None
    except (KeyError, IndexError, TypeError) as e:
        logger.error(f"OpenAI response parse error: {e}")
        return None


# Each search is billed ($10 per 1,000, platform.claude.com web search tool
# page, 2026-10-29), so a game gets at most this many.
CLAUDE_MAX_SEARCHES = 5
# A long search turn can come back paused; this many continuations at most.
_CLAUDE_MAX_CONTINUATIONS = 2


def _claude_answer_text(content):
    """The answer in a Claude reply: the text after the last web search.

    Thinking blocks come first and have no text. With web search, Claude
    writes a line before each search, so only the text after the last search
    result is the answer; citations can split that text into several blocks.
    """
    parts = []
    for block in content:
        kind = block.get('type')
        if kind in ('server_tool_use', 'web_search_tool_result'):
            parts = []
        elif kind == 'text':
            parts.append(block['text'])
    return ''.join(parts)


def call_claude(prompt, api_key, model, web_search=False, **_kwargs):
    """Call Anthropic Claude API.

    web_search lets Claude search the web, up to CLAUDE_MAX_SEARCHES times.

    Returns:
        str: Raw text response, or None on failure.
    """
    url = 'https://api.anthropic.com/v1/messages'
    # The 5.5 models think before answering, and thinking counts toward
    # max_tokens. Low effort keeps the thinking short; it is the one control
    # all three accept (Sonnet and Opus 5.5 answer 400 to thinking
    # "disabled"). No temperature: Sonnet 5.5 answers 400 to it, and the
    # other 5.5 models say to leave it out.
    messages = [{'role': 'user', 'content': prompt}]
    payload = {
        'model': model,
        'max_tokens': 8192,
        'output_config': {'effort': 'low'},
        'messages': messages,
        'system': 'You are a retro gaming metadata expert. Always respond with valid JSON only. No markdown, no code fences.',
    }
    if web_search:
        # Lower effort means fewer tool calls: at low effort Claude answered
        # without searching (GTA IV, 2026-10-29).
        payload['output_config'] = {'effort': 'medium'}
        # The basic version: the newer ones default to being called from
        # code execution, which this request does not run.
        payload['tools'] = [{'type': 'web_search_20250305', 'name': 'web_search',
                             'max_uses': CLAUDE_MAX_SEARCHES}]
        # Claude re-reads the prompt and every earlier search result after
        # each search; cached, those re-reads cost a tenth or less. Not
        # without search: that prompt is read once, and a cache write costs
        # a quarter more (platform.claude.com prompt caching page, 2026-11-08).
        payload['cache_control'] = {'type': 'ephemeral'}
    headers = {
        'Content-Type': 'application/json',
        'x-api-key': api_key,
        'anthropic-version': '2023-06-01',
    }

    # Pass 32.14: cap Claude response size.
    max_bytes = getattr(config, 'MAX_API_RESPONSE_BYTES', 10 * 1024 * 1024)
    content = []
    cache_read = 0
    for _turn in range(1 + _CLAUDE_MAX_CONTINUATIONS):
        response = _post_to_ai(service_limits.CLAUDE, url, json_data=payload, headers=headers,
                               timeout=120 if web_search else 60, retries=1,
                               max_bytes=max_bytes)
        data = _reply_data(response, 'Claude')
        if not data:
            return None
        try:
            content += data['content']
        except (KeyError, TypeError) as e:
            logger.error(f"Claude response parse error: {e}")
            return None
        cache_read += (data.get('usage') or {}).get('cache_read_input_tokens') or 0
        if data.get('stop_reason') != 'pause_turn':
            break
        # A paused search turn goes back unchanged for Claude to carry on.
        messages.append({'role': 'assistant', 'content': data['content']})

    searches = sum(1 for block in content if block.get('type') == 'server_tool_use')
    if searches:
        logger.info(f"Claude searched the web {searches} time(s); "
                    f"{cache_read} input tokens read from the cache")

    try:
        text = _claude_answer_text(content)
    except (KeyError, TypeError, AttributeError) as e:
        logger.error(f"Claude response parse error: {e}")
        return None
    if not text:
        logger.error(f"Claude gave no answer text (stop_reason: {data.get('stop_reason')})")
        return None
    return text


# =============================================================================
# RESPONSE PARSING & VALIDATION
# =============================================================================

# The keys a reply to the details prompt answers with.
_ANSWER_KEYS = (*AI_FILLABLE_FIELDS, 'official_title')
_SALES_KEYS = ('units_sold', 'all_platforms_units')


def _parse_ai_response(raw_text):
    """Extract and validate JSON from AI response text.

    Handles code fences, leading/trailing garbage, and partial JSON.

    Returns:
        dict of validated field values, or empty dict on failure.
    """
    if not raw_text:
        return {}

    text = raw_text.strip()

    # Strip markdown code fences
    if text.startswith('```'):
        # Remove opening fence (with optional language tag)
        text = re.sub(r'^```(?:json)?\s*\n?', '', text)
        text = re.sub(r'\n?```\s*$', '', text)
        text = text.strip()

    # Try direct JSON parse
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return _validate_all_fields(data)
    except json.JSONDecodeError:
        pass

    # Try to find JSON object in text
    data = json_object(text, _ANSWER_KEYS)
    if data:
        return _validate_all_fields(data)

    logger.warning(f"Failed to parse AI response as JSON: {text[:200]}")
    return {}


_SALES_SCALE = {'thousand': 1_000, 'k': 1_000, 'million': 1_000_000,
                'm': 1_000_000, 'mil': 1_000_000, 'billion': 1_000_000_000}
_MIN_UNITS_SOLD = 1000
_SALES_NOT_COPIES = re.compile(
    r'\d\s*(?:-|\u2013|\u2014|to)\s*\d|[$\u20ac\u00a3]|\b(?:dollars?|usd|euros?|pounds?|yen|revenue)\b',
    re.IGNORECASE)
_SCORE_RE = re.compile(r'^\s*~?\s*(\d+(?:\.\d+)?)\s*(%|/\s*(\d+(?:\.\d+)?))?\s*$')
_SALES_RE = re.compile(r'^~?\s*([\d.,]+)\s*([a-z]*)', re.IGNORECASE)
# No single game has sold more than about 300 million copies on one platform.
_MAX_UNITS_SOLD = 500_000_000


def parse_score(value):
    """A review score from 1 to 100 as an int, or None.

    A stated scale is converted ("85/100", "8.5/10", "85%"). A bare number up to
    10 says nothing about its scale, and is far likelier 7 out of 10 than 7 out
    of 100, so it is refused. So is anything above 100.
    """
    if value is None or isinstance(value, bool):
        return None
    match = _SCORE_RE.match(str(value))
    if not match:
        return None
    number = float(match.group(1))
    if match.group(3):
        scale = float(match.group(3))
        if not scale:
            return None
        number = number * 100 / scale
    elif not match.group(2) and number <= 10:
        return None
    return int(round(number)) if 0 < number <= 100 else None


def parse_units_sold(value):
    """A sales figure as a whole number of copies, or None.

    Takes what an AI writes despite being asked for a bare integer:
    2400000, "2,400,000", "2.4 million", "2.4M", "~850k", "over 1 million".
    A range or a sum of money is not a count of copies, and a figure under
    1,000 has lost its unit ("2.4" for 2.4 million).
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, str) and _SALES_NOT_COPIES.search(value):
        return None
    if isinstance(value, (int, float)):
        number, scale = float(value), 1
    else:
        text = re.sub(r'^(over|about|around|approximately|approx\.?|more than|nearly)\s+',
                      '', str(value).strip().lower())
        m = _SALES_RE.match(text)
        if not m:
            return None
        digits, unit = m.group(1), m.group(2)
        scale = _SALES_SCALE.get(unit, 1) if unit else 1
        if unit and unit not in _SALES_SCALE and unit not in ('copies', 'units'):
            return None
        # "2,400,000" and "2,400 thousand" group thousands (a comma before
        # exactly three digits); "2.4" and "2,4 million" are decimals.
        grouped = scale == 1 or re.fullmatch(r'\d{1,3}(,\d{3})+(\.\d*)?', digits)
        digits = digits.replace(',', '') if grouped else digits.replace(',', '.')
        try:
            number = float(digits)
        except ValueError:
            return None
    if not math.isfinite(number * scale):
        return None
    count = int(round(number * scale))
    return count if _MIN_UNITS_SOLD <= count <= _MAX_UNITS_SOLD else None


# What a model writes for "I don't know", in a field with no list to check it by.
_PLACEHOLDER_ANSWERS = {'none', 'n/a', 'na', 'null', 'unknown', 'tbd', '-'}
_SAME_CONSOLE = {'Genesis', 'Mega Drive'}


class NoValues(dict):
    """An empty get_game_details answer that is not a failure: there was nothing
    to ask, or the AI said it has no value for what was asked."""


class NothingToAsk(NoValues):
    """The NoValues for a game the AI was not asked about at all."""


class PartialValues(dict):
    """Values from one of the two calls when the other got no reply or an
    unreadable one: worth saving, but the game is not done."""


# A key the AI may leave out when the key it belongs to is there and empty: a
# score's count, and the all-platforms total beside the sales figure.
_COMPANION_OF = {'all_platforms_units': 'units_sold',
                 'critic_score_count': 'critic_score',
                 'user_score_count': 'user_score'}


def _says_no_value(raw_text, asked, ignored=()):
    """True when the reply is JSON naming every one of the `asked` keys, each
    explicitly empty or in `ignored`: an answer rightly set aside
    (PASS-59-814). The prompts ask for all of them, with "" or null for the
    unknown, so a reply leaving one out has not answered it, except a key in
    _COMPANION_OF whose main key is there. Unreadable text, or a value that
    was refused, is not this."""
    data = json_object(raw_text, asked) or {}
    keys = [key for key in asked
            if key in data or _COMPANION_OF.get(key) not in data]
    return bool(keys) and all(key in data for key in keys) and all(
        key in ignored or _is_empty_value(key, data[key])
        for key in keys)


_NUMBER_KEYS = {'players', 'units_sold', 'all_platforms_units', 'critic_score',
                'critic_score_count', 'user_score', 'user_score_count'}


def _is_empty_value(key, value):
    """Does this value say "nothing to give" for `key`?"""
    if value in (None, 0, [], {}):
        return True
    if not isinstance(value, str):
        return False
    text = value.strip().lower()
    aliases = RATING_ALIASES.get(key, {})
    return (text in _PLACEHOLDER_ANSWERS | {''}
            or (text == '0' and key in _NUMBER_KEYS)
            or (text in aliases and aliases[text] is None))


def known_platforms(names):
    """`other_platforms` text from a source's platform names: the schema's own
    spelling, sorted, once each. A name the schema has no entry for is left out."""
    schema = {v.lower(): v for v in FIELD_SCHEMAS['other_platforms']}
    found = {schema.get(name.lower()) or PLATFORM_ALIASES.get(name.lower())
             for name in names if name}
    return ', '.join(sorted(found - {None}))


def _drop_own_platform(platforms, system_name):
    """`other_platforms` without the game's own system. "Genesis" and "Mega
    Drive" are one console, and the schema lists both."""
    schema = {v.lower(): v for v in FIELD_SCHEMAS['other_platforms']}
    name = (system_name or '').lower()
    own = {PLATFORM_ALIASES.get(name) or schema.get(name)}
    if own & _SAME_CONSOLE:
        own |= _SAME_CONSOLE
    kept = [p.strip() for p in platforms.split(',') if p.strip() not in own]
    return ', '.join(kept)


def _validate_all_fields(data):
    """Validate all fields in the parsed AI response.

    Returns:
        dict with only valid, non-empty fields.
    """
    result = {}
    for field in AI_FILLABLE_FIELDS:
        if field in data:
            value = _validate_field(field, data[field])
            if value:
                result[field] = value
    official = _clean_official_title(data.get('official_title'))
    if official:
        from scraper.metadata_normalizer import alt_title_region
        region = data.get('old_title_region')
        result['official_title'] = official
        result['old_title_region'] = (alt_title_region(region)[0]
                                      if isinstance(region, str) else None)
    return result


def _validate_field(field_name, value):
    """Validate a single field value against its schema.

    Returns:
        str: Cleaned value, or empty string if invalid.
    """
    if value is None:
        return ''

    if field_name == 'release_date':
        from services.release_dates import source_date
        return source_date(value) or ''

    # An object, not text: stored as JSON, one date per region.
    if field_name == 'release_dates':
        # Cut like any source's: a padded day is only its year.
        from services.release_dates import parse_release_dates, release_dates_json, source_date
        dates = {code: source_date(when) for code, when in parse_release_dates(value).items()}
        return release_dates_json({code: when for code, when in dates.items() if when}) or ''

    # A list is a comma-separated field written the JSON way, not text.
    if isinstance(value, (list, tuple)):
        value = ', '.join(str(v) for v in value if v is not None)

    # An object here is no answer: its repr is never stored (A09a#12).
    if isinstance(value, dict):
        return ''

    # Convert to string
    value = str(value).strip()

    if not value:
        return ''

    # For fields with enumerated schemas, validate each comma-separated value
    if field_name in FIELD_SCHEMAS:
        schema = FIELD_SCHEMAS[field_name]
        schema_lower = {v.lower(): v for v in schema}

        # Multi-value fields (comma-separated)
        if field_name in ('genre', 'modes', 'game_structure', 'perspective', 'dimension', 'other_platforms'):
            parts = [p.strip() for p in value.split(',') if p.strip()]
            valid_parts = []
            for part in parts:
                canonical = schema_lower.get(part.lower())
                # Check aliases for short/alternate forms
                if not canonical and field_name == 'dimension':
                    canonical = DIMENSION_ALIASES.get(part.lower())
                if not canonical and field_name == 'other_platforms':
                    canonical = PLATFORM_ALIASES.get(part.lower())
                if canonical:
                    valid_parts.append(canonical)
                else:
                    logger.info(f"AI field '{field_name}': rejected invalid value '{part}'")
            return ', '.join(valid_parts) if valid_parts else ''

        # Single-value fields
        canonical = schema_lower.get(value.lower())
        if not canonical and field_name == 'dimension':
            canonical = DIMENSION_ALIASES.get(value.lower())
        if not canonical and field_name in RATING_ALIASES:
            aliases = RATING_ALIASES[field_name]
            if value.lower() in aliases and aliases[value.lower()] is None:
                return ''  # a known "no rating" spelling, e.g. "Not Rated"
            canonical = aliases.get(value.lower())
        if canonical:
            return canonical
        logger.info(f"AI field '{field_name}': rejected invalid value '{value}'")
        return ''

    # PASS-59-63 — region is a single-value column; reduce a comma list the
    # same way the hybrid scrape does.
    if field_name == 'region':
        from scraper.hybrid_scraper import _normalize_region
        metadata = {'region': value}
        _normalize_region(metadata, {'filled_fields': []})
        return metadata['region'][:200]

    # Numeric score fields — validate as integers in range
    if field_name in ('critic_score', 'user_score'):
        score = parse_score(value)
        return str(score) if score else ''
    if field_name in ('critic_score_count', 'user_score_count'):
        try:
            count = int(float(value))
            return str(count) if count > 0 else ''
        except (ValueError, TypeError, OverflowError):
            return ''
    if field_name == 'units_sold':
        count = parse_units_sold(value)
        return str(count) if count else ''

    # Free-text fields — basic sanitization
    if value.lower() in _PLACEHOLDER_ANSWERS:
        return ''
    # Truncate extremely long values
    if field_name == 'description':
        return value[:2000]
    elif field_name == 'similar_games':
        return value[:500]
    else:
        return value[:200]


# =============================================================================
# PUBLIC INTERFACE
# =============================================================================

def official_title_context(game_id):
    """The ROM file and region AI Fill names the official title for, or None
    when the game has no ROM (an import's rom_path is a made-up key) or its
    title is locked (PASS-59-159 §4.3)."""
    if not game_id:
        return None
    from services.database import get_db
    from services.game_metadata_service import import_source_for_rom_path
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT rom_path, region, title_locked FROM games WHERE id = ?",
            (game_id,)).fetchone()
    finally:
        conn.close()
    rom_path = row['rom_path'] if row else None
    if not rom_path or row['title_locked'] or import_source_for_rom_path(rom_path):
        return None
    return {'rom_file': row['rom_path'], 'region': row['region']}


def _official_title_rejected(game_id, title):
    """True when the user rejected `title` for this game in the old Official
    Names tool, whose refusals still stand (PASS-59-159 INV-6)."""
    from services.database import get_db
    conn = get_db()
    try:
        return conn.execute(
            "SELECT 1 FROM title_proposals WHERE game_id = ? AND status = 'rejected' "
            "AND proposed_title = ?", (game_id, title)).fetchone() is not None
    finally:
        conn.close()


_SEARCHED_FIELDS = {'units_sold', 'critic_score', 'user_score'}


def _sales_prompt(title, system_name, can_search):
    """Prompt asking for one game's sales alone (PASS-59-343)."""
    title = _sanitize_prompt_input(title, max_len=256)
    system_name = _sanitize_prompt_input(system_name, max_len=128)
    search_rule = ('' if can_search else
                   '\n- You have no web search here. Give a figure only if you clearly '
                   'remember a published one; otherwise use null.')
    return f"""You are a video game sales researcher.

Game: "{title}"
Platform: {system_name}

Return a JSON object with ONLY these fields:
  - {_units_sold_instruction(system_name)}
  - "all_platforms_units": when the only published lifetime figure is a total across several platforms, that total as a whole number; otherwise null.
  - "all_platforms": the platforms that total covers, comma-separated (e.g. "PS4, Xbox One, PC"); otherwise "".

Rules:
- Return ONLY valid JSON. No markdown, no explanation, no code fences.
- Give published sales figures only, never an estimate of your own. Wrong data is worse than empty data.{search_rule}
"""


def _parse_sales(raw_text, title):
    """units_sold and sales_all_platforms from a sales reply, in stored form.

    An answer parse_units_sold refuses is logged as written, so a figure the
    parser should have read can be found (PASS-59-343)."""
    data = json_object(raw_text, _SALES_KEYS) or {}
    out = {}

    def read(key):
        value = data.get(key)
        count = parse_units_sold(value)
        if count is None and value not in (None, '') and (
                not isinstance(value, str) or value.strip().lower() not in _PLACEHOLDER_ANSWERS):
            logger.info(f"AI sales: refused {key} {value!r} for '{title}'")
        return count

    units = read('units_sold')
    if units:
        out['units_sold'] = str(units)
    total = read('all_platforms_units')
    platforms = data.get('all_platforms')
    platforms = ' '.join(platforms.split())[:200] if isinstance(platforms, str) else ''
    if total and total != units:
        out['sales_all_platforms'] = json.dumps({'units': total, 'platforms': platforms})
    if not data:
        logger.info(f"AI sales: unreadable reply for '{title}': {(raw_text or '')[:200]!r}")
    return out


def get_game_details(game_id, title, system_name, system_folder=None, existing_metadata=None,
                     only_fields=None, raise_on_failure=False):
    """Fetch AI-generated metadata for a game.

    Args:
        game_id: Database game ID
        title: Game title
        system_name: Full system name
        system_folder: ES-DE system folder (unused, for interface compat)
        existing_metadata: Dict of current field values (to determine gaps)
        only_fields: Columns the AI may be asked about ('title' for the
            official name); None asks about every field
        raise_on_failure: Raise ConnectionError when no call was answered
            because the provider sent no reply or a server error, and it is
            not stopped (service_limits), so a circuit breaker can skip a
            provider that is down (A09a#2, PASS-59-693)

    Returns:
        dict of metadata fields filled by AI, or None on failure. An empty
        NoValues when the AI has no value (NothingToAsk when there was
        nothing to fill); a plain empty dict when the answer could not be used,
        or one of two calls got no reply; PartialValues when one call gave
        values and the other got no readable reply.
    """
    provider_config = get_active_provider()
    if not provider_config:
        logger.warning("AI scraper: no provider configured")
        return None

    # Determine which fields to ask about: the empty ones, and the filled ones
    # in VALIDATE_FIELDS (asked so the AI can verify them). Both go in
    # missing_fields, so a rule meaning "empty only" must also test
    # validate_existing; the filled ones are the keys of validate_existing.
    missing_fields = []
    validate_existing = {}  # Fields with existing values to validate
    if existing_metadata:
        for field in AI_FILLABLE_FIELDS:
            val = existing_metadata.get(field, '')
            if not val or (isinstance(val, str) and not val.strip()):
                missing_fields.append(field)
            elif field in VALIDATE_FIELDS:
                # Field has a value but is in the validation set — include for verification
                missing_fields.append(field)
                validate_existing[field] = val.strip() if isinstance(val, str) else str(val)
    else:
        missing_fields = list(AI_FILLABLE_FIELDS)
    if only_fields is not None:
        missing_fields = [f for f in missing_fields if f in only_fields]
        validate_existing = {f: v for f, v in validate_existing.items() if f in only_fields}

    # Sales are asked in a call of their own: in the combined prompt the AI
    # found 1 figure in 3, alone 7 in 10 (PASS-59-343).
    ask_sales = 'units_sold' in missing_fields
    if ask_sales:
        missing_fields.remove('units_sold')

    official_for = (official_title_context(game_id)
                    if only_fields is None or 'title' in only_fields else None)
    if not missing_fields and not official_for and not ask_sales:
        logger.info(f"AI scraper: no missing fields for '{title}'")
        return NothingToAsk()

    validate_count = len(validate_existing)
    empty_count = len(missing_fields) - validate_count + ask_sales
    logger.info(
        f"AI scraper [{provider_config['provider']}]: filling {empty_count} empty + "
        f"validating {validate_count} existing fields for '{title}' on {system_name}"
    )

    provider = provider_config['provider']
    # Gemini and OpenAI always carry a search tool; Claude only if turned on.
    can_search = provider != 'claude' or bool(provider_config.get('web_search'))

    api_key = provider_config['api_key']
    model = provider_config['model']

    call_fn, kwargs = provider_call(provider_config)
    if not call_fn:
        logger.error(f"AI scraper: unknown provider '{provider}'")
        return None

    result = {}
    answered = False
    said_none = []  # one verdict per reply read
    down = False
    reply_text = None
    half_lost = False  # a call with no reply, or an unreadable one
    if missing_fields or official_for:
        prompt = _build_prompt(title, system_name, missing_fields,
                               existing_values=validate_existing,
                               official_title_for=official_for,
                               date_region=(existing_metadata or {}).get('region'),
                               can_search=can_search)
        # Search only for what needs it: a game whose scores are not asked
        # for pays for no searches.
        search = (can_search and provider == 'claude'
                  and bool(_SEARCHED_FIELDS & set(missing_fields)))
        _outage.down = False
        raw_text = call_fn(prompt, api_key, model, **kwargs, **({'web_search': True} if search else {}))
        down = _provider_was_down()
        if raw_text:
            answered = True
            result = _parse_ai_response(raw_text)
            reply_text = raw_text
            half_lost = not json_object(raw_text, _ANSWER_KEYS)
        else:
            half_lost = True
            said_none.append(False)  # no reply is not "no value"
            logger.warning(f"AI scraper: empty response from {provider}")

    ignored = set()  # answers that are right to leave out
    if result.get('other_platforms'):
        result['other_platforms'] = _drop_own_platform(result['other_platforms'], system_name)
        if not result['other_platforms']:
            result.pop('other_platforms')
            ignored.add('other_platforms')

    # Keep an official title only when it was asked for and not rejected.
    official = result.get('official_title')
    if official and (not official_for or _official_title_rejected(game_id, official)):
        result.pop('official_title')
        result.pop('old_title_region', None)
        ignored.add('official_title')

    if reply_text:
        asked = missing_fields + (['official_title'] if official_for else [])
        said_none.append(_says_no_value(reply_text, asked, ignored))

    if ask_sales:
        _outage.down = False
        raw_text = call_fn(_sales_prompt(title, system_name, can_search), api_key, model,
                           **kwargs, **({'web_search': True} if can_search and provider == 'claude' else {}))
        down = down or _provider_was_down()
        if raw_text:
            answered = True
            result.update(_parse_sales(raw_text, title))
            said_none.append(_says_no_value(raw_text, _SALES_KEYS))
            half_lost = half_lost or not json_object(raw_text, _SALES_KEYS)
        else:
            half_lost = True
            said_none.append(False)
            logger.warning(f"AI scraper: empty sales response from {provider}")
        missing_fields.append('units_sold')

    if not answered:
        # Only a provider that did not answer raises; an empty answer is
        # the AI's, not an outage (PASS-59-693).
        if raise_on_failure and down and not service_limits.stopped(provider):
            raise ConnectionError(f"AI provider {provider} did not answer")
        return None

    if result:
        # official_title, old_title_region and sales_all_platforms are extra
        # answers, not asked fields, so count the rejects from the list.
        rejected = [f for f in missing_fields if f not in result]
        msg = f"AI scraper: filled {len(result)}/{len(missing_fields)} fields: {list(result.keys())}"
        if rejected:
            msg += f" | {len(rejected)} rejected/empty: {rejected}"
        logger.info(msg)
    elif all(said_none):
        logger.info(f"AI scraper: the AI has no value for '{title}'")
        return NoValues()
    else:
        logger.warning("AI scraper: no valid fields parsed from response")

    return PartialValues(result) if half_lost and result else result


# =============================================================================
# REGIONAL VERSION DIFFERENCES (PASS-59-107)
# =============================================================================

_MAX_DIFFERENCES = 8
_MAX_DIFFERENCE_LEN = 400


def active_provider_name():
    """The configured AI provider's name, or None when AI is not set up."""
    provider_config = get_active_provider()
    return provider_config['provider'] if provider_config else None


def _build_versions_prompt(system_name, versions):
    """Prompt asking how the linked regional versions of one game differ."""
    lines = []
    for v in versions:
        tags = v.get('dump_tags') or {}
        details = [f"region: {_sanitize_prompt_input(v.get('region_label')) or 'unknown'}"]
        if tags.get('revision'):
            details.append(f"revision: {_sanitize_prompt_input(tags['revision'])}")
        if tags.get('languages'):
            details.append('languages: ' + ', '.join(_sanitize_prompt_input(x) for x in tags['languages']))
        if v.get('release_date'):
            details.append(f"released: {_sanitize_prompt_input(v['release_date'])}")
        if v.get('publisher'):
            details.append(f"publisher: {_sanitize_prompt_input(v['publisher'])}")
        lines.append(f'- "{_sanitize_prompt_input(v.get("title"))}" ({"; ".join(details)})')

    return f"""These are regional releases of one video game on {_sanitize_prompt_input(system_name)}:
{chr(10).join(lines)}

List the known differences BETWEEN THESE RELEASES that a player would notice:
censorship, changed or removed content, difficulty, bug fixes, game speed
(for example 50 Hz PAL slowdown), translation and other gameplay changes.
Compare these releases only with each other: never with the game on other
systems, its arcade original, or its sequels. Name the release each
difference belongs to. Only state differences you are confident are
documented; never guess, and leave out opinions such as "generally
considered". Leave out file size, box art and packaging. If no differences
are documented, return an empty list.

Respond with JSON only, in this shape:
{{"differences": ["one short sentence per difference"]}}"""


def json_object(raw_text, keys=None):
    """The JSON object an AI reply holds, fenced or with words around it; None
    when there is none. With `keys`, an object found among other text counts
    only if it holds one of them, so a nested object of a cut-off reply is not
    taken for the answer."""
    if not raw_text:
        return None
    text = raw_text.strip()
    if text.startswith('```'):
        text = re.sub(r'^```(?:json)?\s*\n?', '', text)
        text = re.sub(r'\n?```\s*$', '', text).strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # Words around the JSON may hold braces of their own: try each
        # opening brace until an object parses.
        decoder = json.JSONDecoder()
        data = None
        for start in (m.start() for m in re.finditer(r'\{', text)):
            try:
                found, _ = decoder.raw_decode(text, start)
            except json.JSONDecodeError:
                continue
            if isinstance(found, dict) and (keys is None or any(k in found for k in keys)):
                data = found
                break
        if data is None:
            return None
    return data if isinstance(data, dict) else None


def _parse_differences(raw_text):
    """The `differences` list from an AI reply; None when it cannot be read."""
    data = json_object(raw_text)
    items = data.get('differences') if data else None
    if not isinstance(items, list):
        return None
    cleaned = [' '.join(i.split())[:_MAX_DIFFERENCE_LEN]
               for i in items if isinstance(i, str) and i.strip()]
    return cleaned[:_MAX_DIFFERENCES]


def summarize_version_differences(system_name, versions):
    """Ask the configured AI how these regional versions differ.

    `versions` are services.version_groups.members() rows. Returns a list of
    short sentences (empty when none are known), or None on any failure.
    """
    provider_config = get_active_provider()
    if not provider_config:
        return None
    call_fn, kwargs = provider_call(provider_config)
    if not call_fn:
        return None
    raw_text = call_fn(_build_versions_prompt(system_name, versions),
                       provider_config['api_key'], provider_config['model'], **kwargs)
    result = _parse_differences(raw_text)
    if result is None:
        logger.warning(f"AI version summary: unreadable reply from {provider_config['provider']}")
    return result


# =============================================================================
# OFFICIAL TITLE (PASS-59-159)
# =============================================================================

_MAX_OFFICIAL_TITLE_LEN = 200


def _clean_official_title(value):
    """A model-given title, normalized; None when it is not usable."""
    if not isinstance(value, str):
        return None
    if any(ord(ch) < 0x20 or ord(ch) == 0x7f for ch in value):
        return None
    title = ' '.join(value.split())
    if not title or len(title) > _MAX_OFFICIAL_TITLE_LEN:
        return None
    from scraper.metadata_normalizer import normalize_title
    return normalize_title(title)


def check_api_status():
    """Validate the active AI provider's API key without spending anything.

    Asks the provider for the configured model's info (a free metadata read,
    not a generation), so a check costs no tokens. 401/403 means the key is
    rejected; 404 means the model name is unknown to the provider.

    Returns:
        dict with 'online' (bool) and optional 'reason' (str).
    """
    provider_config = get_active_provider()
    if not provider_config:
        return {'online': False, 'reason': 'No AI provider configured'}

    provider = provider_config['provider']
    api_key = provider_config['api_key']
    model = provider_config['model']

    try:
        # Pass 26.2 — key in header, not querystring (see call_gemini).
        headers = provider_auth_headers(provider, api_key, provider_config.get('project_id', ''))
        if headers is None:
            return {'online': False, 'reason': f'Unknown provider: {provider}'}
        url = PROVIDERS[provider]['info_url'].format(model=model)
        response = http_get(url, headers=headers, timeout=15, retries=0)

        if response is not None and response.status_code in (401, 403):
            return {'online': False, 'reason': 'API key rejected'}
        if response is not None and response.status_code == 404:
            return {'online': False, 'reason': f'Model not found: {model}'[:80]}
        if response is not None and response.status_code == 200:
            provider_name = PROVIDERS.get(provider, {}).get('name', provider)
            return {'online': True, 'provider': provider_name, 'model': model}
        elif response is not None:
            # Try to extract error message, truncated for UI display
            try:
                err_data = response.json()
                msg = (err_data.get('error', {}).get('message', '')
                       or err_data.get('error', '')
                       or f'HTTP {response.status_code}')
            except Exception:
                msg = f'HTTP {response.status_code}'
            # Truncate long API error messages for status badge display
            if isinstance(msg, str) and len(msg) > 80:
                msg = msg[:77] + '...'
            return {'online': False, 'reason': msg}
        else:
            return {'online': False, 'reason': 'Connection failed'}

    except Exception as e:
        logger.error(f"AI status check error: {e}")
        return {'online': False, 'reason': 'Connection error'}
