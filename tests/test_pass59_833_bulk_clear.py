# PASS-59-833: bulk Clear keeps a picture another row still names.

import os

import pytest

import config
from services.database import get_db

NAME = 'p833_shared_boxart.png'


@pytest.fixture
def shared(admin_test_client):
    import app  # noqa: F401 — builds the throwaway schema
    db = get_db()
    sid = db.execute("INSERT INTO systems (name, folder) VALUES ('P833b', 'p833b')").lastrowid

    def game(boxart, scraped):
        gid = db.execute("INSERT INTO games (system_id, title, rom_path, boxart, scraped) "
                         "VALUES (?, 'P833b', ?, ?, ?)",
                         (sid, f'clz_import/p833b-{boxart}-{scraped}', boxart, scraped)).lastrowid
        db.commit()
        return gid

    path = os.path.join(config.IMAGE_PATH, 'boxart', NAME)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as fh:
        fh.write(b'x')
    yield db, sid, game, path
    db.execute("DELETE FROM games WHERE system_id = ?", (sid,))
    db.execute("DELETE FROM systems WHERE id = ?", (sid,))
    db.commit()
    db.close()
    if os.path.exists(path):
        os.remove(path)


def test_a_picture_another_row_names_stays(shared):
    from services.game_cleanup import clear_scraped_data
    _db, sid, game, path = shared
    game(NAME, 1)
    game(NAME, 0)
    assert clear_scraped_data(system_id=sid, delete_images=True) == (1, 0)
    assert os.path.exists(path)


def test_a_name_saved_after_the_update_stays(shared, monkeypatch):
    from services import game_cleanup
    db, sid, game, path = shared
    game(NAME, 1)
    other = game(None, 0)

    def scrape_saves_the_name():
        db.execute("UPDATE games SET boxart = ? WHERE id = ?", (NAME, other))
        db.commit()

    # Runs between the UPDATE and the deletes.
    monkeypatch.setattr(game_cleanup.upscale_queue, 'forget_cleared', scrape_saves_the_name)
    game_cleanup.clear_scraped_data(system_id=sid, delete_images=True)
    assert os.path.exists(path)
