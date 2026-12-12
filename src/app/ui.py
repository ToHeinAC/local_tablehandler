"""KI-Tabellen: upload one document, extract its tables with Docling, download the results.

Every user-facing string comes from ``i18n`` (German default, English via the sidebar toggle).
"""

import logging
import os
import signal
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import nullcontext
from pathlib import Path
from typing import Any

import streamlit as st
from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter
from dotenv import load_dotenv
from streamlit.runtime.uploaded_file_manager import UploadedFile

from app import auth, converter, core, usage
from app.config import MODELS, Config, load_config
from app.i18n import DEFAULT_LANG, LANGUAGES, t
from app.ui_stats import stats_panel

_MODEL_KEYS = {preset: key for key, preset in MODELS.items()}  # preset -> "2b" / "500m"
_logger = logging.getLogger(__name__)


@st.cache_resource(show_spinner=False, max_entries=1)  # switching models drops the other one
def _converter(model: str) -> DocumentConverter:
    return converter.build_converter(model)


def _state() -> Any:
    return st.session_state


def _log(cfg: Config, event: str, **fields: Any) -> None:
    """Append one event for the signed-in user to ``data/usage.jsonl`` (see usage.py)."""
    usage.log_event(cfg.data_dir, event, _state().get("user", ""), **fields)


def _language_toggle(container: Any) -> None:
    other = next(code for code in LANGUAGES if code != _state()["ui_lang"])
    if container.button(LANGUAGES[other], key="lang"):
        _state()["ui_lang"] = other
        st.rerun()


def _login_gate(cfg: Config, lang: str) -> None:
    """Show the sign-in form and stop the script until a user is signed in."""
    if _state().get("user"):
        return
    try:
        auth.ensure_seeded(cfg.data_dir, os.environ)
    except RuntimeError:
        st.error(t("seed_missing", lang, vars=" / ".join(auth.SEED_USERS.values())))
        st.stop()
    _left, mid, _right = st.columns([1, 1.4, 1])
    with mid:
        st.markdown(f"## {t('app_title', lang)}")
        st.caption(t("sign_in_hint", lang))
        with st.form("login_form"):
            username = st.text_input(t("username", lang), key="username")
            password = st.text_input(t("password", lang), type="password", key="password")
            submitted = st.form_submit_button(t("sign_in", lang), type="primary", key="login")
        if submitted and auth.verify(cfg.data_dir, username, password):
            _state()["user"] = username
            _log(cfg, "login_ok")
            st.rerun()
        elif submitted:
            usage.log_event(cfg.data_dir, "login_failed", "")  # the typed name may be a password
            st.error(t("bad_credentials", lang))
        _language_toggle(mid)
    st.stop()


def _exit_control(lang: str) -> None:
    """Admin-only exit with a Yes/No confirm step; Yes stops this app's own process."""
    if not _state().get("confirm_exit"):
        if st.sidebar.button(t("exit", lang), key="exit", help=t("exit_help", lang)):
            _state()["confirm_exit"] = True
            st.rerun()
        return
    st.sidebar.warning(t("exit_confirm", lang))
    yes, no = st.sidebar.columns(2)
    if yes.button(t("yes", lang), key="exit_yes", type="primary"):
        os.kill(os.getpid(), signal.SIGTERM)
    if no.button(t("no", lang), key="exit_no"):
        _state()["confirm_exit"] = False
        st.rerun()


def _sidebar(cfg: Config, lang: str) -> str:
    """Render the sidebar; return the selected model preset."""
    st.sidebar.header(t("app_title", lang))
    options = list(MODELS.values())
    # One widget per language: Streamlit doesn't resend an unchanged value, so a shared widget
    # would keep showing the old language's label. The choice itself lives in "chosen_model".
    model: str = st.sidebar.selectbox(
        t("model", lang),
        options,
        index=options.index(_state().get("chosen_model", cfg.default_model)),
        format_func=lambda preset: t(f"model_{_MODEL_KEYS[preset]}", lang),
        key=f"model_{lang}",
    )
    _state()["chosen_model"] = model
    st.sidebar.divider()
    user = _state()["user"]
    st.sidebar.caption(t("signed_in_as", lang, user=user))
    if st.sidebar.button(t("logout", lang), key="logout"):
        _log(cfg, "logout")
        _state().clear()
        _state()["ui_lang"] = lang
        st.rerun()
    _language_toggle(st.sidebar)
    if user in cfg.admins:
        _exit_control(lang)
    return model


