"""Batch 28 (install, update, build): regression pins for PASS-59-400, 404,
536, 537, 670 and 442. Each test names the review finding it locks."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from unittest import mock

import pytest
import yaml
from babel.messages.catalog import Catalog
from babel.messages.pofile import read_po, write_po

import updater_apply
from services import updater
from tests._util import REPO_ROOT

sys.path.insert(0, os.path.join(REPO_ROOT, 'scripts'))
import apply_po_translations as apo  # noqa: E402
import translate_release as tr  # noqa: E402

PREFIX = updater.DOWNLOAD_PREFIX


class FakeResponse:
    def __init__(self, status=200, body=b''):
        self.status_code, self.body = status, body

    def iter_content(self, n):
        for i in range(0, len(self.body), n):
            yield self.body[i:i + n]

    def close(self):
        pass


@pytest.fixture
def sandbox(monkeypatch, tmp_path):
    monkeypatch.setattr(updater, '_base', lambda: str(tmp_path))
    monkeypatch.setattr(updater, '_check_cache', None)
    monkeypatch.delenv('LWSM_MANAGED', raising=False)
    (tmp_path / 'data').mkdir()
    return tmp_path


# -- PASS-59-400: a failed or interrupted update cleans up -------------------

def test_a_copy_that_dies_halfway_is_undone(tmp_path, monkeypatch):
    """A06#3: the partial new file is recorded before the copy, so undo removes it."""
    install, rollback, new = tmp_path / 'i', tmp_path / 'r', tmp_path / 'new.py'
    install.mkdir(), rollback.mkdir()
    new.write_text('x')

    def dies(src, dst):
        Path(dst).write_text('half')
        raise OSError('disk full')
    monkeypatch.setattr(updater_apply.shutil, 'copy', dies)
    swap = updater_apply.Swap(str(install), str(rollback), lambda m: None)
    with pytest.raises(OSError):
        swap.put('added.py', str(new))
    swap.undo()
    assert not (install / 'added.py').exists()


def test_a_failed_download_leaves_nothing_on_disk(sandbox, monkeypatch, tmp_path):
    """A06#4: the archive and the unpacked tree go when validation fails."""
    import hashlib
    import zipfile
    z = tmp_path / 'r.zip'
    with zipfile.ZipFile(z, 'w') as zf:   # two top folders: not a RetroDB release
        zf.writestr('a/app.py', '#')
        zf.writestr('b/app.py', '#')
    blob = z.read_bytes()
    name = 'RetroDB-v9.0.0-Linux.zip'
    urls = {f'{PREFIX}v9.0.0/{name}': blob,
            f'{PREFIX}v9.0.0/SHA256SUMS.txt': f'{hashlib.sha256(blob).hexdigest()}  {name}\n'.encode(),
            f'{PREFIX}v9.0.0/{name}.cosign.bundle': b'B'}
    monkeypatch.setattr(updater, '_http_get', lambda url, **kw: FakeResponse(body=urls[url]))
    monkeypatch.setattr(updater, 'verify_signature', lambda *a, **kw: None)
    monkeypatch.setattr(updater, 'host_platform', lambda: 'Linux')
    release = updater._summarise({'tag_name': 'v9.0.0', 'assets': [
        {'name': n, 'browser_download_url': f'{PREFIX}v9.0.0/{n}', 'size': 10}
        for n in (name, 'SHA256SUMS.txt', name + '.cosign.bundle')]})
    job = updater.UpdateJob()
    assert job.start(release)['success']
    for _ in range(100):
        if job.state != 'downloading':
            break
        time.sleep(0.05)
    assert job.state == 'error'
    for d in ('download', 'staging'):
        path = sandbox / '.update' / d
        assert not path.exists() or not os.listdir(path), d


def _dead_pid():
    p = subprocess.Popen([sys.executable, '-c', 'pass'])
    p.wait()
    return p.pid


def test_a_plan_missing_keys_is_refused_not_crashed(tmp_path, monkeypatch):
    """A06#5: no KeyError; the old version is restarted and the reason logged."""
    restarted = []
    monkeypatch.setattr(updater_apply, '_restart_old', lambda plan, log: restarted.append(1))
    log = tmp_path / 'update.log'
    assert updater_apply.apply({'plan_version': updater_apply.PLAN_VERSION,
                                'pid': _dead_pid(), 'log_path': str(log)}) == 1
    assert restarted and 'lacks' in log.read_text()


