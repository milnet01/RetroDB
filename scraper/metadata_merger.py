# =============================================================================
# METADATA MERGER
# =============================================================================
# Per-source metadata application functions that merge scraped data into
# the unified metadata dict. Extracted from hybrid_scraper.py.
#
# Contains:
#   - apply_tgdb_to_metadata()
#   - apply_igdb_to_metadata()
#   - apply_rawg_to_metadata()
#   - apply_mobygames_to_metadata()
#   - apply_steam_to_metadata()
#   - apply_screenscraper_to_metadata()
#   - apply_ai_to_metadata()
#   - load_scraper_settings()
#
# Shared helpers live in sibling modules:
#   - scraper.image_dedup         — dHash + post-download dedup check
#   - scraper.metadata_normalizer — normalize_title, normalize_esrb_rating,
#                                   alt_title_entry, merge_alt_titles
# =============================================================================

import contextvars
import os
import re
import logging
from collections.abc import Callable, Collection, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from config import IMAGE_PATH
from services import apply_progress
from services.game_utils import RATING_COLUMNS
from scraper.field_vocabulary import RATING_ALIASES
from services.image_utils import (
    preferred_image_extension,
    finalize_downloaded_image,
)
from services.media_paths import video_dir
from services.normalization import (
    clean_description, modes_from_igdb, multiplayer_for_platform, normalize_genre,
    normalize_modes, split_labels,
)
from services.release_dates import (
    igdb_regional_dates,
    igdb_same_console,
    is_fuller_date,
    merge_release_dates,
    pick_release_date,
    screenscraper_regional_dates,
    source_date,
)
from scraper.base_scraper import (
    _refused_screenshots, within_screenscraper_limit,
    downloaded_media_ok, per_game_screenshots_fit, screenshot_impossible_for_game,
)
from scraper.image_dedup import (
    compute_dhash,
    get_existing_screenshot_hashes,
    judged_screenshot_urls,
    keep_screenshot_if_unique,
    remember_screenshot_urls,
    screenshot_url_key,
)
from scraper.metadata_normalizer import (
    normalize_title,
    normalize_esrb_rating,
    alt_title_entry,
    merge_alt_titles,
)
# Pass 38.2 — canonical scraper-settings loader (defaults from config.py +
# 30 s cache). Re-exported here so existing
# `from scraper.metadata_merger import load_scraper_settings` callers get
# the same fully-populated dict; this module previously shipped a divergent
# loader that returned an empty `enabled: {}` on miss, so upstream
# enabled-lookups silently disagreed with scraper_manager's view.
from scraper.scraper_manager import load_scraper_settings
from scraper.ss_regions import by_region, region_codes

logger = logging.getLogger(__name__)


def fill_labels(metadata: dict[str, Any], result: dict[str, Any], field: str, text: str | None, source: str) -> None:
    """Fill `field` from a source's raw text, in canonical names.

    Nothing is recorded, and the field stays open for the next source, when no
    word survives. A word belonging in another field fills it only when empty.
    """
    value, moved = split_labels(field, text)
    if value:
        metadata[field] = value
        result['filled_fields'].append(f'{field} ({source})')
    for target, moved_value in moved.items():
        if not metadata.get(target):
            metadata[target] = moved_value
            result['filled_fields'].append(f'{target} ({source})')


@within_screenscraper_limit
def _fetch_atomic(url: str | None, dest_path: str, *, timeout: float,
                  accept: Callable[[str], bool] | None = None) -> bool:
    """Fetch `url` into `dest_path` whole or not at all; True when it is there.

    The one downloader core behind _download_and_finalize and
    download_ss_media (PASS-59-589): SSRF-checked and IP-pinned on every
    redirect hop, streamed with the MAX_MEDIA_DOWNLOAD_BYTES cap, written to a
    tempfile beside the target, fsynced, made world-readable (mkstemp gives
    0600, PASS-59-585) and renamed into place. A failed fetch leaves the old
    file and no tempfile. `accept(tmp_path)`, when given, may refuse the bytes
    just fetched (it logs its own reason) before they replace anything.
    """
    import tempfile
    from services.ssrf import BlockedURL, pinned_get
    from scraper.base_scraper import _download_session

    if not url or not dest_path:
        return False

    try:
        import config as _config
        max_bytes = getattr(_config, 'MAX_MEDIA_DOWNLOAD_BYTES', 50 * 1024 * 1024)
    except Exception:
        max_bytes = 50 * 1024 * 1024

    dirname = os.path.dirname(dest_path) or '.'
    try:
        os.makedirs(dirname, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(prefix='.dl_', dir=dirname)
        os.close(fd)
    except OSError as e:
        # A full disk or an unwritable folder is a failed download, not a
        # crash of the scrape worker.
        logger.warning(f"Download error for {url}: cannot write to {dirname}: {e}")
        return False
    try:
        # Pass 51.3: reuse base_scraper's download pool so a game's images
        # don't each pay a fresh TCP+TLS handshake. pinned_get checks every
        # redirect hop and pins it to the address checked (Pass 45.2), in one
        # request per hop.
        with pinned_get(_download_session, url, max_redirects=3, timeout=timeout) as r:
            if r.status_code != 200:
                logger.warning(f"Download failed: HTTP {r.status_code} — {url}")
                return False
            declared = int(r.headers.get('Content-Length', 0) or 0)
            if declared and declared > max_bytes:
                logger.warning(
                    f"Download rejected: {url} declared {declared} bytes > {max_bytes}"
                )
                return False
            written = 0
            with open(tmp_path, 'wb') as f, apply_progress.download(dest_path, declared) as dl:
                for chunk in r.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    written += len(chunk)
                    if written > max_bytes:
                        logger.warning(
                            f"Download aborted: {url} exceeded {max_bytes} bytes"
                        )
                        return False
                    f.write(chunk)
                    dl.received(written)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
        if accept is not None and not accept(tmp_path):
            return False
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, dest_path)
        return True
    except BlockedURL as e:
        logger.warning(f"SSRF block: refusing to fetch {url} ({e})")
        return False
    except Exception as e:
        logger.warning(f"Download error for {url}: {e}")
        return False
    finally:
        # PASS-59-238 — every early return above left the temp file behind.
        # After the os.replace it no longer exists.
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _download_and_finalize(url: str | None, local_path: str, image_type: str, *, timeout: float = 15,
                           screenshot_of: int | str | None = None) -> bool:
    """Pass 32.15 — hardened image download helper.

    Downstream of every TGDB / IGDB / RAWG / SS / ESDE boxart+screenshot+
    fanart call. Previously every site did:

        r = requests.get(url, timeout=X)
        f.write(r.content)
        finalize_downloaded_image(local_path, ...)  # best-effort

    which (a) had no `raise_for_status`, so 403/500 HTML bodies got written
    as .jpg; (b) buffered the entire response in memory before write;
    (c) swallowed `finalize_downloaded_image` errors but still committed
    the filename to the metadata dict, leaving a broken reference on disk.

    This helper:
      - SSRF-validates the URL and its redirect chain (Pass 32.6)
      - streams with an explicit size cap (MAX_MEDIA_DOWNLOAD_BYTES)
      - raises for non-200 upstream responses
      - writes atomically (tmp + os.replace)
      - runs finalize_downloaded_image; if it fails, deletes the file and
        returns False so the caller does NOT set metadata[field]
      - with `screenshot_of` (a game id), refuses a shot that cannot be from
        that game's system (PASS-59-161)

    Returns True on success, False on any failure.
    """
    def accept(tmp_path: str) -> bool:
        if not downloaded_media_ok(tmp_path, local_path):
            logger.warning(f"Download rejected: not a usable file — {url}")
            return False
        if screenshot_of and screenshot_impossible_for_game(tmp_path, screenshot_of):
            refused = _refused_screenshots.get()
            if refused is not None:
                refused.append(url)
            return False
        return True

    if not _fetch_atomic(url, local_path, timeout=timeout, accept=accept):
        return False

    try:
        finalize_downloaded_image(local_path, image_type)
    except Exception as e:
        # If we can't finalize the bytes we just wrote (non-image content,
        # bad encoding, decoder crash), remove the file so the caller does
        # NOT set the metadata field to an invalid path.
        logger.warning(f"finalize_downloaded_image failed for {local_path}: {e}")
        try:
            os.remove(local_path)
        except OSError:
            pass
        return False

    return True


# File extensions a ScreenScraper media URL may name in its path. Its media
# URLs are usually `.../mediaJeu.php?devid=...&media=box-2D(us)`, so the text
# after the last dot is "php?..." (query string, account credentials and all),
# not a file type.
_MEDIA_EXTS = frozenset({
    'png', 'jpg', 'jpeg', 'webp', 'gif', 'bmp', 'mp4', 'webm', 'mkv', 'avi',
    'mov', 'pdf', 'cbz', 'zip',
})


def _safe_ext(fmt: object, default: str) -> str:
    """A media format string from a remote reply as a file extension (no dot).

    Only the extensions in _MEDIA_EXTS pass; anything else, including a value
    holding a slash or a dot, becomes `default` (PASS-59-364).
    """
    ext = str(fmt or '').strip().lstrip('.').lower()
    return ext if ext in _MEDIA_EXTS else default


def _url_ext(url: str, default: str) -> str:
    """The media file extension (no dot) a URL's path names, else `default`."""
    from urllib.parse import urlparse
    ext = os.path.splitext(urlparse(url).path)[1].lstrip('.').lower()
    return ext if ext in _MEDIA_EXTS else default


# Bounded concurrency for a game's screenshot downloads. ES-DE fetches a game's
# media files all at once (Scraper.cpp / MediaDownloadHandle) rather than
# one-by-one; this is the Python analogue. Capped so a burst never floods a
# single host or trips a per-account quota (e.g. ScreenScraper's daily limit).
_MEDIA_DOWNLOAD_WORKERS = 4

# A merger's other media (box art, fanart, logo, video, manual...) download at
# most this many at once (PASS-59-412).
_MEDIA_PARALLEL = 3

def _screenscraper_workers() -> int:
    """How many ScreenScraper downloads may run at once: at most
    _MEDIA_PARALLEL, never more than the account's maxthreads. That number is
    read from scrape_screenscraper.account_max_threads when the module keeps
    it; without it the answer is 1, a free account's maxthreads."""
    from scraper import scrape_screenscraper
    try:
        limit = int(getattr(scrape_screenscraper, 'account_max_threads', 1) or 1)
    except (TypeError, ValueError):
        limit = 1
    return max(1, min(_MEDIA_PARALLEL, limit))


def _run_parallel[T](jobs: Sequence[Callable[[], T]], workers: int, thread_name: str) -> list[T]:
    """Run zero-arg callables at most `workers` at a time; their results in
    job order. Each runs in a copy of the caller's context, so the Apply
    Metadata progress tracker follows it; one a job raised is raised here."""
    if not jobs:
        return []
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(jobs))),
                            thread_name_prefix=thread_name) as ex:
        futures = [ex.submit(contextvars.copy_context().run, job) for job in jobs]
        return [fut.result() for fut in futures]


