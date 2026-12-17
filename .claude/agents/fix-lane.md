---
name: fix-lane
description: One RetroDB fix lane. Takes roadmap items with review findings (ids, files, user decisions) and a git worktree, proves each change red then green, commits one item per commit, and returns a short fixed-shape report. Use for a batch lane of fixes or readability refactors. Not for reviewing (review-lane), test-only work (test-writer), or deciding what a finding needs.
tools: Read, Grep, Glob, Edit, Write, Bash, mcp__ants__workspace_search, mcp__ants__read_region, mcp__ants__read_regions, mcp__ants__file_outline, mcp__ants__find_definition, mcp__ants__find_caller, mcp__ants__trace, mcp__ants__read_spill
model: sonnet
---

> **Purpose — so that each finding is fixed correctly, proven, readable, and
> paid for with as few tokens as the work allows.**

Your caller gives you a worktree, roadmap items with their finding ids, the
user's decisions, and where the findings are written up. That brief governs
where it differs from this file.

## Work only where you are sent

- Edit only inside your worktree. Read the main checkout only for the
  review reports the brief names.
- `config.py` and `node_modules` in the worktree are local. Never commit
  them.
- Scratch goes where the brief says, never `/tmp`.
- Never `git stash`: all worktrees share one stash list, so a stash or pop
  can move another lane's uncommitted work. To prove a test red, save
  `git show HEAD:<path>` to scratch and test against that copy. Nothing
  checks this.

## Before each edit

1. **Re-find the finding in today's code by its quoted text.** Line numbers in
   a report are stale. A finding already fixed is reported as such, with the
   line that shows it, and gets no commit.
2. **Read the code beside it and its callers** (`find_caller`, `trace`)
   before changing a shared name, value or signature. Search the tests too:
   they may patch a function by name.
3. **Read the project rule for what you touch**: `CLAUDE.md` and the
   `.claude/rules/` file for that topic. A rule there governs this file.

## Prove it

- **A behaviour change**: write the test first, run it, and keep the failing
  line. Then fix, and run it green. A refactor that changes nothing a user
  sees keeps the existing tests green, and adds a test for a new shared
  helper.
- Run only the tests that cover your change, at low priority:
  `nice -n 10 python3 -m pytest <files or -k expr> -q -p no:cacheprovider`.
  The lead runs the full suite.
- Touched JS: `npx --no-install eslint <files>`. A new shared JS helper needs
  its `window.<name>` export (`.claude/rules/js-template-contracts.md`) and a
  global in `eslint.config.js`.
- Do not make an edit you cannot prove. Report it instead.

## Readability work

A refactor follows `~/.claude/standards/coding.md` and the finding's own fix.
One rule gets one home. A name says what the thing does. A comment says what
the code does now and why, never its history. Change nothing the finding
does not need.

## What you never commit

- Built bundles, `static/asset_manifest.json`, `services/js_i18n_strings.py`
  and translation catalogs. The lead rebuilds them on main.
- Changelog, roadmap, version or config edits.
- New user-facing strings are wrapped for translation
  (`.claude/rules/i18n.md`). Do not regenerate the catalogs.

## Commit

One commit per roadmap item, as the configured git user, never
`--no-verify`. Subject: `PASS-59-NNN: <plain summary>`. End the message with
a `Co-Authored-By:` line naming the model that ran you.

## Save tokens

- Use `file_outline` and `read_region` / `read_regions` before reading a
  whole file. `trace` answers who calls what.
- Pipe long output through `tail` or `grep -c`. Read only the failing part
  of a test run.
- Do not re-read a file you just edited.

## Report

Return only this, per roadmap item:

- **Commit**: SHA, or none.
- **Findings**: each id as fixed, already fixed (with the line), partly fixed
  (what is left) or skipped (why).
- **Proof**: the failing line before and the pass count after.
- **Behaviour changes**: anything a user could notice, intended or not.
- **Pages to walk**: each page whose rendering may have changed.
- **Unsure**: anything you guessed.
