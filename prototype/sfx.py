"""One-shot sound effects for combat and card interactions."""

from __future__ import annotations

from pathlib import Path

import pico2d as p2d


SOUNDS = {
    "attack_A": ("daviddumaisaudio-sword-slash-and-swing-185432.mp3", 68),
    "attack_B": ("Sword_Hori.wav", 68),
    "attack_C": ("freesound_gamestudio-skill-attack-combo-music-note-8-384961.mp3", 68),
    "attack_D": ("daviddumaisaudio-sword-slash-with-metallic-impact-185435.mp3", 68),
    "guard": ("parry-1-limbus.mp3", 72),
    "perfect_guard": ("parry-3-limbus.mp3", 76),
    "avoid": ("avoid.wav", 68),
    "defense_fail": ("universfield-punch-140236.mp3", 73),
    "card_hover": ("card-turn-over.mp3", 35),
    "card_swap": ("card-swap.mp3", 46),
    "paper_select": ("freesound_community-paper-98966.mp3", 35),
    "paper_tear": ("makigai_maimai-paper-245786.mp3", 58),
    "boss_roar": ("apocalypse-bird.mp3", 84),
    "self_destruct": ("capcut-explosion-sound.mp3", 82),
}


class SfxDirector:
    def pause(self) -> None:
        p2d.Mix_Pause(-1)

    def resume(self) -> None:
        p2d.Mix_Resume(-1)

    def __init__(self, project_root: Path, mixer=p2d) -> None:
        self.sounds = {}
        for key, (filename, volume) in SOUNDS.items():
            try:
                sound = mixer.load_wav(str(project_root / "soundeffects" / filename))
                sound.set_volume(volume)
                self.sounds[key] = sound
            except (OSError, RuntimeError) as exc:
                print(f"효과음을 불러올 수 없습니다: {filename} ({exc})")

    def play(self, key: str) -> None:
        sound = self.sounds.get(key)
        if sound is not None:
            sound.play(1)

    def drain(self, *event_lists: list[str]) -> None:
        played: set[str] = set()
        for events in event_lists:
            for key in events:
                if key not in played:
                    self.play(key)
                    played.add(key)
            events.clear()
