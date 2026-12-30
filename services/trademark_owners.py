"""The companies a page's trademark line names (user, 2026-12-30).

The names come from the maker fields of the consoles and controllers on the
page. A shared credit ("NEC / Hudson Soft") names each maker, one company's
several names count once, and a field that names no company is left out.
"""
import re

_SAME_COMPANY = {
    'Atari Corporation': 'Atari',
    'Bally Manufacturing': 'Bally',
    'Coleco Industries': 'Coleco',
    'Commodore Business Machines': 'Commodore',
    'Mattel Electronics': 'Mattel',
    'NEC Avenue': 'NEC',
    'NEC Home Electronics': 'NEC',
    'Sinclair Research': 'Sinclair',
}
_NO_COMPANY = re.compile(r'(various|third[ -]party|custom|modified|boutique|unknown|unlicensed)\b', re.I)


def owners(makers):
    """The companies in the maker fields, each once, in the order met."""
    found = {}
    for maker in makers:
        for name in (maker or '').split(' / '):
            name = re.sub(r'\s*\(.*?\)', '', name).strip()
            if name and not _NO_COMPANY.match(name):
                found[_SAME_COMPANY.get(name, name)] = True
    return list(found)


def with_owner(model, maker):
    """A 3D model with the maker named as its logos' owner, where the model's
    own entry names none. The entry itself is shared, so it is not changed."""
    if not model or model.get('logos'):
        return model
    return {**model, 'logos': owners([maker])}
