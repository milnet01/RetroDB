"""showModal / showConfirm show their message as text unless the caller
passes {allowHtml: true} (Pass 40.13), so markup in a plain message showed
as raw tags: "...results. <br><br>No media is downloaded" (user,
2026-10-27). Pins that no caller sends markup without opting in, and that
the game page binds its search-result Apply handler once."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_TAG = re.compile(r'<\s*/?\s*(?:br|b|strong|em|i|ul|ol|li|code|p|small|span|div|hr|a)\b'
                  r'|&(?:[a-z]+|#\d+);')


def _calls(text):
    """Each showModal/showConfirm/alert call: (line, message part, full call)."""
    for m in re.finditer(r'\b(?:showConfirm|showModal|alert)\s*\(', text):
        i, depth = m.end(), 1
        while depth and i < len(text):
            depth += {'(': 1, ')': -1}.get(text[i], 0)
            i += 1
        call = text[m.start():i]
        message = re.split(r'function\s*\(|\)\s*=>|async\s*\(', call)[0]
        yield text.count('\n', 0, m.start()) + 1, message, call


_IDENT = re.compile(r'[A-Za-z_$][\w$]*')
_FUNC = re.compile(r'function\s+([\w$]+)\s*\(([^)]*)\)')


def _split_args(inner):
    """Top-level comma-separated arguments of a call's text."""
    args, depth, quote, cur, esc = [], 0, '', '', False
    for ch in inner:
        if quote:
            if esc:
                esc = False
            elif ch == '\\':
                esc = True
            elif ch == quote:
                quote = ''
        elif ch in '\'"`':
            quote = ch
        elif ch in '([{':
            depth += 1
        elif ch in ')]}':
            depth -= 1
        elif ch == ',' and depth == 0:
            args.append(cur.strip())
            cur = ''
            continue
        cur += ch
    args.append(cur.strip())
    return args


def _call_texts(text, name):
    """Full text of each call `name(...)`, leaving out the definition itself."""
    for m in re.finditer(rf'(?<![\w$.]){re.escape(name)}\s*\(', text):
        if text[max(0, m.start() - 9):m.start()] == 'function ':
            continue
        i, depth = m.end(), 1
        while depth and i < len(text):
            depth += {'(': 1, ')': -1}.get(text[i], 0)
            i += 1
        yield text[m.start():i]
    for m in re.finditer(rf'data-on-click="{re.escape(name)}"[^>]*?data-args=\'([^\']*)\'', text):
        yield m.group(1)


def _flowed_text(text, start, call, all_texts):
    """Text a variable argument of this call can carry: what it is assigned
    earlier in the file (`name = ...`, spaced so HTML `title="..."` is not one), and, when it is a parameter of the surrounding
    function, what every caller of that function passes."""
    extra = []
    for arg in _split_args(call[call.index('(') + 1:-1])[:2]:
        if not _IDENT.fullmatch(arg):
            continue
        extra += [m.group(1) for m in re.finditer(
            rf'(?<![\w$.]){re.escape(arg)}\s+=(?![=>])\s*([^;]{{0,400}})', text[:start])]
        funcs = list(_FUNC.finditer(text[:start]))
        if funcs and arg in _IDENT.findall(funcs[-1].group(2)):
            for other in all_texts:
                extra += list(_call_texts(other, funcs[-1].group(1)))
    return ' '.join(extra)


def _plain_messages(texts):
    """(where, message text) for each pop-up call that did not opt in to HTML."""
    for where, text in texts:
        for line, message, call in _calls(text):
            if 'allowHtml' in call:
                continue
            start = text.find(call)
            extra = _flowed_text(text, start, call, [t for _, t in texts])
            yield f'{where}:{line}', message + ' ' + extra


def _source_texts():
    files = [f for f in [*ROOT.glob('templates/**/*.html'), *ROOT.glob('static/js/*.js')]
             if 'bundle' not in f.name and not f.name.startswith('help.')
             and f.name != 'base.html']
    assert files
    return [(str(f.relative_to(ROOT)), f.read_text(encoding='utf-8')) for f in files]


def test_no_markup_in_plain_messages():
    found = [where for where, message in _plain_messages(_source_texts())
             if _TAG.search(message)]
    assert not found, found


def test_markup_passed_through_a_variable_is_seen():
    """showConfirm(title, message, ...) names variables; the markup sits in
    what the caller passed, or in what the variable was assigned."""
    page = ("function ask(title, message) { showConfirm(title, message, go); }\n"
            "ask('Delete', 'Sure?<br>No undo');\n")
    assert [w for w, m in _plain_messages([('a.js', page)]) if _TAG.search(m)] == ['a.js:1']
    assigned = "const message = 'a<br>b';\nshowConfirm('T', message, go);\n"
    assert [w for w, m in _plain_messages([('b.js', assigned)]) if _TAG.search(m)] == ['b.js:2']
    clean = "function ask(t, m) { showConfirm(t, m, go); }\nask('Delete', 'Sure?');\n"
    assert [w for w, m in _plain_messages([('c.js', clean)]) if _TAG.search(m)] == []


def test_apply_handler_bound_once():
    """A listener added inside performSearch fired once per search made, so
    one Apply click started several applies and the progress gauge went
    back and forth between them."""
    page = (ROOT / 'templates/game_detail.html').read_text(encoding='utf-8')
    start = page.index('async function performSearch')
    # Search from the start so a reordered page cannot give an empty slice.
    search = page[start:page.index('function applyMetadata(', start)]
    assert len(search) > 200, 'performSearch body not found between the two markers'
    assert "addEventListener('click'" not in search
    assert "resultsDiv.addEventListener('click'" in page


def test_apply_progress_runs_one_at_a_time():
    js = (ROOT / 'static/js/apply-progress.js').read_text(encoding='utf-8')
    # The guard only works if the flag is raised right after it and dropped
    # in a finally, so a failed apply cannot lock out the next one.
    assert re.search(r'if \(running\) return;\s*running = true;', js)
    assert re.search(r'finally\s*\{\s*running = false;', js)
