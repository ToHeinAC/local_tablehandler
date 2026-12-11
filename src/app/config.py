"""Configuration from environment variables (pure: the mapping is passed in)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@dataclass(frozen=True)
class Config:
    admins: tuple[str, ...]
    data_dir: Path


def load_config(env: Mapping[str, str]) -> Config:
    """Read the keys listed in ``.env.example``; empty values mean the default."""
    raw_admins = env.get("ADMIN_USERS", "").strip() or "T. Hein"
    return Config(
        admins=tuple(a.strip() for a in raw_admins.split(",") if a.strip()),
        data_dir=Path(env.get("DATA_DIR", "").strip() or DEFAULT_DATA_DIR),
    )
