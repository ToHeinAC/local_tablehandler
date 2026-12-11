"""Configuration from environment variables (pure: the mapping is passed in)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MODEL_2B = "granite_docling_v2_2b"
MODEL_500M = "granite_docling_v2_500m"
MODELS = {"2b": MODEL_2B, "500m": MODEL_500M}  # DEFAULT_MODEL value -> Docling preset


@dataclass(frozen=True)
class Config:
    admins: tuple[str, ...]
    data_dir: Path
    default_model: str


def load_config(env: Mapping[str, str]) -> Config:
    """Read the keys listed in ``.env.example``; empty values mean the default.

    Raises ValueError for an unknown ``DEFAULT_MODEL``, so a typo can't pick a model silently.
    """
    model = env.get("DEFAULT_MODEL", "").strip().lower() or "2b"
    if model not in MODELS:
        raise ValueError(f"DEFAULT_MODEL must be one of {', '.join(MODELS)}, not {model!r}")
    raw_admins = env.get("ADMIN_USERS", "").strip() or "T. Hein"
    return Config(
        admins=tuple(a.strip() for a in raw_admins.split(",") if a.strip()),
        data_dir=Path(env.get("DATA_DIR", "").strip() or DEFAULT_DATA_DIR),
        default_model=MODELS[model],
    )
