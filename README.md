# RetroDB

**Retro Gaming ROM Library Manager** - A web-based application for organizing, scraping metadata, and managing your retro game ROM collection.

> **4.0 is the last big web version of RetroDB.** New versions will be a desktop app for Windows, Linux and macOS, and an Android app, and will open your existing library. The web version stays available and still gets bug fixes, and now and then a new feature.

> **Status:** Solo-developed; releases on a best-effort cadence. See [`SECURITY.md`](SECURITY.md) for the security disclosure policy and [`CONTRIBUTING.md`](CONTRIBUTING.md) for the developer setup. Bug reports, ideas and pull requests are welcome: [open an issue](https://github.com/milnet01/RetroDB/issues/new/choose) or send a pull request from your fork.

## Features

### Library & Metadata
- **Multi-System Library** - Consoles and computers from the Atari 2600 to the PS5, with one card per game across regional versions
- **Hybrid Metadata Scraping** - Combines data from TheGamesDB, IGDB, RAWG, ScreenScraper, and ES-DE gamelists; Steam imports also fill from the Steam store *(requires your own login/API key per source — see [API Keys](#api-keys))*
- **AI Fill** - Intelligent metadata gap-filling using Gemini, OpenAI, or Claude *(requires your own AI provider API key, which is paid/usage-billed — see [API Keys](#api-keys))*
- **Multi-Rating System** - 9 international age rating systems (ESRB, PEGI, CERO, USK, ACB, FPB, GRAC, ClassInd, CADPA) with cross-mapping
- **Bulk Operations** - Bulk scraping, bulk editing, bulk AI Fill, compare games, and queue management with job recovery
- **Rich Game Pages** - Game logos, a turnable 3D box (with import of a box saved by Slipcase, a separate box-building tool), manuals that turn like a book, release dates per region, and RPCS3 compatibility for PS3 games

### Achievements & Trophies
- **RetroAchievements Integration** - Track achievement progress across retro games
- **Steam Achievements** - Import Steam library and track achievement progress
- **Xbox Achievements** - Import Xbox library and track gamerscore
- **PS3/PSN Trophy Tracking** - RPCS3 local trophies and PSN API trophy sync

### Playing
- **Play Button** - Start a game from RetroDB with RetroArch or a standalone emulator (DuckStation, PCSX2, RPCS3 and others)
- **Built-in Player** - Download RetroDB's own RetroArch from inside the app; cores download when a game needs them
- **Emulator Setup** - Point RetroDB at your emulators and choose one per system
- **Cheats** - Download cheat packs or import your own for RetroArch, DuckStation and PCSX2

### Organization
- **Collections** - Tags, named lists with drag-and-drop ordering, and a wishlist that scrapes itself
- **Bonus Discs and Multi-Disc Games** - Link bonus discs to their game; build `.m3u` playlists for multi-disc games
- **Collector Trophies** - Gamification system with milestone-based trophy unlocks
- **Game Imports** - Import from CLZ Games (PDF), Steam, Xbox, and PlayStation Network

### Tools & Analytics
- **ROM Tools** - Archive scanner, CHD converter/verifier, duplicate finder, multi-disc organizer, MAME Names
- **ROM Reports** - Naming validation and standards compliance checking
- **Analytics Dashboard** - Charts, export (PNG/CSV), and leaderboards
- **Image Standardization** - AI upscaling (Real-ESRGAN) and Lanczos downscaling; Screenshot Review and duplicate screenshot finder
- **Museum** - Interactive gaming system encyclopedia with AI-generated content

### UI & System
- **Themes** - Cyberpunk, Matrix, Amber, Ocean, Cathedral (`christian` internal key), Blade Runner, and Elite (vector starfield) with animated canvas effects, plus still themes in the colours of eras and games: Arcade Cabinet, Pocket LCD, 16-bit Sunset, Vector Display, Pac-Man, Castlevania, Metroid, The Legend of Zelda, Super Mario Bros., Sonic the Hedgehog, Doom, Wipeout, Crash Bandicoot, Spyro the Dragon, Final Fantasy VII, Halo, Gears of War, Forza Horizon and Fable
- **Languages** - The interface, help manual and changelog are translated; pick your language in Settings
- **Multi-User Support** - Role-based access control (admin, editor, player, viewer); a player can view and launch games
- **Play Times** - Playtime estimates from IGDB and RAWG, or typed in by hand, beside your own Steam play time
- **Search Anywhere** - Find any game or console from every page
- **Self-Updater** - An admin installs a new version from Settings; RetroDB backs up the database first and rolls back if the update fails
- **Phone and Tablet Layout** - The pages fit a small screen
- **Log Viewer** - Unified log browser across all categories
- **Genre Normalization** - Automatic normalization with custom rules

> **Heads up:** The metadata scrapers, AI Fill, Museum AI content, and the
> achievement/trophy integrations (RetroAchievements, Steam, Xbox, PSN) each
> need the relevant account login or API key before they'll work. RetroDB runs
> fine without them, but those specific features stay inactive until you supply
> credentials — see [API Keys](#api-keys) below for where to get each one. Most
> are free; the AI providers are paid (billed by usage).

## Quick Start

> **End users:** each [release on GitHub](https://github.com/milnet01/RetroDB/releases) offers two downloads per platform (Linux, macOS, Windows). A **Standalone** zip needs no Python: unzip it and run `start.sh`, `start.command` or `start.bat`. The plain zip runs from source and needs the steps below. **Developers:** `git clone` the repo and see [CONTRIBUTING.md](CONTRIBUTING.md) for the dev setup instead.

### 1. Extract

Extract the RetroDB ZIP to a directory of your choice.

### 2. Install

Open a terminal in the extracted folder (Command Prompt on Windows) and run:

```bash
python install.py
```

If `python` is not found on Linux or macOS, use `python3 install.py`. This installs Python dependencies, creates config files from templates, and sets up required directories. On Linux, `./setup.sh` runs the same install in a graphical installer.

### 3. Launch

```bash
# Linux/macOS
./start.sh

# Windows
start.bat

# Or directly
python app.py
```

Open your browser to `http://localhost:5000` and follow the setup wizard. Sign in with the first account described in [Signing in the first time](#signing-in-the-first-time). The wizard asks for your ROM folder: keep your ROMs in one folder per system, as the in-app **Help** (Getting Started) describes.

## Requirements

- **Python** 3.12 or higher (CI tests on 3.12 and 3.13)
- **pip** (Python package manager)
- **Web Browser** (Chrome, Firefox, Safari, Edge)

### Optional Tools (for ROM Tools features)

- **unzip** - ZIP archive extraction
- **7-Zip** (`p7zip-full`) - 7z archive extraction
- **unrar** - RAR archive support
- **chdman** (`mame-tools`) - CHD conversion and verification

The names in brackets are the Debian and Ubuntu packages. On macOS, run `brew install p7zip unrar rom-tools`. On Windows, install 7-Zip, WinRAR and MAME (MAME includes chdman). RetroDB looks the tools up by name on your `PATH`, so a tool must be callable from a terminal.

## Configuration

RetroDB keeps its settings in three places:

- **`data/settings.json`** - Paths and preferences changed via the web UI.
- **`data/scraper_settings.json`** - The install-wide scraper and AI keys entered under **Settings**.
- **The database** - Each user's own sign-ins (PlayStation, Xbox, RetroAchievements).

**`config.py`** holds server defaults and is created from `config.example.py` during install. You rarely need to edit it.

Most settings can be configured through the web interface at **Settings** or during the first-run **Setup Wizard**.

### API Keys

The metadata scrapers and AI services do **not** work out of the box — each one
needs its own account login or API key, which you create on that provider's
site. RetroDB itself is free and runs without any of them; the related feature
simply stays inactive until you add the credential. Most keys below are free to
obtain, but a few are **paid / usage-billed** — the AI providers (OpenAI,
Anthropic Claude, and Gemini beyond its free tier) charge per request, so you
pay them directly for what you use. Check each provider's current pricing before
enabling it.

| Service | Signup URL | Used For | Cost |
|---|---|---|---|
| TheGamesDB | https://api.thegamesdb.net/key.php | Metadata & boxart | Free |
| IGDB (Twitch) | https://dev.twitch.tv/console | Metadata | Free |
| RAWG.io | https://rawg.io/apidocs | Metadata | Free |
| ScreenScraper | https://www.screenscraper.fr | Metadata, 3D boxart, videos | Free account |
| RetroAchievements | https://retroachievements.org/controlpanel.php | Achievement tracking | Free account |
| Steam Web API | https://steamcommunity.com/dev/apikey | Steam import & achievements | Free |
| PlayStation | https://ca.account.sony.com/api/v1/ssocookie | Trophy sync (an NPSSO sign-in token, per user; sign in to PlayStation in the same browser first, open the link, then copy the `npsso` value into **Settings → Account → My Profile**) | Free account |
| Xbox | https://xbl.io | Xbox import & achievements (an OpenXBL API key, per user) | Free (150 requests an hour) |
| Google Gemini | https://aistudio.google.com/apikey | AI Fill & Museum | Free tier + paid |
| OpenAI | https://platform.openai.com/api-keys | AI Fill & Museum | Paid (usage-billed) |
| Anthropic Claude | https://console.anthropic.com/ | AI Fill & Museum | Paid (usage-billed) |

## Platform Support

RetroDB runs on **Linux**, **Windows**, and **macOS**. Platform-specific launchers are included:

| Platform | Launcher | Notes |
|---|---|---|
| Linux | `start.sh` | Tested on Ubuntu, Fedora, Arch |
| Windows | `start.bat` | Windows 10/11 |
| macOS | `start.command` | Double-clickable from Finder |

## Deployment

RetroDB is built for a trusted home network. The server listens on every
network interface, so other devices in your home can open the Network address
the start script prints. Do not expose it to the internet directly; if you
need access from outside your home, put it behind a reverse proxy as described
in [`docs/PROXY-DEPLOY.md`](docs/PROXY-DEPLOY.md). The full threat model is
[`docs/decisions/0001-threat-model.md`](docs/decisions/0001-threat-model.md).

## Updating

An admin can update from **Settings**: RetroDB downloads the new version, checks it, backs up the database, installs it, restarts, and rolls back if anything fails.

To update by hand instead:

1. Stop RetroDB, then back up your install. Three things to copy:
   - `database/` — the live SQLite DB lives here (`database/roms.db`).
   - `data/` — settings and your own files (`settings.json`, `scraper_settings.json`, `rom_tools_config.json`, `standalone_settings.json`, `.secret_key`, `cheats/`, `player/`).
   - `config.py` — at the project root; copy it separately.
2. Extract the new version over the existing installation
3. Run `python install.py` to install any new dependencies. A **Standalone** copy has no Python to update, so skip this step
4. Your database and settings will be preserved

## Troubleshooting

Problems with installing and starting RetroDB. For problems inside the app, open **Help** in RetroDB: its Troubleshooting section covers each feature.

### "Python not found" or "Python 3.12+ required"

Install Python 3.12 or newer from [python.org](https://www.python.org/downloads/). On Windows, tick the installer's box that adds Python to PATH. On macOS, `brew install python3` also works. On Linux, use your package manager. Check the version with `python3 --version` (`python --version` on Windows), then run the install again. The **Standalone** download needs no Python at all.

### "ERROR: pip is not available"

The installer prints the command that installs pip on your system. Run it, then run `python install.py` again.

### "Installation completed with errors"

Read the red `ERROR` lines above that message: they name what failed. Check the internet connection, then run `python install.py` again; it keeps your config files. On Debian or Ubuntu, a pip "externally-managed-environment" refusal is retried by the installer itself.

### "ERROR: Port 5000 is already in use"

Another program uses port 5000. The message shows how to find and stop it. Or start RetroDB on another port (`RETRODB_PORT` does the same; `PORT` wins if both are set):

```bash
# Linux/macOS
PORT=5001 ./start.sh

# Windows (in the same Command Prompt)
set PORT=5001
start.bat
```

Then open `http://localhost:5001`. Start RetroDB the same way each time to keep that port.

### The browser does not open

The start scripts open the browser by themselves; `python app.py` does not. Open the **Local** address the terminal prints, usually `http://localhost:5000`.

### Signing in the first time

On the first start, the setup wizard asks for the admin account's name and password; sign in with those. If the wizard was never finished, the account is `admin` with the password `admin`, and RetroDB asks you to choose a new password straight away.

### Other devices cannot reach RetroDB

Open the **Network** address the terminal prints, such as `http://192.168.1.20:5000`, not `localhost`. If it shows `127.0.0.1`, RetroDB could not find the computer's network address; use the address your computer's network settings show. A firewall on the computer running RetroDB may also need to allow the port. `RETRODB_HOST` is an optional environment variable that picks the address RetroDB listens on; it is normally not set, and then RetroDB listens on every network address. If you set it to `127.0.0.1`, RetroDB answers only on its own computer.

### "Permission denied" when running `./start.sh`

Unzipping can drop the permission to run a script. Run `chmod +x start.sh`, or start it with `bash start.sh`.

### "ERROR: the 'retrodb' binary is missing"

The **Standalone** folder is incomplete. Extract the zip again and keep the folder as it is.

### Where to find the logs

The `logs/` folder in the RetroDB folder holds the log files. In the app, admins can read them in **Log Viewer**. Old scrape logs can hold your scraper user name and password, so check a log before you share it.

## Support development

[![Sponsor on GitHub](https://img.shields.io/github/sponsors/milnet01?label=Sponsor&logo=github&color=ea4aaa)](https://github.com/sponsors/milnet01)
[![Support on Patreon](https://img.shields.io/badge/Patreon-Support-f96854?logo=patreon&logoColor=white)](https://www.patreon.com/c/AntsProjectsHub)

RetroDB is free and open source, and every release is free to download.
If it saves you time, you can support its development. Donations fund
RetroDB itself: they buy no features, no early access and no downloads.
They do not pay for the emulators or cores RetroDB can launch. Those
belong to their own authors and are covered by their own licences.

- **GitHub Sponsors:** [github.com/sponsors/milnet01](https://github.com/sponsors/milnet01)
- **Patreon:** [patreon.com/c/AntsProjectsHub](https://www.patreon.com/c/AntsProjectsHub)

## License

RetroDB is released under the [MIT License](LICENSE).

## Legal

System logos and platform names are trademarks of their respective owners. RetroDB is not affiliated with any console manufacturer or game publisher. See [LEGAL.md](LEGAL.md) for full details.

RetroDB does not distribute or host ROM files.

## Credits

- Built with [Flask](https://flask.palletsprojects.com/) and [Waitress](https://docs.pylonsproject.org/projects/waitress/)
- Metadata from [TheGamesDB](https://thegamesdb.net/), [IGDB](https://www.igdb.com/), [RAWG](https://rawg.io/), [ScreenScraper](https://www.screenscraper.fr/)
- Achievement data from [RetroAchievements](https://retroachievements.org/), [Steam](https://store.steampowered.com/), [Xbox](https://www.xbox.com/)
- Trophy data from [PlayStation Network](https://www.playstation.com/) and [RPCS3](https://rpcs3.net/)
- AI metadata via [Google Gemini](https://ai.google.dev/), [OpenAI](https://openai.com/), [Anthropic Claude](https://www.anthropic.com/)
- Playtime data from [IGDB](https://www.igdb.com/) and [RAWG](https://rawg.io/)
- Image upscaling via [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) (ONNX Runtime)
