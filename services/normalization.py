# =============================================================================
# RETRODB - Normalization Service
# =============================================================================
# One set of names for genre, modes, perspective, dimension and game_structure.
# A word ends as a value in FIELD_SCHEMAS or that field's dropdown, or it is
# dropped: an unknown word stored as it came splits a filter and cannot be
# translated (PASS-59-206). Used by the scraper during ingestion, by the Tidy
# maintenance tool and by the settings UI for bulk fixes.
# Custom rules in the normalization_rules DB table override hardcoded maps when
# their target is one of those values.
# =============================================================================

import html
import logging
import re
from services.database import query, get_db_with_context

logger = logging.getLogger(__name__)

# Strict whitelist of column names for dynamic SQL. The preview and apply pair
# accepts only these as 'field'; other functions here take other fields.
_ALLOWED_FIELDS = frozenset(('genre', 'modes'))

# Every field with one set of names, and the dropdown_options category holding
# values a user added to it.
_LABEL_CATEGORIES = {
    'genre': 'genre',
    'modes': 'game_modes',
    'perspective': 'perspective',
    'dimension': 'dimension',
    'game_structure': 'game_structure',
}

# =============================================================================
# HARDCODED NORMALIZATION MAPS
# =============================================================================

GENRE_NORMALIZATION = {
    # Platformer variations
    'platform': 'Platformer',
    'platforms': 'Platformer',
    'action-platformer': 'Action-Platformer',
    'action platformer': 'Action-Platformer',
    # RPG variations
    'rpg': 'RPG',
    'role playing': 'RPG',
    'role-playing': 'RPG',
    'role-playing game': 'RPG',
    'roleplaying': 'RPG',
    'jrpg': 'JRPG',
    'action rpg': 'Action-RPG',
    'action-rpg': 'Action-RPG',
    'tactical rpg': 'Strategy',
    'mmorpg': 'MMORPG',
    # Shooter variations
    'shooter': 'Shooter',
    'fps': 'First-Person-Shooter',
    'first person shooter': 'First-Person-Shooter',
    'first-person shooter': 'First-Person-Shooter',
    'first-person-shooter': 'First-Person-Shooter',
    'third person shooter': 'Shooter',
    'third-person shooter': 'Shooter',
    'tps': 'Shooter',
    "shoot 'em up": 'Shoot-em-up',
    "shoot'em up": 'Shoot-em-up',
    'shoot em up': 'Shoot-em-up',
    'shmup': 'Shoot-em-up',
    'scrolling shooter': 'Shoot-em-up',
    'shoot-em-up': 'Shoot-em-up',
    'light gun': 'Light-Gun',
    'light-gun': 'Light-Gun',
    'gun game': 'Light-Gun',
    # Fighting variations
    "beat 'em up": 'Beat-em-up',
    "beat'em up": 'Beat-em-up',
    'beat em up': 'Beat-em-up',
    'brawler': 'Beat-em-up',
    'beat-em-up': 'Beat-em-up',
    'hack and slash': 'Hack-n-Slash',
    'hack & slash': 'Hack-n-Slash',
    'hack-and-slash': 'Hack-n-Slash',
    'hack-n-slash': 'Hack-n-Slash',
    # Strategy variations
    'rts': 'Real-Time Strategy',
    'real time strategy': 'Real-Time Strategy',
    'real-time strategy': 'Real-Time Strategy',
    'turn based strategy': 'Turn-Based Strategy',
    'turn-based strategy': 'Turn-Based Strategy',
    'turn-based': 'Turn-Based Strategy',
    'tower defense': 'Tower-Defence',
    'tower defence': 'Tower-Defence',
    'tower-defense': 'Tower-Defence',
    'tower-defence': 'Tower-Defence',
    # Sports/Racing
    'sport': 'Sports',
    'driving': 'Driving',
    'kart racing': 'Racing',
    # Adventure variations
    'action-adventure': 'Action-Adventure',
    'action adventure': 'Action-Adventure',
    'point and click': 'Adventure',
    'point-and-click': 'Adventure',
    'point-and-click adventure': 'Adventure',
    'visual novel': 'Visual-Novel',
    'visual-novel': 'Visual-Novel',
    'interactive fiction': 'Adventure',
    'interactive movie': 'Adventure',
    # Puzzle variations
    'puzzles': 'Puzzle',
    # Simulation
    'sim': 'Simulation',
    'simulator': 'Simulation',
    'life simulation': 'Life-Simulation',
    'life sim': 'Life-Simulation',
    'life-simulation': 'Life-Simulation',
    'city builder': 'City-Builder',
    'city-builder': 'City-Builder',
    'flight simulator': 'Flight',
    'flight sim': 'Flight',
    'flight': 'Flight',
    # Horror
    'survival horror': 'Survival-Horror',
    'survival-horror': 'Survival-Horror',
    'horror': 'Horror',
    'psychological horror': 'Psychological-Horror',
    'psychological-horror': 'Psychological-Horror',
    # Other
    'battle royale': 'Battle-Royale',
    'battle-royale': 'Battle-Royale',
    'card game': 'Board-Card',
    'board game': 'Board-Card',
    'board': 'Board-Card',
    'card': 'Board-Card',
    'board-card': 'Board-Card',
    'board games': 'Board-Card',
    'card & board game': 'Board-Card',
    'shougi': 'Board-Card',
    'asiatic board game': 'Board-Card',
    'playing cards': 'Board-Card',
    # IGDB, RAWG and TheGamesDB names
    'role-playing (rpg)': 'RPG',
    'real time strategy (rts)': 'Real-Time Strategy',
    'turn-based strategy (tbs)': 'Turn-Based Strategy',
    'tactical': 'Strategy',
    'moba': 'Strategy',
    'quiz': 'Trivia',
    'music': 'Music-Rhythm',
    'rhythm': 'Music-Rhythm',
    'music and dancing': 'Music-Rhythm',
    'massively multiplayer': 'MMORPG',
    'mmo': 'MMORPG',
    'education': 'Educational',
    'pinball': 'Casual',
    'casino': 'Casual',
    'construction and management simulation': 'Management',
    'build and management': 'Management',
    'life': 'Life-Simulation',
    'vehicle simulation': 'Simulation',
    # ScreenScraper and ES-DE names
    'role playing game': 'RPG',
    'japanese rpg': 'JRPG',
    'dungeon crawler rpg': 'RPG',
    'party-based rpg': 'RPG',
    'shooter scrolling': 'Shoot-em-up',
    'space invaders like': 'Shoot-em-up',
    'fighter scrolling': 'Beat-em-up',
    'lightgun shooter': 'Light-Gun',
    'run and gun': 'Shooter',
    'run & jump': 'Platformer',
    'run & jump scrolling': 'Platformer',
    'thinking': 'Puzzle',
    'racing tpv': 'Racing',
    'racing fpv': 'Racing',
    'motorcycle race tpv': 'Racing',
    'motorcycle race fpv': 'Racing',
    'hunting and fishing': 'Hunting',
    # One sport is still Sports: the list holds no single sports.
    'football (american)': 'Sports',
    'football (soccer)': 'Sports',
    'baseball': 'Sports',
    'basketball': 'Sports',
    'boxing': 'Sports',
    'golf': 'Sports',
    'multisports': 'Sports',
    'tennis': 'Sports',
    'hockey': 'Sports',
    'pool': 'Sports',
    'cycling': 'Sports',
    'bowling': 'Sports',
    'skiing': 'Sports',
    'wrestling': 'Sports',
    'rugby': 'Sports',
    'skateboard': 'Sports',
    'volleyball': 'Sports',
    'darts': 'Sports',
    'extreme': 'Sports',
    'fishing': 'Sports',
}

