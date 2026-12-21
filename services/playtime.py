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


def main_story_hours(estimate):
    """The main-story time in hours, or None when the text holds none. RAWG's
    average stands in when there is no main-story time."""
    hours = _hours_in(_MAIN_STORY, estimate)
    return hours if hours is not None else _hours_in(_AVERAGE, estimate)
