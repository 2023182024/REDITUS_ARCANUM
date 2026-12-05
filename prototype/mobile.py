"""Small Android adaptations shared by the existing game screens."""

from __future__ import annotations

import os
import sys


def is_android() -> bool:
    return sys.platform == "android" or bool(os.environ.get("ANDROID_PRIVATE"))


def touch_timing_action(phase: str, *, pressed: bool) -> str | None:
    """Translate one primary-finger mouse event into a timing key action."""
    if pressed and phase in ("hold_wait", "attack_timing", "defense_timing"):
        return "press"
    if not pressed and phase == "hold_timing":
        return "release"
    return None


def mobile_instruction(text: str) -> str:
    return (
        text.replace("스페이스바를 눌러", "화면을 터치해")
        .replace("스페이스바로 판정", "화면을 터치해 판정")
        .replace("Esc를 누르고", "뒤로 가기를 누르고")
        .replace("클릭한 다음", "터치한 다음")
    )
