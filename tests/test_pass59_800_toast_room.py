"""PASS-59-800: a job notice that stays up does not cover the controls under it."""
import json
import re

from tests._util import read_source, run_node_json

ROOM = 'var(--toast-room, 0px)'


def _rule(rel, selector):
    css = re.sub(r'/\*.*?\*/', '', read_source(rel), flags=re.S)
    return ' '.join(body for names, body in re.findall(r'([^{}]+)\{([^{}]*)\}', css)
                    if selector in (name.strip() for name in names.split(',')))


def test_the_page_and_the_box_zoom_leave_room_for_the_notice():
    assert ROOM in _rule('static/css/layout/layout.css', '.main-content')
    assert ROOM in _rule('static/css/layout/mobile-nav.css', '.main-content')


def test_the_room_is_what_the_notices_take_from_the_bottom():
    source = read_source('static/js/toast-controller.js')
    method = re.search(r'^    reserveRoom\(\) \{.*?^    \},', source, re.M | re.S)
    assert method, 'reserveRoom is missing'
    got = run_node_json(f'''
        const set = [];
        const window = {{innerHeight: 800}};
        const document = {{documentElement: {{style: {{setProperty: (n, v) => set.push([n, v])}}}}}};
        const c = {{ {method[0]}
                    container: {{getBoundingClientRect: () => c.rect}} }};
        for (c.rect of [{{top: 676, height: 100}}, {{top: 776, height: 0}}]) c.reserveRoom();
        console.log(JSON.stringify(set));
    ''')
    assert got == [['--toast-room', '132px'], ['--toast-room', '0px']]


def test_bars_at_the_windows_bottom_clear_the_notice():
    for rel, selector in (('static/css/pages/game-list.css', '.bulk-action-bar'),
                          ('static/css/pages/museum-views.css', '.museum-compare-tray'),
                          ('static/css/components/launch-indicator.css', '.launch-indicator'),
                          ('static/css/components/launch-indicator.css', '.launch-indicator-popover')):
        bottom = re.search(r'(?<![-\w])bottom:[^;]+', _rule(rel, selector))
        assert bottom and ROOM in bottom[0], selector
    assert f'bottom: max(20px, {ROOM})' in read_source('static/js/main.js')
    # A phone's own rules outrank those, and lift each bar over the nav bar too.
    for selector in ('.launch-indicator', '.launch-indicator-popover',
                     '.bulk-action-bar', '.museum-compare-tray'):
        bottom = re.search(r'(?<![-\w])bottom:[^;]+', _rule(
            'static/css/layout/mobile-nav.css', f'body:has(.mobile-bottom-bar) {selector}'))
        assert bottom and ROOM in bottom[0], selector
        assert '--mobile-bar-height' in bottom[0], selector


def test_a_resize_reserves_the_room_again():
    """Crossing the phone width moves the notice without resizing it."""
    source = read_source('static/js/toast-controller.js')
    handler = re.search(r'this\._resizeHandler = \(\) => \{.*?\n            \};', source, re.S)
    assert handler and 'this.reserveRoom()' in handler[0]
