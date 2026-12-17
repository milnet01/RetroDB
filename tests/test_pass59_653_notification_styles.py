"""PASS-59-653: the notification look lives only in toasts.css.

main.js used to inject a second .notification stylesheet into <head> that
beat the one in static/css/components/toasts.css.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_main_js_injects_no_notification_rules():
    src = (ROOT / 'static' / 'js' / 'main.js').read_text(encoding='utf-8')
    assert '.notification' not in src


def test_toasts_css_holds_every_notification_rule():
    css = (ROOT / 'static' / 'css' / 'components' / 'toasts.css').read_text(encoding='utf-8')
    for sel in ('.notification-container {', '.notification {', '.notification.show {',
                '.notification-close {', '.notification-success {', '.notification-error {',
                '.notification-warning {', '.notification-info {'):
        assert sel in css
