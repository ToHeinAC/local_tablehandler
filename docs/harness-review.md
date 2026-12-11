# Harness review log

Written by `/harness-review` ([skill](../.claude/skills/harness-review/SKILL.md)). The state lines
below are machine-read: the SessionStart hook reminds you once `last-review` is over 30 days old,
and the skill uses the hash and version to read only what changed since the last review.

## State

- last-review: 2026-11-28
- best-practices-sha256: 37be345e32beaaa7866eb84a7f2c3a91f27158ed39718a5c9abf56bde0baf2d1
- claude-code-version: 2.1.332

The pinned skill releases are in [.claude/skills.toml](../.claude/skills.toml).

## Decisions

Newest first. Rejected and deferred proposals stay listed so they aren't proposed again unchanged.

| Date | Source | Proposal | Decision | Why |
|---|---|---|---|---|
| 2026-11-28 | User request | Curated skill layer: one skill per job from superpowers, Matt Pocock's skills, ponytail and UI UX Pro Max, vendored at pinned releases, visibility in `skillOverrides`, listing capped at 1,600 characters by a test | adopted | [architecture.md](architecture.md#skills) |
| 2026-11-28 | User request | Enable the four complete plugins project-wide | rejected | About 40 overlapping skills plus start hooks: roughly 5,000 tokens per session, and third-party hook code in every session. They stay personal opt-ins |
| 2026-11-28 | User request ([ponytail](https://github.com/DietrichGebert/ponytail)) | Smallest-change rules in `AGENTS.md`, reversing the 2026-10-27 removal of generic guidelines | adopted | A concrete decision order with a measured effect (JetBrains: 15 % less code, 10 % lower cost); an installed but passive skill didn't activate in that test |
| 2026-11-28 | User request | `/spec` skill; `.claude/rules/ui.md` for UI files | adopted | One entry point for new work; the UI rules cost nothing outside UI files |
| 2026-11-28 | [Best practices](https://code.claude.com/docs/en/best-practices) | Code intelligence for typed languages (`pyright-lsp`) | adopted as a recommended per-machine step; pyright config points at `.venv` | Needs a binary on the `PATH`, so it isn't enabled for every clone |
| 2026-11-28 | Best practices | Headless runs with `--permission-mode auto` and without `--bare`; `/sandbox` for unattended runs; `/context all`; branch protection | adopted | HOWTO only |
| 2026-11-28 | [Hooks reference](https://code.claude.com/docs/en/hooks) | Explain the Stop guard correctly: Claude Code's 8-continuation cap resets with every tool call | adopted | architecture.md understated the loop risk |
| 2026-10-27 | [Best practices](https://code.claude.com/docs/en/best-practices) (Opus 5.5) | Align the harness: short AGENTS.md, gate as definition of done, hooks only for rules without exceptions, plugins opt-in | adopted | [architecture.md](architecture.md#harness-design) |
| 2026-10-27 | User request | Regular, dialog-based review of new best practices (`/harness-review`, reminder hook) | adopted | Keep the harness current without loading anything into normal sessions |
