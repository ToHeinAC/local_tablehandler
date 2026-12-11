# Architecture

## Code layers

| Layer | Where | Rule |
|---|---|---|
| Core logic | `src/app/*.py` | Pure functions, fully typed, no I/O. Unit-tested directly. |
| Adapters | `src/app/<adapter>.py` (add when needed) | The only place for network, file, or database I/O. |
| Entry points | CLI / app module, UI in `src/app/ui/` (add when needed) | Wire adapters to core logic; keep them thin. UI files load [the UI rule](../.claude/rules/ui.md). |

## Quality gate flow

```
Claude edits a .py file  -> PostToolUse hook: ruff format (that file only)
Claude stops             -> Stop hook: if .py files changed, run the gate; exit 2 = keep working
git commit               -> pre-commit: the gate on staged files
push / pull request      -> CI: uv sync --locked, then the gate on all files (Python 3.11 and 3.14)
```

The gate itself is defined once, in `.pre-commit-config.yaml`; its numbers live in `pyproject.toml`.
The Stop hook and CI only call it.

## Harness design

The harness follows the [Claude Code best practices](https://code.claude.com/docs/en/best-practices):
tell Claude what it can't see, give it a check to run, enforce only the rules that can't have
exceptions. Every component encodes an assumption about what the model can't do on its own, so
each one has to keep earning its place.

| Component | Kind | Why it exists |
|---|---|---|
| `AGENTS.md` (via `CLAUDE.md`) | guidance, loaded every session | Commands, conventions, the smallest-change rules (ponytail) and gotchas not visible in the code. Capped at 100 lines by `tests/test_docs.py`. |
| `PRD.md` | spec, read on demand | Definition of done for larger work; the reviewer checks against it. Its acceptance criteria are the agreed test seams. |
| Vendored skills ([below](#skills)) | 6 listed to Claude (2 by name only), the rest typed by you | One skill per job from four collections, pinned in `.claude/skills.toml`, updated by `scripts/sync_skills.py`. `tests/test_skills.py` caps what the listing adds to every session at 1,600 characters. |
| `skillOverrides` in `settings.json` | visibility | Hides the ponytail skills from Claude's listing (you type them) and lists ui-ux-pro-max and codebase-design by name only, without editing upstream files. |
| `/spec` skill | user-invoked procedure | Composes grilling, scope cutting, the UI design system and `PRD.md` into one step. |
| `.claude/rules/ui.md` | guidance, loaded with UI files only | Design system first, wireframes before screens, native components, accessibility, look at the result. |
| Edit hook, Stop hook | enforced | Formatting and a passing gate must hold every time. |
| Deny rules | enforced | `.env` stays unread; `--no-verify` can't skip the gate. `git push` asks. |
| `/commit-git` skill | user-invoked procedure | Commit policy with side effects; Claude can't start it on its own. |
| `/harness-review` skill, reminder hook | user-invoked procedure; SessionStart hook shows a user message | Keeps the harness aligned with new guidance; decisions logged in [harness-review.md](harness-review.md). |
| `reviewer` agent | read-only subagent | Independent spec review that can't edit (`tools: Read, Grep, Glob`). |
| pre-commit, CI | enforced | The same checks, independent of Claude's own report. |

Removed when the harness was aligned with the best practices for Opus 5.5:

- **Generic coding guidelines in AGENTS.md** ("think before coding", "simplicity first"). Current
  models already behave this way; the lines cost attention in every session. The ponytail rules
  that replaced them on 2026-11-28 are different: a concrete decision order, a short never-cut list,
  and a measured effect (JetBrains: 15 % less code and 10 % lower cost on 80 paired tasks, same
  quality).
- **IMPLEMENTATION.md with a module map.** Claude reads the layout itself. Milestone status moved
  into `PRD.md`, run/verify commands into `AGENTS.md`.
- **`/documentation-update` command.** Updating affected docs is part of the definition of done in
  `AGENTS.md`; a separate procedure added no knowledge Claude lacks.
- **Custom AST test for function length.** Replaced by ruff `PLR0915` (≤ 50 statements per function).
- **Project-wide plugins** (superpowers, gsd-core, frontend-design, ui-ux-pro-max). Their workflows
  duplicate built-ins (plan mode, `/code-review`, subagents) and their skill descriptions load into
  every session of every user. Replaced on 2026-11-28 by [vendored skills](#skills); the full
  plugins remain personal opt-ins ([HOWTO](HOWTO.md#optional-add-ons)).

## Skills

The four collections overlap: together about 40 skills, three of them for test-driven development
or debugging, and two plugins that inject instructions at every session start. Plugin skills can
only be switched on or off per plugin (`skillOverrides` doesn't reach them), so the template copies
one skill per job instead and picks the best for each:

| Job | Chosen (source) | Considered | Why |
|---|---|---|---|
| Agree on what to build | `grilling`, `/grill-me` (Matt Pocock) | superpowers `brainstorming` | 330 words instead of 2,700; numbered questions with a recommended answer each, so "yes" settles them. |
| Write the spec | `/spec` (this repo) | Matt Pocock `to-spec`, superpowers `writing-plans` | `PRD.md` is the contract the reviewer and the tests use; no issue tracker needed. |
| Test first | `tdd` (Matt Pocock) | superpowers `test-driven-development` | Vertical slices and tests through public interfaces in 570 words instead of 2,800. |
| Module design | `codebase-design` (Matt Pocock), listed by name only | none | `tdd` consults it on seams and module depth; it fits the core-and-adapters layout above. |
| Hard bugs | `diagnosing-bugs` (Matt Pocock) | superpowers `systematic-debugging` | Starts with a fast failing command for this bug; it loads for reported bugs, not for every red test. |
| Minimal code | `AGENTS.md` rules, `/ponytail` levels (ponytail) | the ponytail plugin's start hooks | The core rules cost about 150 tokens per session; the plugin injects about 1,300 plus a copy into every subagent and needs Node. |
| Review | `/ponytail-review`, `/ponytail-audit` (ponytail) | Matt Pocock `code-review`, superpowers `requesting-code-review` | One plain-English report with numbered findings and a lean delta; the `reviewer` agent covers the spec, `/code-review` deep bug hunts. |
| Act on review findings | `receiving-code-review` (superpowers) | none | Verify each finding against the code and push back on unneeded ones (YAGNI), with no performative agreement. |
| UI and UX | `ui-ux-pro-max` (UI UX Pro Max) | Anthropic `frontend-design`, the plugin's brand and slides skills | A searchable local catalog of styles, palettes, font pairings and UX rules; a persisted design system keeps later screens consistent and cheap. |
| Continue later | `/handoff` (Matt Pocock) | `/compact` | A short document for a fresh session instead of a summary of the whole history. |

Vendored files stay byte-identical to upstream: the whitespace fixers skip `.claude/skills/`, ruff
skips the vendored Python, and the secret scans cover everything. Upstream's own tests and
data-validation inputs are excluded in `.claude/skills.toml`. The sync script refuses a manifest
with two skills of the same folder name, and leaves a local copy alone when its upstream path is
gone.

## Design decisions

- **One gate definition.** The pre-commit config is the only list of checks, so the Stop hook,
  commits and CI can't drift apart.
- **Tool versions come from `uv.lock`.** The local pre-commit hooks use `language: unsupported`
  (the new name for `system`) and call `uv run <tool>`, so ruff, pyright and pytest aren't pinned
  a second time.
- **The edit hook formats but never lint-fixes.** `ruff check --fix` would delete an import that
  Claude adds one edit before its first use.
- **The Stop hook is cheap and sends Claude back at most once.** It only runs when `.py` files
  changed, and the `stop_hook_active` guard stops a gate failure Claude can't fix from looping.
  Claude Code's own cap of eight continuations resets with every tool call, so it wouldn't end a
  loop in which Claude keeps editing.
- **Coverage runs only in the gate** (`pytest --cov`), not in `addopts`, so running a single test
  file never fails on the threshold.
- **Skills are vendored, not plugins.** A pinned copy runs no third-party hooks, needs no
  marketplace trust prompt or Node, works offline, and changes only through a reviewed diff. The
  price is updating by hand, which `/harness-review` checks monthly.
- **Visibility lives in `skillOverrides`, not in the skill files.** Upstream copies stay untouched,
  so a sync never undoes a local edit.

## Known limits

- `pre-commit run --all-files` checks only files git tracks. New untracked files are formatted by
  the edit hook, and pyright and pytest cover the whole project; ruff lint reaches them at commit.
- gitleaks scans staged changes, so it protects commits; CI doesn't rescan history. Contributors
  must run `uv run pre-commit install`.
- Permission rules match tool calls, not intent. `Read(.env)` also stops `cat .env`, but not a
  script that opens the file. For an OS-level limit, turn on the sandbox (`/sandbox`).
- Codex reads `AGENTS.md`, including the smallest-change rules, but not `.claude/skills/` or
  `.claude/rules/`.
- A personal skill with the same name as a vendored one (for example your own `grilling`) wins
  over the project copy.