# Words that belong in another field. They fill it only when it is empty.
_FIRST_PERSON = ('perspective', 'First-Person')
_THIRD_PERSON = ('perspective', 'Third-Person')
_VERTICAL = ('perspective', 'Vertical-Scroller')
_SIDE_ON = ('perspective', 'Side-Scroller')
_3D = ('dimension', '3D')
GENRE_MOVES = {
    'fpv': _FIRST_PERSON,
    'racing fpv': _FIRST_PERSON,
    'motorcycle race fpv': _FIRST_PERSON,
    'tpv': _THIRD_PERSON,
    'racing tpv': _THIRD_PERSON,
    'motorcycle race tpv': _THIRD_PERSON,
    'third person shooter': _THIRD_PERSON,
    'third-person shooter': _THIRD_PERSON,
    'vertical': _VERTICAL,
    'vertical scrolling': _VERTICAL,
    'vertical scroller': _VERTICAL,
    'vertical-scroller': _VERTICAL,
    'horizontal': _SIDE_ON,
    'horizontal scrolling': _SIDE_ON,
    'side-scrolling': _SIDE_ON,
    'side scroller': _SIDE_ON,
    'side-scroller': _SIDE_ON,
    '2d': ('dimension', '2D'),
    '3d': _3D,
    'realtime 3d': _3D,
    'roguelike': ('game_structure', 'Roguelike'),
    'rogue-like': ('game_structure', 'Roguelike'),
    'roguelite': ('game_structure', 'Roguelike'),
    'metroidvania': ('game_structure', 'Metroidvania'),
    'sandbox': ('game_structure', 'Sandbox'),
    'open world': ('game_structure', 'Open-World'),
    'open-world': ('game_structure', 'Open-World'),
    'labyrinth': ('game_structure', 'Labyrinth'),
    'maze': ('game_structure', 'Labyrinth'),
}

