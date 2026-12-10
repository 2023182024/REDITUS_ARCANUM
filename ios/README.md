# iPad 배포 준비 상태

**현재 ZIP은 iOS 빌드 입력물이며 iPad 설치 파일이 아닙니다.** Xcode 프로젝트, iOS용 Python/Pico2D/SDL2 빌드, 서명된 IPA는 아직 없습니다. 앱이 실행된다고 검증한 상태도 아닙니다.

## 준비된 부분

- 게임 코드의 iOS 플랫폼 분기, 터치 입력, 앱 `Documents/save/progress.json` 저장 경로
- 앱에 포함할 게임 코드와 기존 리소스의 일괄 수집: `python ios/prepare_payload.py`
- Mac으로 옮길 입력물 ZIP 생성: `python ios/create_source_bundle.py`
- Ad Hoc 서명된 IPA의 코드 서명을 확인하고 설치 안내와 함께 ZIP으로 묶는 도구: `python ios/package_signed_ipa.py <IPA> <출력 ZIP>` (macOS에서 실행)

리소스 원본은 한 벌만 유지하며, `build/`와 `dist/`에 생성되는 사본은 빌드 산출물입니다.

## iPad 설치 파일까지 남은 작업

1. Mac에 현재 macOS와 호환되는 **Xcode 전체 앱**을 설치하고 최초 실행 시 추가 구성 요소 설치를 완료합니다. Command Line Tools만으로는 iOS 앱을 빌드할 수 없습니다.
2. Python을 내장하는 Xcode 앱을 만들고 iOS용 Pico2D 및 PySDL2를 설치합니다. `pico2d`의 기본 종속성 `PySDL2-DLL`은 데스크톱용이므로 iOS에 그대로 넣을 수 없습니다.
3. iOS용 SDL2, SDL2_image, SDL2_mixer, SDL2_ttf **동적 프레임워크**를 앱 `Frameworks/`에 넣고 서명합니다. 현재 `prototype/mobile.py`는 이 경로를 요구합니다. 정적 SDL 레시피를 그대로 연결하면 실행되지 않습니다.
4. 실제 iPad에서 시작, 터치/타이밍 판정, 사운드, 재실행 후 저장을 확인합니다.
5. 직접 배포용으로 Apple Developer Program 팀, 등록된 iPad의 UDID, Ad Hoc 프로비저닝 프로파일, 배포 인증서를 준비하고 Xcode에서 IPA를 내보냅니다. 기기마다 UDID 등록이 필요합니다.
6. Mac에서 `python ios/package_signed_ipa.py <서명된.ipa> dist/REDITUS_ARCANUM_iPad_AdHoc.zip`을 실행합니다. 결과 ZIP에는 IPA와 설치 안내가 들어갑니다.

현재 1단계와 5단계에 필요한 Xcode 및 Apple 개발자 팀/UDID가 준비되지 않았습니다. 따라서 **설치 가능한 IPA나 배포 ZIP은 만들 수 없습니다.** 개인 인증서, 프로비저닝 프로파일, UDID는 저장소에 커밋하거나 채팅에 올리지 마세요.

참고: [Python iOS 내장 방식](https://docs.python.org/3.14/using/ios.html), [Xcode iOS 빌드](https://developer.apple.com/xcode/), [Ad Hoc 프로비저닝](https://developer.apple.com/help/account/provisioning-profiles/create-an-ad-hoc-provisioning-profile/)
