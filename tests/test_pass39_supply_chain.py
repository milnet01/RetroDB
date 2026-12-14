# =============================================================================
# Pass 39 — CI/supply-chain hardening (round 2)
# =============================================================================
# Regression pins for supply-chain controls landed in Pass 39 (CI workflow
# pinning, lockfile hash verification). Tests here are source-grep style
# because the contract is a file-on-disk invariant: lockfile shape, installer
# arguments, and the CI workflow's recompile recipe.
# =============================================================================

import os
import re

import pytest

from tests._util import REPO_ROOT as _REPO_ROOT


def _join_continuations(src: str) -> str:
    """Fold `\\`-continued shell lines into one line.

    These tests grep a workflow's `run:` block for a whole invocation. A long
    command wrapped across continuation lines is the same command, but a naive
    line-wise grep sees only fragments and reports the invocation as missing —
    which is how this file went red on a purely cosmetic rewrap (Pass 57.3).
    """
    return re.sub(r'\\\n\s*', ' ', src)


# -----------------------------------------------------------------------------
# 39.4 — requirements.lock with --generate-hashes + installers --require-hashes
# -----------------------------------------------------------------------------
class TestPass39_4LockfileHashes:
    """Pass 39.4 hardens the install path against MITM / PyPI tamper. The
    lockfile must carry SHA256 hashes for every pinned package, and the
    installers (CLI + GUI) must run `pip install --require-hashes` so an
    altered wheel is rejected at the wire. CI's drift check must also use
    --generate-hashes so its recompile stays comparable to the committed
    lockfile."""

    LOCKFILE = os.path.join(_REPO_ROOT, 'requirements.lock')
    INSTALL_CLI = os.path.join(_REPO_ROOT, 'install.py')
    INSTALL_GUI = os.path.join(_REPO_ROOT, 'install_gui.py')
    CI_GATE = os.path.join(_REPO_ROOT, 'scripts', 'ci_local.sh')

    def _read(self, path):
        # Existence-check before open so a fresh checkout missing one of
        # LOCKFILE/INSTALL_CLI/INSTALL_GUI/CI_GATE surfaces a clean
        # assertion error rather than a raw FileNotFoundError traceback
        # (test-audit c-005 LOW error_handling).
        assert os.path.exists(path), (
            f"required project file missing: {path!r} — this test class "
            "expects the file to ship in the repo"
        )
        with open(path, encoding='utf-8') as f:
            return f.read()

    def test_every_pinned_package_carries_a_hash(self):
        """Every `name==version \\` line in requirements.lock must be
        followed by at least one `--hash=sha256:...` entry. A bare
        `name==version` (no hashes) means `pip install --require-hashes`
        would fail with "hashes required" — that's a contract break."""
        src = self._read(self.LOCKFILE)
        # Match "name==version \" with optional spaces, anchored at line start.
        pinned_lines = re.findall(
            r'^([a-zA-Z0-9_.\-]+==\S+)\s*\\\s*$',
            src,
            flags=re.MULTILINE,
        )
        assert pinned_lines, (
            "requirements.lock has no `name==version \\` entries — lockfile "
            "shape changed; update this test."
        )
        # Per package: every pin block (including pins with an environment
        # marker, which the regex above skips) must hold its own hash line.
        # A total count could hide one unhashed pin behind another's extras.
        blocks, current = [], None
        for line in src.splitlines():
            if re.match(r'^[A-Za-z0-9_.\-]+(\[[^\]]*\])?==\S+', line):
                current = [line]
                blocks.append(current)
            elif current is not None and line.strip() and not line.startswith('#'):
                current.append(line)
            else:
                current = None
        assert len(blocks) >= len(pinned_lines)
        unhashed = [b[0] for b in blocks
                    if not any('--hash=sha256:' in ln for ln in b)]
        assert not unhashed, (
            f"pinned packages without a `--hash=sha256:` entry: {unhashed} "
            f"(re-run the compile with --generate-hashes).")

    def test_lockfile_header_records_generate_hashes_recipe(self):
        """The compiler writes the regeneration command into the lockfile
        header. Pin that the header carries `--generate-hashes` so a future
        regen without that flag is visible in the diff."""
        src = self._read(self.LOCKFILE)
        # Header is the first ~6 lines. Take a generous slice.
        header = src[:512]
        assert '--generate-hashes' in header, (
            "requirements.lock header should record `--generate-hashes` in "
            "its recipe — regenerate with: "
            "uv pip compile requirements.txt --strip-extras "
            "--generate-hashes --universal -o requirements.lock"
        )

    def test_select_pip_args_falls_back_when_lockfile_missing(self, tmp_path):
        """Cover the 'fallback' branch — base_dir with only requirements.txt
        must yield `-r requirements.txt` and source='fallback'. The default
        repo-root call exercises the 'lock' branch only.
        Pass 39.4 — installers ship requirements.lock; the fallback exists
        for fresh dev checkouts before lockfile regen."""
        import installer_core
        (tmp_path / 'requirements.txt').write_text('flask==3.0.0\n')
        args, source = installer_core.select_pip_args(str(tmp_path))
        assert source == 'fallback', (
            f"With only requirements.txt present, expected source='fallback'; "
            f"got {source!r}"
        )
        assert args == ['-r', str(tmp_path / 'requirements.txt')]

    def test_select_pip_args_returns_missing_when_neither_present(self, tmp_path):
        """Empty base_dir — no lockfile, no requirements — must return
        (None, 'missing'). Installer callers branch on this."""
        import installer_core
        args, source = installer_core.select_pip_args(str(tmp_path))
        assert args is None
        assert source == 'missing'

    def test_installers_use_require_hashes(self):
        """Both install.py and install_gui.py prefer the hashed lockfile
        with `--require-hashes` so a tampered wheel fails the install.
        Pass 38.3 — both installers now route through
        `installer_core.select_pip_args`; assert that helper emits
        `--require-hashes` against the real lockfile and that both
        installers import the shared module."""
        import installer_core
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        args, source = installer_core.select_pip_args(repo_root)
        assert source == 'lock', (
            f"installer_core.select_pip_args returned source={source!r} "
            f"against the repo root — expected 'lock' (the committed "
            f"requirements.lock should be the chosen path)."
        )
        assert '--require-hashes' in args, (
            f"installer_core.select_pip_args must emit --require-hashes "
            f"when the lockfile is present (got args={args!r}). MITM-"
            f"tampered wheels would otherwise pass the install (Pass 39.4)."
        )
        cli_src = self._read(self.INSTALL_CLI)
        gui_src = self._read(self.INSTALL_GUI)
        for name, src in (('install.py', cli_src), ('install_gui.py', gui_src)):
            assert 'installer_core' in src, (
                f"{name} must import the shared installer_core module so "
                f"it picks up the --require-hashes contract from "
                f"select_pip_args (Pass 38.3 + 39.4)."
            )

    def test_ci_drift_check_uses_generate_hashes(self):
        """The CI gate's lockfile-drift job regenerates a fresh lock
        for diffing. It must use `--generate-hashes` so the regenerated
        lock is comparable to the committed one (which carries hashes).
        Otherwise the diff false-positives on every PR."""
        src = _join_continuations(self._read(self.CI_GATE))
        # Grab the invocation that recompiles into the scratch lock. Pass 57.3
        # moved the compiler from pip-compile to `uv pip compile`; match either
        # so this pins the FLAG, which is the invariant, not the tool.
        compile_lines = [
            ln for ln in src.splitlines()
            if ('pip-compile' in ln or 'pip compile' in ln) and '"$fresh"' in ln
        ]
        assert compile_lines, (
            "ci_local.sh lockfile-drift job doesn't recompile into "
            "its scratch lock anymore — update this test."
        )
        for ln in compile_lines:
            assert '--generate-hashes' in ln, (
                f"ci_local.sh drift recompile must include --generate-hashes "
                f"(line: {ln.strip()})"
            )


