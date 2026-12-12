#!/usr/bin/env python3
"""Fill a locale's .po catalog from a JSON {msgid: translation} mapping.

Locale-bootstrapping helper for adding a new language (Pass 56). ``pybabel
init`` creates an empty catalog with every msgid present and every msgstr
blank; this script pours the translations in *safely* — via Babel's own PO
reader/writer, so the file format, header, and Plural-Forms are never
hand-mangled — and refuses to pass silently on an incomplete or
placeholder-breaking translation.

Usage:
    python3 scripts/apply_po_translations.py <locale> <translations.json> [more.json ...]

Multiple JSON files are merged in order (later keys win), so a translation may
be produced in several safe-sized chunk files and applied in one call.

It also tops up an existing catalog: an entry the JSON leaves out counts as
missing only when it has no usable translation (empty, or marked fuzzy).
A filled entry loses its `fuzzy` flag and `#|` previous msgid, since Babel does
not compile a fuzzy entry.

Each JSON maps each **singular** msgid to its translation:
  - regular entry  -> "translated string"
  - plural entry   -> ["form 0", "form 1", ...]  (a list, one per plural form)

Exit status is 0 only when every non-header msgid is covered and every
placeholder (``%(name)s``, ``%d``, ``%s``, ``{name}``) in the source survives
in the translation. Anything missing or broken is reported and the exit code
is non-zero, so a translation agent cannot half-finish without noticing. The
catalog is still written (partial progress is kept); the non-zero exit is the
signal to fix and re-run.
"""

import io
import json
import os
import re
import sys

from babel.messages.pofile import read_po, write_po

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _REPO_ROOT)

from services.atomic_io import atomic_write_bytes  # noqa: E402

# gettext-named %(x)s / %(x)d, bare printf %s %d %i %f, brace {name}, and
# the % signs themselves: %% and a lone % count separately, because Jinja's
# newstyle gettext formats every template string and a lone % where the
# English had %% breaks the page.
_PLACEHOLDER_RE = re.compile(r'%%|%\([^)]+\)[sdifgx]|%[sdifgx]|%|\{[a-zA-Z0-9_]+\}')


def _placeholders(text):
    return sorted(_PLACEHOLDER_RE.findall(text or ''))


def _mismatch(msg_id, value):
    """True when a translation does not keep exactly the source's
    placeholders. A plural entry's every form must hold those of the
    singular and the plural together, and nothing else."""
    if isinstance(msg_id, (list, tuple)):
        want = set(_placeholders(msg_id[0])) | set(_placeholders(msg_id[1]))
        forms = value if isinstance(value, (list, tuple)) else [value]
        return any(set(_placeholders(f)) != want for f in forms)
    return _placeholders(msg_id) != _placeholders(value)


def _usable(msg):
    """An entry that already compiles to a translation: not fuzzy, and
    every form non-empty."""
    forms = msg.string if isinstance(msg.string, (list, tuple)) else (msg.string,)
    return not msg.fuzzy and all(forms)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    locale, json_paths = sys.argv[1], sys.argv[2:]
    po_path = os.path.join(_REPO_ROOT, 'translations', locale, 'LC_MESSAGES', 'messages.po')

    with open(po_path, 'rb') as f:
        catalog = read_po(f)
    translations = {}
    for jp in json_paths:
        with open(jp, encoding='utf-8') as f:
            translations.update(json.load(f))

    nplurals = catalog.num_plurals
    total = missing = filled = 0
    missing_ids, ph_bad, empty_forms = [], [], []

    for msg in catalog:
        if not msg.id:  # the header (id == '')
            continue
        total += 1
        key = msg.id[0] if isinstance(msg.id, (list, tuple)) else msg.id
        if key not in translations or translations[key] in (None, '', []):
            if not _usable(msg):
                missing += 1
                missing_ids.append(key)
            elif _mismatch(msg.id, msg.string):
                # Saved by an earlier run: still checked.
                ph_bad.append((key, msg.string))
            continue
        value = translations[key]

        if isinstance(msg.id, (list, tuple)):  # plural entry
            forms = value if isinstance(value, list) else [value]
            # Pad to nplurals by repeating the last supplied form.
            forms = [forms[min(i, len(forms) - 1)] for i in range(nplurals)]
            if any(not f for f in forms):
                empty_forms.append(key)
            msg.string = tuple(forms)
        else:
            msg.string = value
        if _mismatch(msg.id, msg.string):
            ph_bad.append((key, value))
        msg.flags.discard('fuzzy')
        msg.previous_id = []
        filled += 1

    # Whole or not at all: a crash must not lose the catalog (PASS-59-373).
    buf = io.BytesIO()
    write_po(buf, catalog, width=76)
    atomic_write_bytes(po_path, buf.getvalue())

    print(f'[{locale}] {filled}/{total} filled, {missing} missing, '
          f'{len(ph_bad)} placeholder-mismatch, {len(empty_forms)} empty-plural-form')
    if missing_ids:
        print('  MISSING (first 20):')
        for m in missing_ids[:20]:
            print(f'    - {m!r}')
    if ph_bad:
        print('  PLACEHOLDER MISMATCH (first 20):')
        for k, v in ph_bad[:20]:
            print(f'    - {k!r}\n        -> {v!r}')

    sys.exit(1 if (missing or ph_bad or empty_forms) else 0)


if __name__ == '__main__':
    main()
