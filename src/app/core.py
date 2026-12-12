"""Pure table logic: summary and XLSX/Markdown/JSON exports of a DoclingDocument."""

import io
import json
from dataclasses import dataclass
from pathlib import PurePath

import pandas as pd
from docling_core.types.doc.document import DoclingDocument


@dataclass(frozen=True)
class TableSummary:
    """One table: its page (None if unknown), index on that page, shape, caption and data."""

    page: int | None
    index: int
    rows: int
    cols: int
    caption: str
    frame: pd.DataFrame

    @property
    def sheet_name(self) -> str:
        """``S{page}_T{i}``, or ``T{i}`` without a page; always <= 31 characters."""
        prefix = f"S{self.page}_" if self.page is not None else ""
        return f"{prefix}T{self.index}"[:31]


def summarize_tables(doc: DoclingDocument) -> list[TableSummary]:
    """List the document's tables in document order, numbered per page from 1."""
    counts: dict[int | None, int] = {}
    out: list[TableSummary] = []
    for table in doc.tables:
        page = table.prov[0].page_no if table.prov else None
        counts[page] = counts.get(page, 0) + 1
        frame = table.export_to_dataframe(doc=doc)
        frame.columns = _unique(frame.columns)
        caption = table.caption_text(doc)
        out.append(
            TableSummary(
                page, counts[page], table.data.num_rows, table.data.num_cols, caption, frame
            )
        )
    return out


def _unique(names: pd.Index) -> list[str]:
    """Number repeats ``Ci``, ``Ci (2)``: a header cell spanning columns repeats its text, and
    Streamlit's table view rejects duplicate column names."""
    out: list[str] = []
    for name in map(str, names):
        candidate, n = name, 1
        while candidate in out:
            n += 1
            candidate = f"{name} ({n})"
        out.append(candidate)
    return out


def to_xlsx(doc: DoclingDocument) -> bytes:
    """One sheet per table, header row included, no index column; empty bytes without tables."""
    tables = summarize_tables(doc)
    if not tables:
        return b""  # a workbook needs at least one sheet; the UI disables the download
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for table in tables:
            table.frame.to_excel(writer, sheet_name=table.sheet_name, index=False)
    return buf.getvalue()


def to_markdown(doc: DoclingDocument) -> str:
    return doc.export_to_markdown()


def to_json(doc: DoclingDocument) -> str:
    return json.dumps(doc.export_to_dict(), ensure_ascii=False, indent=2)


def download_names(upload_name: str) -> tuple[str, str, str]:
    """File names for the XLSX, Markdown and JSON downloads of ``upload_name``."""
    stem = PurePath(upload_name).stem
    return f"{stem}_tabellen.xlsx", f"{stem}.md", f"{stem}.json"