PERSPECTIVE_NORMALIZATION = {
    'first person': 'First-Person',
    'third person': 'Third-Person',
    'side view': 'Side-Scroller',
    'bird view': 'Isometric',
    'top down': 'Top-Down',
    # MobyGames' perspective names (PASS-59-183).
    '1st-person': 'First-Person',
    '3rd-person (other)': 'Third-Person',
    'behind view': 'Third-Person',
    'diagonal-down': 'Isometric',
}

GAME_STRUCTURE_NORMALIZATION = {
    'open world': 'Open-World',
    'interactive drama': 'Interactive-Drama',
}

_LABEL_MOVES = {
    'genre': GENRE_MOVES,
    'perspective': {'virtual reality': ('dimension', 'VR')},
}

MODES_NORMALIZATION = {
    'single player': 'Single-Player',
    'singleplayer': 'Single-Player',
    'single-player': 'Single-Player',
    'local multiplayer': 'Local Multiplayer',
    'online multiplayer': 'Online Multiplayer',
    # The list has no plain Co-op. Most of a retro library shares one screen.
    'co-op': 'Local Co-op',
    'coop': 'Local Co-op',
    'co-operative': 'Local Co-op',
    'cooperative': 'Local Co-op',
    'co-op multiplayer': 'Local Co-op',
    'local co-op': 'Local Co-op',
    'local coop': 'Local Co-op',
    'online co-op': 'Online Co-op',
    'online coop': 'Online Co-op',
    'split-screen': 'Split-Screen',
    'split screen': 'Split-Screen',
    'splitscreen': 'Split-Screen',
    'split-screen multiplayer': 'Split-Screen',
    'competitive multiplayer': 'Versus',
    'massively multiplayer online (mmo)': 'MMO',
    'battle royale': 'Online Multiplayer',
    'versus': 'Versus',
    'pvp': 'Versus',
    # A bare 'Multiplayer' (IGDB's generic mode, and what the player-count
    # derivations used to emit) is not in the canonical set, so
    # display_field_value() could not translate it and the modes filter chip
    # could not match it. 'Local Multiplayer' is the token this library
    # already uses for it (Pass 59.29).
    'multiplayer': 'Local Multiplayer',
}


def modes_from_player_count(players):
    """Derive canonical `modes` from a max-player count or range ("1-4").

    Single home for a derivation that had three diverged copies - TGDB wrote
    a lowercase 'Single-player', ES-DE wrote 'Single-Player', and neither
    emitted a canonical multiplayer token. Returns '' when the count is
    unknown so each caller decides what an absent value means (Pass 59.29).
    A range starting above one ("2-4") needs a second player, so it is not
    Single-Player. A bare "2" usually means "up to 2", so it still is.
    """
    from services.game_utils import normalize_players_value
    count = normalize_players_value(players)
    if not count:
        return ''
    if count == 1:
        return 'Single-Player'
    needs_two = re.match(r'\s*([2-9]|\d\d+)\s*-', str(players))
    return 'Local Multiplayer' if needs_two else 'Single-Player, Local Multiplayer'


def multiplayer_for_platform(multiplayer_modes, platform_id):
    """IGDB's multiplayer details for this console. Each entry names its platform;
    one that does not (or an unknown console) is kept."""
    details = [m for m in multiplayer_modes or [] if isinstance(m, dict)]
    if not platform_id:
        return details
    return [m for m in details if m.get('platform') in (None, platform_id)]


def modes_from_igdb(mode_names, multiplayer_modes, platform_id=None):
    """Canonical modes from IGDB's game_modes names and multiplayer_modes details.

    IGDB's bare "Multiplayer", "Co-operative" and "Split screen" say nothing of
    where people play, and its details do: an online-only game is not couch
    multiplayer. With no details, each maps to its local mode. With details only
    for other consoles, it may not be on this one, so the name is dropped.
    """
    details = multiplayer_for_platform(multiplayer_modes, platform_id)
    refined = ('multiplayer', 'co-operative', 'split screen')
    if multiplayer_modes and not details:
        mode_names = [n for n in mode_names if n.strip().lower() not in refined]
    found = []
    if any(m.get('offlinemax') for m in details):
        found.append('Local Multiplayer')
    if any(m.get('onlinemax') for m in details):
        found.append('Online Multiplayer')
    if any(m.get('splitscreen') for m in details):
        found.append('Split-Screen')
    if any(m.get('offlinecoop') for m in details):
        found.append('Local Co-op')
    if any(m.get('onlinecoop') for m in details):
        found.append('Online Co-op')

    names = []
    for name in mode_names:
        if name.strip().lower() in refined and found:
            names.extend(found)
        else:
            names.append(name)
    return normalize_modes(', '.join(names))


