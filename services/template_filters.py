# =============================================================================
# RETRODB - Jinja Template Filters
# =============================================================================
# Call `register_filters(app)` from the Flask app setup to install these.
# =============================================================================

import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import g
from flask_babel import gettext as _

from services.formatters import format_size, number_style
from services.image_srcset import boxart_srcset
from services.normalization import split_names


def trophy_type_name_filter(trophy_type):
    """Convert trophy type letter to full name for image filename."""
    return {'P': 'platinum', 'G': 'gold', 'S': 'silver', 'B': 'bronze'}.get(trophy_type, 'bronze')


def format_number_filter(num):
    """Format number with space as thousand separator (e.g., 12573 → 12 573).
    A fraction keeps up to two places, with the reader's decimal mark."""
    if num is None:
        return '0'
    try:
        if isinstance(num, float) and not num.is_integer():
            text = f'{num:,.2f}'.rstrip('0').rstrip('.')
            return text.replace(',', ' ').replace('.', number_style()['decimal'])
        n = int(num)
        return '{:,}'.format(n).replace(',', ' ')
    except (ValueError, TypeError):
        return str(num)


def format_size_filter(bytes_size):
    """Format bytes to human readable size (also available as Jinja filter)."""
    return format_size(bytes_size)


def format_ratio_filter(numerator, denominator):
    """Format a ratio as 'X / Y' with proper number formatting."""
    num = format_number_filter(numerator)
    den = format_number_filter(denominator)
    return f"{num} / {den}"


def tz_filter(value, fmt='datetime'):
    """Convert a UTC datetime, datetime string or Unix time (seconds, as
    Steam's unlock_time) to the current user's timezone.

    fmt: 'datetime' → 'YYYY-MM-DD HH:MM:SS'
         'date'     → 'YYYY-MM-DD'
         'short'    → 'YYYY-MM-DD HH:MM'
    """
    if not value:
        return value

    try:
        user_tz_name = 'UTC'
        user_settings_obj = g.get('user_settings')
        if user_settings_obj:
            if hasattr(user_settings_obj, 'get'):
                user_tz_name = user_settings_obj.get('timezone', 'UTC') or 'UTC'
            elif hasattr(user_settings_obj, 'keys') and 'timezone' in user_settings_obj.keys():
                user_tz_name = user_settings_obj['timezone'] or 'UTC'

        user_tz = ZoneInfo(user_tz_name)

        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            dt = datetime.fromtimestamp(value, tz=timezone.utc)
        elif isinstance(value, str):
            clean = value.strip()
            if clean.endswith('Z'):
                clean = clean[:-1] + '+00:00'
            dt = None
            try:
                dt = datetime.fromisoformat(clean)
            except (ValueError, TypeError):
                pass
            if dt is None:
                clean2 = clean.replace('T', ' ')
                for pattern in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M:%S.%f',
                                '%Y-%m-%d %H:%M', '%Y-%m-%d'):
                    try:
                        dt = datetime.strptime(clean2[:len('2000-01-01 00:00:00.000000')], pattern)
                        break
                    except ValueError:
                        continue
            if dt is None:
                return value
        else:
            return value

        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)

        local_dt = dt.astimezone(user_tz)

        if fmt == 'date':
            return local_dt.strftime('%Y-%m-%d')
        elif fmt == 'short':
            return local_dt.strftime('%Y-%m-%d %H:%M')
        else:
            return local_dt.strftime('%Y-%m-%d %H:%M:%S')

    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError):
        return value


_STORED_TIME = re.compile(r'(\d+(?:\.\d+)?) (hrs|mins)')


def play_time_filter(value):
    """One stored play time ("2.5 hrs", "42 mins") in the reader's language.
    Any other text, such as an old row's "25½ Hours", stays as it is. The JS
    twin is playTimeValue (static/js/utils.js)."""
    match = _STORED_TIME.fullmatch((value or '').strip())
    if not match:
        return value
    text = _('{n} hrs') if match.group(2) == 'hrs' else _('{n} mins')
    return text.replace('{n}', format_number_filter(float(match.group(1))))


def play_time_text_filter(estimate):
    """A whole stored play time ("Main: 2 hrs | 100%: 5 hrs") in the reader's
    language. The JS twin is playTimeText (static/js/utils.js)."""
    names = {'Main': _('Main Story'), 'Main+Extras': _('Main + Extras'),
             '100%': _('Completionist'), 'Average': _('Average')}
    parts = []
    for part in (estimate or '').split('|'):
        name, colon, time = part.strip().partition(': ')
        parts.append(f'{names.get(name, name)}: {play_time_filter(time)}' if colon else name)
    return ' | '.join(parts)


def company_names_filter(value):
    """A publisher or developer list as names, "Foo, Ltd." kept whole (PASS-59-299)."""
    return split_names(value)


def file_name_filter(path):
    """The last part of a path on this server, whose separator is a backslash
    on Windows."""
    return os.path.basename(path or '')


def register_filters(app):
    """Register all RetroDB Jinja filters on the given Flask app."""
    app.template_filter('trophy_type_name')(trophy_type_name_filter)
    app.template_filter('format_number')(format_number_filter)
    app.template_filter('format_size')(format_size_filter)
    app.template_filter('format_ratio')(format_ratio_filter)
    app.template_filter('tz')(tz_filter)
    app.template_filter('play_time')(play_time_filter)
    app.template_filter('play_time_text')(play_time_text_filter)
    app.template_filter('company_names')(company_names_filter)
    app.template_filter('file_name')(file_name_filter)
    app.jinja_env.globals['boxart_srcset'] = boxart_srcset
