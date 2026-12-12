"""Converter adapter: presets, accepted formats, GPU default (PRD M1, M3) and real native runs.

DOCX, XLSX, PPTX and HTML go through Docling's own parsers without a model, so they are
converted for real here, offline, from synthetic files.
"""

import io
import os
import tomllib
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import pytest
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import VlmPipelineOptions
from docling.document_converter import DocumentConverter
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling_core.types.doc.document import DoclingDocument
from docx import Document
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from app import converter, core
from app.config import MODEL_2B, MODEL_500M

F = InputFormat


@pytest.fixture(scope="module")
def conv() -> DocumentConverter:
    return converter.build_converter(MODEL_2B)


def test_converter_accepts_the_six_input_formats(conv: DocumentConverter) -> None:
    assert conv.allowed_formats == [F.PDF, F.IMAGE, F.DOCX, F.XLSX, F.PPTX, F.HTML]


@pytest.mark.parametrize(
    ("model", "name"),
    [(MODEL_2B, "Granite-Docling-v2-2B"), (MODEL_500M, "Granite-Docling-v2-500M")],
)
def test_pdf_and_images_use_the_selected_preset(model: str, name: str) -> None:
    built = converter.build_converter(model)
    for fmt in (F.PDF, F.IMAGE):
        option = built.format_to_options[fmt]
        assert option.pipeline_cls is VlmPipeline
        assert isinstance(option.pipeline_options, VlmPipelineOptions)
        assert option.pipeline_options.vlm_options.model_spec.name == name  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType]


@pytest.mark.parametrize(
    ("ext", "fmt"),
    [
        ("pdf", F.PDF),
        ("png", F.IMAGE),
        ("jpg", F.IMAGE),
        ("jpeg", F.IMAGE),
        ("tif", F.IMAGE),
        ("tiff", F.IMAGE),
        ("docx", F.DOCX),
        ("xlsx", F.XLSX),
        ("pptx", F.PPTX),
        ("html", F.HTML),
        ("htm", F.HTML),
    ],
)
def test_each_accepted_extension_maps_to_its_docling_format(ext: str, fmt: InputFormat) -> None:
    assert converter.FORMATS[ext] == fmt
    assert (fmt in converter.NATIVE) == (fmt in {F.DOCX, F.XLSX, F.PPTX, F.HTML})


def test_gpu_defaults_to_1_but_keeps_an_explicit_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    converter.build_converter(MODEL_2B)
    assert os.environ["CUDA_VISIBLE_DEVICES"] == "1"
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    converter.build_converter(MODEL_2B)
    assert os.environ["CUDA_VISIBLE_DEVICES"] == "0"


def test_hub_kernels_are_off_but_keep_an_explicit_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    """transformers fetches GPU kernels from the Hub unless USE_HUB_KERNELS says no."""
    monkeypatch.delenv("USE_HUB_KERNELS", raising=False)
    converter.build_converter(MODEL_2B)
    assert os.environ["USE_HUB_KERNELS"] == "NO"
    monkeypatch.setenv("USE_HUB_KERNELS", "YES")
    converter.build_converter(MODEL_2B)
    assert os.environ["USE_HUB_KERNELS"] == "YES"


def test_models_load_from_local_models_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("MODELS_DIR", raising=False)
    default = converter.build_converter(MODEL_2B).format_to_options[F.PDF].pipeline_options
    assert default.artifacts_path == Path(__file__).resolve().parents[2] / "models"  # pyright: ignore[reportOptionalMemberAccess]
    monkeypatch.setenv("MODELS_DIR", str(tmp_path))
    for fmt in (F.PDF, F.IMAGE):
        options = converter.build_converter(MODEL_2B).format_to_options[fmt].pipeline_options
        assert options.artifacts_path == tmp_path  # pyright: ignore[reportOptionalMemberAccess]


def test_upload_limit_is_50_mb() -> None:
    config = Path(__file__).parents[1] / ".streamlit" / "config.toml"
    assert tomllib.loads(config.read_text())["server"]["maxUploadSize"] == 50


def _docx(path: Path) -> Path:
    doc = Document()
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text, table.cell(1, 0).text = "Jahr", "2026"
    doc.save(str(path))
    return path


def _pptx(path: Path) -> Path:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    shape = slide.shapes.add_table(2, 2, Inches(1), Inches(1), Inches(4), Inches(1))
    shape.table.cell(0, 0).text = "Jahr"
    prs.save(str(path))
    return path


def _html(path: Path) -> Path:
    path.write_text("<table><tr><th>Jahr</th></tr><tr><td>2026</td></tr></table>")
    return path


def _png() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), "white").save(buf, format="PNG")
    return buf.getvalue()


def _run(conv: DocumentConverter, path: Path, fmt: InputFormat) -> DoclingDocument:
    return converter.convert(conv, path, fmt, MODEL_2B, lambda _done, _total: None)


@pytest.mark.parametrize(
    ("make", "name", "fmt"),
    [(_docx, "t.docx", F.DOCX), (_pptx, "t.pptx", F.PPTX), (_html, "t.html", F.HTML)],
)
def test_office_and_html_files_convert_without_a_model(
    conv: DocumentConverter,
    tmp_path: Path,
    make: Callable[[Path], Path],
    name: str,
    fmt: InputFormat,
) -> None:
    path = make(tmp_path / name)
    assert len(_run(conv, path, fmt).tables) == 1


def test_xlsx_sheets_become_separate_tables(conv: DocumentConverter, tmp_path: Path) -> None:
    wb = Workbook()
    first = wb.active
    assert first is not None
    first.append(["x", "y"])
    first.append([1, 2])
    second = wb.create_sheet("B")
    second.append(["k"])
    second.append(["v"])
    wb.save(tmp_path / "zwei.xlsx")
    doc = _run(conv, tmp_path / "zwei.xlsx", F.XLSX)
    sheets = pd.read_excel(io.BytesIO(core.to_xlsx(doc)), sheet_name=None)
    assert list(sheets) == ["S1_T1", "S2_T1"]


def test_content_of_another_format_is_rejected(conv: DocumentConverter, tmp_path: Path) -> None:
    fake_pdf = tmp_path / "bericht.pdf"
    fake_pdf.write_bytes(_docx(tmp_path / "t.docx").read_bytes())  # Docling would parse it as DOCX
    with pytest.raises(converter.ConversionFailed) as err:
        _run(conv, fake_pdf, F.PDF)
    assert (err.value.key, err.value.fmt) == ("err_unreadable", {"kind": "PDF"})


def test_broken_file_is_unreadable(conv: DocumentConverter, tmp_path: Path) -> None:
    broken = tmp_path / "kaputt.docx"
    broken.write_bytes(b"%PDF-1.7 garbage")
    with pytest.raises(converter.ConversionFailed) as err:
        _run(conv, broken, F.DOCX)
    assert (err.value.key, err.value.fmt) == ("err_unreadable", {"kind": "DOCX"})


@pytest.mark.parametrize("folder", ["empty", "absent"])
def test_model_missing_from_models_dir_is_named(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, folder: str
) -> None:
    """Real VLM pipeline, offline: weights not in MODELS_DIR -> model-name error, no download."""
    models = tmp_path / folder
    if folder == "empty":
        models.mkdir()
    monkeypatch.setenv("MODELS_DIR", str(models))
    png = tmp_path / "scan.png"
    png.write_bytes(_png())
    with pytest.raises(converter.ConversionFailed) as err:
        _run(converter.build_converter(MODEL_2B), png, F.IMAGE)
    assert (err.value.key, err.value.fmt) == ("err_model_missing", {"model": MODEL_2B})