# =============================================================================
# COMBINED MAP (HARDCODED + DB RULES)
# =============================================================================

def _validate_field(field):
    """Validate field is in the strict whitelist. Raises ValueError if not."""
    if field not in _ALLOWED_FIELDS:
        raise ValueError(f"Invalid normalization field: {field!r}")


_combined_map_cache = {}
_combined_map_cache_time = {}
_canonical_cache = {}
_canonical_cache_time = {}
_COMBINED_MAP_CACHE_TTL = 300  # 5 minutes


def _canonical_values(field):
    """{lowercase: proper form} of a field's values: FIELD_SCHEMAS plus its dropdown."""
    import time as _time
    now = _time.time()
    if field in _canonical_cache and (now - _canonical_cache_time.get(field, 0)) < _COMBINED_MAP_CACHE_TTL:
        return _canonical_cache[field]

    from scraper.field_vocabulary import FIELD_SCHEMAS
    values = {v.lower(): v for v in FIELD_SCHEMAS[field]}
    try:
        rows = query("SELECT value FROM dropdown_options WHERE category = ?",
                     (_LABEL_CATEGORIES[field],))
        for row in rows:
            values.setdefault(row['value'].lower(), row['value'])
    except Exception as e:
        if not _table_missing(e):
            return values  # not cached, so the next call reads again

    _canonical_cache[field] = values
    _canonical_cache_time[field] = now
    return values


def _table_missing(error):
    """True for the one expected database error here: a table not created yet
    at startup. Any other is logged."""
    if 'no such table' in str(error):
        return True
    logger.warning(f"Could not read normalization settings: {error}")
    return False


def _get_combined_map(field):
    """Merge hardcoded map with custom DB rules. DB rules override hardcoded.

    A rule whose target is not one of the field's values is ignored, so an old
    rule cannot split a genre in two.

    Results are cached for 5 minutes to avoid repeated DB reads.
    Call invalidate_normalization_cache() after rule changes.
    """
    import time as _time

    now = _time.time()
    if field in _combined_map_cache and (now - _combined_map_cache_time.get(field, 0)) < _COMBINED_MAP_CACHE_TTL:
        return _combined_map_cache[field]

    base_map = dict({
        'genre': GENRE_NORMALIZATION,
        'modes': MODES_NORMALIZATION,
        'perspective': PERSPECTIVE_NORMALIZATION,
        'game_structure': GAME_STRUCTURE_NORMALIZATION,
    }.get(field, {}))
    canonical = _canonical_values(field)
    try:
        db_rules = query(
            "SELECT from_value, to_value FROM normalization_rules WHERE category = ?",
            (field,)
        )
        for rule in db_rules:
            targets = [t.strip().lower() for t in rule['to_value'].split(',')]
            if all(t in canonical for t in targets):
                base_map[rule['from_value'].lower()] = rule['to_value']
    except Exception as e:
        if not _table_missing(e):
            return base_map

    if field in _canonical_cache:  # not when the dropdown read failed
        _combined_map_cache[field] = base_map
        _combined_map_cache_time[field] = now
    return base_map


def invalidate_normalization_cache():
    """Clear cached normalization maps (call after rule changes)."""
    _combined_map_cache.clear()
    _combined_map_cache_time.clear()
    _canonical_cache.clear()
    _canonical_cache_time.clear()
    _spelling_cache.clear()
    _spelling_cache_time.clear()
    _company_alias_cache.clear()


def _invalidate_listing_caches():
    """Drop the filter-option and analytics caches after names change in many games."""
    from services.analytics import invalidate_analytics_cache
    from services.game_query import invalidate_filter_cache
    invalidate_filter_cache()
    invalidate_analytics_cache()


# =============================================================================
# NORMALIZE FUNCTIONS (used by scraper and bulk operations)
# =============================================================================

def split_labels(field, text):
    """(canonical text, {other field: value}) for a field's raw text.

    Splits on commas and on the "/" and "|" that compound names use, so
    "Shoot'em Up / Vertical" gives ('Shoot-em-up', {'perspective': 'Vertical-Scroller'}).
    A word that reaches no canonical value is dropped.
    """
    norm_map = _get_combined_map(field)
    canonical = _canonical_values(field)
    moves = _LABEL_MOVES.get(field, {})

    kept = []
    moved = {}
    words = []
    for part in (text or '').split(','):
        # A value added to the dropdown may itself hold "/" or "|".
        words += [part] if part.strip().lower() in canonical else re.split(r'[/|]', part)
    for word in words:
        key = word.strip().lower()
        if not key:
            continue
        if key in moves:
            target, value = moves[key]
            moved.setdefault(target, value)
        for part in norm_map.get(key, key).split(','):
            value = canonical.get(part.strip().lower())
            if value and value not in kept:
                kept.append(value)
    return ', '.join(kept), moved


