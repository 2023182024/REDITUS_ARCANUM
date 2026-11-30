"""Minimal persistent campaign unlocks."""

import json
from pathlib import Path


def _progress_file(project_root: Path) -> Path:
    return project_root / "save" / "progress.json"


def final_clear_unlocked(project_root: Path) -> bool:
    try:
        return json.loads(_progress_file(project_root).read_text(encoding="utf-8")).get("final_clear", False) is True
    except (OSError, ValueError, AttributeError):
        return False


def record_final_clear(project_root: Path) -> None:
    path = _progress_file(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"final_clear": True}), encoding="utf-8")
    temporary.replace(path)
