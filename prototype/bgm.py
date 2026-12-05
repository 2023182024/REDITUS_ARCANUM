"""Scene-aware background music for the Pico2D campaign."""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

import pico2d as p2d

from final_boss import ENCOUNTER_ID


@dataclass(frozen=True)
class Track:
    filename: str
    loop_end: float | None = None
    once: bool = False


# Loop endpoints skip the fading/cadential endings in the source recordings.
TRACKS = {
    "title": Track("Evening%20Fall%20-%20Harp.mp3", loop_end=134.5),
    "cleared_title": Track("Harp.mp3"),
    "map": Track("great_labyrinth_bpm160.ogg"),
    "vehicle": Track("Vehicle - OGA - Col Legno.wav", loop_end=64.00),
    "winter": Track("Battle in the winter.mp3", loop_end=254.0),
    "battle3": Track("battleThemeA.mp3", loop_end=95.00),
    "final1": Track("Heart of Machine.mp3", loop_end=227.75),
    # The publisher notes that the two filenames were accidentally swapped.
    "final2_intro": Track("boss_battle_#2_metal_loop.wav", once=True),
    "final2_loop": Track("boss_battle_#2_metal_opening.wav"),
    "final_clear": Track("hero_reprise.wav", once=True),
}


def scene_track(
    mode: str,
    floor_number: int = 1,
    node_kind: str | None = None,
    encounter_id: str | None = None,
    boss_stage: int = 1,
    battle_phase: str | None = None,
    title_cleared: bool = False,
) -> str:
    if mode == "final_credits" or (mode == "battle" and battle_phase == "boss_final_clear"):
        return "final_clear"
    if mode in ("title", "select", "records"):
        return "cleared_title" if title_cleared else "title"
    if mode in ("tutorial_reward", "tutorial_reward_target", "tutorial_complete"):
        return "winter"
    if mode == "battle":
        if encounter_id == ENCOUNTER_ID:
            return "final2" if boss_stage == 2 or battle_phase == "boss_revival" else "final1"
        if floor_number == 3:
            return "battle3"
        return "vehicle" if node_kind in ("elite", "boss") else "winter"
    return "vehicle" if floor_number == 3 else "map"


class BgmDirector:
    def pause(self) -> None:
        if self.music is not None:
            self.music.pause()

    def resume_after_pause(self, duration: float) -> None:
        if duration <= 0:
            return
        if self.started_at:
            self.started_at += duration
        if self.music is not None:
            self.music.resume()

    def __init__(self, project_root: Path, mixer=p2d, volume: int = 72) -> None:
        self.folder = project_root / "BGM"
        self.mixer = mixer
        self.volume = volume
        self.scene: str | None = None
        self.track: str | None = None
        self.music = None
        self.started_at = 0.0
        self.disabled = False

    def _play(self, track_key: str, now: float) -> None:
        if self.music is not None:
            self.music.stop()
            self.music = None
        spec = TRACKS[track_key]
        try:
            music = self.mixer.load_music(str(self.folder / spec.filename))
            music.set_volume(self.volume)
            if spec.once or spec.loop_end is not None:
                music.play(0)  # SDL_mixer: zero repeats means play exactly once.
            else:
                music.repeat_play()
        except (OSError, RuntimeError) as exc:
            print(f"BGM을 재생할 수 없습니다: {spec.filename} ({exc})")
            self.disabled = True
            return
        self.music = music
        self.track = track_key
        self.started_at = now

    def update(
        self,
        mode: str,
        floor_number: int = 1,
        node_kind: str | None = None,
        encounter_id: str | None = None,
        boss_stage: int = 1,
        now: float | None = None,
        battle_phase: str | None = None,
        title_cleared: bool = False,
    ) -> None:
        if self.disabled:
            return
        current = time.monotonic() if now is None else now
        desired = scene_track(mode, floor_number, node_kind, encounter_id, boss_stage, battle_phase, title_cleared)
        if desired != self.scene:
            self.scene = desired
            self._play("final2_intro" if desired == "final2" else desired, current)
            return
        if self.track == "final2_intro":
            if not self.mixer.Mix_PlayingMusic():
                self._play("final2_loop", current)
            return
        if self.track and TRACKS[self.track].loop_end is not None:
            if current - self.started_at >= TRACKS[self.track].loop_end:
                self._play(self.track, current)

    def stop(self) -> None:
        if self.music is not None:
            self.music.stop()
            self.music = None
        self.scene = None
        self.track = None