def normalize_genre(genre_str):
    """Genre text as canonical values only."""
    return split_labels('genre', genre_str)[0] if genre_str else genre_str


def normalize_modes(modes_str):
    """Modes text as canonical values only."""
    return split_labels('modes', modes_str)[0] if modes_str else modes_str


_MULTIPLAYER_MODES = frozenset((
    'Asynchronous Multiplayer', 'Cross-Platform Play', 'LAN-System Link', 'Local Co-op',
    'Local Multiplayer', 'MMO', 'Online Co-op', 'Online Multiplayer', 'Split-Screen', 'Versus',
))


def _reconcile_players_and_modes(metadata, keep=()):
    """Stop a game saying "1 player" and "Local Multiplayer" together.

    The higher claim wins, since "1" and "Single-Player" are what a source says
    when it knows no better. Two is the least a multiplayer mode means. A field
    in `keep` is never changed (PASS-59-242).
    """
    players = metadata.get('players')
    modes = metadata.get('modes')
    if not isinstance(players, int) or not modes:
        return
    words = {m.strip() for m in modes.split(',')}
    if players == 1 and words & _MULTIPLAYER_MODES and 'players' not in keep:
        metadata['players'] = 2
    elif players > 1 and words == {'Single-Player'} and 'modes' not in keep:
        metadata['modes'] = 'Single-Player, Local Multiplayer'


_HEADING_MARK = re.compile(r'^#{1,6}(?:\s+|(?![#\d]))', re.MULTILINE)
_BULLET_MARK = re.compile(r'^\*\s+', re.MULTILINE)
_FOOTNOTE_MARK = re.compile(r'(?<=\w)\[(?:[a-z]|\d{1,3})\]')


def clean_description(text):
    """A description as readable text: web codes such as `&quot;`, Windows line
    endings, heading and bullet marks, and footnote marks such as `[a]` go
    (PASS-59-213)."""
    text = html.unescape(str(text)).replace('\r\n', '\n').replace('\r', '\n')
    text = _BULLET_MARK.sub('', _HEADING_MARK.sub('', text))
    lines = (line.rstrip() for line in _FOOTNOTE_MARK.sub('', text).split('\n'))
    return '\n'.join(lines).strip()


# One company under several spellings, as the sources write them. Only names
# that are plainly one company: Atari, Inc. and Atari Games really are two.
COMPANY_ALIASES = {
    'sega': 'SEGA',
    'ubi soft': 'Ubisoft',
    'ubisoft entertainment': 'Ubisoft',
    'ubi soft entertainment software': 'Ubisoft',
    'acclaim': 'Acclaim Entertainment',
    'ocean software': 'Ocean',
    'ocean software ltd.': 'Ocean',
    'ocean software, ltd.': 'Ocean',
}

# A part of a name list that only ends the company before it: "Nintendo Co., Ltd."
# is one company, not "Nintendo Co." and "Ltd." (PASS-59-299). Kept in step with
# COMPANY_SUFFIX in static/js/all-games-controller.js.
_COMPANY_SUFFIX = re.compile(
    r'(?:ltd|limited|inc|incorporated|co|corp|corporation|llc|l\.l\.c|plc|gmbh|ag'
    r'|s\.?a|s\.?a\.?s|s\.?l|s\.?r\.?l|b\.?v|n\.?v|pty|k\.?k|oy|ab)\.?', re.IGNORECASE)


def _split_outside_brackets(text):
    """Parts of text between the commas that are not inside () or [] (PASS-59-301).

    "Majesco (licensed from Konami, Disney)" is one name. A stray closing
    bracket is ignored, so it cannot hide every comma after it.
    """
    parts, start, depth = [], 0, 0
    for i, ch in enumerate(text):
        if ch in '([':
            depth += 1
        elif ch in ')]':
            depth = max(depth - 1, 0)
        elif ch == ',' and depth == 0:
            parts.append(text[start:i])
            start = i + 1
    parts.append(text[start:])
    return parts


def split_names(value):
    """A comma-separated name list as names, each company suffix kept with its name."""
    names = []
    for part in _split_outside_brackets(str(value or '')):
        part = part.strip()
        if not part:
            continue
        if names and _COMPANY_SUFFIX.fullmatch(part):
            names[-1] = f'{names[-1]}, {part}'
        else:
            names.append(part)
    return names


# Merges the user made in Settings > Normalization (PASS-59-300), as
# normalization_rules rows: from_value a casefolded name, to_value the kept one.
COMPANY_RULES = 'company'
_company_alias_cache = {}


