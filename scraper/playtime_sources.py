"""
Play times for one game: IGDB's game_time_to_beats first, RAWG's playtime when
IGDB has none (PASS-59-786, docs/specs/PASS-59-786-play-time-sources.md).

HowLongToBeat answers every request with a JavaScript challenge page, so it is
not asked (scraper/hltb_lookup.py stays in the tree, used by nothing). The
title scorer, the time formatter and the "could not be asked" error live here;
hltb_lookup imports them back, so one copy serves both.
"""

import logging
import re
from datetime import datetime, timezone
from difflib import SequenceMatcher

from . import scrape_igdb, scrape_rawg, service_limits
from .match_scorer import canonical_title, sequel_numbers_agree

logger = logging.getLogger(__name__)

# Alternate titles asked after the primary one (PASS-59-413 PF03b#1).
MAX_ALTERNATES = 3

# A title with a different sequel number scores at most this, under every bar
# that accepts a match.
SEQUEL_SCORE_CAP = 0.5

# A site's game released more than this many years after ours is another game.
# Later than the game's own date, not earlier: a port comes after its original.
YEAR_MISMATCH_GAP = 1

# A title scoring at least this is a near-exact match; the alternate titles are
# only asked when the primary one scores below it.
GOOD_MATCH = 0.95

# A title-search hit scoring under this is another game and is never offered.
# Also the bar a saved match is checked against (hltb_service).
TITLE_FLOOR = 0.6

# Where a title's subtitle starts: a colon, or a dash standing alone.
_SUBTITLE_BREAK = re.compile(':|[ ][-–—][ ]')

# Candidates whose times are fetched in one game_time_to_beats request.
_MAX_CANDIDATES = 10


class HLTBUnavailable(Exception):
    """No source could be asked (no key, no reply, an error status, a stop),
    which is not the same as there being no match. igdb_failed tells a lookup
    where IGDB itself failed from one where only RAWG could not be asked."""

    def __init__(self, message, igdb_failed=False):
        super().__init__(message)
        self.igdb_failed = igdb_failed


def title_score(search_title, result_name):
    """How alike two titles are, 0 to 1, and low for another game of a series."""
    score = SequenceMatcher(None, canonical_title(search_title),
                            canonical_title(result_name)).ratio()
    if not sequel_numbers_agree(result_name, search_title):
        return min(score, SEQUEL_SCORE_CAP)
    return score


def _is_the_title_without_subtitle(short, full):
    """True when `short` is what `full` says before its subtitle."""
    head = _SUBTITLE_BREAK.split(full, maxsplit=1)
    return len(head) > 1 and canonical_title(short) == canonical_title(head[0])


def may_be_same_game(search_title, result_name):
    """False when a title search's hit is too unlike the title to be offered."""
    if title_score(search_title, result_name) >= TITLE_FLOOR:
        return True
    # "Halo" and "Halo: Combat Evolved" score low and are one game.
    return sequel_numbers_agree(result_name, search_title) and (
        _is_the_title_without_subtitle(search_title, result_name)
        or _is_the_title_without_subtitle(result_name, search_title))


def release_year(release_date):
    """The year of a stored date as text, or None."""
    year = str(release_date or '')[:4]
    return year if len(year) == 4 and year.isdigit() else None


def format_playtime(hours):
    """Format hours into readable string"""
    if hours is None:
        return None

    try:
        hours = float(hours)
        if hours < 1:
            return f"{int(hours * 60)} mins"
        elif hours == int(hours):
            return f"{int(hours)} hrs"
        else:
            return f"{hours:.1f} hrs"
    except (ValueError, TypeError):
        return str(hours)


def _seconds_to_hours(seconds):
    """Convert API seconds to hours (or None if 0)"""
    if not seconds or seconds == 0:
        return None
    return round(seconds / 3600, 1)


def _year_of_unix_time(stamp):
    try:
        return datetime.fromtimestamp(int(stamp), tz=timezone.utc).year
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _igdb_candidate(hit):
    """One scrape_igdb.search_games result as a candidate."""
    try:
        game_id = int(hit.get('id'))
    except (TypeError, ValueError):
        return None
    return {'id': game_id, 'name': hit.get('name', ''),
            'on_platform': bool(hit.get('platform_match')),
            'platform': hit.get('matched_platform'),
            'year': _year_of_unix_time(hit.get('first_release_date')), 'playtime': None}


def _rawg_candidate(hit):
    """One scrape_rawg.search_games result as a candidate."""
    year = release_year(hit.get('release_date'))
    return {'id': hit.get('id'), 'name': hit.get('name', ''),
            'on_platform': bool(hit.get('platform_match')),
            'platform': hit.get('matched_platform'),
            'year': int(year) if year else None, 'playtime': hit.get('playtime')}


