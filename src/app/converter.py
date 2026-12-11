"""Docling adapter: builds the VLM converter and runs one conversion under a process-wide lock."""

import logging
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
    """A conversion error with a message that is safe to show to the user."""


def build_converter(model: str) -> DocumentConverter:
    """PDF converter using the Granite Docling preset ``model`` (VLM pipeline, inline engine)."""
    vlm = VlmConvertOptions.from_preset(model)  # pyright: ignore[reportUnknownMemberType]
    options = VlmPipelineOptions(vlm_options=vlm)
    return DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_cls=VlmPipeline, pipeline_options=options)
        }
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
            msg = f"Modell {model} ist nicht lokal vorhanden und kann nicht geladen werden."
            raise ConversionFailed(msg) from exc
        except BaseError as exc:
            msg = "Die Datei ist keine lesbare PDF (beschädigt, verschlüsselt oder falscher Typ)."
            raise ConversionFailed(msg) from exc
        except Exception as exc:  # no stack trace or file name in the UI or the log
            _log.error("conversion failed: %s", type(exc).__name__)
            raise ConversionFailed("Die Verarbeitung ist fehlgeschlagen.") from exc
