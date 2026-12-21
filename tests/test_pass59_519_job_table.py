"""PASS-59-519: one job table drives the interrupted-jobs banner."""
import app as app_module


def test_every_resumable_type_is_in_the_table_and_named():
    names = app_module._job_display_names()
    for jtype in app_module._JOB_TYPES:
        if jtype != 'bulk_scrape':
            assert jtype in names, jtype
    assert app_module._RESUMABLE_JOB_TYPES <= set(app_module._JOB_TYPES)
    assert 'museum_generate' in app_module._RESUMABLE_JOB_TYPES


def test_banner_for_museum_job_uses_its_name(monkeypatch):
    monkeypatch.setattr(app_module, '_may_manage_job', lambda *a: True)
    rj = {'id': 1, 'job_type': 'museum_generate', 'status': 'interrupted',
          'params': {}, 'progress': {'current': 3}}
    with app_module.app.test_request_context('/'):
        banner = app_module._recoverable_job_banner(rj, app_module._job_display_names())
    assert 'museum_generate' not in banner['description']
    assert banner['can_resume'] is True


def test_always_interrupted_job_without_progress_says_interrupted(monkeypatch):
    monkeypatch.setattr(app_module, '_may_manage_job', lambda *a: True)
    rj = {'id': 2, 'job_type': 'mame_names', 'status': 'interrupted',
          'params': {}, 'progress': {}}
    with app_module.app.test_request_context('/'):
        banner = app_module._recoverable_job_banner(rj, app_module._job_display_names())
    assert 'interrupted' in banner['description']
    assert banner['can_resume'] is False
