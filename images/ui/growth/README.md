# 강화 화면 리소스와 실행 캡처

- 프레임 이미지: `python tools/make_growth_ui_art.py`로 재생성합니다. Pillow는 제작 도구에만 필요하며 게임 실행에는 필요하지 않습니다.
- `previews/stat_choice.png`, `previews/roulette.png`, `previews/level_up_result.png`: Pico2D 소프트웨어 렌더러에서 실제 `CampaignScreen` 그리기 함수를 실행해 캡처한 1280×720 화면입니다.
- 캡처 예시: 아델린 Lv.2 → Lv.3, 공격력 선택 및 룰렛 보너스 +7. `python tools/capture_growth_ui.py`로 다시 캡처할 수 있습니다.
