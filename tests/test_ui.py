"""PRD M1 criteria 4-7, M2 criteria 1-4 and M3 via AppTest with a faked Docling converter."""

import json
import os
import signal
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import streamlit as st
from docling.datamodel.base_models import InputFormat
from docling.datamodel.progress import PageCompletedProgress
from docling.exceptions import ConversionError
from docling_core.types.doc.document import DoclingDocument
from huggingface_hub.errors import LocalEntryNotFoundError
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

from app import auth, converter, core, usage
from app.config import MODEL_2B, MODEL_500M

UI = str(Path(__file__).parents[1] / "src" / "app" / "ui.py")
ADMIN, GUEST = "T. Hein", "Gast"


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Users "T. Hein" (admin, password "pw") and "Gast" (password "gast") in a temp data dir."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ADMIN_USERS", ADMIN)
    auth.ensure_seeded(tmp_path, {"SEED_PW_HEIN": "pw", "SEED_PW_GAST": "gast"})
    return tmp_path


F = InputFormat
DETECTED = {
    ".pdf": F.PDF,
    ".png": F.IMAGE,
    ".jpg": F.IMAGE,
    ".tiff": F.IMAGE,
    ".docx": F.DOCX,
    ".xlsx": F.XLSX,
    ".pptx": F.PPTX,
    ".html": F.HTML,
}  # what Docling detects for a file whose content matches its extension


class FakeConverter:
    """Stands in for DocumentConverter: records the temp path, reports pages, returns ``doc``.

    The result's input format is ``detected``, or the format matching the file's extension.
    """

    def __init__(
        self,
        doc: DoclingDocument | None,
        error: Exception | None = None,
        detected: InputFormat | None = None,
    ) -> None:
        self.doc, self.error, self.detected, self.paths = doc, error, detected, list[Path]()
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
        fmt = self.detected or DETECTED[source.suffix]
        return SimpleNamespace(document=self.doc, input=SimpleNamespace(format=fmt))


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


def _app(user: str | None = ADMIN) -> AppTest:
    at = AppTest.from_file(UI, default_timeout=10)
    if user:
        at.session_state["user"] = user
    return at.run()


def _run(name: str = "bericht.pdf", model: str | None = None) -> AppTest:
    at = _app()
    if model:
        at.sidebar.selectbox[0].select(model).run()
    at.file_uploader[0].upload(name, b"fake content", "application/octet-stream").run()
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
    assert built == [MODEL_2B]


def test_converter_is_built_once_per_model(install: Any, three_table_doc: DoclingDocument) -> None:
    built = install(FakeConverter(three_table_doc))
    _run()
    _run()
    assert built == [MODEL_2B]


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
    assert "nicht als PDF lesen" in _texts(at)
    assert not at.get("download_button")
    assert not fake.paths[0].exists()  # criterion 5, failure path


@pytest.mark.parametrize(
    "error", [LocalEntryNotFoundError("offline"), FileNotFoundError("not in models dir")]
)
def test_missing_model_is_named(install: Any, error: Exception) -> None:
    install(FakeConverter(None, error))
    at = _run()
    assert MODEL_2B in _texts(at)


def test_exit_button_sends_sigterm_to_own_pid(
    install: Any, monkeypatch: pytest.MonkeyPatch, three_table_doc: DoclingDocument
) -> None:
    install(FakeConverter(three_table_doc))
    calls: list[tuple[int, int]] = []
    monkeypatch.setattr("os.kill", lambda pid, sig: calls.append((pid, sig)))
    at = _app()
    at.sidebar.button(key="exit").click().run()
    assert calls == []  # M2 criterion 2: confirm step first
    at.sidebar.button(key="exit_no").click().run()
    assert calls == []
    assert "exit_yes" not in [b.key for b in at.sidebar.button]
    at.sidebar.button(key="exit").click().run()
    at.sidebar.button(key="exit_yes").click().run()
    assert calls == [(os.getpid(), signal.SIGTERM)]


def test_exit_button_is_admin_only() -> None:
    at = _app(GUEST)
    assert not [b for b in at.sidebar.button if b.key == "exit"]


def _login(at: AppTest, user: str, password: str) -> AppTest:
    at.text_input(key="username").input(user)
    at.text_input(key="password").input(password)
    return at.button(key="login").click().run()


def test_without_login_only_the_login_form_renders() -> None:
    at = _app(None)
    assert not at.exception
    assert not at.file_uploader
    assert not at.sidebar.button
    at = _login(at, ADMIN, "falsch")
    assert at.error
    assert not at.file_uploader
    at = _login(at, ADMIN, "pw")
    assert not at.error
    assert at.file_uploader


def test_language_switch_to_english() -> None:
    at = _app()
    assert at.header[0].value == "Dokument hochladen"
    at.sidebar.button(key="lang").click().run()
    assert at.header[0].value == "Upload document"


