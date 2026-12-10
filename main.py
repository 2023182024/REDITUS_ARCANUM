"""Mobile SDL2 entry point; runs the same prototype and asset tree."""

from __future__ import annotations

import sys
from pathlib import Path
from types import ModuleType


def main() -> None:
    game_root = Path(__file__).resolve().parent
    sys.path.insert(0, str(game_root / "prototype"))

    from mobile import configure_android_sdl, configure_ios_sdl, is_android, is_ios

    if is_android():
        # Pico2D imports this desktop-only optional package unconditionally.
        # SDL shared libraries come from python-for-android's SDL2 bootstrap.
        sys.modules.setdefault("sdl2dll", ModuleType("sdl2dll"))
        configure_android_sdl()
    elif is_ios():
        # PySDL2 locates the signed SDL frameworks through ctypes on iOS.
        sys.modules.setdefault("sdl2dll", ModuleType("sdl2dll"))
        configure_ios_sdl(game_root)

    from prototype.main import main as run_game

    run_game()


if __name__ == "__main__":
    main()
