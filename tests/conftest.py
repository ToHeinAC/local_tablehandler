"""Shared fixtures. The suite is offline: any socket connect raises."""

import socket
from collections.abc import Callable

import pytest
from docling_core.types.doc.base import BoundingBox, Size
from docling_core.types.doc.common.reference import ProvenanceItem
from docling_core.types.doc.document import DoclingDocument
from docling_core.types.doc.items.table.table_data import TableCell, TableData
from docling_core.types.doc.labels import DocItemLabel


@pytest.fixture(autouse=True)
def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("tests must stay offline; use synthetic fixtures")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)


@pytest.fixture(autouse=True)
def _ignore_real_dotenv(monkeypatch: pytest.MonkeyPatch) -> None:
    """ui.py calls load_dotenv(); the developer's .env must not change test defaults."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *_a, **_k: False)  # pyright: ignore[reportUnknownLambdaType]


def _table_data(rows: list[list[str]]) -> TableData:
    cells = [
        TableCell(
            text=text,
            start_row_offset_idx=r,
            end_row_offset_idx=r + 1,
            start_col_offset_idx=c,
            end_col_offset_idx=c + 1,
            column_header=r == 0,
        )
        for r, row in enumerate(rows)
        for c, text in enumerate(row)
    ]
    return TableData(table_cells=cells, num_rows=len(rows), num_cols=len(rows[0]))


def _prov(page: int) -> ProvenanceItem:
    return ProvenanceItem(page_no=page, bbox=BoundingBox(l=0, t=0, r=1, b=1), charspan=(0, 0))


def make_doc(tables: list[tuple[int | None, list[list[str]], str | None]]) -> DoclingDocument:
    """Build a document with one heading and the given (page, rows, caption) tables."""
    doc = DoclingDocument(name="synthetic")
    for page in {p for p, _, _ in tables if p is not None}:
        doc.add_page(page_no=page, size=Size(width=100, height=100))
    doc.add_text(label=DocItemLabel.TEXT, text="Bericht")
    for page, rows, caption in tables:
        prov = _prov(page) if page is not None else None
        cap = doc.add_text(label=DocItemLabel.CAPTION, text=caption) if caption else None
        doc.add_table(data=_table_data(rows), caption=cap, prov=prov)
    return doc


THREE_TABLES: list[tuple[int | None, list[list[str]], str | None]] = [
    (2, [["Jahr", "Umsatz"], ["2025", "10"], ["2026", "12"]], "Tabelle 1: Umsatz"),
    (2, [["A", "B", "C"], ["1", "2", "3"]], None),
    (5, [["Name"], ["X"], ["Y"], ["Z"]], None),
]


MakeDoc = Callable[[list[tuple[int | None, list[list[str]], str | None]]], DoclingDocument]


@pytest.fixture
def doc_factory() -> MakeDoc:
    return make_doc


@pytest.fixture
def three_table_doc() -> DoclingDocument:
    return make_doc(THREE_TABLES)