def test_run_appends_one_usage_record_without_file_name(
    install: Any, three_table_doc: DoclingDocument, data_dir: Path
) -> None:
    install(FakeConverter(three_table_doc))
    _run("geheimer_bericht.pdf")
    text = (data_dir / usage.FILE_NAME).read_text(encoding="utf-8")
    record = json.loads(text)
    assert set(record) == {
        "ts",
        "event",
        "user",
        "model",
        "pages",
        "tables",
        "status",
        "duration_s",
    }
    assert (record["user"], record["model"], record["tables"]) == (ADMIN, MODEL_2B, 3)
    assert record["status"] == "ok"
    assert record["pages"] == 2
    assert "geheim" not in text


def test_unexpected_error_shows_message_without_trace(install: Any) -> None:
    install(FakeConverter(None, RuntimeError("CUDA out of memory")))
    at = _run()
    assert not at.exception
    assert "Die Verarbeitung ist fehlgeschlagen." in _texts(at)
    assert "CUDA" not in _texts(at)


def test_export_error_shows_message_without_trace(
    install: Any, monkeypatch: pytest.MonkeyPatch, three_table_doc: DoclingDocument
) -> None:
    install(FakeConverter(three_table_doc))

    def boom(_doc: DoclingDocument) -> bytes:
        raise ValueError("illegal character \x07 in cell")

    monkeypatch.setattr(core, "to_xlsx", boom)
    at = _run()
    assert not at.exception
    assert "Die Verarbeitung ist fehlgeschlagen." in _texts(at)
    assert not at.get("download_button")


def test_choosing_500m_builds_the_500m_preset(
    install: Any, three_table_doc: DoclingDocument, data_dir: Path
) -> None:
    built = install(FakeConverter(three_table_doc))
    at = _run(model=MODEL_500M)
    assert not at.exception
    assert built == [MODEL_500M]
    record = json.loads((data_dir / usage.FILE_NAME).read_text(encoding="utf-8"))
    assert record["model"] == MODEL_500M  # M3 criterion 4


def test_model_select_box_offers_both_models_and_defaults_to_2b() -> None:
    box = _app().sidebar.selectbox[0]
    assert box.options == ["Genau (2B)", "Schnell (500M)"]
    assert box.value == MODEL_2B


def test_default_model_comes_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEFAULT_MODEL", "500m")
    assert _app().sidebar.selectbox[0].value == MODEL_500M


def test_switching_models_keeps_only_the_selected_converter(
    install: Any, three_table_doc: DoclingDocument
) -> None:
    built = install(FakeConverter(three_table_doc))
    at = _run()
    for model in (MODEL_500M, MODEL_2B):
        at.sidebar.selectbox[0].select(model).run()
        at.button(key="extract").click().run()
    assert built == [MODEL_2B, MODEL_500M, MODEL_2B]  # 2B was dropped when 500M was built


@pytest.mark.parametrize(
    ("ext", "native"),
    [
        ("pdf", False),
        ("png", False),
        ("jpg", False),
        ("tiff", False),
        ("docx", True),
        ("xlsx", True),
        ("pptx", True),
        ("html", True),
    ],
)
def test_each_format_runs_with_its_docling_format(
    install: Any, downloads: list[str], three_table_doc: DoclingDocument, ext: str, native: bool
) -> None:
    fake = FakeConverter(three_table_doc)
    install(fake)
    at = _run(f"datei.{ext}")
    assert not at.exception
    assert not at.error  # the format Docling detected matches the extension
    assert fake.paths[0].suffix == f".{ext}"  # the temp file keeps the extension Docling reads
    assert ("3 Tabellen gefunden · ohne KI-Modell" in _texts(at)) == native
    assert downloads[-3:] == ["datei_tabellen.xlsx", "datei.md", "datei.json"]


@pytest.mark.parametrize(("ext", "spins"), [("pdf", True), ("png", True), ("docx", False)])
def test_spinner_runs_while_the_model_works(
    install: Any,
    monkeypatch: pytest.MonkeyPatch,
    three_table_doc: DoclingDocument,
    ext: str,
    spins: bool,
) -> None:
    active: list[str] = []
    seen: list[list[str]] = []  # spinner texts active when Docling converts

    @contextmanager
    def spinner(text: str = "", **_kwargs: Any) -> Iterator[None]:
        active.append(text)
        try:
            yield
        finally:
            active.pop()

    monkeypatch.setattr(st, "spinner", spinner)
    fake = FakeConverter(three_table_doc)
    real = fake.convert

    def convert(source: Path, progress_callback: Any = None) -> Any:
        seen.append(list(active))
        return real(source, progress_callback)

    monkeypatch.setattr(fake, "convert", convert)
    install(fake)
    _run(f"datei.{ext}")
    assert seen == [["KI-Modell arbeitet …"] if spins else []]