def _fetch_together[T](media_jobs: dict[str, Callable[[], T]]) -> dict[str, T]:
    """Run {field: job}, a few at a time, as {field: the job's result}. For
    the pictures of one source that is not ScreenScraper, whose own limit
    applies (_screenscraper_workers)."""
    return dict(zip(media_jobs, _run_parallel(list(media_jobs.values()), _MEDIA_PARALLEL, 'media')))


def _judged_screenshots(db_game_id: int | str, listed: list[str]) -> dict[str, tuple[str, str | None]]:
    """The game's screenshot addresses already fetched or judged, by
    screenshot_url_key. None are used while the game lists no screenshot: a
    list the user cleared, or Full Re-scrape's first source, fetches again."""
    return judged_screenshot_urls(db_game_id) if listed else {}


def _judged_before(judged: dict[str, tuple[str, str | None]], url: str, listed: list[str],
                   relisted: list[str]) -> bool:
    """True when an earlier scrape already downloaded or judged `url`, so it
    needs no download. A shot it kept whose file is on disk but not in
    `listed` goes into `relisted`, as in _skip_screenshot."""
    seen = judged.get(screenshot_url_key(url))
    if not seen:
        return False
    outcome, filename = seen
    if outcome == 'kept' and filename and filename not in listed:
        # A kept shot whose file is gone downloads again, as a stale name
        # cleared by pre-population always could.
        if not os.path.exists(os.path.join(IMAGE_PATH, 'screenshots', filename)):
            return False
        if filename not in relisted:
            relisted.append(filename)
    return True


def _skip_screenshot(filename: str, local_path: str, listed: list[str], relisted: list[str]) -> bool:
    """True when a candidate screenshot needs no download.

    A file already on disk but not in `listed` goes into `relisted`: Full
    Re-scrape starts from an empty list, so skipping it outright would leave
    this source's own earlier screenshot on disk and off the game (PASS-59-146).
    """
    if filename in listed:
        return True
    if os.path.exists(local_path):
        if filename not in relisted:
            relisted.append(filename)
        return True
    return False


def empty_metadata() -> dict[str, Any]:
    """A new metadata dict with every field a source can fill set to None.

    The one definition of the field list: apply_hybrid_metadata starts from it,
    and the wishlist scraper seeds its own from it (less the fields it keeps no
    file or record for). The per-source appliers fill only a falsy key, so a
    key must exist here before any source can fill it.
    """
    return {
        'title': None,
        'publisher': None,
        'developer': None,
        'release_date': None,
        'genre': None,
        'description': None,
        'players': None,
        'modes': None,
        **dict.fromkeys(RATING_COLUMNS),
        'boxart': None,
        'boxart_3d': None,
        'screenshots': None,
        'fanart': None,
        'game_logo': None,
        'boxart_back': None,
        'video': None,
        'manual': None,
        'region': None,
        'franchise': None,
        'similar_games': None,
        'playtime_estimate': None,
        'controller_support': None,
        'save_type': None,
        'game_structure': None,
        'perspective': None,
        'dimension': None,
        'edition': None,
        'campaign': None,
        'other_platforms': None,
        'critic_score': None,
        'critic_score_count': None,
        'user_score': None,
        'user_score_count': None,
        'units_sold': None,
        'sales_all_platforms': None,
        'release_dates': None,
        'alternate_titles': None,
        'moby_score': None,
        'mobygames_id': None,
        'box_scans': None,
    }


def _shot_start(existing: list[str], first: int) -> int:
    """The number the next screenshot file takes: past every number a listed
    name carries, so a deleted shot's gap never gives a new address a name in
    use. `first` is the number a game with no screenshots starts at."""
    used = [int(m.group(1)) for m in (_SHOT_NUMBER.search(n) for n in existing) if m]
    return max([len(existing) + first] + [n + 1 for n in used])


_SHOT_NUMBER = re.compile(r'_(?:ss|screenshot_)(\d+)\.\w+$')


def _fetch_new_screenshots(db_game_id: int | str, existing: list[str], candidates: list[tuple[str, str]],
                           source_label: str, fetch: Callable[[str, str], object], *,
                           workers: int | None = None, overwrite: bool = False) -> list[str]:
    """The screenshot loop every source shares (PASS-59-589).

    `candidates` is [(url, filename)] in preference order, `existing` the
    game's listed screenshot names. A candidate an earlier scrape already
    judged (_judged_before), or whose file is listed or on disk
    (_skip_screenshot), needs no download. `fetch(url, local_path)` downloads
    one. Returns the names to add to the game: shots already on disk but
    unlisted first, then the downloads that survived the duplicate check.

    `overwrite` is Full Re-scrape without "Keep existing media": file names go
    by position, so one on disk, or a "kept" verdict, may hold an old picture.
    Only a listed name is skipped, `fetch` replaces the rest, and a picture
    that does not arrive leaves the old file on the game.
    """
    judged = _judged_screenshots(db_game_id, existing)
    if overwrite:
        judged = {url: seen for url, seen in judged.items() if seen[0] != 'kept'}
    relisted: list[str] = []
    jobs: list[Callable[[], str | None]] = []
    urls: list[str] = []
    stale: set[str] = set()  # names whose old picture stands in for a download that failed
    for url, filename in candidates:
        local_path = os.path.join(IMAGE_PATH, 'screenshots', filename)
        if _judged_before(judged, url, existing, relisted):
            continue
        if filename in existing or (
                not overwrite and _skip_screenshot(filename, local_path, existing, relisted)):
            continue
        def _job(u: str = url, p: str = local_path, f: str = filename) -> str | None:
            if fetch(u, p):
                return f
            if overwrite and os.path.exists(p):
                stale.add(f)
                return f
            return None

        urls.append(url)
        jobs.append(_job)
    # Fetch all screenshots concurrently, then dedup in order.
    return relisted + _download_screenshots_parallel(
        jobs,
        lambda: (get_existing_screenshot_hashes(existing, db_game_id)
                 + get_existing_screenshot_hashes(relisted)),
        source_label, urls=urls, game_id=db_game_id, workers=workers, stale=stale)


def _download_screenshots_parallel(
        download_jobs: list[Callable[[], str | None]],
        existing_hashes: list[tuple[str, int]] | Callable[[], list[tuple[str, int]]],
        source_label: str, *, urls: list[str] | None = None, game_id: int | str | None = None,
        workers: int | None = None, stale: Collection[str] = ()) -> list[str]:
    """Two-phase screenshot fetch: download every candidate concurrently, then
    run the perceptual-hash dedup SEQUENTIALLY in the original order.

    Only the network fetch is parallelised. The dedup decision
    (`keep_screenshot_if_unique`, which appends to the shared `existing_hashes`
    list and deletes duplicate files) stays single-threaded and in order, so *which*
    duplicate survives is deterministic and the hash list is never raced — the
    exact concern that made a naive parallel screenshot loop unsafe.

    Args:
        download_jobs: list of zero-arg callables, in the caller's preference
            order. Each performs one screenshot download to a distinct filename
            and returns that filename (str) on success, or a falsy value on
            failure. Distinct filenames mean the concurrent downloads never
            collide (each `_download_and_finalize` writes its own tempfile then
            os.replace()s into its own path).
        existing_hashes: mutable list (not a set: each entry is a
            (filename, dHash) tuple, and callers extend it) already on the
            game, or a zero-arg callable returning one, called only when there
            is a job (PASS-59-412); grown as unique new screenshots are kept.
        source_label: e.g. 'IGDB' — forwarded to keep_screenshot_if_unique.
        urls: each job's source address. With `game_id`, each kept, duplicate
            or refused address is recorded, so a later scrape skips it.
        workers: at most this many at once (default _MEDIA_DOWNLOAD_WORKERS).
        stale: filenames, filled by the jobs, that hold an old picture because
            the download failed or was refused; kept, but not recorded as this
            address's picture.

    Returns:
        list[str]: kept screenshot filenames, in the original job order.
    """
    if not download_jobs:
        return []
    if callable(existing_hashes):
        existing_hashes = existing_hashes()

    # Phase 1 — download all candidates at once (bounded pool over the shared
    # base_scraper download session). results[i] is the filename jobs[i] produced, or None.
    results: list[str | None] = [None] * len(download_jobs)

    def _run(idx: int) -> tuple[int, str | None]:
        return idx, download_jobs[idx]()

    workers = min(workers or _MEDIA_DOWNLOAD_WORKERS, len(download_jobs))
    refused: list[str | None] = []
    refused_token = _refused_screenshots.set(refused)
    try:
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix='ss-dl') as ex:
            # A fresh context copy per job carries the Apply Metadata progress
            # tracker into the pool thread; one Context cannot be entered twice
            # at once, so the copies are not shared.
            futures = [ex.submit(contextvars.copy_context().run, _run, i)
                       for i in range(len(download_jobs))]
            for fut in as_completed(futures):
                try:
                    idx, filename = fut.result()
                    results[idx] = filename or None
                except Exception as e:
                    logger.warning(f"{source_label} screenshot download worker crashed: {e}")
    finally:
        _refused_screenshots.reset(refused_token)

    # Phase 2 — dedup in the original order (single-threaded; grows existing_hashes).
    kept: list[str] = []
    judged: list[tuple[str | None, str, str | None]] = []
    for idx, filename in enumerate(results):
        url = urls[idx] if urls and idx < len(urls) else None
        if not filename:
            if url and url in refused:
                judged.append((url, 'refused', None))
            continue
        local_path = os.path.join(IMAGE_PATH, 'screenshots', filename)
        unique = keep_screenshot_if_unique(local_path, filename, existing_hashes, source_label)
        if unique:
            kept.append(filename)
        if filename in stale:
            if url and url in refused:
                judged.append((url, 'refused', None))
        elif unique:
            judged.append((url, 'kept', filename))
        else:
            judged.append((url, 'duplicate', None))
    if game_id is not None:
        remember_screenshot_urls(game_id, [j for j in judged if j[0]])
    return kept


# Re-export helpers through this module for backward compatibility with
# existing callers (notably `scraper.hybrid_scraper`). New code should import
# from `scraper.image_dedup` / `scraper.metadata_normalizer` directly.
__all__ = [
    'apply_tgdb_to_metadata',
    'apply_igdb_to_metadata',
    'apply_rawg_to_metadata',
    'apply_mobygames_to_metadata',
    'apply_steam_to_metadata',
    'apply_screenscraper_to_metadata',
    'apply_ai_to_metadata',
    'load_scraper_settings',
    'compute_dhash',
    'get_existing_screenshot_hashes',
    'keep_screenshot_if_unique',
    'normalize_title',
    'normalize_esrb_rating',
    'alt_title_entry',
    'merge_alt_titles',
]


