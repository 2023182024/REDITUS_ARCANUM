"""Show startup progress while Pico2D loads the game's images."""

from __future__ import annotations

from pathlib import Path

import pico2d as p2d

from display import present_canvas
from ui import BattleScreen, HEIGHT, WIDTH


class LoadingScreen:
    def __init__(self, asset_root: Path) -> None:
        self.background = p2d.load_image(str(asset_root / "images" / "start_screen.png"))
        self.title_font = p2d.load_font(BattleScreen._font_path(asset_root, "title"), 28)
        self.label_font = p2d.load_font(BattleScreen._font_path(asset_root, "ui"), 17)

    def draw(self, progress: float, message: str) -> None:
        p2d.clear_canvas()
        self.background.draw(WIDTH // 2, HEIGHT // 2, WIDTH, HEIGHT)
        p2d.draw_rectangle(285, 39, 995, 202, 15, 20, 32, filled=True)
        p2d.draw_rectangle(285, 39, 995, 202, 195, 153, 83, filled=False)
        self.title_font.draw(345, 163, "REDITUS ARCANUM", (232, 204, 143))
        self.label_font.draw(345, 117, message, (229, 231, 237))
        p2d.draw_rectangle(345, 69, 935, 85, 47, 55, 69, filled=True)
        filled = round(590 * max(0.0, min(1.0, progress)))
        if filled:
            p2d.draw_rectangle(345, 69, 345 + filled, 85, 205, 169, 96, filled=True)
        p2d.draw_rectangle(345, 69, 935, 85, 195, 153, 83, filled=False)
        present_canvas()
        p2d.SDL_PumpEvents()
