"""Local filesystem storage adapter."""

from __future__ import annotations

from pathlib import Path
from typing import BinaryIO

from app.core.config import get_settings


class LocalStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.root = Path(self.settings.storage_root)
        self.root.mkdir(parents=True, exist_ok=True)

    def save(self, file_obj: BinaryIO, filename: str, assessment_id: str) -> Path:
        dest_dir = self.root / str(assessment_id)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / filename
        with dest_path.open("wb") as f:
            f.write(file_obj.read())
        return dest_path
