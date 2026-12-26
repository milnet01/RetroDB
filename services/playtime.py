# =============================================================================
# RETRODB - Reading stored play times
# =============================================================================
# games.playtime_estimate is text: "Main: 36 mins | Main+Extras: 2 hrs | 100%: 5
# hrs" (scraper/playtime_sources.format_playtime), or RAWG's one figure,
# "Average: 25 hrs". Older rows say "Main Story: 25½ Hours" or "Main: 25h".
# Anything that adds these up reads them here, so a time in minutes is never
# counted as hours (PASS-59-209).
# =============================================================================

import re

from services.database import query


def _time_after(label):
    return re.compile(
        r'(?:^|\|)\s*' + label + r'\s*:\s*(\d+(?:\.\d*)?|\.\d+)?(½?)\s*(min)?',
        re.IGNORECASE)


_MAIN_STORY = _time_after(r'Main(?: Story)?')
_AVERAGE = _time_after('Average')


def _hours_in(pattern, estimate):
    match = pattern.search(estimate or '')
    if not match or not (match.group(1) or match.group(2)):
        return None
    hours = float(match.group(1) or 0) + (0.5 if match.group(2) else 0)
    return hours / 60 if match.group(3) else hours


_BOX_LABELS = {
    'main': r'Main(?: Story)?',
    'extra': r'Main\s*\+\s*Extras?',
    'complete': r'(?:100%|Completionist)',
}


def playtime_boxes(estimate):
    """The three hand-entry boxes, {'main', 'extra', 'complete'}: each the
    stored time in hours to one decimal (the boxes step by 0.1), or None. RAWG's
    average, a time of 0 and a time under 0.05 hours (it rounds to 0) fill no box."""
    boxes = {}
    for key, label in _BOX_LABELS.items():
        hours = _hours_in(_time_after(label), estimate)
        boxes[key] = (round(hours, 1) or None) if hours is not None else None
    return boxes


def main_story_hours(estimate):
    """The main-story time in hours, or None when the text holds none. RAWG's
    average stands in when there is no main-story time."""
    hours = _hours_in(_MAIN_STORY, estimate)
    return hours if hours is not None else _hours_in(_AVERAGE, estimate)


def main_story_counts():
    """[(main-story hours, games), ...] over the library's stored times. Many
    games share a time, so each text is read once, not once per game."""
    rows = query("""
        SELECT playtime_estimate AS estimate, COUNT(*) AS games FROM games
        WHERE playtime_estimate IS NOT NULL AND playtime_estimate != ''
        GROUP BY playtime_estimate
    """)
    counted = ((main_story_hours(row['estimate']), row['games']) for row in rows)
    return [(hours, games) for hours, games in counted if hours is not None]
