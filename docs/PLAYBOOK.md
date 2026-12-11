# Playbook: start a new project from this template

One page, commands only. Step by step with reasons: [HOWTO.md](HOWTO.md). Why each skill was
chosen: [architecture.md](architecture.md#skills).

## Once per machine

- Install [uv](https://docs.astral.sh/uv/), git and
  [Claude Code](https://code.claude.com/docs/en/overview); optionally `gh`, signed in.
- Recommended: `uv tool install pyright`, then `/plugin install pyright-lsp@claude-plugins-official`
  in Claude Code, so Claude jumps to definitions instead of reading files.

## Once per project

1. On GitHub, **Use this template** (or `gh repo create <name> --template <this repo> --clone`).
2. `uv sync && uv run pre-commit install && uv run pre-commit run --all-files`: must pass.
3. Set `name` and `description` in `pyproject.toml`. Protect `main` on GitHub (CI check, review).
4. Start `claude`, accept the trust dialog, and check that `/context all` lists `AGENTS.md`.
5. `/spec <what you want, in two sentences>`. Answer the question rounds; "yes" accepts the
   recommended answer. Read `PRD.md`, then `/commit-git`.

## Every milestone

1. `/clear`, then `Implement M1 from PRD.md`. Many files? Press `Shift+Tab` for plan mode first.
2. Watch the first minute; `Esc` and redirect when Claude drifts.
3. When Claude stops, the gate runs. Ask for evidence: the test red, then green, then the gate.
4. `have the reviewer compare the diff against M1 in PRD.md`, then `/ponytail-review` and reply
   `fix 1 and 3`. Risky change: add `/code-review` and `/security-review`. UI or CLI: `/verify`.
5. `/commit-git`, then `push and open a PR`. CI runs the same gate; a person merges.

## Commands by situation

| Situation | Type |
|---|---|
| A plan needs stress-testing | `/grill-me` |
| A bug you can't pin down | `debug this: <symptom>` |
| Scope keeps growing | `/ponytail ultra` |
| You want more than the minimum | say what, or `/ponytail lite` |
| Context is long, work isn't done | `/handoff <next focus>`, then `/clear` and paste the path |
| Next task is unrelated | `/clear` |
| Unfamiliar bug, flaky test, schema change | `/effort high` |
| The codebase grew messy | `/ponytail-audit` |
| Session start says the review is overdue | `/harness-review` |
| A session feels expensive | `/context all`, `/skill-doctor`, `/usage` |

No command needed: Claude loads `tdd` while building, `diagnosing-bugs` for reported bugs,
`receiving-code-review` when acting on findings, and the UI rules with `ui-ux-pro-max` for UI work.

## Projects with a UI

- `/spec` creates the design system (`design-system/<product>/MASTER.md`) and lets you pick each
  main screen's layout from ASCII wireframes.
- UI code goes in `src/app/ui/` (Streamlit: `streamlit_app.py`, `pages/`); the Streamlit theme
  goes in `.streamlit/config.toml`.
- Done means Claude ran the app and looked at the screen.

## Keep it lean

- Add a line to `AGENTS.md` only after Claude gets the same fact wrong twice.
- Change vendored skills only through `.claude/skills.toml` and `scripts/sync_skills.py`.
- Install a complete plugin only for a task that needs it ([add-ons](HOWTO.md#optional-add-ons)).
- Never `--no-verify`; never `--bare` for a run that should pass the gate.
