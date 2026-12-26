# =============================================================================
# RETRODB - Museum views (PASS-59-181)
# =============================================================================
# What the hall, gallery and encyclopedia work out from facts already stored:
# launch years from the catalogue's release text ("1983 (JP), 1985 (NA)"), a
# maker's consoles in order, the rival among the library's systems, and
# processor speed and memory as numbers for the comparison bars.
# =============================================================================

import re

_LAUNCH_RE = re.compile(r'(\d{4})(?!s)(?:\s*\(([^)]*)\))?')
# The closing year of a range ("1980–1991", "1970s–Present") is not a launch.
_RANGE_END_RE = re.compile(r'(?<=\d)(s?)\s*[–-]\s*(?:\d{4}|Present)')
_MHZ_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(MHz|GHz|kHz)', re.IGNORECASE)
_RAM_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(bytes|KB|MB|GB)\b', re.IGNORECASE)
_RAM_KB = {'bytes': 1 / 1024, 'kb': 1, 'mb': 1024, 'gb': 1024 * 1024}
_MHZ = {'khz': 0.001, 'mhz': 1, 'ghz': 1000}


def launches(released):
    """[(year, regions)] in the order the release text gives them; a range
    gives its first year, and a decade ("1970s") none."""
    text = _RANGE_END_RE.sub(r'\1', released or '')
    return [(int(year), (regions or '').strip())
            for year, regions in _LAUNCH_RE.findall(text)]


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


def lead_maker(manufacturer):
    """The first maker of a shared credit: 'NEC / Hudson Soft' is NEC's."""
    return (manufacturer or '').split(' / ')[0].strip()


def family_line(entries, entry):
    """The maker's systems of the same kind, oldest first; undated ones left out."""
    if not entry.get('manufacturer') or not entry.get('first_year'):
        return []
    maker = lead_maker(entry['manufacturer'])
    line = [e for e in entries
            if lead_maker(e.get('manufacturer')) == maker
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


def lifespan_chart(entries):
    """Bars from launch to the year a system stopped, packed into rows.

    A row takes the next bar that starts after its last one ended. Each bar's
    left and width are a share of the whole span, in percent; a system
    without both years is counted in `undated` and left off.
    """
    dated = sorted((e for e in entries if e.get('first_year') and e.get('discontinued')
                    and e['discontinued'] >= e['first_year']),
                   key=lambda e: (e['first_year'], e['discontinued'], e['name']))
    if not dated:
        return {'rows': [], 'start': None, 'end': None,
                'undated': len(entries) - len(dated), 'makers': []}
    start = dated[0]['first_year']
    end = max(e['discontinued'] for e in dated)
    span = max(end - start + 1, 1)
    rows, row_ends = [], []
    for e in dated:
        bar = dict(e, left=round((e['first_year'] - start) / span * 100, 2),
                   width=round((e['discontinued'] - e['first_year'] + 1) / span * 100, 2))
        for i, last in enumerate(row_ends):
            if e['first_year'] > last:
                rows[i].append(bar)
                row_ends[i] = e['discontinued']
                break
        else:
            rows.append([bar])
            row_ends.append(e['discontinued'])
    tones = {lead_maker(e['manufacturer']): e.get('tone')
             for e in dated if e.get('manufacturer')}
    makers = sorted(tones.items())
    return {'rows': rows, 'start': start, 'end': end,
            'undated': len(entries) - len(dated), 'makers': makers}


TONES = 8   # museum-views.css has a .museum-tone-N colour for each


def add_maker_tones(entries):
    """Give each maker a colour number, the same on every view and page:
    lead makers in name order, the colours repeating after TONES. Systems with
    no maker get the last colour, which every TONES-th maker has too."""
    makers = sorted({lead_maker(e['manufacturer']) for e in entries if e.get('manufacturer')})
    tone = {m: i % TONES for i, m in enumerate(makers)}
    for e in entries:
        e['tone'] = tone.get(lead_maker(e.get('manufacturer')), TONES - 1)
    return entries


def letter_groups(entries):
    """[(letter, entries)] in name order; names not starting with a letter go under '#'."""
    groups = {}
    for e in sorted(entries, key=lambda e: e['name'].lower()):
        first = e['name'][:1].upper()
        groups.setdefault(first if first.isalpha() else '#', []).append(e)
    return sorted(groups.items(), key=lambda kv: (kv[0] != '#', kv[0]))


def family_lines(entries):
    """Every maker's line of one kind with two or more dated systems,
    biggest first, then by maker."""
    lines = {}
    for e in entries:
        if e.get('manufacturer') and e.get('first_year'):
            lines.setdefault((lead_maker(e['manufacturer']), e['system_type']), []).append(e)
    found = [(maker, kind, sorted(line, key=lambda e: (e['first_year'], e['name'])))
             for (maker, kind), line in lines.items() if len(line) > 1]
    return sorted(found, key=lambda f: (-len(f[2]), f[0], f[1]))
