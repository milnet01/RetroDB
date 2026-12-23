# PASS-59-833: the orphan sweep keeps the box files a game records.

import json
import os

import config
from services.database import get_db


def test_box_files_taken_over_by_a_merge_are_not_orphans(admin_test_client):
    import app  # noqa: F401 — builds the throwaway schema
    from services import duplicate_entries
    client, _csrf = admin_test_client()
    db = get_db()
    sid = db.execute("INSERT INTO systems (name, folder) VALUES ('P833', 'p833')").lastrowid
    keep, gone = (db.execute("INSERT INTO games (system_id, title, rom_path) VALUES (?, ?, ?)",
                             (sid, 'P833', f'clz_import/p833-{n}')).lastrowid for n in (1, 2))
    face, scan = f'{gone}_front_abcdef.webp', f'{gone}_front_1_abcdef.webp'
    faces = {'faces': {'front': face, 'spine': None}}
    scans = {'version': 1, 'mobygames': {'items': [{'kind': 'front', 'file': scan}]}}
    db.execute("UPDATE games SET box_faces = ?, box_scans = ? WHERE id = ?",
               (json.dumps(faces), json.dumps(scans), gone))
    db.commit()
    paths = [os.path.join(config.IMAGE_PATH, *parts) for parts in (
        ('box_faces', face), ('box_scans', scan), ('box_scans', 'thumbs', scan))]
    for path in paths:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as fh:
            fh.write(b'x')
    try:
        duplicate_entries.merge(keep, [gone])
        listed = {f['filename']
                  for f in client.get('/api/orphaned-media/preview').get_json()['files']}
        assert listed & {face, scan} == set()
    finally:
        db.execute("DELETE FROM games WHERE system_id = ?", (sid,))
        db.execute("DELETE FROM systems WHERE id = ?", (sid,))
        db.commit()
        db.close()
        for path in paths:
            if os.path.exists(path):
                os.remove(path)