# =============================================================================
# RELEASE DATES (PASS-59-207)
# =============================================================================

def _fill_release_date(metadata: dict[str, Any], when: str | None, label: str, result: dict[str, Any],
                       own: bool = False) -> None:
    """Fill an empty `release_date`. A date for this copy's own region (`own`) may
    also fill out a stored year or month, as it says more and contradicts nothing."""
    if not when:
        return
    stored = metadata.get('release_date') or ''
    if not stored or (own and is_fuller_date(when, stored)):
        metadata['release_date'] = when
        result['filled_fields'].append(f'release_date ({label})')


def _fill_regional_dates(metadata: dict[str, Any], found: dict[str, str], label: str, result: dict[str, Any]) -> None:
    """Add a source's per-region dates for the regions `release_dates` lacks."""
    merged = merge_release_dates(metadata.get('release_dates'), found)
    if merged:
        metadata['release_dates'] = merged
        result['filled_fields'].append(f'release_dates ({label})')


# =============================================================================
# TGDB METADATA APPLICATION
# =============================================================================

def apply_tgdb_to_metadata(metadata: dict[str, Any], tgdb_data: dict[str, Any], db_game_id: int | str, result: dict[str, Any],
                           fill_only: bool = False, media_force: bool = False) -> None:
    """Apply TGDB data to metadata dict"""
    from scraper.scrape_thegamesdb import _download_tgdb_image as download_tgdb_image, tgdb_image_file

    field_map = {
        'title': 'name',
        'publisher': 'publisher',
        'developer': 'developer',
        'description': 'summary',
    }

    _fill_release_date(metadata, source_date(tgdb_data.get('release_date')), 'TGDB', result)

    for meta_field, tgdb_field in field_map.items():
        # Title: always set when primary source (fill_only=False), matching IGDB/RAWG
        # Other fields: only fill if empty (cumulative scraping)
        if meta_field == 'title':
            if not metadata[meta_field] or not fill_only:
                value = tgdb_data.get(tgdb_field)
                if value:
                    metadata[meta_field] = normalize_title(value)
                    result['filled_fields'].append(f"{meta_field} (TGDB)")
        elif not metadata[meta_field]:
            value = tgdb_data.get(tgdb_field)
            if value:
                metadata[meta_field] = value
                result['filled_fields'].append(f"{meta_field} (TGDB)")

    # Other titles. TheGamesDB does not say where each was used.
    alt_entries = [alt_title_entry(name, source='tgdb') for name in tgdb_data.get('alternates') or []]
    _add_alt_titles(metadata, [entry for entry in alt_entries if entry], 'TGDB', result)

    # Genre
    if not metadata['genre']:
        genres = tgdb_data.get('genres', [])
        if genres:
            fill_labels(metadata, result, 'genre', ', '.join(genres), 'TGDB')

    # Players/Modes
    if not metadata['players']:
        # Coerce through the canonical normalizer: TGDB can return players as a
        # string or "1-4" range, and the old bare `players > 1` raised
        # TypeError on a str, silently aborting the entire TGDB apply. This
        # also normalizes ranges to the max int for the INTEGER column.
        from services.game_utils import normalize_players_value
        players = normalize_players_value(tgdb_data.get('players'))
        if players:
            metadata['players'] = players
            if not metadata['modes']:
                from services.normalization import modes_from_player_count
                metadata['modes'] = modes_from_player_count(tgdb_data.get('players'))
                if metadata['modes']:
                    result['filled_fields'].append('modes (TGDB)')
            result['filled_fields'].append('players (TGDB)')

    # Parse rating field into ESRB and PEGI
    rating = tgdb_data.get('rating', '') or ''
    if rating:
        # Check for ESRB rating — shared with the single-source path
        # (scrape_thegamesdb) so the two token parses cannot diverge again.
        if not metadata['esrb_rating']:
            from services.game_utils import parse_esrb_code
            esrb_val = parse_esrb_code(rating)
            if esrb_val:
                metadata['esrb_rating'] = esrb_val
                result['filled_fields'].append('esrb_rating (TGDB)')

        # Check for PEGI rating
        if not metadata['pegi_rating']:
            # The number after "PEGI": the string may name another board first.
            age = re.search(r'pegi\D{0,3}(\d+)', rating, re.IGNORECASE)
            value = _board_rating_value('pegi_rating', age.group(1)) if age else None
            if value:
                metadata['pegi_rating'] = value
                result['filled_fields'].append('pegi_rating (TGDB)')

    # Pictures: only a field still empty is fetched, and never replaced. All
    # but the screenshots download together (PASS-59-699).
    media_jobs: dict[str, Callable[..., str | None]] = {}
    for field, url, suffix in (
            ('boxart', tgdb_data.get('boxart_url'), ''),
            ('boxart_back', tgdb_data.get('boxart_back_url'), '_back'),
            ('fanart', next(iter(tgdb_data.get('fanart_urls') or []), None), '_fanart'),
            ('game_logo', next(iter(tgdb_data.get('logo_urls') or []), None), '_logo')):
        if url and _wants(metadata, field):
            media_jobs[field] = lambda u=url, f=field, s=suffix: download_tgdb_image(
                db_game_id, u, f, suffix=s, overwrite=media_force)
    for field, filename in _fetch_together(media_jobs).items():
        if filename:
            metadata[field] = filename
            if field == 'boxart':
                metadata['_boxart_source'] = 'tgdb'
            result['filled_fields'].append(f'{field} (TGDB)')

    # Download screenshots (append to existing instead of replacing)
    ss_urls = tgdb_data.get('screenshot_urls', [])
    if ss_urls:
        existing_screenshots = metadata['screenshots'].split(',') if metadata['screenshots'] else []
        existing_screenshots = [s.strip() for s in existing_screenshots if s.strip()]
        start_num = _shot_start(existing_screenshots, 1)
        candidates, suffix_of = [], {}
        for i, url in enumerate(ss_urls[:5]):
            suffix = f'_ss{start_num + i}'
            filename = tgdb_image_file(db_game_id, url, 'screenshots', suffix)[1]
            suffix_of[filename] = suffix
            candidates.append((url, filename))

        new_screenshots = _fetch_new_screenshots(
            db_game_id, existing_screenshots, candidates, 'TGDB',
            lambda u, p: download_tgdb_image(db_game_id, u, 'screenshots',
                                             suffix=suffix_of[os.path.basename(p)],
                                             overwrite=media_force),
            overwrite=media_force)

        if new_screenshots:
            all_screenshots = existing_screenshots + new_screenshots
            metadata['screenshots'] = ','.join(all_screenshots)
            result['filled_fields'].append(f'screenshots +{len(new_screenshots)} (TGDB)')


# =============================================================================
# IGDB AGE RATINGS
# =============================================================================
# IGDB's legacy `category` enum names the board (1=ESRB, 2=PEGI, 3=CERO, 4=USK,
# 5=GRAC, 6=CLASS_IND, 7=ACB); its `rating` enum is ONE global list across all
# boards: 1-5 PEGI, 6-12 ESRB, 13-17 CERO, 18-22 USK, 23-27 GRAC, 28-33
# CLASS_IND, 34-39 ACB. IGDB is replacing both with `organization` and
# `rating_category` objects (fetched as organization.name and
# rating_category.rating), so a record may carry only the new shape.
_IGDB_RATING_BOARDS: dict[int | None, str] = {
    1: 'esrb_rating', 2: 'pegi_rating', 3: 'cero_rating', 4: 'usk_rating',
    5: 'grac_rating', 6: 'classind_rating', 7: 'acb_rating',
}
_IGDB_ORG_BOARDS = {
    'ESRB': 'esrb_rating', 'PEGI': 'pegi_rating', 'CERO': 'cero_rating',
    'USK': 'usk_rating', 'GRAC': 'grac_rating', 'CLASS_IND': 'classind_rating',
    'CLASSIND': 'classind_rating', 'ACB': 'acb_rating',
}
_IGDB_RATING_ENUM: dict[int | None, str] = {
    1: 'PEGI 3', 2: 'PEGI 7', 3: 'PEGI 12', 4: 'PEGI 16', 5: 'PEGI 18',
    6: 'RP', 7: 'EC', 8: 'E', 9: 'E10+', 10: 'T', 11: 'M', 12: 'AO',
    13: 'A', 14: 'B', 15: 'C', 16: 'D', 17: 'Z',
    18: '0', 19: '6', 20: '12', 21: '16', 22: '18',
    23: 'ALL', 24: '12', 25: '15', 26: '18',
    28: 'L', 29: '10', 30: '12', 31: '14', 32: '16', 33: '18',
    34: 'G', 35: 'PG', 36: 'M', 37: 'MA15+', 38: 'R18+',
}
# Which enum values belong to which board, so a mismatched pair is ignored.
_IGDB_RATING_ENUM_RANGE = {
    'pegi_rating': range(1, 6), 'esrb_rating': range(6, 13),
    'cero_rating': range(13, 18), 'usk_rating': range(18, 23),
    'grac_rating': range(23, 28), 'classind_rating': range(28, 34),
    'acb_rating': range(34, 40),
}
_IGDB_RATING_WORDS = {
    'THREE': '3', 'SEVEN': '7', 'TEN': '10', 'TWELVE': '12', 'FOURTEEN': '14',
    'FIFTEEN': '15', 'SIXTEEN': '16', 'EIGHTEEN': '18',
}
# A board's rating as text (after word → number and '+' removal) → stored value.
_BOARD_RATING_TEXT = {
    'esrb_rating': {'RP': 'RP', 'EC': 'EC', 'E': 'E', 'E10': 'E10+', 'T': 'T',
                    'M': 'M', 'AO': 'AO'},
    'pegi_rating': {n: f'PEGI {n}' for n in ('3', '7', '12', '16', '18')},
    'cero_rating': {v: v for v in ('A', 'B', 'C', 'D', 'Z')},
    'usk_rating': {v: v for v in ('0', '6', '12', '16', '18')},
    'grac_rating': {'ALL': 'ALL', '12': '12', '15': '15', '18': '18'},
    'classind_rating': {v: v for v in ('L', '10', '12', '14', '16', '18')},
    'acb_rating': {'G': 'G', 'PG': 'PG', 'M': 'M', 'MA15': 'MA15+', 'R18': 'R18+'},
}


def _board_rating_value(field: str, text: object) -> str | None:
    """The stored value for a board's rating written as text ("PEGI 12",
    "E10+", "twelve"), or None when the board's table has no such rating."""
    bare = re.sub(r'^(?:ESRB|PEGI|CERO|USK|GRAC|CLASS_?IND|ACB)[\s_]*', '',
                  str(text).strip().upper())
    token = bare.replace('+', '').strip()
    token = _IGDB_RATING_WORDS.get(token, token)
    return (_BOARD_RATING_TEXT[field].get(token)
            or RATING_ALIASES.get(field, {}).get(bare.strip().lower()))


