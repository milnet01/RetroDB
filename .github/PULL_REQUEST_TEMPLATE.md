<!--
Thanks for the PR! A short, well-framed description gets it merged faster.
Match the project's commit-message contract:
  - title is a single line, imperative voice, ~70 chars max
  - body explains the WHY first, then the WHAT
-->

## What

<!--
1–3 sentences. What does this change actually do? Skip restating the
title; the diff covers the WHAT in detail.
-->

## Why

<!--
The motivation: what bug, what feature request, what user pain. If
this fixes an issue, link it (`Fixes #123`).
-->

## How

<!--
Outline of the approach, only when it's not obvious from the diff.
Mention any non-obvious trade-offs or things you considered and
rejected. Skip otherwise.
-->

## Checklist

<!-- Tick what applies. Leave the version number and data/changelog.yaml
alone: the maintainer adds them at release. -->

- [ ] **Tests pass** (`python3 -m pytest`); new code in `services/` or `scraper/` has tests
- [ ] **CSS rebuilt** (`python3 build_css.py`) — if any `static/css/**.css` changed
- [ ] **JS rebuilt** (`python3 build_js.py`) — if any bundled `static/js/*.js` changed
- [ ] **New on-screen text wrapped for translation** — see `docs/specs/i18n.md`
- [ ] **Lockfiles regenerated** — if `requirements.txt` changed (command in `docs/DEPENDENCY_POLICY.md`)
- [ ] **No API keys, passwords or personal paths** in the change

## Verification

<!--
What did you actually test? Be concrete — "ran pytest" vs "walked the
edit-game flow at desktop + mobile, confirmed the new field saves and
re-renders after a reload, dev-tools console clean". UI changes should
state what was clicked and what was observed.
-->

## Screenshots (UI changes only)

<!--
Before / after if the visual changed. Drag-and-drop into the PR body.
-->
