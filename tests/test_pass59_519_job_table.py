"""PASS-59-519: one job table drives the interrupted-jobs banner."""
import re
from pathlib import Path

import app as app_module

ROOT = Path(__file__).resolve().parent.parent


def _started_job_types():
    """Every job type some module under services/ persists with persist_job_start,
    persist_job_queued or run_game_list_job (ra_queue builds its type from a
    prefix, so it is matched separately)."""
    found = set()
    for path in (ROOT / 'services').rglob('*.py'):
        found |= set(re.findall(r"(?:persist_job_(?:start|queued)\(|run_game_list_job\(\s*self,)\s*'(\w+)'",
                                path.read_text(encoding='utf-8')))
    return found


def test_every_persisted_job_type_has_a_table_entry_and_a_name():
    started = _started_job_types()
    assert {'hltb_bulk', 'ss_region_repair', 'museum_generate'} <= started  # the scan finds jobs
    names = app_module._job_display_names()
    for jtype in started:
        assert jtype in app_module._JOB_TYPES, jtype
        if jtype != 'bulk_scrape':  # its banner names the system instead
            assert jtype in names, jtype


def test_resumable_types_are_those_with_a_resume_handler():
    import services.jobs as jobs_package
    with_handler = {
        jtype for jtype in app_module._JOB_TYPES
        if hasattr(getattr(jobs_package, f'{jtype}_job', None), 'resume_from_params')}
    assert app_module._RESUMABLE_JOB_TYPES == with_handler


def test_resume_roles_cover_the_resumable_types_and_the_region_repair():
    # ss_region_repair cannot be resumed, but its editors may dismiss it.
    assert set(app_module._RESUME_ROLES) == (
        app_module._RESUMABLE_JOB_TYPES | {'ss_region_repair'})


def test_banner_for_museum_job_uses_its_name(monkeypatch):
    monkeypatch.setattr(app_module, '_may_manage_job', lambda *a: True)
    rj = {'id': 1, 'job_type': 'museum_generate', 'status': 'interrupted',
          'params': {}, 'progress': {'current': 3}}
    with app_module.app.test_request_context('/'):
        banner = app_module._recoverable_job_banner(rj, app_module._job_display_names())
    assert 'museum_generate' not in banner['description']
    assert banner['can_resume'] is True


def test_always_interrupted_jobs_without_progress_say_interrupted(monkeypatch):
    assert app_module._ALWAYS_INTERRUPTED_JOB_TYPES == {
        'ai_fill_bulk', 'mame_names', 'ss_region_repair'}
    monkeypatch.setattr(app_module, '_may_manage_job', lambda *a: True)
    for jtype, resumable in (('mame_names', False), ('ss_region_repair', False),
                             ('ai_fill_bulk', True)):
        rj = {'id': 2, 'job_type': jtype, 'status': 'interrupted',
              'params': {}, 'progress': {}}
        with app_module.app.test_request_context('/'):
            banner = app_module._recoverable_job_banner(rj, app_module._job_display_names())
        assert 'interrupted' in banner['description'], jtype
        assert banner['can_resume'] is resumable, jtype