# ScreenScraper's classification type → the column it fills.
_SS_RATING_FIELDS = {
    'ESRB': 'esrb_rating', 'PEGI': 'pegi_rating', 'CERO': 'cero_rating',
    'USK': 'usk_rating', 'ACB': 'acb_rating', 'CLASSIND': 'classind_rating',
    'CLASS_IND': 'classind_rating', 'GRAC': 'grac_rating',
}


def _ss_rating_value(field: str, text: str) -> str | None:
    """The stored value for one ScreenScraper classification: the shared table
    first. A rating the table does not list is kept as sent, except that
    CERO and USK take only listed values; ESRB is normalised and a bare PEGI
    age gets its "PEGI " prefix."""
    value = _board_rating_value(field, text)
    if value or field in ('cero_rating', 'usk_rating'):
        return value
    if field == 'esrb_rating':
        return normalize_esrb_rating(text)
    if field == 'pegi_rating' and text.isdigit():
        return f"PEGI {text}"
    return text if field == 'pegi_rating' else text.strip()


def _ss_text(value: object) -> str:
    """The words of a ScreenScraper entry, sent as {'text': ...} or as a bare
    string; '' when it says nothing."""
    if isinstance(value, dict):
        value = value.get('text')
    return str(value or '').strip()


def _igdb_age_rating(rating: object) -> tuple[str | None, str | None]:
    """(metadata field, value) for one IGDB age_ratings entry, or (None, None)."""
    if not isinstance(rating, dict):
        return None, None
    field = _IGDB_RATING_BOARDS.get(rating.get('category'))
    if not field:
        org = rating.get('organization')
        org_name = org.get('name') if isinstance(org, dict) else None
        field = _IGDB_ORG_BOARDS.get(str(org_name or '').strip().upper())
    if not field:
        return None, None

    val = rating.get('rating')
    if val in _IGDB_RATING_ENUM_RANGE[field]:
        return field, _IGDB_RATING_ENUM.get(val)

    rc = rating.get('rating_category')
    text = rc.get('rating') if isinstance(rc, dict) else None
    if not text:
        return field, None
    return field, _board_rating_value(field, text)


# =============================================================================
# IGDB METADATA APPLICATION
# =============================================================================

def _add_alt_titles(metadata: dict[str, Any], entries: list[dict[str, str]], source_label: str,
                    result: dict[str, Any]) -> None:
    """Merge a source's other titles into the game's, noting how many were new."""
    if not entries:
        return
    before = len(metadata.get('alternate_titles') or [])
    metadata['alternate_titles'] = merge_alt_titles(
        metadata.get('alternate_titles'), entries, primary_title=metadata.get('title'))
    added = len(metadata['alternate_titles']) - before
    if added > 0:
        result['filled_fields'].append(f'alternate_titles +{added} ({source_label})')


def _fill_other_platforms(metadata: dict[str, Any], platforms: list[Any] | None, own_platform_id: int | None,
                          result: dict[str, Any]) -> None:
    """IGDB's other consoles for this game, needing to know which is this one.
    Only this console listed writes nothing: IGDB can miss a version, so that
    does not prove 'Exclusive'."""
    if metadata.get('other_platforms') or own_platform_id is None:
        return
    from scraper.scrape_ai import known_platforms
    own = igdb_same_console(own_platform_id)
    others = known_platforms(p.get('name') for p in _igdb_objects(platforms)
                             if p.get('id') not in own)
    if others:
        metadata['other_platforms'] = others
        result['filled_fields'].append('other_platforms (IGDB)')


def _wants(metadata: dict[str, Any], field: str) -> bool:
    """True when this record keeps `field` and has none yet. A record with no
    such key keeps none, so none is downloaded for it: the wishlist's has no
    `game_logo` (PASS-59-224) or `boxart_back` (PASS-59-225)."""
    return field in metadata and not metadata[field]


# IGDB artwork_type ids (its artwork_types endpoint, asked 2026-11-03).
_IGDB_LOGO_TYPES = (7, 5)                     # colour, then white; 6 (black) is never used
_IGDB_NOT_FANART = {5, 6, 7, 8, 12, 13, 14}   # logos, infographic, icons


def _igdb_objects(items: list[Any] | None) -> list[dict[str, Any]]:
    """The expanded entries of an IGDB list. An unexpanded reference arrives as
    a bare id, and must cost that entry, not the source's whole answer."""
    return [item for item in items or [] if isinstance(item, dict)]


def apply_igdb_to_metadata(metadata: dict[str, Any], igdb_data: dict[str, Any], db_game_id: int | str, result: dict[str, Any],
                           fill_only: bool = False, platform_id: int | None = None,
                           own_region: str | None = None, media_force: bool = False) -> None:
    """Apply IGDB data to metadata dict.

    Dates come from `release_dates` for `platform_id`, nearest `own_region`
    (`ss_regions.own_region`). `first_release_date` is never used: it is the
    earliest for any console or region, and hides how exact it is.
    """
    # Title
    if not metadata['title'] or not fill_only:
        if igdb_data.get('name'):
            metadata['title'] = normalize_title(igdb_data['name'])
            result['filled_fields'].append('title (IGDB)')

    # Alternate names — IGDB returns list of {name, comment?} where comment
    # is typically the region (e.g. "Japanese title") or platform variant.
    alt_entries = []
    for alt in _igdb_objects(igdb_data.get('alternative_names')):
        if alt.get('comment') == 'Windows Executable' or (alt.get('name') or '').lower().endswith('.exe'):
            continue
        entry = alt_title_entry(
            alt.get('name'),
            region=alt.get('comment'),
            source='igdb',
        )
        if entry:
            alt_entries.append(entry)
    # A title made official for one region.
    for local in _igdb_objects(igdb_data.get('game_localizations')):
        region = local.get('region')
        entry = alt_title_entry(local.get('name'), source='igdb',
                                region=region.get('name') if isinstance(region, dict) else None)
        if entry:
            alt_entries.append(entry)
    _add_alt_titles(metadata, alt_entries, 'IGDB', result)

    _fill_other_platforms(metadata, igdb_data.get('platforms'), platform_id, result)

    # Publisher/Developer
    publishers = []
    developers = []
    for comp in _igdb_objects(igdb_data.get('involved_companies')):
        company = comp.get('company')
        name = company.get('name', '') if isinstance(company, dict) else ''
        if not name:
            continue
        if comp.get('publisher'):
            publishers.append(name)
        if comp.get('developer'):
            developers.append(name)

    if publishers and not metadata['publisher']:
        metadata['publisher'] = ', '.join(publishers)
        result['filled_fields'].append('publisher (IGDB)')

    if developers and not metadata['developer']:
        metadata['developer'] = ', '.join(developers)
        result['filled_fields'].append('developer (IGDB)')

    # Release date
    regional = igdb_regional_dates(igdb_data.get('release_dates'), platform_id)
    when, is_own = pick_release_date(regional, own_region or metadata.get('region'))
    _fill_release_date(metadata, when, 'IGDB', result, own=is_own)
    _fill_regional_dates(metadata, regional, 'IGDB', result)

    # Genre
    if not metadata['genre']:
        genres = _igdb_objects(igdb_data.get('genres'))
        if genres:
            fill_labels(metadata, result, 'genre',
                        ', '.join(g.get('name', '') for g in genres), 'IGDB')

    # Description
    if not metadata['description']:
        desc = igdb_data.get('summary') or igdb_data.get('storyline')
        if desc:
            metadata['description'] = desc
            result['filled_fields'].append('description (IGDB)')

    # Modes
    if not metadata['modes']:
        modes = _igdb_objects(igdb_data.get('game_modes'))
        if modes:
            names = [m.get('name', '') for m in modes]
            fill_labels(metadata, result, 'modes',
                        modes_from_igdb(names, igdb_data.get('multiplayer_modes'), platform_id),
                        'IGDB')

    # Players
    if not metadata['players']:
        # `or 0`: IGDB may send an explicit null, which max() cannot
        # compare with an int. No offline count leaves the field open.
        multi = multiplayer_for_platform(igdb_data.get('multiplayer_modes'), platform_id)
        max_p = max(((m.get('offlinemax') or 0) for m in multi), default=0)
        if max_p:
            metadata['players'] = max_p
            result['filled_fields'].append('players (IGDB)')

    # Age ratings — see _igdb_age_rating for the two IGDB shapes.
    for rating in igdb_data.get('age_ratings') or []:
        field, mapped = _igdb_age_rating(rating)
        if field and mapped and not metadata.get(field):
            metadata[field] = mapped
            result['filled_fields'].append(f'{field} (IGDB)')

    # Pictures: only a field still empty is fetched. All but the screenshots
    # download together (PASS-59-699).
    cover = igdb_data.get('cover')
    cover_url = cover.get('url') if isinstance(cover, dict) else None
    # Fanart and logo come from the artworks list, told apart by artwork_type
    artworks = [a for a in _igdb_objects(igdb_data.get('artworks')) if a.get('url')]
    fanart = next((a for a in artworks
                   if a.get('artwork_type') not in _IGDB_NOT_FANART), None)
    logo = next((a for kind in _IGDB_LOGO_TYPES for a in artworks
                 if a.get('artwork_type') == kind), None)
    media_jobs = {}

    def _igdb_job(field: str, folder: str, url: str, name: str, default_ext: str, timeout: float) -> None:
        if not url.startswith('http'):
            url = f"https:{url}"
        filename = f"{db_game_id}_{name}{preferred_image_extension(field, default_ext)}"
        local_path = os.path.join(IMAGE_PATH, folder, filename)
        media_jobs[field] = lambda: (
            filename if _download_and_finalize(url, local_path, field, timeout=timeout) else None)

    if cover_url and not metadata['boxart']:
        _igdb_job('boxart', 'boxart', cover_url.replace('t_thumb', 't_cover_big'),
                  'igdb', '.jpg', 10)
    if fanart and not metadata['fanart']:
        _igdb_job('fanart', 'fanart', fanart['url'].replace('t_thumb', 't_1080p'),
                  'igdb_fanart', '.jpg', 15)
    if logo and _wants(metadata, 'game_logo'):
        # .png at its own size: the .jpg address drops the clear background
        _igdb_job('game_logo', 'game_logos',
                  os.path.splitext(logo['url'].replace('t_thumb', 't_original'))[0] + '.png',
                  'igdb_logo', '.png', 15)
    for field, filename in _fetch_together(media_jobs).items():
        if filename:
            metadata[field] = filename
            if field == 'boxart':
                metadata['_boxart_source'] = 'igdb'
            result['filled_fields'].append(f'{field} (IGDB)')

    # Download screenshots (append to existing)
    screenshots = _igdb_objects(igdb_data.get('screenshots'))
    if screenshots and per_game_screenshots_fit(igdb_data, db_game_id):
        existing_screenshots = metadata['screenshots'].split(',') if metadata['screenshots'] else []
        existing_screenshots = [s.strip() for s in existing_screenshots if s.strip()]

        start_num = _shot_start(existing_screenshots, 1)
        _candidates = []
        for i, ss in enumerate(screenshots[:5]):
            if ss.get('url'):
                url = ss['url'].replace('t_thumb', 't_screenshot_big')
                if not url.startswith('http'):
                    url = f"https:{url}"
                filename = f"{db_game_id}_igdb_ss{start_num + i}{preferred_image_extension('screenshots', '.jpg')}"
                _candidates.append((url, filename))

        new_ss_files = _fetch_new_screenshots(
            db_game_id, existing_screenshots, _candidates, 'IGDB',
            lambda u, p: _download_and_finalize(u, p, 'screenshots', timeout=10, screenshot_of=db_game_id),
            overwrite=media_force)

        if new_ss_files:
            all_screenshots = existing_screenshots + new_ss_files
            metadata['screenshots'] = ','.join(all_screenshots)
            result['filled_fields'].append(f'screenshots +{len(new_ss_files)} (IGDB)')

    # Extended data
    if igdb_data.get('_extended'):
        ext = igdb_data['_extended']

        if ext.get('franchise') and not metadata['franchise']:
            metadata['franchise'] = ext['franchise']
            result['filled_fields'].append('franchise (IGDB)')

        if ext.get('similar_games') and not metadata['similar_games']:
            metadata['similar_games'] = ext['similar_games']
            result['filled_fields'].append('similar_games (IGDB)')

        if ext.get('perspective') and not metadata.get('perspective'):
            fill_labels(metadata, result, 'perspective', ext['perspective'], 'IGDB')

        # Critic and user scores
        if ext.get('critic_score') and not metadata.get('critic_score'):
            metadata['critic_score'] = ext['critic_score']
            metadata['critic_score_count'] = ext.get('critic_score_count')
            result['filled_fields'].append(f"critic_score (IGDB: {ext['critic_score']:.1f})")

        if ext.get('user_score') and not metadata.get('user_score'):
            metadata['user_score'] = ext['user_score']
            metadata['user_score_count'] = ext.get('user_score_count')
            result['filled_fields'].append(f"user_score (IGDB: {ext['user_score']:.1f})")