def test_a_plan_without_a_log_path_still_runs(tmp_path, monkeypatch):
    """A06#5: Log(plan['log_path']) no longer raises before anything is said."""
    monkeypatch.setattr(updater_apply, '_restart_old', lambda plan, log: None)
    monkeypatch.setattr(updater_apply, '_default_log_path', lambda: str(tmp_path / 'u.log'),
                        raising=False)
    assert updater_apply.apply({'plan_version': updater_apply.PLAN_VERSION,
                                'pid': _dead_pid()}) == 1


def test_a_big_update_log_is_rotated(tmp_path):
    """A06#13: the restarted server's output no longer grows the log for ever."""
    log = tmp_path / 'update.log'
    log.write_bytes(b'x' * (updater_apply.UPDATE_LOG_MAX + 1))
    updater_apply.rotate_log(str(log))
    assert not log.exists() and (tmp_path / 'update.log.1').exists()
    small = tmp_path / 'small.log'
    small.write_text('x')
    updater_apply.rotate_log(str(small))
    assert small.exists()


def test_a_future_check_stamp_is_stale(sandbox):
    """A06#6: a clock that went back no longer freezes the update check."""
    assert not updater._is_fresh({'checked_at': time.time() + 3600})


def test_a_cache_file_that_is_not_an_object_is_ignored(sandbox):
    """A06#6: a list in update_check.json no longer breaks status()."""
    (sandbox / 'data' / 'update_check.json').write_text('[1, 2]')
    assert updater._load_check() == {}


def test_the_psn_npsso_file_is_protected():
    """L02-C06: build_dist leaves it out; an archive holding it cannot overwrite it."""
    assert updater_apply.is_protected('docs/psn-npsso.env')


# -- PASS-59-536: installer, ZIP builder and updater edge cases --------------

def test_a_cpu_build_updates_to_a_cpu_build(tmp_path, monkeypatch):
    """L02-C07: the marker beside the executable keeps CPU installs on CPU."""
    exe = tmp_path / 'retrodb'
    exe.write_text('')
    monkeypatch.setattr(updater.sys, 'executable', str(exe))
    full = updater.asset_names('9.0.0', 'standalone', 'Linux')
    assert full[0].endswith('-Linux-Standalone.zip')
    (tmp_path / updater.CPU_MARKER).write_text('')
    assert updater.asset_names('9.0.0', 'standalone', 'Linux')[0].endswith('-CPU-Standalone.zip')


def test_a_checkout_in_a_folder_named_dist_is_still_packed(tmp_path, monkeypatch):
    """L02-C04: only folders inside the project are skipped by name."""
    import build_dist
    base = tmp_path / 'dist'
    base.mkdir()
    (base / 'app.py').write_text('#')
    monkeypatch.setattr(build_dist, '_tracked_files', lambda d: None)
    rels = [rel for rel, _full in build_dist.collect_files(str(base), set())]
    assert 'app.py' in rels


def test_the_walk_without_git_applies_the_shared_exclusion_rule(tmp_path, monkeypatch):
    """L02-F05: a rule added to _is_excluded holds for a build without git."""
    import build_dist
    (tmp_path / 'app.py').write_text('#')
    (tmp_path / 'extra.txt').write_text('#')
    monkeypatch.setattr(build_dist, '_tracked_files', lambda d: None)
    shared = build_dist._is_excluded
    monkeypatch.setattr(build_dist, '_is_excluded',
                        lambda rel, files: rel == 'extra.txt' or shared(rel, files))
    rels = [rel for rel, _full in build_dist.collect_files(str(tmp_path), set())]
    assert rels == ['app.py']


class _FakeText:
    def __init__(self):
        self.lines = []

    def configure(self, **kw):
        pass

    def insert(self, where, text, *tags):
        self.lines.append(text)

    def see(self, where):
        pass


def _fake_installer():
    import queue
    import install_gui
    app = install_gui.InstallerApp.__new__(install_gui.InstallerApp)
    app.msg_queue = queue.Queue()
    app.log_text = _FakeText()
    app.install_btn = mock.Mock()
    app.root = mock.Mock()
    app.python = sys.executable
    return install_gui, app


