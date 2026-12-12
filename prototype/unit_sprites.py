"""Battle unit textures and their foot-anchored defeat animation."""

import ctypes
import math
from dataclasses import dataclass
from pathlib import Path

import pico2d as p2d


def _texture(surface) -> p2d.Image:
    texture = p2d.SDL_CreateTextureFromSurface(p2d.pico2d.renderer, surface)
    if not texture:
        raise RuntimeError(f"Could not create unit texture: {p2d.SDL_GetError()!r}")
    return p2d.Image(texture)


def load_unit_sprites(path: Path) -> tuple[p2d.Image, p2d.Image]:
    source = p2d.IMG_Load(str(path).encode("utf-8"))
    if not source:
        raise OSError(f"Could not load unit sprite: {path}")
    try:
        rgba = p2d.SDL_ConvertSurfaceFormat(source, p2d.SDL_PIXELFORMAT_RGBA32, 0)
    finally:
        p2d.SDL_FreeSurface(source)
    if not rgba:
        raise RuntimeError(f"Could not convert unit sprite: {path}")
    try:
        color = _texture(rgba)
        if p2d.SDL_LockSurface(rgba) != 0:
            raise RuntimeError(f"Could not read unit pixels: {path}")
        try:
            surface = rgba.contents
            pixels = bytearray(ctypes.string_at(surface.pixels, surface.pitch * surface.h))
            # Compute grayscale luminance in place of RGB, preserving alpha.
            gray = bytes(
                (77 * red + 150 * green + 29 * blue + 128) >> 8
                for red, green, blue in zip(pixels[0::4], pixels[1::4], pixels[2::4])
            )
            pixels[0::4] = pixels[1::4] = pixels[2::4] = gray
            ctypes.memmove(surface.pixels, bytes(pixels), len(pixels))
        finally:
            p2d.SDL_UnlockSurface(rgba)
        return color, _texture(rgba)
    finally:
        p2d.SDL_FreeSurface(rgba)


@dataclass
class UnitSpritePose:
    x: int
    y: float
    width: int
    height: int
    defeated_at: float | None = None

    def draw_defeat(self, gray: p2d.Image, now: float, trembles: bool = False) -> bool:
        if self.defeated_at is None:
            self.defeated_at = now
        # Briefly show the full grayscale silhouette before the top falls.
        elapsed = now - self.defeated_at
        progress = max(0.0, (elapsed - 0.12) / 0.50)
        if progress >= 1:
            return False
        height = max(1, round(self.height * (1 - progress * progress)))
        bottom = self.y - self.height / 2
        x = self.x
        if trembles:
            amplitude = self.width * 0.04 * (1 - progress)
            x += round(amplitude * math.sin(math.tau * 8 * elapsed))
        gray.draw(x, bottom + height / 2, self.width, height)
        return True
