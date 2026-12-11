"""PRD M1 criteria 1-3: XLSX, Markdown/JSON exports and the table summary."""

import io
import json
from collections.abc import Callable

import pandas as pd
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.items.table.table import TableItem

from app.core import download_names, summarize_tables, to_json, to_markdown, to_xlsx


def _frames(doc: DoclingDocument) -> list[pd.DataFrame]:
    return [t.export_to_dataframe(doc=doc) for t in doc.tables if isinstance(t, TableItem)]


def test_xlsx_has_one_sheet_per_table_in_order(three_table_doc: DoclingDocument) -> None:
    sheets = pd.read_excel(io.BytesIO(to_xlsx(three_table_doc)), sheet_name=None, dtype=str)
    assert list(sheets) == ["S2_T1", "S2_T2", "S5_T1"]
    for sheet, frame in zip(sheets.values(), _frames(three_table_doc), strict=True):
        assert list(sheet.columns) == list(frame.columns)  # header row
        assert sheet.to_numpy().tolist() == frame.to_numpy().tolist()


def test_pageless_tables_are_named_by_index(doc_factory: Callable[..., DoclingDocument]) -> None:
    doc = doc_factory([(None, [["a"], ["1"]], None), (None, [["b"], ["2"]], None)])
    sheets = pd.read_excel(io.BytesIO(to_xlsx(doc)), sheet_name=None)
    assert list(sheets) == ["T1", "T2"]


def test_markdown_and_json_equal_docling_exports(three_table_doc: DoclingDocument) -> None:
    assert to_markdown(three_table_doc) == three_table_doc.export_to_markdown()
    assert json.loads(to_json(three_table_doc)) == three_table_doc.export_to_dict()


def test_summary_lists_page_index_shape_and_caption(three_table_doc: DoclingDocument) -> None:
    rows = [(s.page, s.index, s.rows, s.cols, s.caption) for s in summarize_tables(three_table_doc)]
    assert rows == [
        (2, 1, 3, 2, "Tabelle 1: Umsatz"),
        (2, 2, 2, 3, ""),
        (5, 1, 4, 1, ""),
    ]


def test_no_tables_gives_empty_summary(doc_factory: Callable[..., DoclingDocument]) -> None:
    assert summarize_tables(doc_factory([])) == []


def test_download_names() -> None:
    assert download_names("bericht 2026.pdf") == (
        "bericht 2026_tabellen.xlsx",
        "bericht 2026.md",
        "bericht 2026.json",
    )


def test_no_tables_gives_empty_xlsx(doc_factory: Callable[..., DoclingDocument]) -> None:
    assert to_xlsx(doc_factory([])) == b""
