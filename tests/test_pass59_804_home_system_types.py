"""PASS-59-804: the home Neo Geo is a console and Visual Pinball a computer
program, on new systems and on ones already in a library."""
import importlib
import sqlite3

import pytest


@pytest.mark.parametrize('folder, expected', [
    ('neogeoaes', 'Console'), ('vpinball', 'Computer'), ('naomi', 'Arcade')])
def test_detected_type(folder, expected):
    from services.game_utils import detect_system_type
    assert detect_system_type(folder) == expected


def test_migration_moves_only_these_two_and_only_from_arcade():
    from services import migrations
    assert '059_home_system_types' in migrations.MIGRATIONS
    conn = sqlite3.connect(':memory:')
    conn.execute('CREATE TABLE systems (folder TEXT, system_type TEXT)')
    conn.executemany('INSERT INTO systems VALUES (?, ?)', [
        ('NeoGeoAES', 'Arcade'), ('vpinball', 'Arcade'), ('mame', 'Arcade'), ('neogeoaes', 'Handheld')])
    migration = importlib.import_module('services.migrations.scripts.059_home_system_types')
    migration.apply(conn)
    migration.apply(conn)
    assert conn.execute('SELECT * FROM systems').fetchall() == [
        ('NeoGeoAES', 'Console'), ('vpinball', 'Computer'), ('mame', 'Arcade'), ('neogeoaes', 'Handheld')]
