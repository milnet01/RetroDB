"""PASS-59-396 (PF04#10): deleting a game reads only the rows that may name
its files, not the whole library, and still keeps a file another row names."""
import os

import config
from services import media_cleanup
from services.database import get_db


def _game(**cols):
    db = get_db()
    sys_id = db.execute("SELECT id FROM systems LIMIT 1").fetchone()
    if sys_id is None:
        sys_id = db.execute(
            "INSERT INTO systems (name, folder) VALUES ('Test 396', 'test396')").lastrowid
    else:
        sys_id = sys_id[0]
    names = ['title', 'rom_path', 'system_id'] + list(cols)
    cur = db.execute(
        f"INSERT INTO games ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
        ['Game 396', f'test396/g-{os.urandom(4).hex()}.bin', sys_id, *cols.values()])
    db.commit()
    return cur.lastrowid


def _drop(ids, wish=()):
    db = get_db()
    db.executemany("DELETE FROM games WHERE id = ?", [(i,) for i in ids])
    db.executemany("DELETE FROM wishlist WHERE id = ?", [(i,) for i in wish])
    db.commit()


def test_only_exact_names_still_used_are_returned():
    a = _game(screenshots='396_a1.png, 396_b2.png')
    b = _game(boxart='396aX1.png')
    db = get_db()
    wish = db.execute("INSERT INTO wishlist (title, boxart, owner_id) VALUES ('W 396', 'w396_x.png', 1)").lastrowid
    db.commit()
    try:
        found = media_cleanup.names_still_used(
            ['/static/images/screenshots/396_b2.png', '396a_1.png', 'w396_x.png', '396_none.png', ''])
        assert found == {'396_b2.png', 'w396_x.png'}
    finally:
        _drop([a, b], [wish])


def test_a_delete_does_not_read_every_game(monkeypatch):
    ids = [_game(boxart=f'396_other_{i}.png') for i in range(30)]
    keeper = _game(fanart='396_shared.png')
    seen = []
    real = media_cleanup._collect_referenced_files
    monkeypatch.setattr(media_cleanup, '_collect_referenced_files',
                        lambda rows: (seen.append(len(list(rows))), real(rows))[1])
    shared = os.path.join(config.IMAGE_PATH, 'boxart', '396_shared.png')
    own = os.path.join(config.IMAGE_PATH, 'boxart', '396_own.png')
    os.makedirs(os.path.dirname(shared), exist_ok=True)
    for p in (shared, own):
        with open(p, 'wb') as fh:
            fh.write(b'x')
    try:
        gone = {'id': -1, 'boxart': '396_own.png', 'fanart': '396_shared.png'}
        media_cleanup.delete_unshared_media(_Row(gone), box_faces=False)
        assert not os.path.exists(own)
        assert os.path.exists(shared)
        assert sum(seen) < 5
    finally:
        _drop(ids + [keeper])
        for p in (shared, own):
            if os.path.exists(p):
                os.remove(p)


class _Row(dict):
    """A row as delete_unshared_media reads one: keys() and [field]."""
