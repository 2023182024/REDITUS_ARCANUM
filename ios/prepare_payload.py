"""Stage one iOS app payload from the shared game source and assets.

The generated directory is a build artifact; game resources stay in their
original locations in the repository.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = ("prototype", "images", "fonts", "BGM", "soundeffects")


def _ignore(directory: str, names: list[str]) -> set[str]:
    path = Path(directory)
    ignored = {name for name in names if name == "__pycache__" or name.endswith((".pyc", ".pyo"))}
    if path.name == "prototype":
        ignored.update({"tests", "README.md"} & set(names))
    return ignored


def prepare(destination: Path) -> Path:
    destination = destination.resolve()
    if destination == ROOT or ROOT.is_relative_to(destination):
        raise ValueError("빌드 출력 폴더를 저장소 루트나 상위 폴더에 둘 수 없습니다.")
    if any(destination.is_relative_to(ROOT / name) for name in SOURCE_DIRS):
        raise ValueError("빌드 출력 폴더를 복사할 리소스 폴더 안에 둘 수 없습니다.")
    if destination.exists() and any(destination.iterdir()):
        raise FileExistsError(f"빌드 출력 폴더가 비어 있지 않습니다: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "main.py", destination / "main.py")
    for name in SOURCE_DIRS:
        source = ROOT / name
        if not source.is_dir():
            raise FileNotFoundError(source)
        shutil.copytree(source, destination / name, ignore=_ignore)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", nargs="?", type=Path,
        default=ROOT / "build" / "ios-source",
    )
    args = parser.parse_args()
    print(prepare(args.destination))
