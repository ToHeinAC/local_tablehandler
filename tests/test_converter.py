"""Converter adapter setup: PDF only, GPU 1 by default (PRD M1 edge cases, §3 hardware)."""

import os
import tomllib
from pathlib import Path

import pytest
from docling.datamodel.base_models import InputFormat

from app import converter


def test_converter_accepts_only_pdf(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    conv = converter.build_converter(converter.MODEL_2B)
    assert conv.allowed_formats == [InputFormat.PDF]  # mislabeled files are rejected


def test_gpu_defaults_to_1_but_keeps_an_explicit_choice(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
    converter.build_converter(converter.MODEL_2B)
    assert os.environ["CUDA_VISIBLE_DEVICES"] == "1"
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0")
    converter.build_converter(converter.MODEL_2B)
    assert os.environ["CUDA_VISIBLE_DEVICES"] == "0"


def test_upload_limit_is_50_mb() -> None:
    config = Path(__file__).parents[1] / ".streamlit" / "config.toml"
    assert tomllib.loads(config.read_text())["server"]["maxUploadSize"] == 50
