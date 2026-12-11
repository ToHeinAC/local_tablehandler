# HOWTO: develop software with this template and Claude Code

Step by step, from a new repository to a merged milestone. The rules Claude follows are in
[AGENTS.md](../AGENTS.md); why the harness looks the way it does is in
[architecture.md](architecture.md#harness-design).

The short version: say what Claude can't see, give it a check to run, and let the hooks enforce the
few rules that can't have exceptions. Claude Code's defaults (Opus 5.5, medium effort, auto mode,
automatic compaction) need no tuning for most work.

The one-page version with every command is [PLAYBOOK.md](PLAYBOOK.md). Which skill does which job,
and why: [architecture.md](architecture.md#skills).

## 0. Prerequisites

- [uv](https://docs.astral.sh/uv/) (it installs Python), git, and
  [Claude Code](https://code.claude.com/docs/en/overview).
- Optional: the [GitHub CLI](https://cli.github.com/) `gh`, signed in. Claude then opens PRs and
  reads review comments without further setup.
- Recommended, once per machine: `uv tool install pyright`, then in Claude Code
  `/plugin install pyright-lsp@claude-plugins-official`. Claude then jumps to a definition instead
  of reading files to find it, and sees type errors right after each edit.

## 1. Create the project (once)

1. On GitHub, click **Use this template** (or `gh repo create <name> --template <this repo> --clone`)
   and clone the new repository.
2. Install and check the baseline:
   ```bash
   uv sync && uv run pre-commit install
   uv run pre-commit run --all-files   # must pass before you change anything
   ```
3. Set `name` and `description` in `pyproject.toml`.
4. Start `claude` in the repo and accept the trust dialog. Only then do the project's hooks and
   `allow` rules take effect. Run `/context all` once to confirm that `AGENTS.md` is loaded.
5. Ask Claude to replace the example (`src/app/core.py`, `tests/test_core.py`) once your first
   milestone defines real code; until then it keeps the gate green.

## 2. Shape the work (larger features only)

For a new product or a feature that spans several sessions, write the spec first. Let Claude
interview you instead of writing it alone:

```text
/spec <goal in one or two sentences>
```

Claude grills you in rounds: numbered questions, each with its recommended answer, so "yes" accepts
it. It argues for the smallest version that does the core job and moves the rest to **Non-goals**.
If the product has a UI, it also creates the design system (`design-system/<product>/MASTER.md`)
and lets you pick each main screen's layout from ASCII wireframes. Then it writes `PRD.md`.

- `/effort low` makes the back-and-forth faster; the interview doesn't need deep reasoning.
- Read `PRD.md` yourself before you approve it, then commit it (`/commit-git`).
- Alternative: write `PRD.md` by hand or with your own skills. The headings are the contract.

Skip this step for a bug fix or a small change. Go to [Small changes](#small-changes).

## 3. Build one milestone

1. Start clean: `/clear` (or a new `claude` session). The build begins with a fresh context and the
   written definition of done.
2. Prompt with the milestone and how to prove it:
   ```text
   Implement M1 from PRD.md. Tests first: show each new test failing, then make it pass.
   Update M1's status line when done.
   ```
   Add what Claude can't know: a preferred library, an approach you rejected, a file to copy the
   pattern from. Claude loads the `tdd` skill (one test, one minimal implementation, repeat) and
   follows the smallest-change rules in `AGENTS.md`: reuse before new code, no unrequested
   options, and a closing line on what it skipped. If you want more than the minimum, name it, or
   say `/ponytail lite` to have Claude build what you asked and only name the smaller option.
3. Watch the first minute. Press `Esc` the moment Claude drifts and redirect it.
4. For a change across many files, press `Shift+Tab` for plan mode first and approve the plan.
5. When Claude stops, the Stop hook runs the full gate if `.py` files changed. If it fails, Claude
   gets the failures back and keeps working.

Effort: the default `medium` fits scoped feature work. Use `/effort high` (or `xhigh`) for a bug in
unfamiliar code, a flaky test, or a schema change with many readers. For one hard question in
otherwise routine work, put `ultrathink` in that prompt instead.

## 4. Verify and review

1. Ask for evidence, not a claim: the commands Claude ran and their output (red, then green, then
   the gate).
2. Spec review by a reader who didn't write the code:
   ```text
   have the reviewer compare the diff against M1 in PRD.md
   ```
   The `reviewer` agent can only read. It reports correctness gaps and skips style; fix only what
   affects correctness.
3. Quality review: `/ponytail-review` reads the diff and the code around it and reports numbered
   findings (must fix, should fix, nice to have) in plain English, with a verdict and how many
   lines could go. Say `fix 1 and 3`. For risky changes add `/code-review` (a deeper bug hunt in
   fresh subagents) and `/security-review`.
4. When Claude acts on review findings, the `receiving-code-review` skill makes it check each one
   against the code first and push back on suggestions that are wrong or unneeded.
5. For anything with a UI or CLI, `/verify` has Claude run the app and look at the result. UI
   files load `.claude/rules/ui.md`, which already asks Claude to look at the changed screen.

## 5. Commit, push, merge

1. `/commit-git` creates small Conventional Commits through the gate. Only you can start it.
2. Say `push and open a PR` when you're ready. `git push` always asks for your approval.
3. CI runs the same gate on Python 3.11 and 3.14. A person approves the merge. Protect `main` on
   GitHub (require the CI check and a review), so nothing merges around the gate.
4. Next milestone: `/clear`, then step 3 again.

## Small changes

No PRD. Name the file, the symptom, and what "fixed" looks like:

```text
slugify drops digits after an umlaut ("Ä1" -> "ä"). Look at src/app/core.py, write a failing test
that reproduces it, then fix it.
```

Then step 4 (evidence; `/ponytail-review`, plus `/code-review` if the change is risky) and step 5.

A bug you can't pin down: `debug this: <symptom>` loads `diagnosing-bugs`. Claude first builds a
fast command that fails on exactly this bug, shrinks the case, ranks three to five hypotheses (shown
to you before it tests them), then fixes the cause. The failing case becomes a regression test
wherever a test can reach the bug; where none can, Claude says so and you decide.

## UI work

The first UI task creates the design system with ui-ux-pro-max (`/spec` does this for you):
palette, fonts, style and anti-patterns in `design-system/<product>/MASTER.md`. Every later UI
change reads that small file instead of searching again, so screens stay consistent and cheap to
build. Put UI code in `src/app/ui/` (or Streamlit's `streamlit_app.py` and `pages/`) so the rule in
`.claude/rules/ui.md` loads with it:

- A new screen starts with two or three ASCII wireframes to pick from.
- Native components and the stack's theme come first (Streamlit: `.streamlit/config.toml`).
- Labels, 4.5:1 contrast, keyboard access and inline errors are part of done.
- Claude runs the app and checks the screen against ui-ux-pro-max's rules for its platform.

A project without a UI pays 13 characters per session for this (the skill's name).

## Steer the session and keep cost down

| Situation | Do this |
|---|---|
| Claude heads the wrong way | `Esc`, then redirect. `/rewind` (or `Esc Esc`) rolls code and conversation back. |
| Two corrections didn't help | `/clear` and write one better prompt that includes what you learned. |
| Scope keeps growing | `/ponytail ultra`: Claude questions every part the need doesn't justify. |
| Context is long but the work isn't done | `/handoff <next focus>`, then `/clear` and paste the path it prints. |
| Switching to an unrelated task | `/clear`, so the old history isn't paid for on every turn. |
| Work spans several days | `/rename <name>` now, `claude --resume <name>` later. |
| Quick side question | `/btw <question>` adds nothing to the history. |
| Usage seems high | `/usage` shows what each skill, subagent, plugin and MCP server costs. |
| Long session, cache cold | Prefer a fresh session over `/compact` if you don't need the history. |

Checkpoints only cover edits made with Claude's file tools. Commit often; git is the real safety net.

## Parallel and unattended runs

- Parallel work: `claude -w <name>` starts a session in its own worktree. A worktree has no `.venv`
  and no `.env`; Claude runs the setup command from `AGENTS.md`, and a `.worktreeinclude` file at
  the repo root (gitignore syntax, e.g. `.env`) copies small gitignored files into each worktree.
- Long run in a session: `/goal all tests pass and the gate is green` keeps Claude going until a
  separate check confirms the condition.
- From a script: `claude -p "<task>" --permission-mode auto --max-turns 30` (add
  `--max-budget-usd`), see the [headless docs](https://code.claude.com/docs/en/headless). Don't add
  `--bare`: it skips the hooks and `AGENTS.md`, so the Stop gate wouldn't run. Before leaving a run
  alone, check: does it know what done is (PRD milestone or failing test), can it check itself
  (gate), what may it touch (`/sandbox` limits it at the OS level), what stops it, who approves the
  result.

## Extend the harness only when a gap shows up

Every addition costs tokens or maintenance. Add one only after you have seen the problem twice.

| You observe | Add |
|---|---|
| Claude rediscovers or gets a project fact wrong | One line in `AGENTS.md` (limit: 100 lines) |
| A convention applies only to part of the code | `.claude/rules/<topic>.md` with a `paths:` filter |
| A repeated procedure (release, migration, deploy) | `.claude/skills/<name>/SKILL.md`; `disable-model-invocation: true` if it has side effects |
| An upstream skill does a job better than the current one | Its path in `.claude/skills.toml`, then `uv run python scripts/sync_skills.py`; set its visibility in `skillOverrides` |
| Something must happen or never happen, no exceptions | A hook or a deny rule in `.claude/settings.json` |
| Your personal preference only | `CLAUDE.local.md` (gitignored) or `~/.claude/` |
| Repeated permission prompts in manual mode | `/fewer-permission-prompts` |

`/doctor prompt-audit` flags instructions that are outdated, contradictory or point at missing files.
Remove what no longer earns its place.

## Keep the harness current

Anthropic updates its guidance as models improve, and advice that was right last quarter can become
dead weight. When a session starts and the last review is more than 30 days old, a reminder appears.
Before you begin work in that session:

1. Run `/harness-review` (optionally with extra sources, e.g. `/harness-review <announcement URL>`).
2. Claude checks the [best practices](https://code.claude.com/docs/en/best-practices) (only if the
   page changed), the Claude Code changelog since the last reviewed version, and new releases of
   the four skill sources pinned in `.claude/skills.toml`, and evaluates the impact on each harness
   component.
3. It presents a table of proposals and asks you about each one: adopt, reject, or defer.
4. It applies only what you adopted (tests first, gate green, docs updated) and records every
   decision in [harness-review.md](harness-review.md). Then `/commit-git`.

You can run the review at any time, for example after an announcement of a new model.

## Optional add-ons

The repository vendors one skill per job from four collections. Their complete plugins are not
enabled: together they list about 40 overlapping skills and inject instructions at every session
start. Install one for yourself (user scope) when a task needs more, and check `/skill-doctor` to
see whether it pays off. A plugin next to a vendored copy lists that skill twice, as `name` and
`plugin:name`.

| Add-on | What the full plugin adds | Install |
|---|---|---|
| [superpowers](https://github.com/obra/superpowers) (MIT) | brainstorming, plans, subagent-driven development | `/plugin install superpowers@claude-plugins-official` |
| [mattpocock-skills](https://github.com/mattpocock/skills) (MIT) | spec and ticket flows, architecture, domain modeling | `/plugin install mattpocock-skills@claude-plugins-official` |
| [ponytail](https://github.com/DietrichGebert/ponytail) (MIT, needs Node) | rules injected at each start and into subagents, status line | `/plugin marketplace add DietrichGebert/ponytail`, then `/plugin install ponytail@ponytail` |
| [ui-ux-pro-max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) (MIT) | brand, banner, slides, logo and shadcn/Tailwind skills | `/plugin marketplace add nextlevelbuilder/ui-ux-pro-max-skill`, then `/plugin install ui-ux-pro-max@ui-ux-pro-max-skill` |
| [frontend-design](https://github.com/anthropics/claude-plugins-official/tree/main/plugins/frontend-design) | Anthropic's aesthetic direction for web UIs | `/plugin install frontend-design@claude-plugins-official` |
| [gsd-core](https://github.com/open-gsd/gsd-core) (MIT) | spec-driven phase loop | `/plugin marketplace add open-gsd/gsd-core`, then `/plugin install gsd-core` |
| [gstack](https://github.com/garrytan/gstack) (MIT, needs Bun) | office hours, QA, ship skills | see its README (`~/.claude/skills/gstack`, `./setup`) |
| [OpenSpec](https://github.com/Fission-AI/OpenSpec) (MIT, Node ≥ 20.19) | change proposals as specs | `npm install -g @fission-ai/openspec@latest`, then `openspec init` |

[pi](https://github.com/earendil-works/pi) is a separate coding-agent CLI, not a Claude Code add-on.
