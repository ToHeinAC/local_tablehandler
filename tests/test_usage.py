"""Usage log: one JSON line per event, never raising (PRD M2 criterion 4, storage side)."""

import json
from datetime import UTC, datetime
from pathlib import Path

from app.usage import FILE_NAME, log_event

NOW = datetime(2026, 12, 11, 9, 30, 5, tzinfo=UTC)


def test_events_are_appended_as_one_json_line_each(tmp_path: Path) -> None:
    log_event(tmp_path, "run", "Jürgen", now=lambda: NOW, model="m", pages=3, tables=2)
    log_event(tmp_path, "run", "Jürgen", now=lambda: NOW, model="m", pages=1, tables=0)
    lines = (tmp_path / FILE_NAME).read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    assert json.loads(lines[0]) == {
        "ts": "2026-12-11T09:30:05+00:00",
        "event": "run",
        "user": "Jürgen",
        "model": "m",
        "pages": 3,
        "tables": 2,
    }
    assert "Jürgen" in lines[1]  # readable, not \u-escaped


def test_a_write_error_never_reaches_the_caller(tmp_path: Path) -> None:
    blocked = tmp_path / "file"
    blocked.write_text("not a directory")
    log_event(blocked, "run", "x")  # must not raise
    assert blocked.read_text() == "not a directory"
