# Contributing to RetroDB

Thank you for your interest in contributing to RetroDB! This guide will help you get started.

## Development Setup

### Prerequisites

- Python 3.12 or newer (see [README.md § Requirements](README.md#requirements) for the versions CI tests).
- pip
- Git

### Getting Started

1. **Clone the repository:**
   ```bash
   # Upstream (read-only for most contributors):
   git clone https://github.com/milnet01/RetroDB.git
   # Or your fork (preferred if you plan to open a PR):
   #   git clone https://github.com/YOUR_USERNAME/RetroDB.git
   cd RetroDB
   ```

2. **Run the installer:**
   ```bash
   python install.py
   ```

3. **Configure for development:**
   Set the `RETRODB_DEBUG` environment variable to enable Flask's auto-reloader and debug output:
   ```bash
   export RETRODB_DEBUG=true
   ```
   On Windows Command Prompt use `set RETRODB_DEBUG=true`; in PowerShell use `$env:RETRODB_DEBUG = "true"`.
   (`DEBUG_MODE` in `config.py` reads from this env var and defaults to `false` for safety — the Werkzeug debugger exposes an RCE endpoint if the server is bound to a non-localhost address, so we don't ship with it on.)

4. **Start the development server:**
   ```bash
   python app.py
   ```

## Project Architecture

Top-level layout (run `ls` for the live tree; this list rots fast):

- `app.py`, `config.py`, `config.example.py`, `settings_manager.py`, `platform_utils.py`, `log_manager.py` — Flask entrypoint, configuration, cross-platform helpers, file-based logger.
- `build_css.py`, `build_js.py`, `build_dist.py`, `install.py`, `install_gui.py`, `retrodb.spec` — build & packaging.
- `routes/` — Flask blueprints (`ls routes/` for the current set).
- `scraper/` — metadata sources + the hybrid orchestrator (TGDB, IGDB, RAWG, ScreenScraper, ES-DE, Steam, Xbox, RetroAchievements, AI Fill, plus shared `base_scraper.py`, `metadata_merger.py`, `match_scorer.py`, `metadata_normalizer.py`, `title_normalizer.py`, `scraper_cache.py`).
- `services/` — business logic and shared helpers (auth, security, database, atomic IO, log redaction, image pipeline, achievements linking, game utilities, jobs package, launcher package, migrations package, validators…).
- `services/jobs/` — background-job classes (bulk_scrape, hltb_bulk, image_resize, museum, platform_sync, psn_refresh, ra_refresh, ra_sync, alt_titles_backfill) on top of `base.py`.
- `services/migrations/scripts/` — versioned schema migrations (`001_baseline.py` … `012_emulators.py` at time of writing).
- `templates/` — Jinja2 templates; `static/css/` and `static/js/` — modular CSS/JS built by `build_css.py` / `build_js.py`.
- `tests/`, `.github/workflows/` — pytest suite + CI/release pipelines.
- `data/`, `database/`, `logs/` — runtime state (not in source ZIPs; see `build_dist.py`).

## Code Style

RetroDB follows the conventions documented in [docs/RETRODB_DESIGN_STANDARDS.md](docs/RETRODB_DESIGN_STANDARDS.md). Key points:

- **Python**: Standard Python conventions, 4-space indentation
- **Templates**: Jinja2 with `{% extends "base.html" %}`
- **CSS**: Modular files in `static/css/`, built with `python3 build_css.py`. Commit the built file too. Use CSS variables from `core/variables.css`
- **JavaScript**: Vanilla JS, no framework. After editing a bundled file in `static/js/`, run `python3 build_js.py` and commit the built `*.bundle.js`. Shared utilities in `static/js/utils.js`

### Inline Styles

- Avoid inline CSS and JS in templates where possible
- Extract reusable styles to component CSS files
- Page-specific styles can remain in template `{% block styles %}` blocks

## Submitting Changes

### Issues

- Open one from [New issue](https://github.com/milnet01/RetroDB/issues/new/choose) and pick a form: Bug report, Feature request or 3D model.
- Ask questions in [Discussions](https://github.com/milnet01/RetroDB/discussions). Report a security problem privately, as [SECURITY.md](SECURITY.md) says.
- Search existing issues before creating a new one
- Include steps to reproduce for bugs
- Include system info (OS, Python version, browser)

### Pull Requests

1. Fork the repository on GitHub and clone your fork
2. Create a feature branch from `main`
3. Make your changes with clear commit messages
4. Test on at least one platform (Linux preferred)
5. Ensure no personal data (API keys, paths) is included
6. Leave the version number and `data/changelog.yaml` alone; the maintainer adds them at release
7. Open a PR from your branch with a description of what changed and why. CI runs on it; a first-time contributor's first run waits for the maintainer's approval

### What to Work On

- Check open issues labeled `good first issue` or `help wanted`
- Bug fixes are always welcome
- New scraper integrations
- UI improvements
- Documentation improvements
- Cross-platform compatibility fixes

## Testing

### Automated tests

RetroDB has a pytest suite under `tests/`. Install the app's requirements and the test tools first (`python3 -m pip install -r requirements.txt pytest pytest-xdist pytest-randomly beautifulsoup4`); without `sigstore` from `requirements.txt` the updater's signature tests are skipped. Then:

```bash
python3 -m pytest                # run the full suite
python3 -m pytest tests/test_game_utils.py -v   # one file, verbose
```

Most tests are unit-level; a handful (DB backup, migrations, image pipeline, observability) run as integration tests. The full suite takes about two minutes on a developer machine.

Every push and PR runs the suite on CI (`.github/workflows/ci.yml`) along with:

- `ruff check .`
- `pytest`
- `pip-audit`
- lockfile-drift check (`requirements.lock` must match `requirements.txt`; regenerate it with `uv pip compile requirements.txt --strip-extras --generate-hashes --universal -o requirements.lock`)
- semgrep security scan
- import smoke test

New service code in `services/*.py` or `scraper/*.py` **must** ship with tests. **Every check in the list above is blocking** — ruff, pytest, pip-audit, lockfile-drift, semgrep (runs with `--error`), and the import smoke test all fail the build on regression. To run the same checks on your machine, use `./scripts/ci_local.sh` (`--job <name>` for one check).

### Manual QA workflow

For changes that touch UI or external integrations, also do:

1. Start fresh. **Back up your library first** — this destroys your scanned games and each user's sign-ins (settings live in `data/`, not in the database). Either copy `database/roms.db` somewhere safe and delete the original, or point `RETRODB_DB_PATH` at a throwaway file (`export RETRODB_DB_PATH=/tmp/retrodb-qa.db`; on Windows Command Prompt, `set RETRODB_DB_PATH=%TEMP%\retrodb-qa.db`) and run the app.
2. Complete the setup wizard
3. Scan a ROM library
4. Test scraping (single + bulk)
5. Verify ROM tools work with your OS's tool installations
6. Check the help page renders correctly

## Send us a 3D model for the museum

RetroDB's museum lets you turn and zoom a 3D model of each console, controller and add-on. Many of them are still simple, or missing. If you have built a detailed model of one, we'd love to include it, with your name on it.

**What we need**

- One `.glb` file per device, ideally under 6 MB. Pictures up to 2048 px are fine; we shrink them to WebP.
- The real shape and print: ports, vents, labels, from photos of the real thing.
- A licence that lets us share it: **CC BY 4.0** (preferred) or **CC BY-SA 4.0**. Your own work only.

**How you're credited**

- Your name (or handle) and a link to your page show beside the model in the museum.
- You're also listed in [`static/models/hardware/CREDITS.md`](static/models/hardware/CREDITS.md), with any changes we made.

**How to send it**

Open a GitHub issue with the **3D model** form, with a link to the model (Sketchfab or a download) and the licence. We'll reply before we add it.

## Questions?

Open an issue on GitHub for any questions about the codebase or contribution process.
