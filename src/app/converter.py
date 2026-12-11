"""Docling adapter: builds the VLM converter and runs one conversion under a process-wide lock."""

import logging
import os
import threading
from collections.abc import Callable
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import VlmConvertOptions, VlmPipelineOptions
from docling.datamodel.progress import PageCompletedProgress
from docling.document_converter import DocumentConverter, PdfFormatOption
from docling.exceptions import BaseError
from docling.pipeline.vlm_pipeline import VlmPipeline
from docling_core.types.doc.document import DoclingDocument
from huggingface_hub.errors import LocalEntryNotFoundError

MODEL_2B = "granite_docling_v2_2b"

LOCK = threading.Lock()  # one GPU job at a time across all sessions
_log = logging.getLogger(__name__)


class ConversionFailed(Exception):
    """A conversion error safe to show: an ``i18n`` key plus its format values."""

    def __init__(self, key: str, **fmt: str) -> None:
        super().__init__(key)
        self.key, self.fmt = key, fmt


def build_converter(model: str) -> DocumentConverter:
    """PDF converter using the Granite Docling preset ``model`` (VLM pipeline, inline engine).

    Only PDF is allowed, so a mislabeled file is rejected instead of parsed by another pipeline.
    GPU 1 is the default; CUDA reads the variable when the model first runs, after this call.
    """
    os.environ.setdefault("CUDA_VISIBLE_DEVICES", "1")
    vlm = VlmConvertOptions.from_preset(model)  # pyright: ignore[reportUnknownMemberType]
    options = VlmPipelineOptions(vlm_options=vlm)
    return DocumentConverter(
        allowed_formats=[InputFormat.PDF],
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_cls=VlmPipeline, pipeline_options=options)
        },
    )


def convert(
    conv: DocumentConverter, path: Path, model: str, on_page: Callable[[int, int], None]
) -> DoclingDocument:
    """Convert ``path``; report ``(done, total)`` pages; raise ConversionFailed on any error."""

    def progress(event: object) -> None:
        if isinstance(event, PageCompletedProgress):
            on_page(event.completed_pages, event.total_pages)

    with LOCK:
        try:
            return conv.convert(path, progress_callback=progress).document
        except LocalEntryNotFoundError as exc:
            raise ConversionFailed("err_model_missing", model=model) from exc
        except BaseError as exc:
            raise ConversionFailed("err_unreadable") from exc
        except Exception as exc:  # no stack trace or file name in the UI or the log
            _log.error("conversion failed: %s", type(exc).__name__)
            raise ConversionFailed("err_failed") from exc
