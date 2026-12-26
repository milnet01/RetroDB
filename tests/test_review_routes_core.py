"""Regression pins for the 2026-10-27 review of app.py and the import /
achievement / trophy route blueprints."""
import sqlite3

import pytest

import config


# ---------------------------------------------------------------------------
# routes/auth.py — the last active admin cannot be demoted or deactivated
# ---------------------------------------------------------------------------

def _admins_db(tmp_path, monkeypatch, admins):
    """A copy of the test database whose only active admins are `admins` new
    rows; returns their ids and a reader of one user's (role, is_active).
    The guard and the write share one transaction (PASS-59-438), so these
    pins run against a real database rather than stubbed query calls."""
    path = tmp_path / 'users.db'
    src, dst = sqlite3.connect(config.DB_PATH), sqlite3.connect(path)
    src.backup(dst)
    src.close()
    dst.execute("UPDATE users SET is_active = 0 WHERE role = 'admin'")
    ids = [dst.execute("INSERT INTO users (username, display_name, password_hash, role, is_active) "
                       "VALUES (?, ?, 'h', 'admin', 1)", (f'solo{i}', f'solo{i}')).lastrowid
           for i in range(admins)]
    dst.commit()
    dst.close()
    monkeypatch.setattr(config, 'DB_PATH', str(path))

    def row(uid):
        with sqlite3.connect(path) as conn:
            return conn.execute("SELECT role, is_active, display_name FROM users WHERE id = ?",
                                (uid,)).fetchone()
    return ids, row