def company_aliases():
    """{casefolded name: company name}: COMPANY_ALIASES, then the user's merges.

    A merge wins over the built-in list, and one merge followed by another
    ends at the last kept name.
    """
    import time as _time
    now = _time.time()
    cached = dict(_company_alias_cache)  # one snapshot: another thread may clear it
    if cached and now - cached['time'] < _COMBINED_MAP_CACHE_TTL:
        return cached['map']
    aliases = dict(COMPANY_ALIASES)
    try:
        for row in query("SELECT from_value, to_value FROM normalization_rules WHERE category = ?",
                         (COMPANY_RULES,)):
            aliases[row['from_value']] = row['to_value']
    except Exception as e:
        cache = _table_missing(e)
    else:
        cache = True
    resolved = {}
    for key, name in aliases.items():
        seen = {key}
        while name.casefold() in aliases and name.casefold() not in seen:
            seen.add(name.casefold())
            name = aliases[name.casefold()]
        resolved[key] = name
    if cache:
        _company_alias_cache.update(map=resolved, time=now)
    return resolved


def canonical_companies(value):
    """A publisher or developer list with one spelling per company, each once."""
    aliases = company_aliases()
    return ', '.join(dict.fromkeys(
        aliases.get(name.casefold(), name) for name in split_names(value)))


def canonicalize_metadata(metadata, keep=()):
    """The conversion after the merge, whatever filled each field (PASS-59-206).

    Words belonging in another field fill it only when it is empty. A field left
    with no words holds '', which the save's COALESCE writes over the old text.
    `keep` names fields holding a stored value: renamed, but never emptied, and
    never changed to make players and modes agree (PASS-59-242).
    """
    if metadata.get('description'):
        metadata['description'] = clean_description(metadata['description']) or None
    for field in ('publisher', 'developer'):
        if metadata.get(field):
            metadata[field] = canonical_companies(metadata[field])
    for field in _LABEL_CATEGORIES:
        text = metadata.get(field)
        if not text:
            continue
        value, moved = split_labels(field, str(text))
        if value or field not in keep:
            metadata[field] = value
        for target, moved_value in moved.items():
            if not metadata.get(target):
                metadata[target] = moved_value
    _reconcile_players_and_modes(metadata, keep)


# =============================================================================
# PREVIEW & APPLY (used by Settings UI)
# =============================================================================

def get_unique_values(field):
    """
    Query all games, split comma-separated field values, count occurrences
    per unique value, look up each in combined map, return analysis list.

    Returns:
        list of dicts: [{value, count, suggested, needs_change}, ...]
    """
    _validate_field(field)

    # field is validated against _ALLOWED_FIELDS whitelist above — safe for SQL interpolation
    rows = query(f"SELECT id, {field} FROM games WHERE {field} IS NOT NULL AND {field} != ''")

    # Count occurrences of each unique value
    value_counts = {}
    for row in rows:
        raw = row[field]
        parts = [v.strip() for v in raw.split(',')]
        for part in parts:
            if not part:
                continue
            # Preserve original casing for display
            key = part.lower()
            if key not in value_counts:
                value_counts[key] = {'display': part, 'count': 0}
            value_counts[key]['count'] += 1

    # Build result with suggestions
    results = []
    for key, info in sorted(value_counts.items(), key=lambda x: x[1]['display'].lower()):
        # Canonical names only, as a scrape would store them; a word that
        # belongs to another field is left out. Nothing left is flagged with no
        # suggestion: a scrape would not keep the value. A compound value is
        # always worth splitting.
        suggested = split_labels(field, info['display'])[0]
        needs_change = (not suggested or bool(re.search(r'[/|]', info['display']))
                        or suggested.lower() != key)
        results.append({
            'value': info['display'],
            'count': info['count'],
            'suggested': suggested,
            'needs_change': needs_change
        })

    return results


