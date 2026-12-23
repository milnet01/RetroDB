"""PASS-59-712: a service whose rate-limit check fails still shows a card."""
import json
import re

import pytest

from tests._util import read_source, run_node_json

SERVICES = ('IGDB', 'RetroAchievements', 'MobyGames')


def _draw(reply_js):
    source = read_source('templates/settings.html')
    fn = re.search(r'^async function drawRateLimits\(.*?^\}', source, re.M | re.S)
    assert fn, 'drawRateLimits is missing'
    body = re.sub(r"\{\{\s*_\('((?:[^'\\]|\\.)*)'\)\s*\|\s*tojson\s*\}\}",
                  lambda m: json.dumps(m[1]), fn[0])
    return run_node_json(f'''
        const t = (s) => s, escapeHtml = (s) => String(s), formatNumber = String;
        const fetch = async () => ({reply_js});
        const RATE_GRAY = {{css: 'status-gray', text: '', bar: ''}};
        const getUsageColor = () => RATE_GRAY, getTgdbColor = () => RATE_GRAY;
        {body}
        const el = {{innerHTML: ''}};
        drawRateLimits(el).then(() => console.log(JSON.stringify(el.innerHTML)));
    ''')


@pytest.mark.parametrize('reply, reason', [
    ("{json: async () => ({success: false, error: 'no luck'})}", 'no luck'),
    ("{json: async () => ({success: false})}", 'Error checking'),
    ("{json: async () => { throw new Error('down'); }}", 'Connection error'),
])
def test_a_failed_check_still_names_the_service(reply, reason):
    html = _draw(reply)
    for service in SERVICES:
        card = re.search(rf'<strong>[^<]*{service}</strong>\s*<span[^>]*>([^<]*)</span>', html)
        assert card, f'no card for {service}'
        assert card[1] == reason, service