def _igdb_figures(row):
    """The three times of one game_time_to_beats row, in hours; a figure IGDB
    left out is None."""
    return {'main_story': _seconds_to_hours(row.get('hastily')),
            'main_plus_sides': _seconds_to_hours(row.get('normally')),
            'completionist': _seconds_to_hours(row.get('completely')),
            'players': row.get('count') or None}


def _has_a_time(figures):
    return any(figures.get(key) for key in ('main_story', 'main_plus_sides', 'completionist',
                                            'average'))


def _near_exact_or_all(scored):
    """Only the near-exact titles when there is one: a lesser match must not
    lend its times to a game whose own entry has none."""
    return [c for c in scored if c[1] >= GOOD_MATCH] or scored


class _Lookup:
    """One lookup_playtime call: its inputs and what each source reported."""

    def __init__(self, game_title, system_folder, year, alternate_titles, igdb_id,
                 platform_name=None):
        self.game_title = game_title
        self.platform_name = platform_name
        self.system_folder = system_folder
        self.wanted_year = int(release_year(year) or 0)
        self.alternate_titles = alternate_titles
        self.igdb_id = igdb_id
        # A source that failed or was stopped, and one with no key or login:
        # told apart because only a failure can hide a time that exists.
        self.failed = []
        self.skipped = []

    # --- scoring, shared by both sources -----------------------------------

    def _fits_platform(self, cand):
        return not self.system_folder or cand['on_platform']

    def _year_gap(self, cand):
        if not self.wanted_year:
            return 0
        return abs(cand['year'] - self.wanted_year) if cand['year'] else 9999

    def _rank(self, scored):
        """Higher is better: a near-exact title, then the game's own platform,
        then the closer title, then the nearest year."""
        cand, score, _term = scored
        return (score >= GOOD_MATCH, self._fits_platform(cand), score, -self._year_gap(cand))

    def _gather(self, search):
        """Search the primary title, then alternates while no title scores near
        exact. search(term) returns candidates. Returns [(candidate, score,
        term_searched)], one per candidate, at its best score; a candidate
        that is another game by its title is left out."""
        seen = {}
        best = 0.0

        def ask(term):
            nonlocal best
            for cand in search(term):
                if cand is None or not may_be_same_game(term, cand['name']):
                    continue
                score = title_score(term, cand['name'])
                if cand['id'] not in seen or score > seen[cand['id']][1]:
                    seen[cand['id']] = (cand, score, term)
                best = max(best, score)

        ask(self.game_title)
        if best < GOOD_MATCH and self.alternate_titles:
            # An alternate that reads the same as one already asked (case,
            # accents, article, numerals) is skipped, and at most MAX_ALTERNATES
            # are asked: each costs a paced request.
            tried = {canonical_title(self.game_title) or self.game_title.lower()}
            for alt in self.alternate_titles:
                if len(tried) > MAX_ALTERNATES:
                    break
                alt_clean = str(alt or '').strip()
                if not alt_clean:
                    continue
                alt_key = canonical_title(alt_clean) or alt_clean.lower()
                if alt_key in tried:
                    continue
                tried.add(alt_key)
                logger.info(f"Play time: retrying with alternate title '{alt_clean}' "
                            f"(primary score={best:.4f})")
                ask(alt_clean)
                if best >= GOOD_MATCH:
                    break
        return list(seen.values())

    def _describe(self, source, scored, figures):
        """One match in the shape lookup_playtime returns."""
        cand, score, term = scored
        year = cand['year'] or None
        return {
            'source': source,
            'game_id': cand['id'],
            'players': figures.get('players'),
            'match_name': cand['name'] or self.game_title,
            'match_platform': cand['platform'],
            'match_confidence': round(score * 100),
            'platform_mismatch': not self._fits_platform(cand),
            'year_mismatch': bool(self.wanted_year and year
                                  and year > self.wanted_year + YEAR_MISMATCH_GAP),
            'main_story': figures.get('main_story'),
            'main_plus_sides': figures.get('main_plus_sides'),
            'completionist': figures.get('completionist'),
            'average': figures.get('average'),
            'release_world': year,
            'search_term_used': term,
            'matched_via_alternate': term.lower() != self.game_title.lower(),
        }

    def _pick(self, source, with_figures):
        """The best of [(scored, figures)], with the other same-named games on
        other platforms as choices when the best is not on the game's platform."""
        ranked = sorted(with_figures, key=lambda pair: self._rank(pair[0]), reverse=True)
        best_scored, best_figures = ranked[0]
        found = self._describe(source, best_scored, best_figures)
        if found['platform_mismatch']:
            named = [pair for pair in ranked if pair[0][1] >= GOOD_MATCH]
            if len(named) > 1:
                found['choices'] = [self._describe(source, s, f) for s, f in named]
        return found

    # --- IGDB ---------------------------------------------------------------

    def _igdb_times(self, token, ids, several):
        """{game id: figures} for the ids that have at least one time."""
        where = f"({','.join(str(i) for i in ids)})" if several else str(ids[0])
        body = f'fields game_id,hastily,normally,completely,count; where game_id = {where};'
        times = {}
        for row in scrape_igdb.igdb_request('game_time_to_beats', body, token) or []:
            try:
                game_id = int(row.get('game_id'))
            except (TypeError, ValueError, AttributeError):
                continue
            figures = _igdb_figures(row)
            if _has_a_time(figures) and game_id not in times:
                times[game_id] = figures
        return times

    def from_igdb(self):
        if service_limits.stopped(service_limits.IGDB):
            self.failed.append('igdb')
            return None
        try:
            token = scrape_igdb.igdb_auth()
        except scrape_igdb.IGDBNotConfigured:
            logger.info("Play time: IGDB credentials not set; asking RAWG")
            self.skipped.append('igdb')
            return None
        except Exception as e:
            logger.warning(f"Play time: IGDB sign-in failed: {e}")
            self.failed.append('igdb')
            return None
        try:
            if self.igdb_id:
                times = self._igdb_times(token, [self.igdb_id], several=False)
                figures = times.get(int(self.igdb_id))
                if not figures:
                    return None
                own = {'id': int(self.igdb_id), 'name': self.game_title,
                       'on_platform': True, 'platform': self.platform_name, 'year': None}
                found = self._describe('igdb', (own, 1.0, self.game_title), figures)
                return found
            candidates = self._gather(lambda term: [
                _igdb_candidate(hit) for hit in scrape_igdb.search_games(
                    term, self.system_folder or None)])
            if not candidates:
                return None
            candidates = _near_exact_or_all(candidates)
            candidates.sort(key=self._rank, reverse=True)
            candidates = candidates[:_MAX_CANDIDATES]
            times = self._igdb_times(token, [c[0]['id'] for c in candidates], several=True)
            with_figures = [(c, times[c[0]['id']]) for c in candidates if c[0]['id'] in times]
            return self._pick('igdb', with_figures) if with_figures else None
        except Exception as e:
            logger.warning(f"Play time: IGDB did not answer for '{self.game_title}': {e}")
            self.failed.append('igdb')
            return None

    # --- RAWG ---------------------------------------------------------------

    def from_rawg(self):
        if service_limits.stopped(service_limits.RAWG):
            self.failed.append('rawg')
            return None
        if not scrape_rawg._get_api_key():
            logger.info("Play time: no RAWG key set")
            self.skipped.append('rawg')
            return None

        def search(term):
            return [_rawg_candidate(hit) for hit in scrape_rawg.search_games(
                term, self.system_folder or None)]

        try:
            candidates = self._gather(search)
        except Exception as e:
            logger.warning(f"Play time: RAWG did not answer for '{self.game_title}': {e}")
            self.failed.append('rawg')
            return None
        candidates = [c for c in _near_exact_or_all(candidates)
                      if (c[0]['playtime'] or 0) > 0]
        if service_limits.stopped(service_limits.RAWG) and not candidates:
            self.failed.append('rawg')
            return None
        if not candidates:
            return None
        return self._pick('rawg', [(c, {'average': float(c[0]['playtime'])})
                                   for c in candidates])