def apply_normalization(field, mappings):
    """
    Apply normalization mappings to existing game data and save as custom rules.

    Args:
        field: 'genre' or 'modes'
        mappings: list of {old: str, new: str}

    Returns:
        dict with games_updated and rules_saved counts, and `skipped`: the
        new values that are not one of the field's names, which are not
        applied, because _get_combined_map drops such a rule, so scrapes ignore it.

    This does not go through split_labels: the old value is replaced by the
    new one within `field`. Unlike a scrape, no word is moved to another field.
    """
    _validate_field(field)

    games_updated = 0
    rules_saved = 0
    skipped = []
    canonical = _canonical_values(field)

    with get_db_with_context() as conn:
        cursor = conn.cursor()

        for mapping in mappings:
            old_val = mapping.get('old', '').strip()
            new_val = mapping.get('new', '').strip()
            if not old_val or not new_val or old_val.lower() == new_val.lower():
                continue
            if not all(t.strip().lower() in canonical for t in new_val.split(',')):
                skipped.append(new_val)
                continue

            # field is validated against _ALLOWED_FIELDS whitelist — safe for SQL interpolation
            rows = cursor.execute(
                f"SELECT id, {field} FROM games WHERE {field} LIKE ? COLLATE NOCASE",
                (f'%{old_val}%',)
            ).fetchall()

            for row in rows:
                game_id = row[0]
                current = row[1] or ''
                parts = [v.strip() for v in current.split(',')]

                updated_parts = []
                changed = False
                seen = set()
                for part in parts:
                    if not part:
                        continue
                    if part.lower() == old_val.lower():
                        # new_val may be comma-separated (e.g., "Action, Labyrinth")
                        new_parts = [v.strip() for v in new_val.split(',')]
                        for np in new_parts:
                            if np and np.lower() not in seen:
                                seen.add(np.lower())
                                updated_parts.append(np)
                        changed = True
                    else:
                        if part.lower() not in seen:
                            seen.add(part.lower())
                            updated_parts.append(part)

                if changed:
                    new_field_value = ', '.join(updated_parts)
                    cursor.execute(
                        f"UPDATE games SET {field} = ? WHERE id = ?",
                        (new_field_value, game_id)
                    )
                    games_updated += 1

            # Save as custom rule (upsert)
            cursor.execute("""
                INSERT INTO normalization_rules (category, from_value, to_value)
                VALUES (?, ?, ?)
                ON CONFLICT(category, from_value) DO UPDATE SET to_value = excluded.to_value
            """, (field, old_val.lower(), new_val))
            rules_saved += 1

        conn.commit()

    # Invalidate cached maps since rules changed
    invalidate_normalization_cache()
    _invalidate_listing_caches()
    logger.info(f"Normalization applied for {field}: {games_updated} games updated, {rules_saved} rules saved")
    return {'games_updated': games_updated, 'rules_saved': rules_saved, 'skipped': skipped}


# =============================================================================
# ONE SPELLING PER NAME (PASS-59-298)
# =============================================================================

# Comma-separated name fields, where "Doom" and "DOOM" are one name.
NAME_FIELDS = ('franchise', 'publisher', 'developer')
_spelling_cache = {}
_spelling_cache_time = {}


def _name_counts(field):
    """{casefolded name: {spelling: games}} for one name field."""
    if field not in NAME_FIELDS:
        raise ValueError(f"Invalid name field: {field!r}")
    counts = {}
    # field is one of NAME_FIELDS — safe for SQL interpolation
    for row in query(f"SELECT {field} FROM games WHERE {field} IS NOT NULL AND {field} != ''"):
        for name in dict.fromkeys(split_names(row[field])):
            if name:
                spellings = counts.setdefault(name.casefold(), {})
                spellings[name] = spellings.get(name, 0) + 1
    return counts


def _most_used(spellings):
    """The spelling on most games. A tie goes to one with capitals, then the
    same way every time, so "monster rancher" never beats "Monster Rancher"."""
    return max(spellings, key=lambda s: (spellings[s], s != s.lower(), s))


def _library_spellings(field):
    """{casefolded name: the library's most-used spelling}, cached like the maps."""
    import time as _time
    now = _time.time()
    if field in _spelling_cache and (now - _spelling_cache_time.get(field, 0)) < _COMBINED_MAP_CACHE_TTL:
        return _spelling_cache[field]
    spellings = {key: _most_used(s) for key, s in _name_counts(field).items()}
    _spelling_cache[field] = spellings
    _spelling_cache_time[field] = now
    return spellings


def use_library_spellings(metadata, keep=()):
    """A scraped or AI name takes the library's spelling when only capitals differ.

    `keep` names fields holding the game's stored value, which stay as they are:
    only the user merges spellings already saved (Settings > Normalization).
    """
    for field in NAME_FIELDS:
        value = metadata.get(field)
        if not value or not isinstance(value, str) or field in keep:
            continue
        # A company alias names the spelling itself, whatever the library holds.
        library = {**_library_spellings(field),
                   **(company_aliases() if field != 'franchise' else {})}
        metadata[field] = ', '.join(dict.fromkeys(
            library.get(n.casefold(), n) for n in split_names(value)))


def case_twin_groups(field):
    """Names the library spells more than one way apart from capitals.

    Returns [{suggested, count, spellings: [{value, count}]}], most-used
    spelling first in each group and as its suggestion.
    """
    groups = []
    for spellings in _name_counts(field).values():
        if len(spellings) < 2:
            continue
        groups.append({
            'suggested': _most_used(spellings),
            'count': sum(spellings.values()),
            'spellings': [{'value': s, 'count': n} for s, n in
                          sorted(spellings.items(), key=lambda kv: (-kv[1], kv[0]))],
        })
    return sorted(groups, key=lambda g: g['suggested'].casefold())


