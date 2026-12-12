"""Docling adapter: builds the converter and runs one conversion under a process-wide lock."""

import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import VlmConvertOptions, VlmPipelineOptions
from docling.datamodel.progress import PageCompletedProgress
from docling.document_converter import DocumentConverter, ImageFormatOption, PdfFormatOption
from docling.exceptions import BaseError
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling_core.types.doc.document import DoclingDocument
from huggingface_hub.errors import LocalEntryNotFoundError

# Where `docling-tools models download -o` put the weights (repo id with / -> --, one folder each).
DEFAULT_MODELS_DIR = Path(__file__).resolve().parents[3] / "models"

_F = InputFormat
FORMATS = {  # accepted upload extension -> the Docling format its content must have
    "pdf": _F.PDF,
    "png": _F.IMAGE,
    "jpg": _F.IMAGE,
    "jpeg": _F.IMAGE,
    "tif": _F.IMAGE,
    "tiff": _F.IMAGE,
    "docx": _F.DOCX,
    "xlsx": _F.XLSX,
    "pptx": _F.PPTX,
    "html": _F.HTML,
    "htm": _F.HTML,
}
NATIVE = frozenset({_F.DOCX, _F.XLSX, _F.PPTX, _F.HTML})  # Docling's own parsers, no model

LOCK = threading.Lock()  # one GPU job at a time across all sessions
_log = logging.getLogger(__name__)


class ConversionFailed(Exception):
    """A conversion error safe to show: an ``i18n`` key plus its format values."""

    def __init__(self, key: str, **fmt: str) -> None:
        super().__init__(key)
        self.key, self.fmt = key, fmt


def _models_dir() -> Path:
    return Path(os.environ.get("MODELS_DIR", "").strip() or DEFAULT_MODELS_DIR)


def build_converter(model: str) -> DocumentConverter:
    """Converter for the accepted formats; PDFs and images use the Granite Docling preset ``model``.

    The VLM pipeline (inline engine) loads the model on the first PDF or image, not here.
    GPU 1 is the default; CUDA reads the variable when the model first runs, after this call.
    Weights come only from ``MODELS_DIR`` (default ``<repo>/../models``), never from the network;
    Hub kernels are off, so the model runs with transformers' built-in PyTorch code.
    """
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "1")
    os.environ.setdefault("USE_HUB_KERNELS", "NO")  # else transformers fetches GPU kernels online
    vlm = VlmConvertOptions.from_preset(model)  # pyright: ignore[reportUnknownMemberType]
    options = VlmPipelineOptions(vlm_options=vlm, artifacts_path=_models_dir())
    return DocumentConverter(
        allowed_formats=list(dict.fromkeys(FORMATS.values())),
        format_options={
            _F.PDF: PdfFormatOption(pipeline_cls=VlmPipeline, pipeline_options=options),
            _F.IMAGE: ImageFormatOption(pipeline_cls=VlmPipeline, pipeline_options=options),
        },
    )


def convert(
    conv: DocumentConverter,
    path: Path,
    fmt: InputFormat,
    model: str,
    on_page: Callable[[int, int], None],
) -> DoclingDocument:
    """Convert ``path``, whose content must be ``fmt``; report ``(done, total)`` pages.

    Docling detects the format from the content, so a mislabeled file (e.g. a DOCX named .pdf)
    would be parsed by another pipeline: it is rejected instead. Raises ConversionFailed on any
    error.
    """
    unreadable = ConversionFailed("err_unreadable", kind=path.suffix[1:].upper())

    def progress(event: object) -> None:
        if isinstance(event, PageCompletedProgress):
            on_page(event.completed_pages, event.total_pages)

    if fmt not in NATIVE and not _models_dir().is_dir():  # Docling would raise a bare RuntimeError
        raise ConversionFailed("err_model_missing", model=model)
    with LOCK:
        try:
            result = conv.convert(path, progress_callback=progress)
        except (LocalEntryNotFoundError, FileNotFoundError) as exc:
            raise ConversionFailed("err_model_missing", model=model) from exc
        except BaseError as exc:
            raise unreadable from exc
        except Exception as exc:  # no stack trace or file name in the UI or the log
            _log.error("conversion failed: %s", type(exc).__name__)
            raise ConversionFailed("err_failed") from exc
    if result.input.format != fmt:
        raise unreadable
    return result.document
