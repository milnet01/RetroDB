"""base.run_game_list_job, the loop the game-list jobs share (PASS-59-592)."""

import sqlite3
import threading
from types import SimpleNamespace

import pytest

from services.jobs import base


@pytest.fixture
def saved(monkeypatch):
    calls = {'complete': []}
    monkeypatch.setattr(base, '_get_conn', lambda: sqlite3.connect(':memory:'))
    monkeypatch.setattr(base, 'persist_job_start', lambda t, p: calls.update(start=(t, p)) or 1)
    monkeypatch.setattr(base, 'release_singleton_fd', lambda job: None)
    monkeypatch.setattr(base, 'persist_job_complete',
                        lambda i, status, error=None: calls['complete'].append((status, error)))
    return calls


def _job():
    return SimpleNamespace(_lock=threading.Lock(), _singleton_fd=None, cancelled=False,
                           completed=False, running=True, error_message=None, failed_count=0,
                           total_games=0, current_index=0, current_game='', current_system='')


def _run(job, games, handle, stop_reason=None):
    base.run_game_list_job(
        job, 'demo', 'Demo', lambda: (games, {'flag': True}, handle, stop_reason),
        progress_counts=dict, summary=lambda: 'done', log=base.logger)


GAMES = [{'id': 1, 'title': 'A', 'system_name': 'NES'}, {'id': 2, 'title': 'B'}]


def test_a_game_that_raises_is_counted_and_the_run_goes_on(saved):
    job, seen = _job(), []

    def handle(_conn, game):
        seen.append(game['id'])
        if game['id'] == 1:
            raise ValueError('boom')

    _run(job, GAMES, handle)
    assert (seen, job.failed_count, job.completed, job.running) == ([1, 2], 1, True, False)
    assert saved['start'] == ('demo', {'flag': True, 'total': 2})
    assert saved['complete'] == [('completed', None)]


def test_a_true_return_stops_the_run_and_an_error_message_fails_it(saved):
    job, seen = _job(), []

    def handle(_conn, game):
        seen.append(game['id'])
        job.error_message = 'down'
        return True

    _run(job, GAMES, handle)
    assert seen == [1]
    assert saved['complete'] == [('failed', 'down')]


def test_a_stop_reason_is_asked_before_each_game(saved):
    job = _job()
    _run(job, GAMES, lambda *_: pytest.fail('asked a game'), stop_reason=lambda: 'stopped')
    assert (job.current_index, saved['complete']) == (0, [('failed', 'stopped')])


def test_an_empty_list_and_a_failing_prepare(saved):
    job = _job()
    _run(job, [], None)
    assert job.completed and saved['complete'] == [('completed', None)]

    def prepare():
        raise RuntimeError('no table')

    broken = _job()
    saved.pop('start')
    base.run_game_list_job(broken, 'demo', 'Demo', prepare, progress_counts=dict,
                           summary=lambda: '', log=base.logger)
    assert (broken.completed, broken.running, broken.error_message) == (True, False, 'no table')
    assert 'start' not in saved and saved['complete'] == [('completed', None)]  # no row for it