def test_the_launch_message_shows_and_a_failure_adds_no_poller(tmp_path, monkeypatch):
    """L02-C01 / L02-C02: the queue had stopped polling after the install."""
    install_gui, app = _fake_installer()
    app.base_dir = str(tmp_path)
    proc = mock.Mock()
    proc.poll.return_value = 1          # stopped while starting
    monkeypatch.setattr(install_gui.subprocess, 'Popen', lambda *a, **k: proc)
    install_gui.InstallerApp._launch(app)
    assert any('Starting RetroDB server' in line for line in app.log_text.lines)
    (_delay, check), = [c.args for c in app.root.after.call_args_list]
    app.root.after.reset_mock()
    check()
    assert any('stopped while starting' in line for line in app.log_text.lines)
    assert not app.root.after.called


# -- PASS-59-404: translation scripts reject broken translations -------------

def test_a_lone_percent_for_a_double_percent_is_refused():
    """B11#2: Jinja formats the string; a lone % breaks the page."""
    assert not tr._good('%(pct)s%% scraped', '%(pct)s% gescrapt')
    assert tr._good('%(pct)s%% scraped', '%(pct)s %% gescrapt')
    assert tr._good('100%', '100 %')


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / 'translations' / 'de').mkdir(parents=True)
    data = tmp_path / 'data'
    data.mkdir()
    monkeypatch.setattr(tr, 'TRANSLATIONS', str(tmp_path / 'translations'))
    monkeypatch.setattr(tr, 'DATA', str(data))
    monkeypatch.setattr(tr, 'TERMS_DIR', str(tmp_path / 'terms'))
    return tmp_path


def _entry(v, body=None, en=True, label=None):
    e = {'version': v, 'date': '2026-10-30',
         'tags': [{'type': 'fix', 'label': label or f'Label {v}'}]}
    if body:
        e['body'] = body
    return e


def _echo(system, payload, key):
    return {n: f'DE {item}' for n, item in payload.items()}


def test_an_older_failed_entry_is_retried(repo, monkeypatch):
    """B11#3 / L03-C04: 2.0.0 failed earlier; 3.0.0 and 1.0.0 are held."""
    (repo / 'data' / 'changelog.yaml').write_text(yaml.safe_dump(
        [_entry('3.0.0'), _entry('2.0.0'), _entry('1.0.0'), _entry('0.9.0')]), encoding='utf-8')
    held = [{**_entry(v, label=f'DE Label {v}'),
             'tags': [{'type': 'fix', 'label': f'DE Label {v}', 'en': f'Label {v}'}]}
            for v in ('3.0.0', '1.0.0')]
    (repo / 'data' / 'changelog.de.yaml').write_text(yaml.safe_dump(held, sort_keys=False),
                                                     encoding='utf-8')
    monkeypatch.setattr(tr, '_ask_claude', _echo)
    assert tr.translate_changelog('de', 'k', dry_run=False) == (1, 0)
    rows = yaml.safe_load((repo / 'data' / 'changelog.de.yaml').read_text(encoding='utf-8'))
    assert sorted(r['version'] for r in rows) == ['1.0.0', '2.0.0', '3.0.0']


def test_a_body_added_later_is_translated(repo, monkeypatch):
    """B11#4: the held entry has no body_en; the English gained a body."""
    (repo / 'data' / 'changelog.yaml').write_text(
        yaml.safe_dump([_entry('1.0.0', body='<p>New</p>')]), encoding='utf-8')
    held = [{'version': '1.0.0', 'date': '2026-10-30',
             'tags': [{'type': 'fix', 'label': 'DE', 'en': 'Label 1.0.0'}]}]
    (repo / 'data' / 'changelog.de.yaml').write_text(yaml.safe_dump(held, sort_keys=False),
                                                     encoding='utf-8')
    monkeypatch.setattr(tr, '_ask_claude', _echo)
    tr.translate_changelog('de', 'k', dry_run=False)
    rows = yaml.safe_load((repo / 'data' / 'changelog.de.yaml').read_text(encoding='utf-8'))
    assert rows[0]['body'] == 'DE <p>New</p>'


