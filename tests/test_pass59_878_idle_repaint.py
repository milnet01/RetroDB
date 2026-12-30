"""PASS-59-878: a job message on screen must not keep the page redrawing.

A pulsing icon made the browser repaint for as long as a message stood there,
finished ones included, and the graphics card worked the whole time.
"""
import re

from tests._util import read_source


def _rules(path):
    css = re.sub(r'/\*.*?\*/', '', read_source(path), flags=re.S)
    return re.findall(r'([^{}]+)\{([^{}]*)\}', css)


def test_no_toast_rule_animates_for_ever_or_blurs_the_page_behind_it():
    toast_rules = [(names.strip(), body) for names, body in _rules('static/css/components/toasts.css')
                   if 'toast' in names]
    assert toast_rules
    for names, body in toast_rules:
        assert 'infinite' not in body, names
        assert 'backdrop-filter' not in body, names


def test_a_game_card_under_the_pointer_glows_without_moving():
    glow = [body for names, body in _rules('static/css/pages/game-list.css') if '.card-glow' in names]
    assert glow and not any('animation' in body for body in glow)
