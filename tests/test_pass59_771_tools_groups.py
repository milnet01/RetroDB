"""PASS-59-771: the ROM Tools page groups its cards, file tools first."""
import re

GROUPS = ['romFilesHeading', 'gameInfoHeading', 'picturesHeading']


def _groups(make_client, role='admin'):
    client, _csrf = make_client(user={'id': 1, 'username': 'u', 'role': role})
    html = client.get('/tools/').get_data(as_text=True)
    parts = re.split(r'<section class="tools-group" aria-labelledby="(\w+)"', html)
    return dict(zip(parts[1::2], parts[2::2], strict=True))


def test_an_admin_sees_three_groups_in_order_with_no_card_lost(admin_test_client):
    groups = _groups(admin_test_client)
    assert list(groups) == GROUPS
    assert sum(part.count('class="tool-card"') for part in groups.values()) == 24
    assert 'Duplicate Finder' in groups['romFilesHeading']
    assert 'MAME Names' in groups['gameInfoHeading']
    assert 'Image Resizer' in groups['picturesHeading']


def test_only_file_tools_say_they_change_rom_files(admin_test_client):
    groups = _groups(admin_test_client)
    assert groups['romFilesHeading'].count('tool-card-changes') == 5
    assert 'tool-card-changes' not in groups['gameInfoHeading'] + groups['picturesHeading']


def test_a_viewer_sees_only_the_file_group_and_no_change_marks(admin_test_client):
    groups = _groups(admin_test_client, 'viewer')
    assert list(groups) == ['romFilesHeading']
    assert groups['romFilesHeading'].count('class="tool-card"') == 2
    assert 'tool-card-changes' not in groups['romFilesHeading']
