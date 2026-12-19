"""PASS-59-543 — the task start-up and file-guard helpers in routes/tools.py."""
from flask import Flask, g

from routes import tools


def _task(task_type='chd_verify', first_log=None, **kw):
    app = Flask(__name__)
    with app.test_request_context():
        g.user = {'id': 7}
        return tools._start_task(task_type, first_log, **kw)


def test_start_task_registers_a_running_task_for_the_caller():
    task = _task('duplicate_scan', 'Starting', total=3, results={'x': 1}, method='hash')
    try:
        assert tools._rom_tool_tasks[task['task_id']] is task
        assert (task['started_by'], task['status'], task['total']) == (7, 'running', 3)
        assert task['results'] == {'x': 1} and task['method'] == 'hash'
        assert task['logs'][0].endswith('] Starting')
    finally:
        tools._rom_tool_tasks.pop(task['task_id'], None)


def test_start_task_without_a_first_line_has_no_logs():
    task = _task('screenshot_review')
    tools._rom_tool_tasks.pop(task['task_id'], None)
    assert task['logs'] == []


def test_rejected_outside_library_logs_and_counts_progress(tmp_path):
    root = tmp_path / 'roms'
    root.mkdir()
    inside = root / 'a.chd'
    inside.write_text('x')
    task = {'logs': [], 'progress': 0}
    assert tools._rejected_outside_library(task, 0, str(inside), str(root)) is False
    assert task == {'logs': [], 'progress': 0}
    assert tools._rejected_outside_library(task, 4, str(tmp_path / 'b.chd'), str(root)) is True
    assert task['progress'] == 5 and 'Rejected' in task['logs'][0]


def test_enter_file_sets_progress_name_and_percent():
    task = {}
    tools._enter_file(task, 1, 4, '/x/y/game.cue')
    assert task == {'progress': 2, 'current_file': 'game.cue', 'percent': 50.0}


def test_inside_root_is_boundary_aware():
    assert tools._inside_root('/roms', '/roms')
    assert tools._inside_root('/roms/a', '/roms')
    assert not tools._inside_root('/roms_other', '/roms')
