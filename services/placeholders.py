"""The substitutions a translation must keep, shared by the translation scripts.

gettext-named (%(name)s), printf with optional flags, width and precision
(%d, %-10.2f), brace-style ({name}, {size:.1f}), and the % signs themselves:
%% and a lone % are matched separately, because Jinja's newstyle gettext
formats every template string. A space is not read as a printf flag, so
"50% off" holds a lone % and no conversion.
"""

import re

# One capturing group, so re.split yields the matches at odd indices.
PLACEHOLDER_RE = re.compile(
    r'(%%'
    r'|%\([^)]+\)[diouxXeEfFgGsrc]'
    r'|%[-+#0]*\d*(?:\.\d+)?[diouxXeEfFgGsrc]'
    r'|%'
    r'|\{[^{}]*\})'
)


def placeholders(text):
    """The substitutions in `text`, sorted, one per occurrence."""
    return sorted(PLACEHOLDER_RE.findall(text or ''))