def test_a_real_run_always_compiles(repo, monkeypatch):
    """B11#12: an interrupted earlier run left the .po saved and the .mo stale."""
    monkeypatch.setattr(tr, '_api_key', lambda: 'k')
    monkeypatch.setattr(tr, 'translate_catalog', lambda *a: (0, 0))
    monkeypatch.setattr(tr, 'translate_changelog', lambda *a: (0, 0))
    runs = []
    monkeypatch.setattr(tr.subprocess, 'run', lambda cmd, **kw: runs.append(cmd))
    monkeypatch.setattr(sys, 'argv', ['x', '--locale', 'de'])
    assert tr.main() == 0
    assert runs and runs[0][:2] == ['pybabel', 'compile']


def _apply(tmp_path, monkeypatch, entries, translations):
    po_dir = tmp_path / 'translations' / 'de' / 'LC_MESSAGES'
    po_dir.mkdir(parents=True)
    cat = Catalog(locale='de')
    for msgid, string in entries:
        cat.add(msgid, string)
    with open(po_dir / 'messages.po', 'wb') as f:
        write_po(f, cat)
    (tmp_path / 't.json').write_text(json.dumps(translations), encoding='utf-8')
    monkeypatch.setattr(apo, '_REPO_ROOT', str(tmp_path))
    monkeypatch.setattr(sys, 'argv', ['x', 'de', str(tmp_path / 't.json')])
    with pytest.raises(SystemExit) as exit_info:
        apo.main()
    return exit_info.value.code


def test_an_extra_placeholder_is_refused(tmp_path, monkeypatch):
    """B11#8: the check now runs both ways."""
    assert _apply(tmp_path, monkeypatch, [('Saved %(n)s', '')],
                  {'Saved %(n)s': '%(n)s %(m)s gespeichert'}) == 1


def test_a_plural_only_placeholder_is_checked(tmp_path, monkeypatch):
    """B11#9: the singular has %(x)s, only the plural has %(n)s."""
    assert _apply(tmp_path, monkeypatch, [(('%(x)s: one game', '%(x)s: %(n)s games'), ('', ''))],
                  {'%(x)s: one game': ['%(x)s: ein Spiel', '%(x)s: Spiele']}) == 1


def test_every_shipped_translation_keeps_its_placeholders():
    """B11#2 found five live ones: a lone % broke the ROM Tools page in fr,
    ja, ko and both Chinese locales (Jinja formats every template string)."""
    bad = []
    for locale in sorted(os.listdir(os.path.join(REPO_ROOT, 'translations'))):
        path = os.path.join(REPO_ROOT, 'translations', locale, 'LC_MESSAGES', 'messages.po')
        if not os.path.exists(path):
            continue
        with open(path, 'rb') as f:
            bad += [(locale, m.id) for m in read_po(f)
                    if m.id and apo._usable(m) and apo._mismatch(m.id, m.string)]
    assert bad == []


def test_a_saved_broken_entry_fails_a_rerun(tmp_path, monkeypatch):
    """B11#10: an entry the JSON leaves out is still checked."""
    assert _apply(tmp_path, monkeypatch, [('Saved %(n)s', 'Gespeichert'), ('Done', '')],
                  {'Done': 'Fertig'}) == 1


# -- PASS-59-537 / 442: build and helper scripts -----------------------------

def test_the_zip_is_named_from_config_example(tmp_path):
    """L02-C03 / A06#11: a stale local config.py no longer names the ZIP."""
    import build_dist
    (tmp_path / 'config.py').write_text('APP_VERSION = "1.0.0"\n')
    (tmp_path / 'config.example.py').write_text('APP_VERSION = "2.0.0"\n')
    assert build_dist.get_version(str(tmp_path)) == '2.0.0'


def _aged(path, seconds):
    t = time.time() - seconds
    os.utime(path, (t, t))


def test_css_freshness_watches_fonts_css(tmp_path, monkeypatch):
    """L03-C02 / B04#14."""
    import build_css
    (tmp_path / 'core').mkdir()
    (tmp_path / 'main.min.css').write_text('')
    (tmp_path / 'core' / 'fonts.css').write_text('')
    _aged(tmp_path / 'main.min.css', 10)
    monkeypatch.setattr(build_css, 'get_css_dir', lambda: tmp_path)
    assert not build_css.is_output_fresh()