def test_file_of_another_format_is_rejected(install: Any, three_table_doc: DoclingDocument) -> None:
    fake = FakeConverter(three_table_doc, detected=F.DOCX)
    install(fake)
    at = _run("bericht.pdf")
    assert "nicht als PDF lesen" in _texts(at)
    assert not at.get("download_button")
    assert not fake.paths[0].exists()


def test_unsupported_extension_is_rejected_by_the_uploader() -> None:
    at = _app()
    at.file_uploader[0].upload("notizen.txt", b"text", "text/plain").run()
    assert "extract" not in [b.key for b in at.button]  # the converter never sees it


def test_native_run_logs_no_model(
    install: Any, three_table_doc: DoclingDocument, data_dir: Path
) -> None:
    install(FakeConverter(three_table_doc))
    _run("tabelle.xlsx")
    record = json.loads((data_dir / usage.FILE_NAME).read_text(encoding="utf-8"))
    assert record["model"] is None  # M3 criterion 4: no model was used


def test_model_choice_survives_a_language_switch(
    install: Any, three_table_doc: DoclingDocument
) -> None:
    built = install(FakeConverter(three_table_doc))
    at = _app()
    german = at.sidebar.selectbox[0].select(MODEL_500M).run().sidebar.selectbox[0]
    at.sidebar.button(key="lang").click().run()
    box = at.sidebar.selectbox[0]
    assert (box.options, box.value) == (["Accurate (2B)", "Fast (500M)"], MODEL_500M)
    # Streamlit doesn't resend an unchanged value, so the browser would keep showing the German
    # label: the English box must be a new widget that starts on the chosen model.
    assert box.id != german.id
    assert box.proto.default == 1
    at.file_uploader[0].upload("report.pdf", b"fake", "application/pdf").run()
    at.button(key="extract").click().run()
    assert built == [MODEL_500M]


def test_upload_named_only_by_its_extension_converts(
    install: Any, three_table_doc: DoclingDocument
) -> None:
    fake = FakeConverter(three_table_doc)
    install(fake)
    at = _run(".pdf")  # Streamlit accepts it; a hidden-file suffix would be ""
    assert not at.exception
    assert "3 Tabellen gefunden" in _texts(at)
    assert fake.paths[0].suffix == ".pdf"


def _events(data_dir: Path) -> list[dict[str, Any]]:
    return usage.read_events(data_dir)


def test_sign_in_and_out_are_logged(data_dir: Path) -> None:
    at = _login(_app(None), ADMIN, "falsch")
    at = _login(at, ADMIN, "pw")
    at.sidebar.button(key="logout").click().run()
    logged = [(e["event"], e["user"]) for e in _events(data_dir)]
    assert logged == [("login_failed", ""), ("login_ok", ADMIN), ("logout", ADMIN)]  # no typed name
    assert "falsch" not in (data_dir / usage.FILE_NAME).read_text(encoding="utf-8")


def test_failed_run_is_logged_as_error(install: Any, data_dir: Path) -> None:
    install(FakeConverter(None, error=ConversionError("kaputt")))
    _run()
    (record,) = _events(data_dir)
    assert (record["event"], record["status"], record["model"]) == ("run", "error", MODEL_2B)
    assert record["duration_s"] >= 0


def test_download_is_logged_with_its_format(
    install: Any, three_table_doc: DoclingDocument, data_dir: Path
) -> None:
    install(FakeConverter(three_table_doc))
    at = _run()
    at.get("download_button")[1].click().run()  # pyright: ignore[reportAttributeAccessIssue]
    assert [(e["event"], e.get("format")) for e in _events(data_dir)][-1] == ("download", "md")


def _seed_log(data_dir: Path) -> None:
    usage.log_event(data_dir, "login_ok", GUEST)
    usage.log_event(data_dir, "run", GUEST, model=None, status="ok", duration_s=90.0)
    usage.log_event(data_dir, "login_failed", "Tippfehler")


def test_usage_statistics_are_admin_only(data_dir: Path) -> None:
    _seed_log(data_dir)
    assert "Nutzungsstatistik" not in [e.label for e in _app(GUEST).expander]
    at = _app()
    assert "Nutzungsstatistik" in [e.label for e in at.expander]
    assert at.get("plotly_chart")
    assert {m.label for m in at.metric} >= {"Aktive Benutzer", "Läufe"}
    assert any(GUEST in str(df.value) for df in at.dataframe)
    at.select_slider(key="stats_period").set_value("period_week").run()
    at.selectbox(key="stats_metric").set_value("minutes").run()
    at.toggle(key="stats_by_user").set_value(False).run()
    assert not at.exception
    assert at.get("plotly_chart")


def test_usage_statistics_without_a_log_say_so() -> None:
    assert any("Noch keine Nutzungsdaten" in i.value for i in _app().info)


def test_table_with_repeated_header_names_renders(install: Any, doc_factory: Any) -> None:
    install(FakeConverter(doc_factory([(1, [["Ci", "Ci"], ["1", "2"]], None)])))
    at = _run()
    assert not at.exception
    assert at.dataframe
