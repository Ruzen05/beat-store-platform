"""Configuration for beat-store-platform."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    """Application storage paths."""

    db_path: Path
    preview_dir: Path


def load_settings(
    db_path: str | Path | None = None,
    preview_dir: str | Path | None = None,
) -> Settings:
    """Load database and preview directory settings."""
    load_dotenv()
    raw_db = db_path or os.getenv("BEATSTORE_DB_PATH", "data/beatstore.db")
    raw_prev = preview_dir or os.getenv("BEATSTORE_PREVIEW_DIR", "data/previews")
    return Settings(db_path=Path(raw_db), preview_dir=Path(raw_prev))
