# REDITUS ARCANUM

## 실행

프로젝트 루트에서 `python prototype/main.py`를 실행합니다. Python 환경에 `pico2d`가 필요합니다.

## 배경 음악과 출처

음원은 `BGM/`에 보관합니다. 아래 곡은 원본 파일을 배포 페이지에서 내려받은 것이며, 게임은 마무리 구간이 있는 곡을 지정된 시점까지만 재생한 뒤 처음부터 다시 재생합니다.

| 사용 화면 | 파일 | 제작자 · 라이선스 | 인터넷 출처 | 반복 시점 |
| --- | --- | --- | --- | --- |
| 메인 화면·시작 캐릭터 선택 | `Evening%20Fall%20-%20Harp.mp3` | Kevin MacLeod · CC BY 4.0 | [Evening Fall (Harp)](https://www.incompetech.com/music/royalty-free/index.html?isrc=USUAN1100236) | 134.5초 |
| 최종 보스 클리어 후 메인 화면·시작 캐릭터 선택 | `Harp.mp3` | https://lpc.opengameart.org/content/soft-mysterious-harp-loop | — | 파일 전체 반복 |
| 1·2층 스테이지 선택 | `great_labyrinth_bpm160.ogg` | MintoDog · CC0 | [Great Labyrinth](https://opengameart.org/node/155823) | 파일 전체 반복 |
| 3층 스테이지 선택, 1·2층 정예·층 보스 | `Vehicle - OGA - Col Legno.wav` | Vehicle · CC0 | [Col Legno](https://opengameart.org/content/col-legno) | 64.25초 |
| 1·2층 일반 전투 | `Battle in the winter.mp3` | Johan Brodd (jobromedia) · CC BY 3.0 | [Battle in the winter](https://opengameart.org/content/battle-in-the-winter) | 254.0초 |
| 3층 전투 | `battleThemeA.mp3` | cynicmusic · CC0 | [Battle Theme A](https://opengameart.org/content/battle-theme-a) | 93.75초 |
| 최종 보스 1페이즈 | `Heart of Machine.mp3` | Alexandr Zhelanov · CC BY 3.0 | [Heart of Machine](https://opengameart.org/content/heart-of-machine) | 227.75초 |
| 최종 보스 2페이즈 도입 | `boss_battle_#2_metal_loop.wav` | nene · CC0 | [Boss Battle #2 (Symphonic Metal)](https://opengameart.org/content/boss-battle-2-symphonic-metal) | 1회 재생 |
| 최종 보스 2페이즈 반복 | `boss_battle_#2_metal_opening.wav` | nene · CC0 | [Boss Battle #2 (Symphonic Metal)](https://opengameart.org/content/boss-battle-2-symphonic-metal) | 파일 전체 반복 |
| 최종 보스 클리어·결과 화면 | `hero_reprise.wav` | nene · CC0 | [Hero's Reprise](https://opengameart.org/content/heros-reprise) | 1회 재생 |

`Boss Battle #2`의 배포 페이지에는 ZIP 내부의 `loop`와 `opening` 파일명이 서로 바뀌었다고 명시돼 있습니다. 따라서 파일명 기준 `loop`를 한 번 재생한 다음 `opening`을 반복합니다. 반복 시점은 원곡의 종료 페이드 구간을 제외하도록 정한 값이며, `prototype/bgm.py`에서 조정할 수 있습니다.