@pytest.mark.parametrize('body', [{'role': 'editor'}, {'is_active': False}])
def test_last_admin_cannot_be_demoted_or_deactivated(admin_test_client, monkeypatch, tmp_path, body):
    (uid,), row = _admins_db(tmp_path, monkeypatch, 1)
    client, csrf = admin_test_client()
    resp = client.post(f'/api/users/{uid}/update', json=body, headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 403
    assert resp.get_json()['success'] is False
    assert resp.get_json()['error'] == 'The last admin must stay an active admin'
    assert row(uid)[:2] == ('admin', 1)


def test_admin_can_be_demoted_when_another_admin_remains(admin_test_client, monkeypatch, tmp_path):
    (uid, _other), row = _admins_db(tmp_path, monkeypatch, 2)
    client, csrf = admin_test_client()
    resp = client.post(f'/api/users/{uid}/update', json={'role': 'editor'},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    assert row(uid)[0] == 'editor'


def test_last_admin_can_still_be_renamed(admin_test_client, monkeypatch, tmp_path):
    (uid,), row = _admins_db(tmp_path, monkeypatch, 1)
    client, csrf = admin_test_client()
    resp = client.post(f'/api/users/{uid}/update', json={'display_name': 'Boss', 'role': 'admin'},
                       headers={'X-CSRF-Token': csrf})
    assert resp.status_code == 200
    assert row(uid) == ('admin', 1, 'Boss')


# ---------------------------------------------------------------------------
# routes/collector_trophies.py — batched refresh keeps the old semantics
# ---------------------------------------------------------------------------

def test_collector_trophy_refresh_batches_and_keeps_earned_at(monkeypatch):
    import app as app_module
    import routes.collector_trophies as ct

    stats = {td['stat']: 0 for td in ct.TROPHY_DEFINITIONS}
    first = ct.TROPHY_DEFINITIONS[0]
    stats[first['stat']] = first['threshold']
    monkeypatch.setattr(ct, '_gather_collection_stats', lambda user_id=None: dict(stats))

    conn = sqlite3.connect(config.DB_PATH)
    conn.execute("DELETE FROM collector_trophies WHERE user_id = 1")
    conn.commit()
    try:
        with app_module.app.test_request_context():
            r1 = ct._refresh_trophies(user_id=1)
        earned_ids = {td['id'] for td in ct.TROPHY_DEFINITIONS
                      if stats[td['stat']] >= td['threshold']}
        assert r1['newly_earned'] == r1['total_earned'] == len(earned_ids) >= 1
        rows = dict(conn.execute(
            "SELECT id, earned_at FROM collector_trophies WHERE user_id = 1").fetchall())
        assert len(rows) == len(ct.TROPHY_DEFINITIONS)
        assert {k for k, v in rows.items() if v} == earned_ids

        # Second refresh: nothing new, earned_at untouched, total still counted.
        conn.execute("UPDATE collector_trophies SET earned_at = '2000-01-01T00:00:00Z' "
                     "WHERE user_id = 1 AND earned_at IS NOT NULL")
        conn.commit()
        with app_module.app.test_request_context():
            r2 = ct._refresh_trophies(user_id=1)
        assert r2['newly_earned'] == 0
        assert r2['total_earned'] == len(earned_ids)
        kept = {r[0] for r in conn.execute(
            "SELECT earned_at FROM collector_trophies WHERE user_id = 1 "
            "AND earned_at IS NOT NULL")}
        assert kept == {'2000-01-01T00:00:00Z'}
    finally:
        conn.execute("DELETE FROM collector_trophies WHERE user_id = 1")
        conn.commit()
        conn.close()


# ---------------------------------------------------------------------------
# app.py — the sidebar rank is read once per request
# ---------------------------------------------------------------------------

def test_collector_rank_read_once_per_request(monkeypatch):
    import app as app_module
    import routes.collector_trophies as ct
    calls = []
    monkeypatch.setattr(ct, 'get_current_rank', lambda: calls.append(1) or {'name': 'x'})
    with app_module.app.test_request_context():
        assert app_module._get_collector_rank_safe() == {'name': 'x'}
        assert app_module._get_collector_rank_safe() == {'name': 'x'}
    assert len(calls) == 1


# ---------------------------------------------------------------------------
# routes/platform_import.py — one duplicate index per fetched library
# ---------------------------------------------------------------------------

def test_duplicate_index_matches_like_the_per_title_check(monkeypatch):
    import routes.platform_import as pi
    rows = [
        {'id': 1, 'title': 'Halo', 'system_id': 10, 'pid': None},
        {'id': 2, 'title': 'Portal', 'system_id': 20, 'pid': '400'},
        {'id': 3, 'title': 'HALO!', 'system_id': 10, 'pid': None},
        {'id': 4, 'title': 'Abzû', 'system_id': 10, 'pid': '400'},
    ]
    seen_sql = []

    def fake_query(sql, args=(), one=False):
        seen_sql.append(sql)
        return rows

    monkeypatch.setattr(pi, 'query', fake_query)
    idx = pi._DuplicateIndex('steam_app_id', {10, 20})
    # Platform ID wins over title, across systems; first row wins.
    assert idx.find('Something else', 10, '400') == 2
    # Normalised title, same system only; first row wins.
    assert idx.find('halo', 10, '999') == 1
    assert idx.find('halo', 20, '999') is None
    assert idx.find('Abzu', 10) == 4
    assert idx.find('', 10) is None
    assert idx.find('Halo', None) is None
    assert len(seen_sql) == 1

    with pytest.raises(ValueError):
        pi._DuplicateIndex('title; DROP TABLE games', {10})


def test_duplicate_index_reads_titles_of_the_target_systems_only(monkeypatch):
    # PASS-59-178: normalising every title in the library on each fetch
    # undid the index's saving; only the systems the import fills count.
    import routes.platform_import as pi
    rows = [
        {'id': 1, 'title': 'Halo', 'system_id': 10, 'pid': None},
        {'id': 2, 'title': 'Portal', 'system_id': 20, 'pid': '400'},
        {'id': 3, 'title': 'Tetris', 'system_id': 30, 'pid': None},
    ]
    seen_sql, normalised = [], []
    monkeypatch.setattr(pi, 'query', lambda sql, args=(), one=False: seen_sql.append((sql, args)) or rows)
    real = pi.normalize_title
    monkeypatch.setattr(pi, 'normalize_title', lambda t: normalised.append(t) or real(t))
    idx = pi._DuplicateIndex('steam_app_id', {10})
    assert normalised == ['Halo']
    assert 'system_id IN' in seen_sql[0][0] and 10 in seen_sql[0][1]
    # A platform ID still matches anywhere in the library.
    assert idx.find('Something else', 10, '400') == 2
    assert idx.find('Halo', 10) == 1


# ---------------------------------------------------------------------------
# routes/trophies.py — local-trophy matching reads the games once
# ---------------------------------------------------------------------------

def test_find_matching_game_with_candidates_skips_the_query(monkeypatch):
    import routes.trophies as tr
    rows = [
        {'id': 1, 'title': 'Journey', 'folder': 'ps4'},
        {'id': 2, 'title': 'Journey', 'folder': 'ps3'},
        {'id': 3, 'title': 'Uncharted 2: Among Thieves', 'folder': 'ps3'},
    ]
    calls = []
    monkeypatch.setattr(tr, 'query', lambda *a, **k: calls.append(a) or rows)
    candidates = tr._ps_match_candidates()
    assert len(calls) == 1

    # PS3 exact match beats an earlier exact match on another system.
    assert tr.find_matching_game('Journey', candidates)['id'] == 2
    # Substring pass.
    assert tr.find_matching_game('Uncharted 2', candidates)['id'] == 3
    assert tr.find_matching_game('Nothing Like It', candidates) is None
    assert len(calls) == 1
    # Without candidates it still reads them itself.
    assert tr.find_matching_game('Journey')['id'] == 2
    assert len(calls) == 2


def test_psn_games_api_clamps_paging(admin_test_client):
    client, _csrf = admin_test_client()
    resp = client.get('/api/psn/games?per_page=0&page=-3')
    assert resp.status_code == 200
    body = resp.get_json()
    assert body['per_page'] == 1 and body['page'] == 1


def test_screenscraper_passwords_are_masked():
    """The ScreenScraper account and developer passwords are secrets: masked
    on GET /api/scraper-settings and the settings page, kept on a masked echo."""
    from routes.scraper import SECRET_API_KEY_FIELDS, mask_api_keys_for_response
    assert {'screenscraper_password', 'screenscraper_devpassword'} <= SECRET_API_KEY_FIELDS
    masked = mask_api_keys_for_response({
        'screenscraper_username': 'player1',
        'screenscraper_password': 'hunter2secret',
        'screenscraper_devpassword': 'devpass9876',
    })
    assert masked['screenscraper_username'] == 'player1'
    # PASS-59-362: passwords show no characters at all.
    assert masked['screenscraper_password'] == '***'
    assert masked['screenscraper_devpassword'] == '***'


@pytest.mark.parametrize('job_type,params,role,allowed', [
    ('bulk_scrape', {'system_id': 3}, 'player', False),       # editor job
    ('bulk_scrape', {'system_id': 3}, 'editor', True),
    ('ra_refresh', {'system_id': None}, 'editor', False),     # admin-only job
    ('psn_refresh', {'user_id': 1}, 'player', False),         # someone else's job
    ('psn_refresh', {'user_id': 2}, 'editor', True),          # the caller's own
    ('psn_refresh', {'user_id': 2}, 'player', False),         # editor job
])
def test_dismiss_job_needs_the_resume_rights(admin_test_client, monkeypatch,
                                             job_type, params, role, allowed):
    """Dismissing a recoverable job throws it away, so it takes the rights
    resuming it does (it was open to any signed-in user)."""
    import json as _json
    import app as app_module
    import services.jobs.base as base
    real_query = app_module.query

    def fake_query(sql, args=(), one=False):
        if 'FROM job_queue' in sql:
            return {'job_type': job_type, 'params': _json.dumps(params)}
        return real_query(sql, args, one=one)

    monkeypatch.setattr(app_module, 'query', fake_query)
    dismissed = []
    monkeypatch.setattr(base, 'dismiss_job', dismissed.append)
    client, csrf = admin_test_client(user={'id': 2, 'username': 'u-stub', 'role': role})
    resp = client.post('/api/jobs/dismiss/4242', headers={'X-CSRF-Token': csrf})
    assert (resp.status_code, dismissed) == ((200, [4242]) if allowed else (403, []))


@pytest.mark.parametrize('role,shown', [('player', False), ('editor', True)])
def test_recovery_banner_hides_jobs_the_user_cannot_manage(admin_test_client, monkeypatch,
                                                           role, shown):
    """An interrupted bulk scrape is an editor job: a player is not shown it."""
    import services.jobs.base as base
    monkeypatch.setattr(base, 'get_recoverable_jobs', lambda: [{
        'id': 4243, 'job_type': 'bulk_scrape', 'status': 'interrupted',
        'params': {'system_id': 3, 'system_name': 'SNES', 'game_count': 9},
        'progress': {'current': 4, 'total': 9}}])
    client, _csrf = admin_test_client(user={'id': 2, 'username': 'u-stub', 'role': role})
    resp = client.get('/dashboard')
    assert resp.status_code == 200
    assert ('recoveryItem4243' in resp.get_data(as_text=True)) is shown
