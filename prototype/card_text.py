"""Pixel-width wrapping and paced scrolling for card descriptions."""

from __future__ import annotations

from collections.abc import Callable, Sequence


def wrap_card_lines(
    paragraphs: Sequence[str], max_width: int, measure: Callable[[str], int]
) -> list[str]:
    lines: list[str] = []
    for paragraph in paragraphs:
        current = ""
        for char in paragraph:
            candidate = current + char
            if current and measure(candidate) > max_width:
                lines.append(current.rstrip())
                current = char.lstrip()
            else:
                current = candidate
        lines.append(current.rstrip())
    return lines or [""]


def card_scroll_offset(
    content_height: float, viewport_height: float, elapsed: float, speed: float = 14.0
) -> float:
    overflow = max(0.0, content_height - viewport_height)
    if overflow == 0:
        return 0.0
    travel_time = overflow / speed
    cycle = 1.0 + travel_time + 1.0
    phase = max(0.0, elapsed) % cycle
    return min(overflow, max(0.0, phase - 1.0) * speed)
