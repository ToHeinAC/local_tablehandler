"""KI-Tabellen: upload one PDF, extract its tables with Granite Docling, download the results."""

import os
import signal
import tempfile
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path
from typing import Any

import streamlit as st
from docling.document_converter import DocumentConverter
from streamlit.runtime.uploaded_file_manager import UploadedFile

from app import converter, core

MODEL = converter.MODEL_2B
MODEL_LABEL = "Granite Docling V2 2B"


@st.cache_resource(show_spinner="Modell wird geladen …")
def _converter(model: str) -> DocumentConverter:
    return converter.build_converter(model)


def _sidebar() -> None:
    st.sidebar.header("KI-Tabellen")
    st.sidebar.caption(f"Modell: {MODEL_LABEL}")
    st.sidebar.divider()
    if st.sidebar.button("Beenden", key="exit", help="Beendet die App für alle Nutzer"):
        os.kill(os.getpid(), signal.SIGTERM)


def _convert_with_progress(path: Path) -> Any:
    bar = st.progress(0.0, text="Warte auf die GPU …")
    pages = {"done": 0, "total": 0}

    def on_page(done: int, total: int) -> None:  # runs in the worker thread: no st calls here
        pages.update(done=done, total=total)

    conv = _converter(MODEL)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(converter.convert, conv, path, MODEL, on_page)
        while wait([future], timeout=0.25).not_done:
            if pages["total"]:
                text = f"Seite {pages['done']}/{pages['total']}"
                bar.progress(pages["done"] / pages["total"], text=text)
    bar.empty()
    return future.result()


def _extract(upload: UploadedFile) -> None:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(upload.getvalue())
    path = Path(tmp.name)
    try:
        doc = _convert_with_progress(path)
    except converter.ConversionFailed as exc:
        st.session_state.pop("result", None)
        st.error(str(exc))
        return
    finally:
        path.unlink(missing_ok=True)
    st.session_state["result"] = {
        "names": core.download_names(upload.name),
        "tables": core.summarize_tables(doc),
        "xlsx": core.to_xlsx(doc),
        "md": core.to_markdown(doc),
        "json": core.to_json(doc),
    }


def _show_tables(tables: list[core.TableSummary]) -> None:
    for t in tables:
        page = f"S.{t.page} " if t.page is not None else ""
        caption = f" · {t.caption}" if t.caption else ""
        st.markdown(f"**{page}Tab.{t.index}** · {t.rows} Zeilen, {t.cols} Spalten{caption}")
        st.dataframe(t.frame, hide_index=True)  # pyright: ignore[reportUnknownMemberType]


def _show_result(result: dict[str, Any]) -> None:
    tables: list[core.TableSummary] = result["tables"]
    n = len(tables)
    if n:
        st.success(f"{n} Tabelle{'n' if n != 1 else ''} gefunden")
    else:
        st.info("Keine Tabellen gefunden")
    tab_tables, tab_md, tab_json = st.tabs(["Tabellen", "Markdown", "JSON"])
    with tab_tables:
        _show_tables(tables)
    with tab_md:
        st.code(result["md"], language="markdown")
    with tab_json:
        st.code(result["json"], language="json")
    xlsx_name, md_name, json_name = result["names"]
    col_x, col_m, col_j = st.columns(3)
    col_x.download_button(
        "XLSX", result["xlsx"], file_name=xlsx_name, disabled=not n, mime="application/vnd.ms-excel"
    )
    col_m.download_button("Markdown", result["md"], file_name=md_name, mime="text/markdown")
    col_j.download_button("JSON", result["json"], file_name=json_name, mime="application/json")


def main() -> None:
    st.set_page_config(page_title="KI-Tabellen", layout="wide")
    _sidebar()
    st.header("Dokument hochladen")
    upload = st.file_uploader("PDF-Dokument", type=["pdf"])
    if upload is None:
        st.session_state.pop("result", None)
        return
    if st.button("Tabellen extrahieren", key="extract", type="primary"):
        _extract(upload)
    if "result" in st.session_state:
        _show_result(st.session_state["result"])


main()