# -----------------------------------------------------------------------------
# 39.5 — Dependabot lockfile auto-regeneration workflow
# -----------------------------------------------------------------------------
class TestPass39_5DependabotLockfileWorkflow:
    """Pass 39.5 closes the loop opened by Pass 39.4: every Dependabot bump
    of requirements.txt would otherwise fail the CI lockfile-drift check
    until a human regenerated requirements.lock by hand. The new workflow
    `.github/workflows/dependabot-lockfile.yml` does that automatically
    against the Dependabot PR branch."""

    WORKFLOW = os.path.join(
        _REPO_ROOT, '.github', 'workflows', 'dependabot-lockfile.yml'
    )

    def test_workflow_file_exists(self):
        assert os.path.exists(self.WORKFLOW), (
            "Pass 39.5 expects .github/workflows/dependabot-lockfile.yml "
            "to exist — Dependabot bumps would otherwise leave the lockfile "
            "out of sync until a human regenerates it."
        )

    def test_workflow_is_parseable_yaml_with_correct_shape(self):
        """The workflow must trigger only on PRs that touch requirements.txt,
        guard execution to the dependabot[bot] actor, request the
        write-permissions needed to push back, and run pip-compile with
        --generate-hashes (matches the lockfile recipe pinned in 39.4)."""
        # pyyaml is a hard dependency in requirements.txt but installer
        # environments without it should skip cleanly rather than crash
        # at collection time.
        yaml = pytest.importorskip("yaml")
        with open(self.WORKFLOW, encoding='utf-8') as f:
            cfg = yaml.safe_load(f)

        # Path-scoped trigger on requirements.txt change.
        # PyYAML rewrites the bare `on` key to True (boolean key) — accept
        # both the unparsed string and the boolean form.
        triggers = cfg.get('on') or cfg.get(True)
        assert triggers, "workflow must declare triggers under `on:`"
        pr = triggers.get('pull_request', {})
        assert 'requirements.txt' in (pr.get('paths') or []), (
            "workflow must scope to PRs touching requirements.txt"
        )

        # Only run for Dependabot-authored PRs.
        regen_job = cfg.get('jobs', {}).get('regenerate-lockfile', {})
        assert regen_job, "workflow must define a `regenerate-lockfile` job"
        assert "dependabot[bot]" in str(regen_job.get('if', '')), (
            "workflow must guard the regen job to dependabot[bot] actor"
        )

        # contents:write only on the job that pushes (PASS-59-365); the
        # compile job and the workflow default stay read-only.
        perms = cfg.get('permissions', {})
        assert perms.get('contents') == 'read'
        push_job = cfg.get('jobs', {}).get('push-lockfile', {})
        assert push_job.get('permissions', {}).get('contents') == 'write', (
            "push-lockfile must request contents:write so it can push the "
            "regenerated lockfile back to the Dependabot PR branch"
        )
        assert "dependabot[bot]" in str(push_job.get('if', ''))

    def test_pip_compile_invocation_uses_generate_hashes(self):
        """Without --generate-hashes the auto-regen would land an
        unhashed lockfile that breaks `pip install --require-hashes` in
        the installers (Pass 39.4)."""
        import yaml

        with open(self.WORKFLOW, encoding='utf-8') as f:
            cfg = yaml.safe_load(f)
        # Look only at the commands the steps run: a comment in the run block
        # that mentions the flag must not count (the workflow has one).
        commands = []
        for job in cfg['jobs'].values():
            for step in job.get('steps', []):
                run = step.get('run')
                if not run:
                    continue
                code = '\n'.join(
                    ln for ln in run.splitlines()
                    if not ln.lstrip().startswith('#')
                )
                commands.extend(_join_continuations(code).splitlines())
        # Pass 57.3 moved the compiler from pip-compile to `uv pip compile`;
        # match either, since the invariant being pinned is the flag.
        compile_cmds = [
            c for c in commands if 'pip-compile' in c or 'pip compile' in c
        ]
        # One for requirements.lock, one for requirements-build.lock.
        assert len(compile_cmds) >= 2, (
            "workflow should compile both lockfiles — update this test: "
            f"{compile_cmds}"
        )
        for cmd in compile_cmds:
            assert '--generate-hashes' in cmd, (
                "every lockfile-compile command must include "
                f"--generate-hashes: {cmd}"
            )


