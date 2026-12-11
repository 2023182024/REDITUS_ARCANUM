# REDITUS ARCANUM

속도 순서로 행동하는 턴제 카드 전투 게임입니다. 시작 캐릭터를 고르고 1층부터 3층까지 지도의 노드를 따라 진행합니다.

## 실행

`dist` 디렉터리에서 운영체제에 맞는 배포 파일을 **개별 다운로드**하세요.

- Windows: [Windows 배포 ZIP](dist/REDITUS_ARCANUM_windows_x64.zip)을 풀고 `REDITUS_ARCANUM.exe`를 실행합니다.
- Android: [Android 배포 ZIP](dist/REDITUS_ARCANUM_Android_Release.zip)을 풀어 APK를 설치합니다. [APK만 다운로드](dist/reditusarcanum-0.1.4-arm64-v8a-release.apk)해도 됩니다.

큰 배포 파일은 Git LFS로 저장됩니다. 저장소 전체를 Git으로 복제할 때는 Git LFS가 필요합니다. `iOS_build_inputs.zip`은 iPad 설치 파일이 아닙니다.

64비트 Windows 배포본에서는 `REDITUS_ARCANUM.exe`를 실행합니다. 실행 파일과 함께 제공되는 `_internal` 폴더를 같은 위치에 두어야 하며, 대상 PC에 Python이나 Pico2D를 설치할 필요가 없습니다. 빌드 방법은 [windows/README.md](windows/README.md)를 참고하세요.

개발용 `run_game.bat`는 별도로 준비한 `runtime/windows-x64` 폴더가 있을 때 사용할 수 있습니다.

Android용 APK 빌드 준비와 터치 조작은 [android/README.md](android/README.md)를 참고하세요.

개발 환경에서 직접 실행하려면 다음 명령을 사용합니다.

```powershell
python -m pip install -r prototype/requirements.txt
python prototype/main.py
```

게임 창의 크기를 바꾸면 UI와 유닛이 같은 비율로 확대·축소됩니다. 화면비가 달라질 때는 게임 화면을 중앙에 맞추고 남는 부분에 공용 장식 이미지를 출력합니다.

## 기본 규칙

- 전투 시작 시 캐릭터마다 자신의 덱에서 카드 3장을 뽑습니다. 손패는 최대 5장입니다.
- 매 턴 속도가 높은 유닛부터 행동합니다. 아군은 카드 한 장으로 공격하거나 휴식할 수 있습니다.
- 공격 타이밍은 `MISS`·`GOOD`·`PERFECT`로 판정합니다. 적이 공격할 때도 타이밍에 맞춰 방어하며, 네이라의 `PERFECT` 방어는 회피가 됩니다.
- 사용한 카드는 버림패로 갑니다. 덱이 비면 버림패를 섞어 다시 뽑습니다. 휴식하면 카드를 보충하고 적의 표적이 될 확률이 낮아집니다.
- 같은 층에서 잃은 체력은 다음 전투에도 유지되며, 다음 층으로 올라가면 파티가 완전히 회복됩니다. 파티가 전멸하면 전투 시작 전 상태로 재도전하거나 시작 화면으로 돌아갈 수 있습니다.
- 전투 승리 후 적의 스킬을 골라 캐릭터의 덱에 추가하거나 카드 보상을 포기하고 코인 20개를 받을 수 있습니다. 일반 카드의 덱 한도는 캐릭터당 9장, 유물 한도는 3개입니다.
- 상점에서 코인으로 카드·유물·캐릭터 영입·강화·회복 등을 구매할 수 있습니다. 3층 보스를 처치하면 게임을 클리어합니다.

## 조작

- 방향키 또는 `WASD`, 마우스로 카드와 공격 대상을 고릅니다. `Space` 또는 클릭으로 선택합니다.
- 공격·방어 **타이밍 판정은 `Space`만** 사용합니다. 홀드형 공격은 `Space`를 누르고 있다가 놓아 판정합니다.
- 적 선택 중 `Q` 또는 취소 버튼을 누르면 카드 선택으로 돌아갑니다. `Esc`는 시작 화면으로 돌아가기 확인 창을 엽니다.

처음 플레이한다면 시작 화면의 **튜토리얼**에서 공격, 방어, 행동 순서와 휴식을 연습할 수 있습니다.
