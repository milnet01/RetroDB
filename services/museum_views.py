# =============================================================================
# RETRODB - Museum views (PASS-59-181)
# =============================================================================
# What the hall, gallery and encyclopedia work out from facts already stored:
# launch years from the catalogue's release text ("1983 (JP), 1985 (NA)"), a
# maker's consoles in order, the rival among the library's systems, and
# processor speed and memory as numbers for the comparison bars.
# =============================================================================

import re

_LAUNCH_RE = re.compile(r'(\d{4})(?:\s*\(([^)]*)\))?')
_MHZ_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(MHz|GHz|kHz)', re.IGNORECASE)
_RAM_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(bytes|KB|MB|GB)\b', re.IGNORECASE)
_RAM_KB = {'bytes': 1 / 1024, 'kb': 1, 'mb': 1024, 'gb': 1024 * 1024}
_MHZ = {'khz': 0.001, 'mhz': 1, 'ghz': 1000}


def launches(released):
    """[(year, regions)] in the order the release text gives them."""
    return [(int(year), (regions or '').strip())
            for year, regions in _LAUNCH_RE.findall(released or '')]


def first_year(released):
    years = [year for year, _ in launches(released)]
    return min(years) if years else None


def life_events(released, discontinued):
    """Each launch, then the year it stopped being made where that is known."""
    events = [{'year': year, 'kind': 'launch', 'regions': regions}
              for year, regions in launches(released)]
    if discontinued:
        events.append({'year': discontinued, 'kind': 'end', 'regions': ''})
    return events


def family_line(entries, entry):
    """The maker's systems of the same kind, oldest first; undated ones left out."""
    if not entry.get('manufacturer') or not entry.get('first_year'):
        return []
    line = [e for e in entries
            if e.get('manufacturer') == entry['manufacturer']
            and e.get('system_type') == entry.get('system_type') and e.get('first_year')]
    return sorted(line, key=lambda e: (e['first_year'], e['name']))


def neighbours(entries, entry):
    """(came before, came after) in the family line, each None at an end."""
    line = family_line(entries, entry)
    ids = [e['id'] for e in line]
    if entry['id'] not in ids:
        return None, None
    i = ids.index(entry['id'])
    return (line[i - 1] if i > 0 else None), (line[i + 1] if i + 1 < len(line) else None)


def _words(text):
    return ' ' + re.sub(r'[^a-z0-9]+', ' ', text.lower()).strip() + ' '


def find_rival(rival, entries):
    """The library system the rival text names; the longest name wins."""
    if not rival:
        return None
    text = _words(rival)
    found = [e for e in entries if _words(e['name']).strip() and _words(e['name']) in text]
    return max(found, key=lambda e: len(e['name'])) if found else None


def cpu_mhz(cpu):
    """The first processor's clock in MHz, or None."""
    m = _MHZ_RE.search(cpu or '')
    if not m:
        return None
    value = float(m.group(1)) * _MHZ[m.group(2).lower()]
    return int(value) if value.is_integer() else value


def ram_kb(ram):
    """The first memory figure in KB, or None."""
    m = _RAM_RE.search(ram or '')
    if not m:
        return None
    value = float(m.group(1)) * _RAM_KB[m.group(2).lower()]
    return int(value) if value.is_integer() else value
