"""Create a single ZIP of the shared game source and assets for the macOS build."""

from __future__ import annotations

import argparse
import tempfile
import zipfile
from pathlib import Path

from prepare_payload import ROOT, prepare


def create_bundle(destination: Path) -> Path:
    destination = destination.resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="reditus_ios_source_") as temp_dir:
        staged = prepare(Path(temp_dir) / "game")
        with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(staged.rglob("*")):
                if path.is_file():
                    archive.write(path, Path("game") / path.relative_to(staged))
            archive.write(ROOT / "ios" / "README.md", "README_iOS.md")
            archive.write(ROOT / "ios" / "package_signed_ipa.py", "package_signed_ipa.py")
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", nargs="?", type=Path,
        default=ROOT / "dist" / "REDITUS_ARCANUM_iOS_build_inputs.zip",
    )
    args = parser.parse_args()
    print(create_bundle(args.destination))