# =============================================================================
# RAWG METADATA APPLICATION
# =============================================================================

def _rawg_date(rawg_data: dict[str, Any], platform_id: int | None) -> str | None:
    """This console's date from a RAWG record, else the record's own date."""
    for entry in rawg_data.get('platforms') or []:
        if (entry.get('platform') or {}).get('id') == platform_id and entry.get('released_at'):
            return entry['released_at']
    return rawg_data.get('release_date')


def apply_rawg_to_metadata(metadata: dict[str, Any], rawg_data: dict[str, Any], db_game_id: int | str, result: dict[str, Any],
                           fill_only: bool = False, platform_id: int | None = None,
                           media_force: bool = False) -> None:
    """Apply RAWG.io data to metadata dict"""

    # Title
    if rawg_data.get('name') and (not metadata['title'] or not fill_only):
        metadata['title'] = normalize_title(rawg_data['name'])
        result['filled_fields'].append('title (RAWG)')

    # Non-title fields are fill-only regardless of fill_only flag, matching
    # TGDB / IGDB / ScreenScraper. Only title overwrites on primary source.

    # Description
    if rawg_data.get('description') and not metadata['description']:
        metadata['description'] = rawg_data['description']
        result['filled_fields'].append('description (RAWG)')

    # Release date
    _fill_release_date(metadata, source_date(_rawg_date(rawg_data, platform_id)), 'RAWG', result)

    # Developer
    if rawg_data.get('developer') and not metadata['developer']:
        metadata['developer'] = rawg_data['developer']
        result['filled_fields'].append('developer (RAWG)')

    # Publisher
    if rawg_data.get('publisher') and not metadata['publisher']:
        metadata['publisher'] = rawg_data['publisher']
        result['filled_fields'].append('publisher (RAWG)')

    # Genres
    if rawg_data.get('genre') and not metadata['genre']:
        fill_labels(metadata, result, 'genre', rawg_data['genre'], 'RAWG')

    # ESRB Rating
    if rawg_data.get('esrb_rating') and not metadata['esrb_rating']:
        metadata['esrb_rating'] = rawg_data['esrb_rating']
        result['filled_fields'].append('esrb_rating (RAWG)')

    # Players
    if rawg_data.get('players') and not metadata['players']:
        metadata['players'] = rawg_data['players']
        result['filled_fields'].append('players (RAWG)')

    # Modes
    if rawg_data.get('modes') and not metadata['modes']:
        fill_labels(metadata, result, 'modes', rawg_data['modes'], 'RAWG')

    # Critic score (Metacritic)
    if rawg_data.get('metacritic') and not metadata['critic_score']:
        metadata['critic_score'] = rawg_data['metacritic']
        metadata['critic_score_count'] = None  # RAWG doesn't provide review count
        result['filled_fields'].append('critic_score (RAWG)')

    # User score
    if rawg_data.get('user_score') and not metadata['user_score']:
        metadata['user_score'] = rawg_data['user_score']
        metadata['user_score_count'] = rawg_data.get('user_score_count')
        result['filled_fields'].append('user_score (RAWG)')

    # Alternate names — RAWG returns flat list of strings with no region info.
    alt_entries = [
        alt_title_entry(name, source='rawg')
        for name in (rawg_data.get('alternative_names') or [])
    ]
    alt_entries = [e for e in alt_entries if e]
    if alt_entries:
        before = len(metadata.get('alternate_titles') or [])
        metadata['alternate_titles'] = merge_alt_titles(
            metadata.get('alternate_titles'), alt_entries, primary_title=metadata.get('title')
        )
        added = len(metadata['alternate_titles']) - before
        if added > 0:
            result['filled_fields'].append(f'alternate_titles +{added} (RAWG)')

    # No box art: RAWG has none (PASS-59-203). Fanart only if not already present.
    if rawg_data.get('fanart_url') and not metadata.get('fanart'):
        url = rawg_data['fanart_url']
        filename = f"{db_game_id}_rawg_fanart{preferred_image_extension('fanart', '.jpg')}"
        local_path = os.path.join(IMAGE_PATH, 'fanart', filename)
        if _download_and_finalize(url, local_path, 'fanart', timeout=15):
            metadata['fanart'] = filename
            result['filled_fields'].append('fanart (RAWG)')

    # Screenshots (always append, never replace)
    if rawg_data.get('screenshot_urls') and per_game_screenshots_fit(rawg_data, db_game_id):
        screenshot_dir = os.path.join(IMAGE_PATH, 'screenshots')
        os.makedirs(screenshot_dir, exist_ok=True)

        existing_ss = [s.strip() for s in metadata['screenshots'].split(',') if s.strip()] if metadata['screenshots'] else []

        # Offset by what is already stored and skip a name that exists, the
        # same guard the IGDB / TGDB / ScreenScraper loops carry. Fixed indices
        # 1-3 collided on a re-scrape: the same path was overwritten, and since
        # existing_hashes was computed BEFORE that write, the re-download was a
        # visual duplicate of itself -- so dedup deleted the file while its name
        # was still in existing_ss and still went into games.screenshots. That
        # left a good screenshot gone from disk and dangling in the DB, which
        # the next scrape's stale prune then dropped from the DB too.
        start_num = _shot_start(existing_ss, 1)

        _candidates = [
            (url, f"{db_game_id}_rawg_ss{start_num + i}{preferred_image_extension('screenshots', '.jpg')}")
            for i, url in enumerate(rawg_data['screenshot_urls'][:3]) if url
        ]
        downloaded = _fetch_new_screenshots(
            db_game_id, existing_ss, _candidates, 'RAWG',
            lambda u, p: _download_and_finalize(u, p, 'screenshots', timeout=15, screenshot_of=db_game_id),
            overwrite=media_force)

        if downloaded:
            metadata['screenshots'] = ','.join(existing_ss + downloaded)
            result['filled_fields'].append('screenshots (RAWG)')


# =============================================================================
# MOBYGAMES METADATA APPLICATION (PASS-59-183)
# =============================================================================

_MOBY_SCREENSHOTS = 5


def _moby_description(text: str | None) -> str:
    """MobyGames' HTML description as plain paragraphs."""
    import html
    text = _HTML_TAG.sub('', _STEAM_LINE_BREAK.sub('\n', text or ''))
    return re.sub(r'\n{3,}', '\n\n', clean_description(html.unescape(text))).strip()


def _moby_credits(companies: list[dict[str, Any]] | None, platform_name: str | None) -> str | None:
    """The companies credited on this platform, joined. A record covers every
    platform, so a credit for none named is left for another source."""
    names = [c['name'] for c in companies or []
             if c.get('name') and platform_name and platform_name in (c.get('platforms') or [])]
    return ', '.join(dict.fromkeys(names)) or None


def _download_box_scans(db_game_id: int, group: dict[str, Any]) -> dict[str, Any] | None:
    """Download every image of one cover group into box_scans/; its record, or
    None when the front did not arrive (the downloads made are then deleted)."""
    import json as _json
    import secrets
    from services import box_scans
    images = (group.get('images') or [])[:box_scans.MAX_ITEMS]
    counts: dict[str, int] = {}
    jobs: list[tuple[dict[str, Any], str, str]] = []
    for image in images:
        kind = box_scans.kind_of(image)
        n = counts.get(kind, 0)
        counts[kind] = n + 1
        name = f'{db_game_id}_{kind}_{n}_{secrets.token_hex(3)}.webp'
        jobs.append((image, kind, name))

    def fetch(job: tuple[dict[str, Any], str, str]) -> bool:
        image, _kind, name = job
        path = os.path.join(IMAGE_PATH, 'box_scans', name)
        return _download_and_finalize(image.get('image_url'), path, 'box_scans', timeout=15)

    with ThreadPoolExecutor(max_workers=_MEDIA_DOWNLOAD_WORKERS, thread_name_prefix='scan-dl') as ex:
        arrived = list(ex.map(lambda job: contextvars.copy_context().run(fetch, job), jobs))
    items = [{'kind': kind, 'caption': image.get('caption'), 'file': name,
              'width': image.get('width'), 'height': image.get('height')}
             for (image, kind, name), ok in zip(jobs, arrived) if ok]
    record = {'version': box_scans.VERSION, 'mobygames': {
        'group': group.get('cover_group_id'), 'countries': box_scans.countries(group),
        'packaging': box_scans.packaging(group), 'items': items}}
    if not any(item['kind'] == 'front' for item in items):
        box_scans.delete_scans(_json.dumps(record))
        return None
    return record


# Most cover groups whose front is fetched to find the one the 3D box
# picture shows (PASS-59-331); each costs one small picture download.
_MOBY_GROUP_PROBES = 4


