"""Minimal persistent campaign unlocks."""

import json
import os
import sys
from pathlib import Path


def _progress_file(project_root: Path) -> Path:
    # Android bundles project resources read-only; keep records in app storage.
    private_dir = os.environ.get("ANDROID_PRIVATE")
    if private_dir:
        root = Path(private_dir)
    elif sys.platform == "ios":
        root = Path.home() / "Documents"
    elif getattr(sys, "frozen", False):
        local_data = os.environ.get("LOCALAPPDATA")
        root = (Path(local_data) if local_data else Path.home()) / "REDITUS_ARCANUM"
    else:
        root = project_root
    return root / "save" / "progress.json"


def _load_progress(project_root: Path) -> dict:
    try:
        data = json.loads(_progress_file(project_root).read_text(encoding="utf-8"))
    except (OSError, ValueError, AttributeError):
        return {}
    return data if isinstance(data, dict) else {}


def final_clear_unlocked(project_root: Path) -> bool:
    return _load_progress(project_root).get("final_clear") is True


def clear_turn_records(project_root: Path) -> list[int]:
    records = _load_progress(project_root).get("clear_turns", [])
    if not isinstance(records, list):
        return []
    return [turns for turns in records if type(turns) is int and turns > 0]


def record_final_clear(project_root: Path, turns: int | None = None) -> None:
    if turns is not None and (type(turns) is not int or turns <= 0):
        raise ValueError("클리어 턴 수는 양의 정수여야 합니다.")
    data = _load_progress(project_root)
    data["final_clear"] = True
    if turns is not None:
        data["clear_turns"] = [*clear_turn_records(project_root), turns]
    _save_progress(project_root, data)


def delete_clear_turn_records(project_root: Path) -> None:
    data = _load_progress(project_root)
    data.pop("clear_turns", None)
    _save_progress(project_root, data)


def _save_progress(project_root: Path, data: dict) -> None:
    path = _progress_file(project_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)
