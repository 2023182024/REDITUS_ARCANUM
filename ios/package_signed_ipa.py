"""Verify and package a signed iPad IPA for direct distribution.

Run this on the Mac that exported the IPA. This does not create or sign an IPA.
"""

from __future__ import annotations

import argparse
import hashlib
import plistlib
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path


def package(ipa: Path, destination: Path) -> Path:
    if sys.platform != "darwin":
        raise RuntimeError("서명 검증에는 macOS와 Xcode가 필요합니다.")
    ipa = ipa.resolve(strict=True)
    destination = destination.resolve()
    if destination == ipa:
        raise ValueError("출력 ZIP과 입력 IPA 경로가 같습니다.")
    with zipfile.ZipFile(ipa) as archive:
        apps = [name for name in archive.namelist()
                if name.startswith("Payload/") and name.count("/") == 2
                and name.endswith(".app/Info.plist")]
        if len(apps) != 1:
            raise ValueError("IPA에 앱이 정확히 하나 있어야 합니다.")
        info = plistlib.loads(archive.read(apps[0]))
        app_dir = apps[0].removesuffix("/Info.plist")
        if f"{app_dir}/embedded.mobileprovision" not in archive.namelist():
            raise ValueError("기기 설치에 필요한 프로비저닝 프로파일이 없습니다.")
        bundle_id = info.get("CFBundleIdentifier", "")
        version = info.get("CFBundleShortVersionString", "")
        if not bundle_id or not version:
            raise ValueError("앱 식별자 또는 버전 정보가 없습니다.")
    with tempfile.TemporaryDirectory(prefix="reditus_ios_verify_") as temp_dir:
        with zipfile.ZipFile(ipa) as archive:
            archive.extractall(temp_dir)
        extracted_app = Path(temp_dir) / app_dir
        subprocess.run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(extracted_app)], check=True)
        subprocess.run(["codesign", "-dv", "--verbose=2", str(extracted_app)], check=True)
    hasher = hashlib.sha256()
    with ipa.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            hasher.update(chunk)
    digest = hasher.hexdigest()
    instructions = (
        f"REDITUS ARCANUM iPad 설치 파일\n"
        f"Bundle ID: {bundle_id}\nVersion: {version}\n"
        f"IPA SHA-256: {digest}\n\n"
        "등록된 iPad에만 설치할 수 있습니다. 기기 UDID가 이 앱의 Ad Hoc "
        "프로비저닝 프로파일에 포함되어 있어야 합니다.\n"
        "Apple Configurator 또는 Xcode Devices and Simulators에서 IPA를 설치하세요.\n"
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(ipa, ipa.name)
        archive.writestr("설치 안내.txt", instructions)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ipa", type=Path, help="Xcode에서 Ad Hoc으로 내보낸 서명된 IPA")
    parser.add_argument("zip", type=Path, help="배포할 ZIP 경로")
    args = parser.parse_args()
    print(package(args.ipa, args.zip))
