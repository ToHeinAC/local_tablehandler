# claude-dev-schema

A GitHub template for Python projects built with Claude Code. It follows the
[Claude Code best practices](https://code.claude.com/docs/en/best-practices): a short instruction
file with only what Claude can't see in the code, one executable quality gate as the definition of
done, and hooks only for the rules that can't have exceptions. Everything else is left to Claude
Code's defaults.

## What a new project gets

- **A spec-first loop.** `/spec` interviews you and writes `PRD.md` with testable milestones.
  Claude builds one milestone per session, test first, and a read-only reviewer checks the result.
- **One quality gate** (ruff, pyright strict, pytest with 85 % branch coverage, secret scan) that
  runs when Claude stops, on every commit and in CI.
- **One skill per job** from superpowers, Matt Pocock's skills, ponytail and UI UX Pro Max,
  pinned to releases and capped at about 200 tokens per session.
- **Small code by default:** reuse before new code, nothing nobody asked for (ponytail rules).
- **Clean UI** for apps with an interface: one design system, wireframes before screens, and
  accessibility as part of done.
- **A harness that stays current:** `/harness-review` checks Anthropic's guidance and the skill
  releases every month.

**Start here: [docs/PLAYBOOK.md](docs/PLAYBOOK.md) (one page). Step by step with reasons:
[docs/HOWTO.md](docs/HOWTO.md).**

## Quickstart

1. On GitHub, click **Use this template**, then clone your new repository.
2. `uv sync && uv run pre-commit install`
3. `uv run pre-commit run --all-files` must pass.
4. Set `name` and `description` in `pyproject.toml`, then start `claude` in the repo.

Requirements: [uv](https://docs.astral.sh/uv/), git and Claude Code. uv installs Python itself.

## Layout

```
AGENTS.md            facts and rules for AI coding tools (Claude Code via CLAUDE.md, Codex natively)
CLAUDE.md            imports AGENTS.md
PRD.md               spec template: goals, non-goals, milestones with status and acceptance criteria
docs/PLAYBOOK.md     one-page usage playbook: every command, in order
docs/HOWTO.md        step-by-step workflow with reasons
docs/architecture.md code layers, gate flow, harness design decisions
docs/harness-review.md review state and decision log of /harness-review
src/app/             code (the slugify example is a placeholder); UI goes in src/app/ui/
tests/               pytest suite (offline), the docs checks and the skill checks
scripts/sync_skills.py           copies the vendored skills from upstream at the pinned refs
.claude/settings.json            shared permissions, hooks and skill visibility (skillOverrides)
.claude/hooks/                   format-on-edit, Stop-gate and review-reminder scripts (tested)
.claude/skills.toml              vendored skills: upstream repo, pinned commit, paths
.claude/skills/                  this repo's skills (spec, commit-git, harness-review) and the vendored ones
.claude/rules/ui.md              UI rules, loaded only when Claude touches UI files
.claude/agents/reviewer.md       read-only reviewer that checks a diff against PRD.md
.pre-commit-config.yaml          the quality gate
.github/workflows/ci.yml         runs the gate on Python 3.11 and 3.14
```

## Where each rule is enforced

| Rule | Edit hook | Stop hook | Commit | CI |
|---|---|---|---|---|
| Formatting (ruff) | yes | yes | yes | yes |
| Lint, complexity ≤ 10, ≤ 50 statements per function (ruff); types (pyright, strict in `src/`) | | yes | yes | yes |
| Tests, branch coverage ≥ 85 %, suite ≤ 60 s | | yes | yes | yes |
| Doc size limits (AGENTS.md ≤ 100 lines), no broken local links | | yes | yes | yes |
| Skill listing ≤ 1,600 characters, vendored skills present, rules path-scoped | | yes | yes | yes |
| No `.env` files, no private keys | | yes | yes | yes |
| Secret scan of staged changes (gitleaks) | | | yes | |

The Stop hook runs only when `.py` files changed. Permission rules add: Claude can't read `.env`,
can't pass `--no-verify`, and asks before `git push`. The numbers live in `pyproject.toml`. Process
rules (tests first, docs in the same change) are in [AGENTS.md](AGENTS.md) and are checked in review.
Details: [docs/architecture.md](docs/architecture.md).

## Skills, agents and add-ons

One skill per job, vendored from four collections at pinned releases
([why these](docs/architecture.md#skills), [how to use them](docs/PLAYBOOK.md#commands-by-situation)).
Together they add under 800 characters (about 200 tokens) to every session; the rest loads only
when used.

- [Matt Pocock's skills](https://github.com/mattpocock/skills): `grilling` and `/grill-me` (agree
  on what to build), `tdd` with `codebase-design` (seams, deep modules), `diagnosing-bugs`,
  `/handoff`.
- [ponytail](https://github.com/DietrichGebert/ponytail): the smallest-change rules in `AGENTS.md`,
  `/ponytail [lite|full|ultra]`, `/ponytail-review` (review with a lean delta), `/ponytail-audit`.
- [superpowers](https://github.com/obra/superpowers): `receiving-code-review` (check each finding
  before acting on it).
- [UI UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill): `ui-ux-pro-max` (design
  system, styles, palettes, fonts, UX rules), loaded with UI files through `.claude/rules/ui.md`.
- This repo: `/spec` (idea to `PRD.md`), `/commit-git` (small commits through the gate, only you
  start it), `/harness-review` (checks Anthropic's guidance and the pinned skill releases, decides
  changes with you; a reminder appears after 30 days), and the read-only `reviewer` agent
  (`have the reviewer compare the diff against M1 in PRD.md`).
- Claude Code built-ins: `/code-review`, `/security-review`, `/verify`, `/simplify`, `/init`,
  `/doctor`, `/skill-doctor`.
- The complete plugins and other frameworks (gsd-core, gstack, OpenSpec) are personal opt-ins:
  [HOWTO: Optional add-ons](docs/HOWTO.md#optional-add-ons).

## Credits and license

Apache-2.0, see [LICENSE](LICENSE). Third-party material: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
