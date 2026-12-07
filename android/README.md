# Android 빌드 및 배포

이 프로젝트의 Android 배포 파일은 `.exe`가 아닌 APK입니다. `buildozer.spec`는 저장소 루트의 `main.py`를 진입점으로 사용하며, `prototype/`의 게임 코드와 기존 `images/`, `fonts/`, `BGM/`, `soundeffects/`를 그대로 묶습니다. 모바일용 리소스 사본은 만들지 않습니다.

## 조작

- 카드는 터치해 선택하고, 적도 터치해 지정합니다. 지도는 손가락으로 드래그합니다.
- 공격·방어 타이밍은 화면을 터치해 판정합니다. 홀드 공격은 화면을 누르고 있다가 손을 떼어 판정합니다.
- Android 뒤로 가기는 기존 Esc 동작을 사용합니다.
- 클리어 기록은 앱 내부 저장소의 `save/progress.json`에 기록됩니다.

## 빌드와 검증

Buildozer의 Android 빌드는 Linux 또는 Windows의 WSL2에서 실행합니다. [공식 설치 절차](https://buildozer.readthedocs.io/en/1.5.0/installation.html)에 따라 Buildozer와 Android SDK/NDK를 준비한 뒤, 저장소 루트에서 다음을 실행합니다.

```sh
buildozer android debug
```

생성된 APK는 `bin/`에 저장됩니다. 기기에 설치한 후 시작 화면, 카드 터치, 지도 드래그, 일반·홀드 판정, 뒤로 가기, 재실행 후 클리어 기록 보존을 확인해야 합니다. 로컬 Windows에서는 Buildozer를 실행하지 않고 GitHub Actions에서 빌드합니다. 2026-12-07 Android 16 테스트 패드(SM_X620)에서 별도 패키지의 0.1.4 디버그 APK가 시작 화면과 전투 화면을 실행하고, 전투 중 시스템 뒤로 가기에서 시작 화면 복귀 확인 창을 띄우는 것을 확인했습니다. 모든 전투·지도 기능과 장기 실행 안정성은 아직 검증하지 않았습니다.

관리자 권한이 없는 Windows에서도 빌드를 시작할 수 있도록 `.github/workflows/android-apk.yml`에 수동 실행 워크플로를 준비했습니다. GitHub Actions의 [빌드 실행 47603342937](https://github.com/2023182024/REDITUS_ARCANUM/actions/runs/47603342937)에서 arm64 APK가 생성되었습니다. APK 압축 무결성과 Python, SDL, 이미지, 폰트, 음악 포함 여부를 확인했습니다. `.github/workflows/android-smoke.yml`은 별도 실행 검사 작업이며 이 배포본에 대해서는 실행 검증을 요구하지 않습니다.

릴리즈 빌드는 `.github/workflows/android-release.yml`에서 서명 전 APK로 생성합니다. 다운로드한 APK는 로컬 `.android-signing/`의 키와 `.android-tools/`의 Google Build Tools를 사용해 `powershell -ExecutionPolicy Bypass -File android/sign_release.ps1`로 서명합니다. 개인 키와 암호는 GitHub로 전송하지 않습니다. 서명 키를 분실하면 같은 앱의 후속 릴리즈에 사용할 수 없으므로 안전하게 백업해야 합니다.

서명된 APK를 한 번에 전달할 폴더와 ZIP으로 묶으려면 저장소 루트에서 `powershell -ExecutionPolicy Bypass -File android/package_distribution.ps1`을 실행합니다. 산출물은 `dist/REDITUS_ARCANUM_Android_Release/`와 `dist/REDITUS_ARCANUM_Android_Release.zip`입니다. 설치 안내는 [DISTRIBUTION_README.md](DISTRIBUTION_README.md)에 있습니다.

GitHub Actions는 러너에 설치된 정식 Android SDK를 사용합니다. Buildozer가 미제공 시험 버전의 Build Tools를 자동 선택하는 문제를 피하기 위해 SDK 자동 업데이트를 건너뜁니다.

`pico2d==1.5.1`의 설치 메타데이터는 데스크톱 전용 `PySDL2-DLL`을 요구하므로, `android/recipes/pico2d`에서 이를 제외하고 설치합니다. 실행 진입점은 Pico2D의 불필요한 `sdl2dll` import를 Android에서만 비워 두며, PySDL2가 python-for-android SDL2 bootstrap의 공유 라이브러리를 이름으로 찾도록 설정합니다. `android` 요구사항은 Python 3.14의 `ctypes.util`이 시작 시 가져오는 `android._ctypes_library_finder`를 제공합니다. 이 모듈이 없으면 이미지 로딩 이전에 `ModuleNotFoundError`로 종료됩니다.

`android/recipes/pysdl2`는 PySDL2 0.9.17의 실제 PyPI 소스 아카이브 경로를 사용합니다. python-for-android 기본 레시피의 오래된 대문자 파일 경로는 해당 버전에서 404를 반환합니다.
