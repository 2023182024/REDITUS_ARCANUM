"""Detect interruptions that should freeze the game's real-time sequences."""

from __future__ import annotations

from dataclasses import dataclass


RESIZE_SETTLE_SECONDS = 0.25
FRAME_STALL_SECONDS = 0.30


@dataclass(frozen=True)
class PauseChange:
    paused: bool
    started: bool = False
    resumed_after: float = 0.0


class WindowPause:
    def __init__(self) -> None:
        self.last_frame_at: float | None = None
        self.last_size: tuple[int, int] | None = None
        self.resize_at: float | None = None
        self.paused_at: float | None = None

    def observe(
        self, now: float, *, focused: bool, minimized: bool, size: tuple[int, int],
    ) -> PauseChange:
        stalled = self.last_frame_at is not None and now - self.last_frame_at > FRAME_STALL_SECONDS
        if self.last_size is not None and size != self.last_size:
            self.resize_at = now
        self.last_size = size

        resizing = self.resize_at is not None and now - self.resize_at < RESIZE_SETTLE_SECONDS
        should_pause = not focused or minimized or resizing
        started = False
        if self.paused_at is None and (should_pause or stalled):
            self.paused_at = self.last_frame_at if stalled else now
            started = True
        self.last_frame_at = now
        if should_pause:
            return PauseChange(paused=True, started=started)
        if self.paused_at is not None:
            elapsed = max(0.0, now - self.paused_at)
            self.paused_at = None
            return PauseChange(paused=False, started=started, resumed_after=elapsed)
        return PauseChange(paused=False)
