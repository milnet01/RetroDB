"""PASS-59-654: the "show the card, poll fast, tell other tabs" sequence has one home."""
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / 'static' / 'js'


def _js(name):
    return (JS / name).read_text(encoding='utf-8')


def test_job_start_sequence_lives_in_start_job_card():
    ctrl = _js('toast-controller.js')
    body = ctrl.split('startJobCard(type, initialData) {', 1)[1].split('\n    },', 1)[0]
    assert 'this.showActiveToast(type' in body
    assert 'this.adjustPollingSpeed(type, true)' in body
    assert "this.broadcast('job-started', type" in body


def test_pages_start_a_job_card_through_the_helper():
    for name, job in (('main.js', 'ra-refresh'), ('bulk-scrape.js', 'bulk-scrape'),
                      ('achievements.js', 'ra-sync')):
        src = _js(name)
        assert f"UnifiedToastController.startJobCard('{job}'" in src
        assert "broadcast('job-started'" not in src
        assert 'UnifiedToastController.showActiveToast(' not in src