def _group_like_3d_box(db_game_id: int, groups: list[dict[str, Any]], boxart_3d: str | None) -> dict[str, Any] | None:
    """The best-ranked cover group whose front is the artwork the game's 3D
    box picture shows, trying at most _MOBY_GROUP_PROBES; the best-ranked
    one when none is, there is no 3D picture, or there is one group."""
    if len(groups) < 2 or not boxart_3d:
        return groups[0] if groups else None
    import secrets
    from PIL import Image
    from services import box_scans
    from services.box3d import cut3d
    from services.security import safe_path
    base = os.path.join(IMAGE_PATH, 'boxart_3d')
    path = safe_path(os.path.join(base, os.path.basename(boxart_3d)), base)
    try:
        cut = cut3d.cut_faces(path, None, 360) if path and os.path.isfile(path) else None
    except Exception as e:  # matching is a nicety; it must never stop a scrape
        logger.warning(f'Could not cut the 3D box picture of game {db_game_id}: {e}')
        cut = None
    if cut is None:
        return groups[0]
    for group in groups[:_MOBY_GROUP_PROBES]:
        image = next((i for i in group.get('images') or [] if box_scans.kind_of(i) == 'front'), None)
        url = (image or {}).get('thumbnail_url') or (image or {}).get('image_url')
        if not url:
            continue
        probe = os.path.join(IMAGE_PATH, 'box_scans', f'{db_game_id}_probe_{secrets.token_hex(3)}.webp')
        try:
            if not _download_and_finalize(url, probe, 'box_scans', timeout=15):
                continue
            with Image.open(probe) as im:
                score = cut3d.same_art(cut[0], im.convert('RGB'))
        except Exception as e:  # as above
            logger.warning(f'Could not compare a MobyGames front for game {db_game_id}: {e}')
            continue
        finally:
            if os.path.isfile(probe):
                os.remove(probe)
        if score >= cut3d.SAME_ART:
            return group
    return groups[0]


def _moby_cover(group: dict[str, Any] | None, type_name: str) -> str | None:
    for image in (group or {}).get('images') or []:
        if (image.get('type') or {}).get('name') == type_name and image.get('image_url'):
            return image['image_url']
    return None


def apply_mobygames_to_metadata(metadata: dict[str, Any], moby_data: dict[str, Any], db_game_id: int, result: dict[str, Any],
                                fill_only: bool = False, platform_id: int | None = None,
                                own_region: str | None = None, media_force: bool = False) -> None:
    """Apply one MobyGames record, fill-only (spec §4.4). The covers come from one
    cover group for this platform, so front, back and scans are one box."""
    from services import box_scans
    label = 'MobyGames'

    def fill(field: str, value: object) -> None:
        if value and not metadata.get(field):
            metadata[field] = value
            result['filled_fields'].append(f'{field} ({label})')

    if moby_data.get('title') and (not metadata['title'] or not fill_only):
        metadata['title'] = normalize_title(moby_data['title'])
        result['filled_fields'].append(f'title ({label})')
    fill('description', _moby_description(moby_data.get('description')))

    entry = next((p for p in moby_data.get('platforms') or []
                  if platform_id and p.get('platform_id') == platform_id), None)
    platform_name = (entry or {}).get('name')
    fill('developer', _moby_credits(moby_data.get('developers'), platform_name))
    fill('publisher', _moby_credits(moby_data.get('publishers'), platform_name))
    for field, category in (('genre', 'Basic Genres'), ('perspective', 'Perspective')):
        names = [g['name'] for g in moby_data.get('genres') or []
                 if g.get('category') == category and g.get('name')]
        if names and not metadata.get(field):
            fill_labels(metadata, result, field, ', '.join(names), label)
    if entry:
        _fill_release_date(metadata, source_date(entry.get('release_date')), label, result)
    fill('moby_score', moby_data.get('moby_score'))
    fill('mobygames_id', moby_data.get('game_id'))

    groups = box_scans.ranked_groups(moby_data.get('covers'), platform_id, own_region) if platform_id else []
    wanted = (not metadata.get('boxart') or not metadata.get('boxart_back')
              or not box_scans.has_source(metadata.get('box_scans'), 'mobygames'))
    group = (_group_like_3d_box(db_game_id, groups, metadata.get('boxart_3d')) if wanted
             else groups[0] if groups else None)
    media_jobs: dict[str, Callable[..., str | None]] = {}
    filename: str | None
    for field, type_name in (('boxart', 'Front Cover'), ('boxart_back', 'Back Cover')):
        url = _moby_cover(group, type_name)
        if url and not metadata.get(field):
            filename = f"{db_game_id}_moby_{field}{preferred_image_extension(field, _url_ext(url, 'jpg'))}"
            path = os.path.join(IMAGE_PATH, field, filename)
            media_jobs[field] = lambda u=url, p=path, f=field, n=filename: (
                n if _download_and_finalize(u, p, f, timeout=15) else None)
    for field, filename in _fetch_together(media_jobs).items():
        if filename:
            metadata[field] = filename
            result['filled_fields'].append(f'{field} ({label})')
            if field == 'boxart':
                metadata['_boxart_source'] = 'mobygames'
    if group and not box_scans.has_source(metadata.get('box_scans'), 'mobygames'):
        record = _download_box_scans(db_game_id, group)
        if record:
            metadata['box_scans'] = box_scans.with_source(
                metadata.get('box_scans'), 'mobygames', record['mobygames'])
            result['filled_fields'].append(f"box_scans +{len(record['mobygames']['items'])} ({label})")

    shots = next((s for s in moby_data.get('screenshots') or []
                  if platform_id and s.get('platform_id') == platform_id), None)
    urls = [i.get('image_url') for i in (shots or {}).get('images') or [] if i.get('image_url')]
    if urls:
        screenshot_dir = os.path.join(IMAGE_PATH, 'screenshots')
        os.makedirs(screenshot_dir, exist_ok=True)
        existing_ss = [s.strip() for s in (metadata.get('screenshots') or '').split(',') if s.strip()]
        start_num = _shot_start(existing_ss, 1)
        candidates = [
            (url, f"{db_game_id}_moby_ss{start_num + i}"
                  f"{preferred_image_extension('screenshots', _url_ext(url, 'png'))}")
            for i, url in enumerate(urls[:_MOBY_SCREENSHOTS])
        ]
        downloaded = _fetch_new_screenshots(
            db_game_id, existing_ss, candidates, label,
            lambda u, p: _download_and_finalize(u, p, 'screenshots', timeout=15, screenshot_of=db_game_id),
            overwrite=media_force)
        if downloaded:
            metadata['screenshots'] = ','.join(existing_ss + downloaded)
            result['filled_fields'].append(f'screenshots ({label})')


# =============================================================================
# STEAM STORE METADATA APPLICATION (PASS-59-218)
# =============================================================================

# The boards in a store reply's `ratings` that RetroDB has a column for.
_STEAM_RATING_BOARDS = {
    'esrb': 'esrb_rating', 'pegi': 'pegi_rating', 'usk': 'usk_rating',
    'oflc': 'acb_rating', 'cero': 'cero_rating', 'kgrb': 'grac_rating',
    'dejus': 'classind_rating',
}
_STEAM_LINE_BREAK = re.compile(r'<br\s*/?>|</p>|<li\b[^>]*>|</ul>|<h\d\b[^>]*>|</h\d>', re.IGNORECASE)
_HTML_TAG = re.compile(r'<[^>]+>')
_STEAM_SCREENSHOTS = 5


def _steam_description(details: dict[str, Any]) -> str:
    """The store's long text as plain lines, else its short one."""
    text = details.get('about_the_game') or details.get('short_description') or ''
    text = _HTML_TAG.sub('', _STEAM_LINE_BREAK.sub('\n', text))
    return re.sub(r'\n{3,}', '\n\n', clean_description(text))


def _steam_rating(board: str, rating: object) -> str | None:
    """The stored value for one `ratings` entry, or None. A `rating_generated`
    entry is Steam's own estimate, not the board's. Korea's top rating is
    written 19 on the store and 18 in RetroDB."""
    if not isinstance(rating, dict) or rating.get('rating_generated') not in (None, '', '0', 0):
        return None
    value = str(rating.get('rating') or '').strip().upper().replace('+', '')
    if board == 'kgrb' and value == '19':
        value = '18'
    return _BOARD_RATING_TEXT[_STEAM_RATING_BOARDS[board]].get(value)


def _download_first(urls: Iterable[str], directory: str, filename: str, image_type: str) -> bool:
    """Save the first address that answers. True when one did."""
    local_path = os.path.join(IMAGE_PATH, directory, filename)
    return any(_download_and_finalize(url, local_path, image_type, timeout=15) for url in urls)


def apply_steam_to_metadata(metadata: dict[str, Any], details: dict[str, Any], app_id: int | str, db_game_id: int,
                            result: dict[str, Any], media_force: bool = False) -> None:
    """Fill empty fields from a Steam store reply for this exact game.

    Left out on purpose. The date is the Steam release: DOOM 3 says 2007, not
    2004. The genre is nearly always just Action. A filled field is not asked
    for again, so either would keep a scrape's better answer out.
    """
    from scraper.scrape_steam import box_art_urls, fanart_urls, logo_urls

    def fill(field: str, value: object) -> None:
        if value and not metadata[field]:
            metadata[field] = value
            result['filled_fields'].append(f'{field} (Steam)')

    fill('description', _steam_description(details))
    fill('developer', ', '.join(details.get('developers') or []))
    fill('publisher', ', '.join(details.get('publishers') or []))
    fill('critic_score', (details.get('metacritic') or {}).get('score'))
    if not metadata['modes']:
        names = [c.get('description', '') for c in details.get('categories') or []]
        fill_labels(metadata, result, 'modes', ', '.join(names), 'Steam')
    for board, rating in (details.get('ratings') or {}).items():
        if board in _STEAM_RATING_BOARDS:
            fill(_STEAM_RATING_BOARDS[board], _steam_rating(board, rating))

    media_jobs: dict[str, Callable[..., str | None]] = {}
    filename: str | None
    for field, name, folder, urls, default_ext in (
            ('boxart', 'boxart', 'boxart', box_art_urls(app_id), '.jpg'),
            ('fanart', 'fanart', 'fanart', fanart_urls(app_id, details), '.jpg'),
            ('game_logo', 'logo', 'game_logos', logo_urls(app_id), '.png')):
        if _wants(metadata, field):
            filename = f"{db_game_id}_steam_{name}{preferred_image_extension(field, default_ext)}"
            media_jobs[field] = lambda u=urls, d=folder, n=filename, f=field: (
                n if _download_first(u, d, n, f) else None)
    for field, filename in _fetch_together(media_jobs).items():
        if filename:
            metadata[field] = filename
            result['filled_fields'].append(f'{field} (Steam)')

    urls = [s.get('path_full') for s in details.get('screenshots') or []]
    urls = [url for url in urls if url][:_STEAM_SCREENSHOTS]
    if urls:
        screenshot_dir = os.path.join(IMAGE_PATH, 'screenshots')
        os.makedirs(screenshot_dir, exist_ok=True)
        existing = [s.strip() for s in (metadata['screenshots'] or '').split(',') if s.strip()]
        candidates = [
            (url, f"{db_game_id}_steam_ss{i}{preferred_image_extension('screenshots', '.jpg')}")
            for i, url in enumerate(urls, start=_shot_start(existing, 1))
        ]
        downloaded = _fetch_new_screenshots(
            db_game_id, existing, candidates, 'Steam',
            lambda u, p: _download_and_finalize(u, p, 'screenshots', timeout=15, screenshot_of=db_game_id),
            overwrite=media_force)
        if downloaded:
            metadata['screenshots'] = ','.join(existing + downloaded)
            result['filled_fields'].append('screenshots (Steam)')


