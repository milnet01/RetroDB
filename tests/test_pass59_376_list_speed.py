"""PASS-59-376: a library page reads each console's systeminfo.txt once and
keeps the box-art folder listing until the folder changes."""
import os
import time

from services import image_srcset, launch_resolver, rom_scanner


def test_rom_checker_reads_each_systeminfo_once(tmp_path, monkeypatch):
    root = tmp_path / 'roms'
    (root / 'snes').mkdir(parents=True)
    (root / 'snes' / 'systeminfo.txt').write_text('Supported file extensions:\n.sfc .zip\n')
    roms = []
    for name in ('a.sfc', 'b.sfc', 'c.txt'):
        (root / 'snes' / name).write_bytes(b'x')
        roms.append(str(root / 'snes' / name))
    monkeypatch.setattr(launch_resolver, '_allowed_rom_roots', lambda: [root.resolve()])
    reads = []
    real = rom_scanner.parse_systeminfo
    monkeypatch.setattr(rom_scanner, 'parse_systeminfo',
                        lambda path: reads.append(path) or real(path))

    one_by_one = [launch_resolver.rom_launch_problem(p) for p in roms]
    reads.clear()
    check = launch_resolver.rom_problem_checker()
    batched = [check(p) for p in roms]

    assert batched == one_by_one
    assert batched[0] is None and batched[1] is None and batched[2]
    assert len(reads) == 1


def _age(path, seconds=60):
    past = time.time() - seconds
    os.utime(path, (past, past))


def test_listing_is_kept_until_the_folder_changes(tmp_path, monkeypatch):
    folder = tmp_path / 'boxart'
    folder.mkdir()
    (folder / 'a.webp').write_bytes(b'x')
    _age(folder)
    scans = []
    real = os.scandir
    monkeypatch.setattr(image_srcset.os, 'scandir', lambda p: scans.append(p) or real(p))

    assert image_srcset._listing_until_folder_changes(str(folder)) == {'a.webp'}
    assert image_srcset._listing_until_folder_changes(str(folder)) == {'a.webp'}
    assert len(scans) == 1

    (folder / 'b.webp').write_bytes(b'x')
    _age(folder, 30)
    assert image_srcset._listing_until_folder_changes(str(folder)) == {'a.webp', 'b.webp'}


def test_a_kept_listing_is_taken_again_after_its_time(tmp_path, monkeypatch):
    # FAT and some network shares never change a folder's mtime.
    folder = tmp_path / 'boxart'
    folder.mkdir()
    (folder / 'a.webp').write_bytes(b'x')
    _age(folder)
    assert image_srcset._listing_until_folder_changes(str(folder)) == {'a.webp'}
    (folder / 'b.webp').write_bytes(b'x')
    _age(folder)  # same mtime as before: the folder looks unchanged
    monkeypatch.setattr(image_srcset, '_LISTING_MAX_AGE_NS', 0)
    assert image_srcset._listing_until_folder_changes(str(folder)) == {'a.webp', 'b.webp'}


def test_a_just_changed_folder_is_listed_every_time(tmp_path, monkeypatch):
    # Two changes inside one filesystem clock tick share an mtime, so a
    # listing taken that soon is not kept.
    folder = tmp_path / 'boxart'
    folder.mkdir()
    (folder / 'a.webp').write_bytes(b'x')
    os.utime(folder)  # changed just now, whatever the machine's speed
    assert image_srcset._listing_until_folder_changes(str(folder)) == {'a.webp'}
    stamp = os.stat(folder).st_mtime_ns
    (folder / 'b.webp').write_bytes(b'x')
    os.utime(folder, ns=(stamp, stamp))
    assert image_srcset._listing_until_folder_changes(str(folder)) == {'a.webp', 'b.webp'}
