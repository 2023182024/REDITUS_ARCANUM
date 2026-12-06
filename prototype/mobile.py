"""Small Android adaptations shared by the existing game screens."""

from __future__ import annotations

import os
import sys
from ctypes import CDLL
from ctypes import util as ctypes_util


_SDL_LIBRARIES = frozenset(("SDL2", "SDL2_image", "SDL2_mixer", "SDL2_ttf"))


def is_android() -> bool:
    return sys.platform == "android" or bool(os.environ.get("ANDROID_PRIVATE"))


def configure_android_sdl() -> None:
    """Make the SDL bootstrap's already-loaded libraries visible to PySDL2.

    Android does not provide the desktop ldconfig lookup used by
    ctypes.util.find_library. The SDL2 bootstrap loads these sonames before
    the Python entrypoint runs, so PySDL2 can open them by soname directly.
    """
    for name in _SDL_LIBRARIES:
        CDLL(f"lib{name}.so")

    original_find_library = ctypes_util.find_library

    def android_find_library(name: str) -> str | None:
        if name in _SDL_LIBRARIES:
            return f"lib{name}.so"
        return original_find_library(name)

    ctypes_util.find_library = android_find_library
    os.environ.setdefault("PYSDL2_DLL_PATH", "system")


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