# -----------------------------------------------------------------------------
# 59.1 — retrodb.spec must not bundle a directory tree wholesale
# -----------------------------------------------------------------------------
class TestPass59_99UniversalLockfile:
    """Pass 59.99 — the lock is compiled on Linux but installed on every
    platform. A platform-specific lock omits Windows-only transitive deps
    (click needs colorama there), and `pip install --require-hashes` then
    refuses the whole install. Seen on the v3.24.0 Windows zip, 2026-10-17.
    `--universal` writes those deps with environment markers instead."""

    LOCKFILE = os.path.join(_REPO_ROOT, 'requirements.lock')
    COMPILE_SITES = (
        os.path.join(_REPO_ROOT, '.github', 'workflows', 'dependabot-lockfile.yml'),
        os.path.join(_REPO_ROOT, 'CLAUDE.md'),
        os.path.join(_REPO_ROOT, 'scripts', 'ci_local.sh'),
        os.path.join(_REPO_ROOT, 'docs', 'DEPENDENCY_POLICY.md'),
    )

    def test_lockfile_carries_windows_only_dependency(self):
        with open(self.LOCKFILE, encoding='utf-8') as f:
            src = f.read()
        assert re.search(r'^colorama==\S+ ; sys_platform == .win32.', src, re.M), (
            "requirements.lock has no win32-marked colorama pin — regenerate "
            "it with `uv pip compile ... --universal`"
        )

    @pytest.mark.parametrize('path', COMPILE_SITES, ids=os.path.basename)
    def test_every_lock_compile_command_is_universal(self, path):
        with open(path, encoding='utf-8') as f:
            src = _join_continuations(f.read())
        compile_lines = [ln for ln in src.splitlines()
                         if 'uv pip compile requirements.txt' in ln]
        assert compile_lines, f"{path} names no lock compile command"
        for ln in compile_lines:
            assert '--universal' in ln, f"compile without --universal: {ln.strip()}"