def test_js_freshness_watches_vendor_files(tmp_path, monkeypatch):
    """L03-C03 / B04#15."""
    import build_js
    (tmp_path / 'vendor').mkdir()
    outputs = [tmp_path / name for name, _order in build_js.BUNDLES]
    manifest = tmp_path / 'i18n.py'
    for out in outputs + [manifest]:
        out.write_text('')
        _aged(out, 10)
    (tmp_path / 'vendor' / 'chart.min.js').write_text('')
    monkeypatch.setattr(build_js, 'get_js_dir', lambda: tmp_path)
    monkeypatch.setattr(build_js, 'js_i18n_manifest_path', lambda: manifest)
    monkeypatch.setattr(build_js, 'js_i18n_sources', lambda d: [])
    assert not build_js.is_output_fresh()


def test_js_build_is_fresh_after_an_edit_that_adds_no_msgid(tmp_path, monkeypatch):
    """Found in this batch: the msgid manifest is rewritten only when it
    changes, so one edited page script left the build stale for good."""
    import build_js
    outputs = [tmp_path / name for name, _order in build_js.BUNDLES]
    manifest = tmp_path / 'i18n.py'
    for out in outputs:
        out.write_text('')
    manifest.write_text(build_js.render_js_i18n_module([]), encoding='utf-8')
    _aged(manifest, 10)
    (tmp_path / 'page.js').write_text('// no t() here')
    _aged(tmp_path / 'page.js', 5)     # older than the bundles, newer than the manifest
    monkeypatch.setattr(build_js, 'get_js_dir', lambda: tmp_path)
    monkeypatch.setattr(build_js, 'js_i18n_manifest_path', lambda: manifest)
    monkeypatch.setattr(build_js, 'js_i18n_sources', lambda d: ['page.js'])
    monkeypatch.setattr(build_js, 'collect_js_i18n_keys', lambda d: [])
    monkeypatch.setattr(build_js, 'BUNDLES', [(o.name, []) for o in outputs])
    monkeypatch.setattr(build_js, 'get_manifest_path', lambda: tmp_path / 'assets.json')
    build_js.update_manifest_entries(
        {f'js/{o.name}': build_js._content_hash(o) for o in outputs})
    assert build_js.is_output_fresh()


@pytest.mark.parametrize('module', ['build_css', 'build_js'])
def test_dev_verify_fails_on_missing_files(module, monkeypatch):
    """B04#16: --dev exists only to verify, so a missing file is a failure."""
    mod = __import__(module)
    monkeypatch.setattr(mod, 'verify_files', lambda: ['gone.x'])
    monkeypatch.setattr(sys, 'argv', [module, '--dev'])
    with pytest.raises(SystemExit) as exit_info:
        mod.main()
    assert exit_info.value.code == 1


def test_contrast_audit_refuses_a_missing_theme_block(tmp_path, monkeypatch, capsys):
    """L03-C09: a theme with no block was audited as the defaults."""
    import audit_contrast
    themes = tmp_path / 'themes.css'
    themes.write_text('/* no theme blocks */')
    monkeypatch.setattr(audit_contrast, 'THEMES_CSS', themes)
    monkeypatch.setattr(audit_contrast, 'REPORT', tmp_path / 'report.md')
    assert audit_contrast.main() == 1
    assert 'matrix' in capsys.readouterr().err
    assert not (tmp_path / 'report.md').exists()


def test_rocsolver_script_survives_a_missing_rocm_version_file():
    """L03-C06: under pipefail the cat of a missing file ended the script silently."""
    text = Path(REPO_ROOT, 'scripts', 'fix_onnxruntime_rocm_rocsolver.sh').read_text()
    assert 'cat /opt/rocm/.info/version' not in text
    line = next(l for l in text.splitlines() if l.startswith('ROCM_VER='))
    assert '|| true' in line


# -- PASS-59-670: release notes as readable text -----------------------------

NODE = shutil.which('node')


@pytest.mark.skipif(NODE is None, reason='node not available')
def test_release_notes_html_becomes_readable_text():
    """VD-M4: the release body is HTML; the card showed its tags."""
    src = Path(REPO_ROOT, 'static', 'js', 'updates.js').read_text()
    start = src.index('function notesText(')
    end = src.index('\n    }\n', start) + 6
    html = ('<ul>\n  <li><strong>4.0 is</strong> the last &amp; best.</li>\n'
            '  <li>Help is\n    up to date.</li>\n</ul>')
    script = src[start:end] + f'\nprocess.stdout.write(notesText({json.dumps(html)}));'
    out = subprocess.run([NODE, '-e', script], capture_output=True, text=True, check=True).stdout
    assert out == '• 4.0 is the last & best.\n• Help is up to date.'
