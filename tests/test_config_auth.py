"""PRD M2 criterion 5 and the login store (seeding, verify)."""

import json
import re
from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

from app.auth import SEED_USERS, ensure_seeded, verify
from app.config import DEFAULT_DATA_DIR, MODEL_2B, MODEL_500M, load_config

ENV_EXAMPLE = Path(__file__).parents[1] / ".env.example"


class _Recorder(Mapping[str, str]):
    """An empty environment that remembers every key it was asked for."""

    def __init__(self) -> None:
        self.asked: set[str] = set()

    def __getitem__(self, key: str) -> str:
        self.asked.add(key)
        raise KeyError(key)

    def get(self, key: str, default: object = None) -> object:  # type: ignore[override]
        self.asked.add(key)
        return default

    def __iter__(self) -> Iterator[str]:
        return iter(())

    def __len__(self) -> int:
        return 0


def test_every_env_key_read_is_listed_in_env_example() -> None:
    env = _Recorder()
    load_config(env)
    listed = set(re.findall(r"^([A-Z_]+)=", ENV_EXAMPLE.read_text(), re.MULTILINE))
    assert env.asked
    assert env.asked | set(SEED_USERS.values()) <= listed


def test_config_defaults_and_overrides(tmp_path: Path) -> None:
    cfg = load_config({})
    assert (cfg.admins, cfg.data_dir) == (("T. Hein",), DEFAULT_DATA_DIR)
    cfg = load_config({"ADMIN_USERS": "A, B C,", "DATA_DIR": str(tmp_path)})
    assert (cfg.admins, cfg.data_dir) == (("A", "B C"), tmp_path)
    assert load_config({"ADMIN_USERS": " ", "DATA_DIR": ""}) == load_config({})


def test_default_model_is_2b_unless_set() -> None:
    assert load_config({}).default_model == MODEL_2B
    assert load_config({"DEFAULT_MODEL": " 500M "}).default_model == MODEL_500M
    assert load_config({"DEFAULT_MODEL": "2b"}).default_model == MODEL_2B
    with pytest.raises(ValueError, match="DEFAULT_MODEL"):
        load_config({"DEFAULT_MODEL": "7b"})


def test_seeding_hashes_passwords_and_verify_checks_them(tmp_path: Path) -> None:
    env = {"SEED_PW_HEIN": "geheim", "SEED_PW_GAST": "gast", "SEED_PW_BRENK": "brenk"}
    ensure_seeded(tmp_path, env)
    assert "geheim" not in (tmp_path / "users.json").read_text()
    assert verify(tmp_path, "T. Hein", "geheim")
    assert verify(tmp_path, "Gast", "gast")
    assert verify(tmp_path, "Brenk", "brenk")
    assert not verify(tmp_path, "T. Hein", "falsch")
    assert not verify(tmp_path, "Unbekannt", "geheim")


def test_seeding_is_once_and_needs_passwords(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="SEED_PW_HEIN"):
        ensure_seeded(tmp_path, {})
    ensure_seeded(tmp_path, {"SEED_PW_HEIN": "a"})
    ensure_seeded(tmp_path, {"SEED_PW_HEIN": "b"})  # an existing file is never touched
    assert verify(tmp_path, "T. Hein", "a")
    assert list(json.loads((tmp_path / "users.json").read_text())["users"]) == ["T. Hein"]


def test_corrupt_user_file_denies_everyone(tmp_path: Path) -> None:
    (tmp_path / "users.json").write_text("{not json")
    assert not verify(tmp_path, "T. Hein", "x")