def sources_stopped():
    """True when both sources are stopped, so every lookup would come back
    empty unasked."""
    return (service_limits.stopped(service_limits.IGDB)
            and service_limits.stopped(service_limits.RAWG))


def lookup_playtime(game_title, system_folder=None, year=None, alternate_titles=None,
                    raise_unavailable=False, igdb_id=None, platform_name=None):
    """
    Look up play times: IGDB (by the game's IGDB id when it has one, else by
    title), then RAWG by title when IGDB answered with no time or was not asked
    for want of credentials. An IGDB failure or stop ends the lookup unanswered:
    RAWG's average must not stand in for times IGDB may hold.
    platform_name is the game's own platform, shown as the match platform of an
    IGDB id match.

    Returns a dict (see _Lookup._describe) or None. With `raise_unavailable`, no
    answer from a source that failed, or from no source at all (no key for
    either), raises HLTBUnavailable instead of returning None: down is not "no
    match". The title that produced the match is `search_term_used`; when it is
    an alternate, `matched_via_alternate` is True so a person confirms it.
    """
    try:
        lookup = _Lookup(game_title, system_folder, year, alternate_titles, igdb_id,
                         platform_name)
        found = lookup.from_igdb()
        if not found and not lookup.failed:
            found = lookup.from_rawg()
        if found:
            logger.info(f"Play time: '{found['match_name']}' for '{game_title}' from "
                        f"{found['source']} (confidence={found['match_confidence']}%)")
            return found
        if raise_unavailable and (lookup.failed or len(lookup.skipped) == 2):
            raise HLTBUnavailable(f"No play-time source answered for '{game_title}'",
                                  igdb_failed='igdb' in lookup.failed)
        logger.info(f"Play time: no result for '{game_title}'")
        return None
    except HLTBUnavailable:
        raise
    except Exception as e:
        logger.error(f"Play time lookup error for '{game_title}': {e}")
        return None
