# Windows 실행 파일

PowerShell에서 저장소 루트 기준으로 `powershell -ExecutionPolicy Bypass -File windows/build.ps1`을 실행하면 `dist/REDITUS_ARCANUM/REDITUS_ARCANUM.exe`가 생성됩니다. 스크립트는 `.venv`에 빌드 도구를 설치합니다. 오류를 터미널에서 확인하려면 `-Console` 옵션으로 빌드할 수 있습니다.

배포할 때는 `dist/REDITUS_ARCANUM` **폴더 전체**를 전달합니다. `.exe` 옆의 `_internal` 폴더에 Python, Pico2D, SDL 및 게임 리소스가 들어 있으므로 대상 PC에 별도 Python 설치가 필요하지 않습니다. 64비트 Windows용 빌드입니다.

클리어 기록은 `%LOCALAPPDATA%/REDITUS_ARCANUM/save/progress.json`에 저장됩니다.
