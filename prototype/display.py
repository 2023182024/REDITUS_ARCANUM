"""Decorate the unused area around Pico2D's aspect-preserving canvas."""

from __future__ import annotations

from ctypes import byref, c_int
from pathlib import Path

import pico2d as p2d


_margin_image: p2d.Image | None = None


def load_margin_image(asset_root: Path) -> None:
    global _margin_image
    _margin_image = p2d.load_image(str(asset_root / "images" / "ui" / "screen_margin.png"))


def margin_rects(
    output_width: int, output_height: int, canvas_width: int, canvas_height: int,
) -> tuple[tuple[int, int, int, int], ...]:
    """Return physical-pixel strips outside the centered logical canvas."""
    if min(output_width, output_height, canvas_width, canvas_height) <= 0:
        return ()
    scale = min(output_width / canvas_width, output_height / canvas_height)
    content_width = min(output_width, round(canvas_width * scale))
    content_height = min(output_height, round(canvas_height * scale))
    left = (output_width - content_width) // 2
    top = (output_height - content_height) // 2
    right = output_width - left - content_width
    bottom = output_height - top - content_height
    return tuple(rect for rect in (
        (0, 0, left, output_height),
        (output_width - right, 0, right, output_height),
        (left, 0, content_width, top),
        (left, output_height - bottom, content_width, bottom),
    ) if rect[2] > 0 and rect[3] > 0)


def present_canvas() -> None:
    """Fill letterbox strips after game drawing, then present the frame."""
    image = _margin_image
    if image is not None:
        core = p2d.pico2d
        renderer = core.renderer
        output_width, output_height = c_int(), c_int()
        core.SDL_GetRendererOutputSize(renderer, byref(output_width), byref(output_height))
        width, height = output_width.value, output_height.value
        canvas_width, canvas_height = core.canvas_width, core.canvas_height
        strips = margin_rects(width, height, canvas_width, canvas_height)
        if strips and core.SDL_RenderSetLogicalSize(renderer, 0, 0) == 0:
            scale = max(width / image.w, height / image.h)
            image_width = round(image.w * scale)
            image_height = round(image.h * scale)
            destination = core.SDL_Rect(
                (width - image_width) // 2, (height - image_height) // 2,
                image_width, image_height,
            )
            try:
                for x, y, strip_width, strip_height in strips:
                    clip = core.SDL_Rect(x, y, strip_width, strip_height)
                    core.SDL_RenderSetClipRect(renderer, byref(clip))
                    core.SDL_RenderCopy(renderer, image.texture, None, byref(destination))
            finally:
                core.SDL_RenderSetClipRect(renderer, None)
                core.SDL_RenderSetLogicalSize(renderer, canvas_width, canvas_height)
    p2d.update_canvas()
