"""PRD M1 criteria 4-7 and edge cases, driven through AppTest with a faked Docling converter."""

import os
import signal
from pathlib import Path
from typing import Any

import pytest
import streamlit as st
from docling.datamodel.progress import PageCompletedProgress
from docling.exceptions import ConversionError
from docling_core.types.doc.document import DoclingDocument
from huggingface_hub.errors import LocalEntryNotFoundError
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

from app import converter

UI = str(Path(__file__).parents[1] / "src" / "app" / "ui.py")


class FakeConverter:
    """Stands in for DocumentConverter: records the temp path, reports pages, returns ``doc``."""

    def __init__(self, doc: DoclingDocument | None, error: Exception | None = None) -> None:
        self.doc, self.error, self.paths = doc, error, list[Path]()
        self.held_lock = False

    def convert(self, source: Path, progress_callback: Any = None) -> Any:
        self.paths.append(source)
        self.held_lock = converter.LOCK.locked()
        assert source.exists()
        progress_callback(
            PageCompletedProgress(
                document_index=0,
                document_name="x",
                page_no=1,
                success=True,
                completed_pages=1,
                total_pages=1,
            )
        )
        if self.error:
            raise self.error
        return type("Result", (), {"document": self.doc})()


@pytest.fixture
def install(monkeypatch: pytest.MonkeyPatch) -> Any:
    st.cache_resource.clear()
    built: list[str] = []

    def _install(fake: FakeConverter) -> list[str]:
        def build(model: str) -> FakeConverter:
            built.append(model)
            return fake

        monkeypatch.setattr(converter, "build_converter", build)
        return built

    return _install


@pytest.fixture
def downloads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    names: list[str] = []
    real = DeltaGenerator.download_button

    def spy(self: DeltaGenerator, *args: Any, **kwargs: Any) -> Any:
        names.append(kwargs["file_name"])
        return real(self, *args, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "download_button", spy)
    return names


def _run(name: str = "bericht.pdf") -> AppTest:
    at = AppTest.from_file(UI, default_timeout=10).run()
    at.file_uploader[0].upload(name, b"%PDF-1.7 fake", "application/pdf").run()
    at.button(key="extract").click().run()
    return at


def _texts(at: AppTest) -> str:
    parts = [e.value for e in [*at.success, *at.info, *at.error, *at.markdown]]
    return "\n".join(str(p) for p in parts)


def test_three_tables_show_count_and_three_downloads(
    install: Any, downloads: list[str], three_table_doc: DoclingDocument
) -> None:
    fake = FakeConverter(three_table_doc)
    built = install(fake)
    at = _run()
    assert not at.exception
    assert "3 Tabellen gefunden" in _texts(at)
    buttons = at.get("download_button")
    assert len(buttons) == 3
    assert all(not b.proto.disabled for b in buttons)
    assert downloads[-3:] == ["bericht_tabellen.xlsx", "bericht.md", "bericht.json"]
    assert len(at.dataframe) == 3
    assert not fake.paths[0].exists()  # criterion 5, success path
    assert fake.held_lock  # criterion 6: runs are serialized
    assert built == [converter.MODEL_2B]


def test_converter_is_built_once_per_model(install: Any, three_table_doc: DoclingDocument) -> None:
    built = install(FakeConverter(three_table_doc))
    _run()
    _run()
    assert built == [converter.MODEL_2B]


def test_no_tables_disables_xlsx(install: Any, downloads: list[str], doc_factory: Any) -> None:
    install(FakeConverter(doc_factory([])))
    at = _run()
    assert not at.exception
    assert "Keine Tabellen gefunden" in _texts(at)
    disabled = [b.proto.disabled for b in at.get("download_button")]
    assert disabled == [True, False, False]


def test_corrupt_file_shows_error_and_deletes_temp(install: Any) -> None:
    fake = FakeConverter(None, ConversionError("broken"))
    install(fake)
    at = _run("kaputt.pdf")
    assert not at.exception
    assert "keine lesbare PDF" in _texts(at)
    assert not at.get("download_button")
    assert not fake.paths[0].exists()  # criterion 5, failure path


def test_missing_model_is_named(install: Any) -> None:
    install(FakeConverter(None, LocalEntryNotFoundError("offline")))
    at = _run()
    assert converter.MODEL_2B in _texts(at)


def test_exit_button_sends_sigterm_to_own_pid(
    install: Any, monkeypatch: pytest.MonkeyPatch, three_table_doc: DoclingDocument
) -> None:
    install(FakeConverter(three_table_doc))
    calls: list[tuple[int, int]] = []
    monkeypatch.setattr("os.kill", lambda pid, sig: calls.append((pid, sig)))
    at = AppTest.from_file(UI).run()
    at.sidebar.button(key="exit").click().run()
    assert calls == [(os.getpid(), signal.SIGTERM)]


def test_unexpected_error_shows_message_without_trace(install: Any) -> None:
    install(FakeConverter(None, RuntimeError("CUDA out of memory")))
    at = _run()
    assert not at.exception
    assert "Die Verarbeitung ist fehlgeschlagen." in _texts(at)
    assert "CUDA" not in _texts(at)