# =============================================================================
# SCREENSCRAPER METADATA APPLICATION
# =============================================================================

def download_ss_media(url: str, dest_path: str, timeout: float = 15, image_type: str | None = None,
                      screenshot_of: int | str | None = None) -> bool:
    """Download a media file from ScreenScraper URL.

    Pass 32.15: routes through the hardened _download_and_finalize
    helper (SSRF gate, streamed size cap, atomic write, rollback on
    finalize failure) when `image_type` is provided. Manual and video
    downloads (image_type=None) get the SSRF gate, the streaming size cap and
    the same signature check, without the image finalize step.
    """
    if image_type:
        return _download_and_finalize(url, dest_path, image_type, timeout=timeout, screenshot_of=screenshot_of)

    # Manuals and videos: the same fetch, checked by signature, so a 200 error
    # reply is neither kept as media nor put over a good file.
    def accept(tmp_path: str) -> bool:
        if downloaded_media_ok(tmp_path, dest_path):
            return True
        logger.warning(f"Download rejected: not a usable file — {url}")
        return False

    return _fetch_atomic(url, dest_path, timeout=timeout, accept=accept)


def _pick_media(medias: list[dict[str, Any]], types: tuple[str, ...], default_ext: str,
                own_region: str | None) -> tuple[str | None, str]:
    """The (url, format) of the entry of `types` nearest the game's region."""
    matches = [m for m in medias if m.get('type') in types and m.get('url')]
    for m in by_region(matches, own_region):
        return m['url'], _safe_ext(m.get('format'), default_ext)
    return None, default_ext


def apply_screenscraper_to_metadata(metadata: dict[str, Any], ss_data: dict[str, Any], db_game_id: int, result: dict[str, Any],
                                    fill_only: bool = False, own_region: str | None = None,
                                    media_force: bool = False) -> None:
    """
    Apply ScreenScraper data to metadata dict.

    `own_region` is this copy's region (`ss_regions.own_region`); titles, dates
    and regional media follow it, then the stored region, then the user's
    preferred regions.

    IMPORTANT: This function follows the "augment, don't replace" principle:
    - Text fields are only filled if currently empty
    - Screenshots are always appended, never replaced
    - Boxart/fanart only downloaded if not already present
    """

    own_region = own_region or metadata.get('region')

    def get_regional(items: list[dict[str, Any]] | None) -> str | None:
        """The text of the entry nearest the game's region."""
        for item in by_region(items, own_region):
            if item.get('text'):
                return item['text']
        return None

    def get_localized(items: list[dict[str, Any]] | None, lang: str = 'en', any_language: bool = True) -> str | None:
        """Get localized text from ScreenScraper format. With any_language
        false, text in no wanted language gives None."""
        if not items:
            return None
        # Priority: en/us, wor, ss, first available
        for region in ['us', 'eu', 'wor', 'ss']:
            for item in items:
                if item.get('region', '').lower() == region or item.get('langue', '').lower() == region:
                    return item.get('text', '')
        # Language-based
        for item in items:
            if item.get('langue', '').lower() == lang:
                return item.get('text', '')
        # Fallback
        if any_language and items and isinstance(items[0], dict):
            return items[0].get('text', '')
        return None

    if ss_data.get('_matched_file'):
        result['filled_fields'].append('matched by file (ScreenScraper)')

    # `ss_data` is a raw jeu record.

    # Title - always set when primary source (fill_only=False), matching IGDB/RAWG
    title = get_regional(ss_data.get('noms'))
    if title and (not metadata['title'] or not fill_only):
        metadata['title'] = normalize_title(title)
        result['filled_fields'].append('title (ScreenScraper)')

    # Alternate names — ScreenScraper's `noms` list is already region-tagged
    # with every regional release title. Keep the whole list (minus the one
    # chosen as primary title) as alt titles.
    alt_entries = []
    for nom in ss_data.get('noms') or []:
        if not isinstance(nom, dict):
            continue
        entry = alt_title_entry(
            nom.get('text'),
            region=nom.get('region') or nom.get('langue'),
            source='screenscraper',
        )
        if entry:
            alt_entries.append(entry)
    _add_alt_titles(metadata, alt_entries, 'ScreenScraper', result)

    # Description - only fill if empty
    # Wrong-language text would stop an English source filling the field.
    desc = get_localized(ss_data.get('synopsis'), any_language=False)
    if desc and not metadata['description']:
        metadata['description'] = desc
        result['filled_fields'].append('description (ScreenScraper)')

    # Release date - only fill if empty
    dates = ss_data.get('dates')
    if dates:
        nearest: dict[str, Any] = next((i for i in by_region(dates, own_region) if i.get('text')), {})
        is_own = (nearest.get('region') or '').lower() in region_codes(own_region)
        _fill_release_date(metadata, source_date(nearest.get('text')), 'ScreenScraper',
                           result, own=is_own)
        _fill_regional_dates(metadata, screenscraper_regional_dates(dates), 'ScreenScraper', result)

    # Developer/Publisher - only fill if empty
    field: str | None  # the ratings loop below may find no column
    for field, key in (('developer', 'developpeur'), ('publisher', 'editeur')):
        company = _ss_text(ss_data.get(key))
        if company and not metadata[field]:
            metadata[field] = company
            result['filled_fields'].append(f'{field} (ScreenScraper)')

    # Genre - only fill if empty
    genres = ss_data.get('genres', [])
    if genres and not metadata['genre']:
        genre_names = []
        for g in genres:
            name = get_localized(g.get('noms', []))
            if name:
                genre_names.append(name)
        if genre_names:
            fill_labels(metadata, result, 'genre', ', '.join(genre_names), 'ScreenScraper')

    # Players - only fill if empty
    players = _ss_text(ss_data.get('joueurs'))
    if players and not metadata['players']:
        metadata['players'] = players
        result['filled_fields'].append('players (ScreenScraper)')

    # Franchise/series (familles) - only fill if empty
    familles = ss_data.get('familles', [])
    if familles and not metadata.get('franchise'):
        franchise_names = []
        for f in familles:
            name = get_localized(f.get('noms', []))
            if name:
                franchise_names.append(name)
        if franchise_names:
            metadata['franchise'] = ', '.join(dict.fromkeys(franchise_names))
            result['filled_fields'].append('franchise (ScreenScraper)')

    # Game modes - only fill if empty
    modes_data = ss_data.get('modes', [])
    if modes_data and not metadata.get('modes'):
        mode_names = []
        for m in modes_data:
            if isinstance(m, dict):
                name = get_localized(m.get('noms', []))
                if name:
                    mode_names.append(name)
            elif isinstance(m, str):
                mode_names.append(m)
        if mode_names:
            fill_labels(metadata, result, 'modes', ', '.join(mode_names), 'ScreenScraper')

    # Ratings - only fill if empty
    for c in ss_data.get('classifications', []):
        field = _SS_RATING_FIELDS.get(c.get('type', '').upper())
        c_text = c.get('text', '')
        if field and c_text and not metadata.get(field):
            value = _ss_rating_value(field, c_text)
            if value:
                metadata[field] = value
                result['filled_fields'].append(f'{field} (ScreenScraper)')

    # User score (community rating) - only fill if empty
    # ScreenScraper's "note" is 0-20 scale, convert to 0-100
    if not metadata.get('user_score'):
        note = ss_data.get('note', {})
        if isinstance(note, dict):
            note_text = note.get('text', '')
        else:
            note_text = str(note) if note else ''
        if note_text:
            try:
                note_value = float(note_text)
                # Convert 0-20 scale to 0-100
                metadata['user_score'] = round(note_value * 5, 1)
                result['filled_fields'].append('user_score (ScreenScraper)')
            except (ValueError, TypeError):
                pass

    # Media downloads
    medias = ss_data.get('medias', [])
    workers = _screenscraper_workers()

    # Every file but the screenshots is chosen first, then they download
    # together, at most `workers` at once (PASS-59-412). Each job returns the
    # name of the file it saved, or None; the fields are filled afterwards, in
    # the order below, by the same rules as before.
    media_jobs = {}

    def _ss_job(choices: list[tuple[str | None, str]], folder: str, name_of: Callable[..., str],
                **kw: Any) -> Callable[[], str | None]:
        """Try each (url, ext) in turn; the first saved file's name."""
        def job() -> str | None:
            for url, ext in choices:
                if not url:
                    continue
                filename = name_of(ext)
                if download_ss_media(url, os.path.join(folder, filename), **kw):
                    return filename
            return None
        return job

    # Boxart (2D) - only download if not already present (never replace existing)
    if not metadata['boxart']:
        boxart_url, ext = _pick_media(medias, ('box-2D', 'boite-2D'), 'png', own_region)

        if boxart_url:
            media_jobs['boxart'] = _ss_job(
                [(boxart_url, ext)], os.path.join(IMAGE_PATH, 'boxart'),
                lambda e: f"{db_game_id}_ss_boxart{preferred_image_extension('boxart', '.' + e)}",
                image_type='boxart')

    # 3D Boxart - only download if not already present
    if not metadata.get('boxart_3d'):
        boxart_3d_url, ext = _pick_media(medias, ('box-3D',), 'png', own_region)

        if boxart_3d_url:
            media_jobs['boxart_3d'] = _ss_job(
                [(boxart_3d_url, ext)], os.path.join(IMAGE_PATH, 'boxart_3d'),
                lambda e: f"{db_game_id}_ss_boxart3d{preferred_image_extension('boxart_3d', '.' + e)}",
                image_type='boxart_3d')

    # Back of the box - only download if not already present
    if _wants(metadata, 'boxart_back'):
        back_url, ext = _pick_media(medias, ('box-2D-back',), 'png', own_region)
        if back_url:
            media_jobs['boxart_back'] = _ss_job(
                [(back_url, ext)], os.path.join(IMAGE_PATH, 'boxart_back'),
                lambda e: f"{db_game_id}_ss_back{preferred_image_extension('boxart_back', '.' + e)}",
                image_type='boxart_back')

    # The disc or cartridge, for the open box, while no source has one
    # (PASS-59-328). A record with no box_scans slot (the wishlist's) keeps none.
    from services import box_scans
    if 'box_scans' in metadata and not box_scans.has_kind(metadata['box_scans'], 'media'):
        media_url, _ext = _pick_media(medias, ('support-2D',), 'png', own_region)
        if media_url:
            import secrets
            name = box_scans.media_name(db_game_id, secrets.token_hex(3))
            media_jobs['box_scans'] = _ss_job(
                [(media_url, _ext)], os.path.join(IMAGE_PATH, 'box_scans'),
                lambda _e, n=name: n, image_type='box_scans')

    # Fanart - only download if not already present
    if not metadata['fanart']:
        fanart_url, ext = None, 'jpg'
        for m in medias:
            if m.get('type') == 'fanart' and m.get('url'):
                fanart_url, ext = m['url'], _safe_ext(m.get('format'), 'jpg')
                break

        if fanart_url:
            media_jobs['fanart'] = _ss_job(
                [(fanart_url, ext)], os.path.join(IMAGE_PATH, 'fanart'),
                lambda e: f"{db_game_id}_ss_fanart{preferred_image_extension('fanart', '.' + e)}",
                image_type='fanart')

    # Logo - wheel-hd, else wheel, nearest the game's region
    if _wants(metadata, 'game_logo'):
        logo_choices = [_pick_media(medias, (kind,), 'png', own_region)
                        for kind in ('wheel-hd', 'wheel')]
        if any(url for url, _e in logo_choices):
            media_jobs['game_logo'] = _ss_job(
                logo_choices, os.path.join(IMAGE_PATH, 'game_logos'),
                lambda e: f"{db_game_id}_ss_logo{preferred_image_extension('game_logo', '.' + e)}",
                image_type='game_logo')

    # Video - only download if not already present
    if not metadata['video']:
        # The smaller `video-normalized` first; the full `video` only if that
        # one cannot be had, such as over the download size cap.
        video_choices = [_pick_media(medias, (kind,), 'mp4', own_region)
                         for kind in ('video-normalized', 'video')]
        if any(url for url, _e in video_choices):
            media_jobs['video'] = _ss_job(
                video_choices, video_dir(),
                lambda e: f"{db_game_id}_ss_video.{e}", timeout=60)

    # Manual - only download if not already present
    if not metadata['manual']:
        manual_url, ext = _pick_media(medias, ('manuel',), 'pdf', own_region)

        if manual_url:
            media_jobs['manual'] = _ss_job(
                [(manual_url, ext)], os.path.join(IMAGE_PATH, 'manuals'),
                lambda e: f"{db_game_id}_ss_manual.{e}", timeout=60)

    saved = dict(zip(media_jobs, _run_parallel(list(media_jobs.values()), workers, 'ss-media')))

    if saved.get('boxart'):
        metadata['boxart'] = saved['boxart']
        metadata['_boxart_source'] = 'screenscraper'
        result['filled_fields'].append('boxart (ScreenScraper)')
    if saved.get('boxart_3d'):
        metadata['boxart_3d'] = saved['boxart_3d']
        result['filled_fields'].append('boxart_3d (ScreenScraper)')
    if saved.get('boxart_back'):
        metadata['boxart_back'] = saved['boxart_back']
        result['filled_fields'].append('boxart_back (ScreenScraper)')
    if saved.get('box_scans'):
        entry = box_scans.media_entry(saved['box_scans'])
        if entry:
            metadata['box_scans'] = box_scans.with_source(
                metadata.get('box_scans'), 'screenscraper', entry)
            result['filled_fields'].append('box_scans +1 (ScreenScraper)')

    # Screenshots - ALWAYS append, never replace
    existing_screenshots = metadata['screenshots'].split(',') if metadata['screenshots'] else []
    existing_screenshots = [s.strip() for s in existing_screenshots if s.strip()]
    start_num = _shot_start(existing_screenshots, 0)

    # Collect up to 5 candidate screenshot URLs from the medias list,
    # assigning a distinct indexed filename to each,
    # skipping any already present. They then download concurrently.
    _ss_candidates = []
    for m in medias:
        if m.get('type') == 'ss' and m.get('url'):
            _ss_candidates.append((m['url'], _safe_ext(m.get('format'), 'png')))
    # Four shots and the title screen, which keeps its place in the five.
    _ss_candidates = _ss_candidates[:4]
    _title_url, _title_ext = _pick_media(medias, ('sstitle',), 'png', own_region)
    if _title_url:
        _ss_candidates.append((_title_url, _title_ext))

    _candidates = [
        (url, f"{db_game_id}_ss_screenshot_{start_num + idx}{preferred_image_extension('screenshots', '.' + ext)}")
        for idx, (url, ext) in enumerate(_ss_candidates)
    ]
    ss_files = _fetch_new_screenshots(
        db_game_id, existing_screenshots, _candidates, 'ScreenScraper',
        lambda u, p: download_ss_media(u, p, timeout=10, image_type='screenshots', screenshot_of=db_game_id),
        workers=workers, overwrite=media_force)

    if ss_files:
        all_screenshots = existing_screenshots + ss_files
        metadata['screenshots'] = ','.join(all_screenshots)
        result['filled_fields'].append(f'screenshots +{len(ss_files)} (ScreenScraper)')

    if saved.get('fanart'):
        metadata['fanart'] = saved['fanart']
        result['filled_fields'].append('fanart (ScreenScraper)')
    if saved.get('game_logo'):
        metadata['game_logo'] = saved['game_logo']
        result['filled_fields'].append('game_logo (ScreenScraper)')
    if saved.get('video'):
        metadata['video'] = saved['video']
        result['filled_fields'].append('video (ScreenScraper)')
    if saved.get('manual'):
        metadata['manual'] = saved['manual']
        result['filled_fields'].append('manual (ScreenScraper)')


