# iPhone 이식 상태

이 디렉터리는 기존 게임 코드와 리소스를 iOS 앱에 넣기 위한 준비 작업입니다. 현재 **iPhone에서 실행 가능한 앱이나 서명된 IPA는 생성되지 않았습니다.**

## 준비된 부분

- `main.py`가 iOS에서 앱 내부의 동적 SDL2, SDL2_image, SDL2_mixer, SDL2_ttf 프레임워크를 찾도록 준비했습니다.
- iOS에서 터치 입력을 Android와 같은 게임 조작으로 전달합니다.
- 클리어 기록을 앱의 `Documents/save/progress.json`에 저장합니다.
- `python ios/prepare_payload.py`로 게임 코드와 기존 리소스를 `build/ios-source/`에 모읍니다. 저장소 안에 별도의 리소스 사본을 추가하지 않습니다.

## IPA를 만들기 전에 필요한 검증

1. macOS와 Xcode에서 iOS용 Python, Pico2D, PySDL2, SDL2 및 확장 프레임워크를 하나의 앱으로 빌드합니다. `pico2d`의 기본 의존성인 `PySDL2-DLL`은 데스크톱용 바이너리이므로 iOS 빌드에는 그대로 넣지 않습니다.
2. SDL 연결 방식을 검증합니다. Kivy iOS가 제공하는 SDL2 레시피는 정적 라이브러리를 만들지만, 현재 PySDL2 설정은 앱에 포함된 **동적 프레임워크**를 요구합니다. 정적 빌드 결과를 그대로 연결하면 게임이 시작되지 않습니다.
3. 실제 iPhone에서 앱 시작, 터치 판정, 소리, 재실행 후 기록 보존을 확인합니다.
4. 배포 방식에 맞는 Apple 서명 인증서와 프로비저닝 프로파일로 IPA를 내보냅니다.

Windows의 `.exe`와 Android의 APK는 iPhone에서 실행되지 않습니다. `ios/prepare_payload.py`는 앱 소스만 준비하며, Xcode 프로젝트나 IPA를 만들지 않습니다.
