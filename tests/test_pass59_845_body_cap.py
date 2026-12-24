"""PASS-59-845 (medium finding): a signed-out visitor cannot make the server read a huge
JSON body into memory."""

BIG = {'password': 'x' * (2 * 1024 * 1024)}


def test_a_guest_json_body_over_the_cap_is_refused(anon_client):
    assert anon_client.post('/api/login', json=BIG).status_code == 413


def test_a_guest_sign_in_of_ordinary_size_is_read(anon_client):
    assert anon_client.post('/api/login', json={'user_id': None}).status_code == 400


def test_a_signed_in_user_keeps_the_upload_limit(admin_test_client):
    client, csrf = admin_test_client()
    resp = client.post('/api/login', json=BIG, headers={'X-CSRF-Token': csrf})
    assert resp.status_code != 413