def apply_spellings(field, chosen):
    """Write each chosen spelling over every spelling of that name apart from capitals.

    `chosen` is a list of spellings. A spelling cannot rename anything: it only
    replaces names equal to it apart from capitals. Returns games updated.
    """
    if field not in NAME_FIELDS:
        raise ValueError(f"Invalid name field: {field!r}")
    wanted = {c.strip().casefold(): c.strip() for c in chosen
              if isinstance(c, str) and c.strip()}
    updated = 0
    with get_db_with_context() as conn:
        rows = conn.execute(
            f"SELECT id, {field} FROM games WHERE {field} IS NOT NULL AND {field} != ''"
        ).fetchall()
        for game_id, value in rows:
            names = split_names(value)
            new_names = [wanted.get(n.casefold(), n) for n in names]
            if new_names == names:
                continue
            conn.execute(f"UPDATE games SET {field} = ? WHERE id = ?",
                         (', '.join(dict.fromkeys(new_names)), game_id))
            updated += 1
        conn.commit()
    invalidate_normalization_cache()
    _invalidate_listing_caches()
    logger.info(f"Spellings applied for {field}: {updated} games updated")
    return updated


# =============================================================================
# ONE COMPANY UNDER DIFFERENT NAMES (PASS-59-300)
# =============================================================================

COMPANY_FIELDS = ('publisher', 'developer')

# Words that end a company's name without naming it: "Eidos Interactive" is Eidos.
_COMPANY_WORDS = frozenset({
    'interactive', 'entertainment', 'software', 'games', 'game', 'studios',
    'studio', 'productions', 'publishing', 'digital', 'multimedia',
})


def _company_key(name):
    """A name without its company words, suffixes, spaces and punctuation.

    "Eidos Interactive, Ltd." and "Eidos" share the key "eidos"; so do
    "Ubi Soft" and "Ubisoft". A name made only of such words keeps them all.
    """
    words = [w for w in re.split(r'[\s,]+', name.casefold()) if w]
    while len(words) > 1 and (words[-1] in _COMPANY_WORDS or _COMPANY_SUFFIX.fullmatch(words[-1])):
        words.pop()
    return re.sub(r'\W', '', ''.join(words)) or name.casefold()


def company_lookalike_groups(field):
    """Names in a company field that may be one company, for the user to judge.

    Returns [{suggested, count, names: [{value, count}]}], the name on most
    games first and as the suggestion. Lists only; merge_companies merges.
    """
    if field not in COMPANY_FIELDS:
        raise ValueError(f"Invalid company field: {field!r}")
    buckets = {}
    for spellings in _name_counts(field).values():
        name = _most_used(spellings)
        buckets.setdefault(_company_key(name), []).append(
            {'value': name, 'count': sum(spellings.values())})
    groups = []
    for names in buckets.values():
        if len(names) < 2:
            continue
        names.sort(key=lambda n: (-n['count'], n['value'].casefold()))
        groups.append({'suggested': names[0]['value'],
                       'count': sum(n['count'] for n in names), 'names': names})
    return sorted(groups, key=lambda g: g['suggested'].casefold())


def merge_companies(keep, merge):
    """Write `keep` over each name in `merge`, in both company fields.

    Names are matched apart from capitals. Each merged name, and the kept one,
    is saved as a rule, so a later scrape of any of them gives `keep`.
    Returns the number of games updated.
    """
    keep = keep.strip() if isinstance(keep, str) else ''
    gone = {m.strip().casefold() for m in merge
            if isinstance(m, str) and m.strip()} - {keep.casefold()}
    if not keep or not gone:
        return 0
    updated = set()
    with get_db_with_context() as conn:
        for field in COMPANY_FIELDS:
            # field is one of COMPANY_FIELDS — safe for SQL interpolation
            rows = conn.execute(
                f"SELECT id, {field} FROM games WHERE {field} IS NOT NULL AND {field} != ''"
            ).fetchall()
            for game_id, value in rows:
                names = split_names(value)
                new_names = [keep if n.casefold() in gone else n for n in names]
                if new_names == names:
                    continue
                conn.execute(f"UPDATE games SET {field} = ? WHERE id = ?",
                             (', '.join(dict.fromkeys(new_names)), game_id))
                updated.add(game_id)
        # The kept name's own rule outranks a built-in alias that renamed it.
        for name in gone | {keep.casefold()}:
            conn.execute("""
                INSERT INTO normalization_rules (category, from_value, to_value)
                VALUES (?, ?, ?)
                ON CONFLICT(category, from_value) DO UPDATE SET to_value = excluded.to_value
            """, (COMPANY_RULES, name, keep))
        conn.commit()
    invalidate_normalization_cache()
    _invalidate_listing_caches()
    logger.info(f"Companies merged into {keep!r}: {len(updated)} games updated")
    return len(updated)
