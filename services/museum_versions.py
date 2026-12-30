"""How each console evolved, version by version (PASS-59-876).

data/museum_versions.json holds, per console, its versions in order of release
with their size, weight, power and what changed outside and inside since the
one before. Every change, and each version's `figures`, names a source from the
file's `sources` table; what no source states is left out, and the page says so.
A photo of a sister model says which one in its `shows`.
"""
import json
import logging
import os
from functools import lru_cache

import config
from services.i18n_labels import N_

DATA_PATH = os.path.join(config.BASE_DIR, 'data', 'museum_versions.json')
PHOTO_DIR = 'images/hardware/versions'

# A version's photos, in tab order: key, label.
PHOTOS = (('front', N_('Front')), ('back', N_('Back')), ('board', N_('Inside')))

# The compared features after size, weight and power: key in `features`, label.
FEATURES = (
    ('screen', N_('Screen')),
    ('loading', N_('Loading a game')),
    ('power_supply', N_('Power supply')),
    ('network', N_('Network socket')),
    ('chips', N_('Main chips')),
)

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _data():
    try:
        with open(DATA_PATH, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        logger.warning("No console versions until restart: %s unreadable: %s", DATA_PATH, e)
        return {}


def _with_sources(changes, sources):
    return [{**c, 'source': sources[c['source']]} for c in changes]


@lru_cache(maxsize=None)
def for_system(folder):
    """The console's versions, oldest first; empty when fewer than two are known."""
    data = _data()
    sources = data.get('sources', {})
    found = next((c for c in data.get('consoles', []) if folder in c['systems']), None)
    if not found or len(found['versions']) < 2:
        return ()
    return tuple({**v,
                  'figures': sources.get(v.get('figures')),
                  'outside': _with_sources(v['outside'], sources),
                  'inside': _with_sources(v['inside'], sources)}
                 for v in found['versions'])


def position(versions, version_id, default=0):
    """Where the version with this id stands, or `default` for an unknown one."""
    return next((i for i, v in enumerate(versions) if v['id'] == version_id), default)


def compare_rows(a, b):
    """[(label, a's value, b's value, differ)] for the side-by-side table.

    A value no source gives is None, and a row marks a difference only when
    both are known. Rows neither version has are left out.
    """
    pairs = [(N_('Size'), a.get('size'), b.get('size')),
             (N_('Weight'), a.get('weight_kg'), b.get('weight_kg')),
             (N_('Power'), a.get('watts'), b.get('watts'))]
    pairs += [(label, a.get('features', {}).get(key), b.get('features', {}).get(key))
              for key, label in FEATURES]
    return [(label, x, y, x is not None and y is not None and x != y)
            for label, x, y in pairs if x is not None or y is not None]


def changes_between(versions, i, j, side):
    """Every sourced change on one side ('outside' or 'inside') made after the
    older of two versions, up to and including the newer: [(version, change)]."""
    low, high = sorted((i, j))
    return [(v, c) for v in versions[low + 1:high + 1] for c in v[side]]