# =============================================================================
# AI METADATA
# =============================================================================

def _apply_ai_official_title(metadata: dict[str, Any], ai_data: dict[str, Any], db_game_id: int, result: dict[str, Any]) -> None:
    """Take the AI's official title over the scraped one (user request
    2026-10-27), keeping the name it replaces as an alternate title.

    The AI is asked only for games whose title is not locked
    (scrape_ai.official_title_context). The lock is read again here: a
    title locked while the AI answered is kept by _save_game_row, so no
    alternate title or history line may claim a rename either."""
    official = ai_data.get('official_title')
    current = metadata.get('title')
    if not official or official == current:
        return
    from scraper.scrape_ai import official_title_context
    if not official_title_context(db_game_id):
        return
    if current and current.lower() != official.lower():
        alts = merge_alt_titles(
            metadata.get('alternate_titles'),
            [alt_title_entry(current, region=ai_data.get('old_title_region'), source='ai')],
            primary_title=official)
        # merge_alt_titles keeps a stored entry equal to the new primary.
        metadata['alternate_titles'] = [
            a for a in alts if a['title'].lower() != official.lower()] or None
    metadata['title'] = official
    result['filled_fields'].append('title (AI official name)')


def apply_ai_to_metadata(metadata: dict[str, Any], ai_data: dict[str, Any] | None, db_game_id: int, result: dict[str, Any],
                         fill_only: bool = True) -> None:
    """Apply AI-generated data to metadata dict.

    AI only fills text fields — never images, screenshots, video, or manuals.
    fill_only=True by default: AI never overwrites existing data, except the
    title, which the AI's official name replaces (_apply_ai_official_title).

    Args:
        metadata: The unified metadata dict being built.
        ai_data: Dict returned by scrape_ai.get_game_details().
        db_game_id: Database game ID (its title lock is read before a rename).
        result: The result tracking dict with 'filled_fields' list.
        fill_only: If True (default), only fill empty fields.
    """
    if not ai_data:
        return

    def _should_apply(field: str) -> bool:
        """True when the AI's value may be written: the field is empty, or
        fill_only is off. The hybrid scraper only calls with fill_only=True, so
        the AI never replaces a value the user or another source set.

        The user-invoked AI Fill path (routes/games_ai.py) does not use this and
        applies its own VALIDATE_FIELDS handling; overwriting is its point.
        """
        return not metadata.get(field) or not fill_only

    _apply_ai_official_title(metadata, ai_data, db_game_id, result)

    # Simple text fields — direct mapping
    simple_fields = [
        'description', 'developer', 'publisher', 'release_date',
        'players', 'region', 'franchise', 'similar_games',
        'controller_support', 'save_type', 'campaign', 'other_platforms',
        'edition',
    ]

    for field in simple_fields:
        if ai_data.get(field) and _should_apply(field):
            metadata[field] = ai_data[field]
            result['filled_fields'].append(f'{field} (AI)')

    # Normalized fields
    if ai_data.get('genre') and _should_apply('genre'):
        metadata['genre'] = normalize_genre(ai_data['genre'])
        result['filled_fields'].append('genre (AI)')

    if ai_data.get('modes') and _should_apply('modes'):
        metadata['modes'] = normalize_modes(ai_data['modes'])
        result['filled_fields'].append('modes (AI)')

    # Age rating fields, one per board
    for field in RATING_COLUMNS:
        if ai_data.get(field) and _should_apply(field):
            metadata[field] = ai_data[field]
            result['filled_fields'].append(f'{field} (AI)')

    # Multi-value text fields (already validated/normalized by scrape_ai)
    multi_fields = ['game_structure', 'perspective', 'dimension']
    for field in multi_fields:
        if ai_data.get(field) and _should_apply(field):
            metadata[field] = ai_data[field]
            result['filled_fields'].append(f'{field} (AI)')

    # Score fields — convert to int before storing. A count belongs to its
    # score, so it is written only with an AI score (PASS-59-211).
    wanted = [f for f in ('critic_score', 'user_score') if ai_data.get(f) and _should_apply(f)]
    if ai_data.get('units_sold') and _should_apply('units_sold'):
        wanted.append('units_sold')
    wanted += [f'{f}_count' for f in wanted if f != 'units_sold']
    for field in wanted:
        val = ai_data.get(field)
        if val:
            try:
                metadata[field] = int(float(val))
                result['filled_fields'].append(f'{field} (AI)')
            except (ValueError, TypeError):
                pass

    # A sales total across several consoles, JSON from scrape_ai (PASS-59-343).
    if ai_data.get('sales_all_platforms') and _should_apply('sales_all_platforms'):
        metadata['sales_all_platforms'] = ai_data['sales_all_platforms']
        result['filled_fields'].append('sales_all_platforms (AI)')

    # Release dates by region — already JSON text from scrape_ai's validation.
    if ai_data.get('release_dates') and _should_apply('release_dates'):
        metadata['release_dates'] = ai_data['release_dates']
        result['filled_fields'].append('release_dates (AI)')
