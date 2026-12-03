"""Capture actual Pico2D growth screens with SDL's software renderer."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_RENDER_DRIVER", "software")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from PIL import Image
import pico2d as p2d


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "prototype"))

from campaign_ui import CampaignScreen  # noqa: E402
from ui import HEIGHT, WIDTH  # noqa: E402
from units import create_party  # noqa: E402


def capture(path: Path) -> None:
    surface = p2d.SDL_CreateRGBSurfaceWithFormat(
        0, WIDTH, HEIGHT, 32, p2d.SDL_PIXELFORMAT_RGBA32,
    )
    if not surface:
        raise RuntimeError("Could not create screenshot surface")
    try:
        result = p2d.SDL_RenderReadPixels(
            p2d.pico2d.renderer, None, p2d.SDL_PIXELFORMAT_RGBA32,
            surface.contents.pixels, surface.contents.pitch,
        )
        if result != 0:
            raise RuntimeError(f"Could not read the game renderer: {p2d.SDL_GetError()!r}")
        pixels = ctypes.string_at(surface.contents.pixels, surface.contents.pitch * HEIGHT)
        image = Image.frombytes("RGBA", (WIDTH, HEIGHT), pixels, "raw", "RGBA",
                                surface.contents.pitch, 1)
        path.parent.mkdir(parents=True, exist_ok=True)
        image.convert("RGB").save(path, optimize=True)
    finally:
        p2d.SDL_FreeSurface(surface)


def main() -> None:
    p2d.SDL_SetHint(p2d.SDL_HINT_RENDER_SCALE_QUALITY, b"2")
    p2d.open_canvas(WIDTH, HEIGHT)
    try:
        screen = CampaignScreen(ROOT)
        hero = create_party(["A"])[0]
        hero.level_up("hp", 5)
        before = {
            "level": hero.level, "hp": hero.hp, "max_hp": hero.max_hp,
            "attack": hero.attack, "speed": hero.speed,
        }
        roll_range = hero.level_up_roll_range("attack")
        output = ROOT / "images" / "ui" / "growth" / "previews"
        screen.draw_level_up(hero, "attack", False, 0, roll_range, 200,
                             present=False)
        capture(output / "stat_choice.png")
        screen.draw_level_up(hero, "attack", True, 7, roll_range, 200,
                             present=False)
        capture(output / "roulette.png")
        hero.level_up("attack", 7)
        after = {
            "level": hero.level, "hp": hero.hp, "max_hp": hero.max_hp,
            "attack": hero.attack, "speed": hero.speed,
        }
        screen.draw_level_up_result(hero.name, "공격력", 7, before, after,
                                    present=False)
        capture(output / "level_up_result.png")
        print(f"Captured growth screens in {output}")
    finally:
        p2d.close_canvas()


if __name__ == "__main__":
    main()
