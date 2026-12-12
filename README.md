# KI-Tabellen (local_tablehandler)

Streamlit app that extracts tables from a private document on our own GPU with IBM Granite Docling
V2 (via the [Docling](https://github.com/docling-project/docling) library) and offers them as XLSX
(one sheet per table), plus the whole document as Markdown and JSON. Nothing leaves the server;
the upload is written to a temp file and deleted after processing. Spec and milestone status:
[PRD.md](PRD.md).

Status: M1 (PDF to tables), M2 (login, admin exit, German/English UI, usage log) and M3 (model
choice 2B/500M, PDF, images, DOCX, XLSX, PPTX and HTML input) and M5 (usage statistics for
admins).

## Setup

Requirements: [uv](https://docs.astral.sh/uv/), git, an NVIDIA GPU with CUDA.

1. `uv sync && uv run pre-commit install`
2. `cp .env.example .env` and set at least one `SEED_PW_*` password: on the first start the
   accounts are hashed into `data/users.json` (delete that file to re-seed).
3. Once per server: download the model weights (`ibm-granite`, presets `granite_docling_v2_2b`
   and `granite_docling_v2_500m`) into `../models/` (or `MODELS_DIR`):
   `uv run docling-tools models download -o ../models granite_docling_v2_2b granite_docling_v2_500m`.
   The app loads them only from there and never downloads; a missing model is shown as an error
   naming it. It also sets `USE_HUB_KERNELS=NO` (unless set), so transformers doesn't fetch GPU
   kernels from the Hub either: the app needs no network at all.

## Run

```bash
CUDA_VISIBLE_DEVICES=1 uv run streamlit run src/app/ui.py
```

Open <http://localhost:8570/tbl/>. Port, path (`baseUrlPath = "tbl"`), upload limit (50 MB) and
the house theme are set in [.streamlit/config.toml](.streamlit/config.toml). Sign in first. For
users in `ADMIN_USERS` the sidebar shows **App beenden**; after a Yes/No confirm it stops the
app's own process (SIGTERM to its PID). The sidebar also switches the UI between German and
English.

`data/usage.jsonl` gets one line per sign-in (failed ones without the typed name), sign-out, run (time, user,
model or `null` for runs without a model, page and table count, `status` ok/error,
`duration_s`) and download (`format`); no password, file name or content. Admins see a
collapsed **Nutzungsstatistik** expander above the upload: period, metric (runs, run minutes
incl. GPU wait, logins, downloads), split by user, KPI tiles, a daily bar chart and a per-user table.

Use: pick the model in the sidebar (**Genau (2B)** or **Schnell (500M)**), upload one PDF, image
(PNG, JPG, TIFF), DOCX, XLSX, PPTX or HTML file, click **Tabellen extrahieren**, watch the page
progress, check the tables in the tabs, download `<name>_tabellen.xlsx`, `<name>.md` or
`<name>.json`. Only PDFs and images use the model; DOCX, XLSX, PPTX and HTML are read by Docling's
own parsers ("ohne KI-Modell" in the result). Sheets are named `S{page}_T{i}` (table *i* on page
*page*; for XLSX input each sheet is a page). Without tables the XLSX download is disabled. A file
whose content doesn't match its extension is rejected.

## Environment

| Key | Default | Meaning |
|---|---|---|
| `CUDA_VISIBLE_DEVICES` | `1` (set by the app if unset) | GPU the model runs on |
| `SEED_PW_HEIN`, `SEED_PW_GAST`, `SEED_PW_BRENK` | none | First-start passwords for the accounts |
| `ADMIN_USERS` | `T. Hein` | Comma-separated users who see the exit button |
| `DATA_DIR` | `<repo>/data` | Folder for `users.json` and `usage.jsonl` |
| `DEFAULT_MODEL` | `2b` | Preselected model: `2b` or `500m` |
| `MODELS_DIR` | `<repo>/../models` | Folder with the downloaded model weights |

Keys go in `.env` (see [.env.example](.env.example)).

## Layout

```
src/app/core.py       pure logic: table summary, XLSX/Markdown/JSON exports
src/app/converter.py  Docling adapter: accepted formats, converter per model, lock, error keys
src/app/config.py     env keys (pure);  i18n.py  German/English UI strings (pure)
src/app/auth.py       user store adapter (bcrypt hashes in data/users.json)
src/app/usage.py      usage log adapter (data/usage.jsonl)
src/app/usage_stats.py  pure aggregation of the usage log; usage_chart.py  plotly bar chart
src/app/ui_stats.py   admin-only Nutzungsstatistik panel
src/app/ui.py         Streamlit screen (layout A in PRD.md)
.streamlit/config.toml  port 8570, /tbl, upload limit, theme
tests/                offline pytest suite; Docling is faked, documents are synthetic
design-system/        design system (house theme override)
examples/             sample documents for manual checks (sources: THIRD_PARTY_NOTICES.md)
```

## Development

Built from the claude-dev-schema template: spec-first milestones in [PRD.md](PRD.md), one quality
gate (`uv run pre-commit run --all-files`), usage in [docs/PLAYBOOK.md](docs/PLAYBOOK.md) and
[docs/HOWTO.md](docs/HOWTO.md), code layers in [docs/architecture.md](docs/architecture.md).

### Where each rule is enforced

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

### Skills, agents and add-ons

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
