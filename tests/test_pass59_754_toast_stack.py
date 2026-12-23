"""PASS-59-754: the error and the other pop-ups stack instead of overlapping."""
import re

from tests._util import read_source, run_node_json


def test_both_containers_sit_in_one_stack():
    source = read_source('static/js/utils.js')
    init = re.search(r'^    init\(\) \{.*?^    \},', source, re.M | re.S)
    got = run_node_json(f'''
        const el = () => ({{kids: [], setAttribute() {{}},
                           appendChild(c) {{ this.kids.push(c); c.parent = this; }}}});
        const document = {{createElement: el, body: el()}};
        const window = {{}};
        const n = {{ {init[0]} }};
        n.init(); n.init();
        const stack = document.body.kids;
        console.log(JSON.stringify([stack.map(s => s.className),
                                    stack[0].kids.map(c => c.id)]));
    ''')
    assert got == [['notification-stack'],
                   ['notification-container-assertive', 'notification-container']]


def test_only_the_stack_is_fixed_to_the_corner():
    css = re.sub(r'/\*.*?\*/', '', read_source('static/css/components/toasts.css'), flags=re.S)
    rules = {names.strip(): body for names, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)}
    assert 'position: fixed' in rules['.notification-stack']
    assert 'position' not in rules['.notification-container']
