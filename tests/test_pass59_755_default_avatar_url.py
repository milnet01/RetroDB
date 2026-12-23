"""PASS-59-755: the settings page asks the server for a default avatar's address."""
from tests._util import read_source


def test_the_address_is_built_by_get_avatar_url_alone():
    assert '/static/images/avatars/' not in read_source('static/js/settings-accounts.js')
    partial = read_source('templates/_settings_tabs/account.html')
    assert '/static/images/avatars/' not in partial
    assert "get_avatar_url(current_user, {'avatar': 'default_' ~ i})" in partial