def _convert_with_progress(path: Path, fmt: InputFormat, model: str, lang: str) -> Any:
    bar = st.progress(0.0, text=t("waiting_gpu", lang))
    pages = {"done": 0, "total": 0}

    def on_page(done: int, total: int) -> None:  # runs in the worker thread: no st calls here
        pages.update(done=done, total=total)

    # The model loads on the first PDF or image and then works page by page: spin all along.
    busy = nullcontext() if fmt in converter.NATIVE else st.spinner(t("model_working", lang))
    with busy, ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(converter.convert, _converter(model), path, fmt, model, on_page)
        while wait([future], timeout=0.25).not_done:
            if pages["total"]:
                text = t("page_progress", lang, done=pages["done"], total=pages["total"])
                bar.progress(pages["done"] / pages["total"], text=text)
    bar.empty()
    return future.result()


def _extract(cfg: Config, upload: UploadedFile, model: str, lang: str) -> None:
    ext = upload.name.rsplit(".", 1)[-1].lower()  # Streamlit's rule: ".pdf" alone is a PDF
    fmt = converter.FORMATS[ext]  # Streamlit rejects other extensions server-side
    with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
        tmp.write(upload.getvalue())  # Docling reads the format from content and extension
    path = Path(tmp.name)
    native = fmt in converter.NATIVE
    used = None if native else model
    started = time.monotonic()
    try:
        doc = _convert_with_progress(path, fmt, model, lang)
    except converter.ConversionFailed as exc:
        _log(cfg, "run", model=used, status="error", duration_s=_since(started))
        _state().pop("result", None)
        st.error(t(exc.key, lang, **exc.fmt))
        return
    finally:
        path.unlink(missing_ok=True)
    try:
        tables = core.summarize_tables(doc)
        _state()["result"] = {
            "names": core.download_names(upload.name),
            "tables": tables,
            "xlsx": core.to_xlsx(doc),
            "md": core.to_markdown(doc),
            "json": core.to_json(doc),
            "native": native,
        }
    except Exception as exc:  # e.g. openpyxl rejects control characters; no trace in the UI
        _logger.error("export failed: %s", type(exc).__name__)
        _log(cfg, "run", model=used, status="error", duration_s=_since(started))
        _state().pop("result", None)
        st.error(t("err_failed", lang))
        return
    pages = len(doc.pages)
    seconds = _since(started)
    _log(cfg, "run", model=used, pages=pages, tables=len(tables), status="ok", duration_s=seconds)


def _since(started: float) -> float:
    return round(time.monotonic() - started, 1)


def _show_tables(tables: list[core.TableSummary], lang: str) -> None:
    for tab in tables:
        page = t("page_prefix", lang, page=tab.page) if tab.page is not None else ""
        caption = f" · {tab.caption}" if tab.caption else ""
        fmt = {"page": page, "index": tab.index, "rows": tab.rows, "cols": tab.cols}
        st.markdown(t("table_line", lang, caption=caption, **fmt))
        st.dataframe(tab.frame, hide_index=True)  # pyright: ignore[reportUnknownMemberType]


def _show_result(cfg: Config, result: dict[str, Any], lang: str) -> None:
    tables: list[core.TableSummary] = result["tables"]
    n = len(tables)
    note = f" · {t('no_model', lang)}" if result["native"] else ""
    if n:
        st.success((t("table_found", lang) if n == 1 else t("tables_found", lang, n=n)) + note)
    else:
        st.info(t("no_tables", lang) + note)
    tab_tables, tab_md, tab_json = st.tabs([t("tab_tables", lang), "Markdown", "JSON"])
    with tab_tables:
        _show_tables(tables, lang)
    with tab_md:
        st.code(result["md"], language="markdown")
    with tab_json:
        st.code(result["json"], language="json")
    xlsx_name, md_name, json_name = result["names"]
    buttons = [
        ("XLSX", "xlsx", xlsx_name, "application/vnd.ms-excel"),
        ("Markdown", "md", md_name, "text/markdown"),
        ("JSON", "json", json_name, "application/json"),
    ]
    for col, (label, fmt, name, mime) in zip(st.columns(3), buttons, strict=True):
        col.download_button(
            label,
            result[fmt],
            file_name=name,
            mime=mime,
            disabled=fmt == "xlsx" and not n,
            on_click=_log,
            args=(cfg, "download"),
            kwargs={"format": fmt},
        )


def main() -> None:
    load_dotenv()
    cfg = load_config(os.environ)
    lang = _state().setdefault("ui_lang", DEFAULT_LANG)
    st.set_page_config(page_title=t("app_title", lang), layout="wide")
    _login_gate(cfg, lang)
    model = _sidebar(cfg, lang)
    if _state()["user"] in cfg.admins:
        stats_panel(cfg.data_dir, lang)
    st.header(t("upload_header", lang))
    upload = st.file_uploader(t("upload_label", lang), type=list(converter.FORMATS))
    if upload is None:
        _state().pop("result", None)
        return
    if st.button(t("extract", lang), key="extract", type="primary"):
        _extract(cfg, upload, model, lang)
    if "result" in _state():
        _show_result(cfg, _state()["result"], lang)


main()
