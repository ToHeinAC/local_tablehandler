# PRD — KI-Tabellen (local_tablehandler)

> The spec Claude builds and reviews against. Keep the headings.
> Each milestone's **Status** line is the only place for progress.

## 1. Problem & goal
Tables in private documents (PDF, scans, images, Office files) are hard to reuse: copying them
by hand is slow and error-prone, and cloud converters are not allowed for private data. Solved
means: a user of the internal app suite uploads one document in a Streamlit app, the tables are
extracted on our own GPU with IBM Granite Docling V2 (2B or 500M, via the Docling library), and
the user downloads them as XLSX (tables only), Markdown and JSON (whole document). The app runs
like local_summarizer and local_translator and is listed in local_app-orchestrator.

## 2. Non-goals
- vLLM or any separate inference server; the model runs in-process via Docling (Transformers).
- Batch upload, background jobs, queues, an HTTP API or CLI.
- Storing documents or results after the session; history of past runs.
- Merging tables that span pages; editing tables in the UI.
- Automatic GPU picking (summarizer's `gpu_placement.py`), the VRAM/unload panel.
- Older models (Granite-Docling-258M, SmolDocling) and the standard TableFormer pipeline.
- Feeding results into a downstream consumer (e.g. a LangGraph agent).

## 3. Constraints
- Everything local: documents and model inference never leave the server. Model weights are
  downloaded once from Hugging Face (`ibm-granite`) into `../models/` (`MODELS_DIR`), and the
  app loads them only from there.
- Model access only through Docling presets `granite_docling_v2_2b` and `granite_docling_v2_500m`
  (VLM pipeline, inline engine). These apply to PDFs and images; DOCX, XLSX, PPTX and HTML go
  through Docling's native parsers without a model.
- Hardware: 2x RTX 4090 (24 GB) shared with the Ollama apps; GPU chosen by
  `CUDA_VISIBLE_DEVICES`, default `1`.
- Streamlit on port **8570**, `baseUrlPath="tbl"`, set in `.streamlit/config.toml`, house theme
  copied from local_translator (see `design-system/ki-tabellen/MASTER.md` override note).
- Pattern copied from local_translator: `src/app/` package, core/adapters/`ui.py` layers,
  `auth.py`, `i18n.py` (German default), `theme.py`, `usage.py`. Licenses Apache-2.0 compatible
  (Docling: MIT; Granite Docling V2: Apache-2.0).
- Privacy: uploads are written to a temp file and deleted after processing (also on error). Logs
  and the usage log never contain file names or document content.
- Tests stay offline: the Docling converter sits behind an adapter and is faked in tests;
  synthetic `DoclingDocument` fixtures from docling-core.

## 4. Milestones

### M1 — PDF to tables, end to end
- **Status:** in progress: criteria 1-7 and edge cases verified by tests/test_core.py,
  tests/test_ui.py, tests/test_converter.py (upload limit: `maxUploadSize` in config.toml, no env
  key); criterion 8 (manual GPU check) open; missing weights (empty or absent `MODELS_DIR`) show the
  model-name error, tested offline with the real VLM pipeline in tests/test_converter.py
  <!-- planned | in progress | done (verified by: <tests>) -->
- **Deliverable:** `uv run streamlit run src/app/ui.py` serves layout A on port 8570 under
  `/tbl/`: upload one PDF, click "Tabellen extrahieren", see progress, see found tables, download
  XLSX, Markdown and JSON. Model: Granite Docling V2 2B. Exit button in the sidebar stops the
  app's own process (SIGTERM to own PID).
  ```
  +-------------+------------------------------------+
  | KI-Tabellen | Dokument hochladen                 |
  | Modell      | [ Drag & drop  PDF/IMG/DOCX/XLSX ] |
  | [2B v]      | [ Tabellen extrahieren ]           |
  |             | ==========>----  Seite 12/40       |
  | Nutzer: TH  | 3 Tabellen gefunden                |
  |             | [Tabellen] [Markdown] [JSON] tabs  |
  |             |  S.2 Tab.1  (st.dataframe)         |
  | [Beenden]   | [XLSX] [Markdown] [JSON] download  |
  +-------------+------------------------------------+
  ```
- **Acceptance criteria:**
  1. Core: for a document with n tables, the XLSX export has n sheets, one per table in document
     order, named `S{page}_T{i}` (page-less tables: `T{i}`), each sheet equal to the table's
     DataFrame including the header row.
  2. Core: Markdown and JSON exports equal Docling's `export_to_markdown()` / `export_to_dict()`
     of the whole document.
  3. Core: the table summary lists for each table its page, index, row and column count, and
     caption if present.
  4. UI (AppTest, faked converter): uploading a PDF and clicking the button shows
     "3 Tabellen gefunden" and three enabled download buttons with names
     `<stem>_tabellen.xlsx`, `<stem>.md`, `<stem>.json`.
  5. The uploaded temp file no longer exists after a successful and after a failed run.
  6. The converter is created once per process and per model (`st.cache_resource`); concurrent
     runs are serialized by a lock.
  7. The exit button sends SIGTERM to `os.getpid()` (test patches `os.kill`).
  8. Manual check, recorded in the status line: a real 10+ page PDF with tables converts on the
     GPU and the XLSX opens in Excel/LibreOffice.
- **Edge cases:**
  - No tables found: MD and JSON still offered; message "Keine Tabellen gefunden"; XLSX button
    disabled.
  - Corrupt, encrypted or mislabeled file: error message naming the file type problem, no stack
    trace in the UI, temp file deleted.
  - File above `MAX_UPLOAD_MB` (default 50): rejected by Streamlit (`maxUploadSize`) before
    processing.
  - Model weights not in `MODELS_DIR`: error message naming the missing model.
  - Two tables with the same page and index cannot occur; sheet names stay ≤ 31 characters.
- **Dependencies:** `uv add docling streamlit openpyxl pandas`.

### M2 — Login, admin exit, German UI, usage counts
- **Status:** done (verified by: tests/test_ui.py, tests/test_config_auth.py, tests/test_usage.py,
  tests/test_i18n.py)
- **Deliverable:** translator's `auth.py`, `i18n.py`, `usage.py` adapted; app requires login.
- **Acceptance criteria:**
  1. Without login only the login form renders; after a valid login the main screen renders.
  2. The exit button renders only for users in `ADMIN_USERS`; confirm step (Yes/No) before
     SIGTERM.
  3. All UI strings come from `i18n.py`; German is the default, English switchable.
  4. A completed run appends one usage record (user, timestamp, model, page count, table count)
     and contains no file name or content.
  5. Every env key read in `config.py` is listed in `.env.example` (test like translator's
     `ENV_KEYS`).
- **Edge cases:** wrong password shows an error and no main screen; missing `data/users.json`
  is seeded from `SEED_PW_*` like the translator.
- **Dependencies:** M1.

### M3 — Model select box and all input formats
- **Status:** in progress: criteria 1-4 and the XLSX edge case verified by tests/test_ui.py,
  tests/test_converter.py (real offline Docling runs on DOCX/XLSX/PPTX/HTML),
  tests/test_config_auth.py; a file whose content is another format than its extension is
  rejected. Image edge case open: Docling's page count (1 per image, 1 per TIFF frame) was
  checked offline, the table pages need the VLM; check them with the M1 manual GPU run
- **Deliverable:** sidebar select box "Genau (2B)" / "Schnell (500M)", default from
  `DEFAULT_MODEL` (2B); uploader accepts PDF, PNG, JPG, TIFF, DOCX, XLSX, PPTX, HTML.
- **Acceptance criteria:**
  1. Choosing 500M builds the converter with preset `granite_docling_v2_500m`; 2B with
     `granite_docling_v2_2b` (asserted on the fake converter's options).
  2. Only the converter of the selected model stays cached; switching clears the other.
  3. For each accepted extension the converter is called with the matching Docling input format;
     DOCX/XLSX/PPTX/HTML runs show "ohne KI-Modell" in the result header.
  4. The usage record contains the model actually used; `null` for DOCX/XLSX/PPTX/HTML runs,
     which use no model.
- **Edge cases:** XLSX input with several sheets: each sheet's table is exported as its own
  table; a single image yields page 1 for all tables, a multi-page TIFF one page per frame.
- **Dependencies:** M1.

### M4 — Registered in local_app-orchestrator
- **Status:** in progress: apps.toml block, start-all.sh line and nginx blocks written in
  local_app-orchestrator (its tests/test_registry.py checks the block); the start-all.sh line
  uses `env CUDA_VISIBLE_DEVICES=1 …`, because nohup can't run a bare `VAR=1` prefix; the
  health check got `curl -m 2` so a silent process on 8570 can't hang it; the nginx block sets
  `client_max_body_size 51m` (nginx's default 1m would block uploads). Criteria 1-3 open: need
  the server and the proxy
- **Deliverable:** separate commit in `local_app-orchestrator`: `[[apps]]` block in `apps.toml`
  (`name="KI-Tabellen"`, `port=8570`, `url="https://ai.brenk.com/tbl/"`, `section="Services"`),
  line in `start-all.sh` (`local_tablehandler|8570|tbl|/tmp/tablehandler-app.log|
  CUDA_VISIBLE_DEVICES=1 uv run streamlit run src/app/ui.py --server.port 8570
  --server.headless true`), nginx `location = /tbl` redirect and `location /tbl/` block.
- **Acceptance criteria:**
  1. After `./start-all.sh`, its health check on `http://localhost:8570/tbl/` succeeds.
  2. The orchestrator shows KI-Tabellen as online.
  3. `nginx -t` passes with the new blocks.
- **Edge cases:** port 8570 already in use: `start-all.sh` reports the failed health check
  instead of hanging.
- **Dependencies:** M2 (login must exist before the app is reachable via nginx).

### M5 — Usage statistics for admins
- **Status:** done (verified by: tests/test_ui.py, tests/test_usage.py,
  tests/test_usage_stats.py, tests/test_usage_chart.py)
- **Deliverable:** local_summarizer's statistics panel adapted: `usage_stats.py` (pure),
  `usage_chart.py` (plotly), `ui_stats.py`; more usage events.
- **Acceptance criteria:**
  1. The usage log records `login_ok`, `login_failed` (empty user), `logout`, `run` (also on
     error: `status` ok/error, `duration_s`) and `download` (`format` xlsx/md/json); never a
     password, file name or content.
  2. Only users in `ADMIN_USERS` see a collapsed **Nutzungsstatistik** expander: period slider
     (all, 30 days, 7 days), metric (runs, run minutes incl. GPU wait, logins, downloads),
     split-by-user toggle, KPI tiles, stacked daily bar chart and per-user table.
  3. Without a log the expander says "Noch keine Nutzungsdaten."
- **Edge cases:** broken log lines are skipped; beyond eight users the rest share one "Andere"
  series; user colors stay fixed when the period changes.
- **Dependencies:** M2.

## 5. Open risks & assumptions
- Granite Docling V2 was released 2026-11-30; accuracy figures are self-reported by IBM.
  Revisit if table quality on our documents is poor (trigger: M1 manual check).
- VRAM shared with Ollama apps on GPU 1: the 2B model plus an Ollama model may not fit.
  Trigger to revisit: CUDA OOM in practice; then move to GPU 0 or add GPU picking.
- Synchronous processing blocks the session for long documents (≈110 pages); assumed
  acceptable for one-file-per-run use. Revisit if users hit timeouts.
- Docling's DataFrame export of merged cells is taken as-is.

## 6. Definition of done
- M1–M4 status `done` with the tests that verify them; M1 manual check recorded.
- Full gate passes (`uv run pre-commit run --all-files`, branch coverage ≥ 85 %).
- README describes setup, env keys and launch; `.env.example` lists every key.
- App reachable at `/tbl/` via the orchestrator, login required, no document data persisted.
