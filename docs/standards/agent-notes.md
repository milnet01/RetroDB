# Agent notes

Project rules for the shared agents in `~/.claude/agents/`. Each agent reads
only its own section.

## fixer

- `config.py` and `node_modules` in a worktree are local. Never commit them.
- Before touching a topic, read its `.claude/rules/` file (`CLAUDE.md` lists
  them). A rule there governs.
- Run the covering tests as
  `nice -n 10 python3 -m pytest <files or -k expr> -q -p no:cacheprovider`.
- Touched JS: run `npx --no-install eslint <files>`. A new shared JS helper
  needs its `window.<name>` export (`.claude/rules/js-template-contracts.md`)
  and a readonly global in `eslint.config.js`.
- Never commit built bundles, `static/asset_manifest.json`,
  `services/js_i18n_strings.py` or translation catalogs; the lead rebuilds
  them on main. Wrap new user-facing strings for translation
  (`.claude/rules/i18n.md`) without regenerating catalogs.
- Commit subject: `PASS-59-NNN: <plain summary>`.
- Add one field to the report: **Pages to walk**, each page whose rendering
  may have changed.