class TestPass59_1SpecBundlesNoSecretTrees:
    """A PyInstaller `datas` entry of the form ('docs', 'docs') copies the
    WHOLE directory with no per-file filter.

    That is how a real PSN NPSSO credential shipped: `docs/psn-npsso.env` is
    gitignored and is excluded from the source ZIPs by name, so the source
    path was safe — but `retrodb.spec` bundled `('docs', 'docs')` and swept it
    into every standalone build. Verified in a bundle built 2026-04-27, where
    `dist/retrodb/_internal/docs/psn-npsso.env` was byte-identical to the live
    file. `gitleaks` could not have caught it: the file is untracked, so it is
    absent from the `git ls-files` set a secret scan is scoped to.

    These are source-grep pins, matching this file's house style — the
    contract is a file-on-disk invariant, and building a bundle to assert it
    would cost minutes per test run.
    """

    SPEC = 'retrodb.spec'

    def _read(self, rel):
        with open(os.path.join(_REPO_ROOT, rel), encoding='utf-8') as fh:
            return fh.read()

    def _datas_sources(self):
        """Every source path in retrodb.spec's DATAS, as a path relative to
        the project root. Read from the parsed spec, so `./docs`, `docs/`,
        `PROJECT_ROOT / 'docs'` and `os.path.join('docs')` all count, not
        only the literal quoted name. A source this cannot work out fails the
        test rather than slipping through."""
        import ast
        import pathlib

        tree = ast.parse(self._read(self.SPEC))
        datas = next(
            n.value for n in ast.walk(tree)
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.List)
            and any(isinstance(t, ast.Name) and t.id == 'DATAS'
                    for t in n.targets)
        )
        root = pathlib.Path('/retrodb-root')
        sources = []
        for elt in datas.elts:
            if isinstance(elt, ast.Starred):
                continue  # computed lists: the changelog glob, sigstore files
            assert isinstance(elt, ast.Tuple) and elt.elts, ast.unparse(elt)
            try:
                # eval of the spec's own source expression only (a string or
                # PROJECT_ROOT / 'x'), with no builtins beyond a fixed set.
                value = eval(
                    compile(ast.Expression(elt.elts[0]), self.SPEC, 'eval'),
                    {'PROJECT_ROOT': root, 'Path': pathlib.Path, 'os': os},
                )
            except Exception as exc:  # noqa: BLE001
                pytest.fail(
                    f"cannot work out DATAS source {ast.unparse(elt.elts[0])}"
                    f" ({exc}) — teach this test about it"
                )
            rel = os.path.normpath(
                os.path.relpath(os.path.join(str(root), str(value)), str(root))
            )
            sources.append(rel)
        assert len(sources) > 10, "DATAS parsed to almost nothing"
        return sources

    def test_spec_does_not_bundle_docs_directory(self):
        """docs/ holds maintainer-only material and one gitignored credential.

        Nothing reads it at runtime — `app.py::help_page` renders the
        TEMPLATE `templates/help.<locale>.html`, not a file under docs/.
        A specific file under docs/ is fine; the directory itself, or a
        parent of it, is not.
        """
        offenders = [s for s in self._datas_sources() if s in ('docs', '.')]
        assert not offenders, (
            "retrodb.spec bundles the whole docs/ tree. PyInstaller's "
            "directory form has no per-file filter, so this ships "
            "docs/psn-npsso.env (a real credential) in every standalone "
            "build. Ship individual files if a doc is genuinely needed."
        )

    def test_no_datas_entry_sources_a_secret_bearing_dir(self):
        """Generalises the above: `data/` and `logs/` carry the same hazard.

        data/ holds settings.json, scraper_settings.json, psn_tokens.json,
        xbox_tokens.json and .secret_key; logs/ accumulates scraper output
        that the redactor is meant to scrub. Neither may be bundled whole.
        The spec's per-FILE data entries (changelog.yaml and the per-locale
        changelog.<locale>.yaml globs) are deliberate and are not matched
        here, because their source is a file path, not the bare directory.
        """
        sources = self._datas_sources()
        for risky in ('data', 'logs', 'database'):
            assert risky not in sources, (
                f"retrodb.spec bundles the whole {risky}/ tree — that "
                f"directory holds user or maintainer secrets. Bundle "
                f"individual files instead."
            )
        secret_names = {
            '.secret_key', 'psn_tokens.json', 'xbox_tokens.json',
            'settings.json', 'scraper_settings.json', 'psn-npsso.env',
        }
        leaked = [s for s in sources if os.path.basename(s) in secret_names
                  or s.endswith('.env')]
        assert not leaked, f"retrodb.spec bundles a secret file: {leaked}"
