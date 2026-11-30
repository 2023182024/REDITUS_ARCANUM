"""Sound event routing for combat outcomes and boss transitions."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from final_boss import ENCOUNTER_ID, ROAR_FPS, ROAR_IMPACT_FRAME
from sfx import SOUNDS, SfxDirector


class FakeSound:
    def __init__(self) -> None:
        self.plays = 0

    def set_volume(self, value: int) -> None:
        self.volume = value

    def play(self, repeats: int) -> None:
        self.plays += 1


class FakeMixer:
    def __init__(self) -> None:
        self.sounds: dict[str, FakeSound] = {}

    def load_wav(self, path: str) -> FakeSound:
        sound = FakeSound()
        self.sounds[Path(path).name] = sound
        return sound


class SfxTest(unittest.TestCase):
    def test_every_sound_is_deployed_and_queued_events_play_once(self):
        root = Path(__file__).resolve().parents[2]
        for filename, _ in SOUNDS.values():
            self.assertTrue((root / "soundeffects" / filename).is_file(), filename)
        mixer = FakeMixer()
        director = SfxDirector(root, mixer=mixer)
        events = ["card_hover", "card_hover", "attack_A"]
        director.drain(events)
        self.assertEqual(events, [])
        self.assertEqual(mixer.sounds["card-turn-over.mp3"].plays, 1)
        self.assertEqual(mixer.sounds[SOUNDS["attack_A"][0]].plays, 1)

    def test_attack_and_defense_outcomes(self):
        battle = Battle(["A", "B"])
        hero = battle.party[0]
        battle.phase, battle.active = "player", hero
        battle.begin_attack(hero, hero.hand[0], battle.enemies[0])
        battle._resolve_player_attack("GOOD")
        self.assertIn("attack_A", battle.sfx_events)

        cases = (("GOOD", hero, "guard"), ("PERFECT", hero, "perfect_guard"),
                 ("PERFECT", battle.party[1], "avoid"), ("MISS", hero, "defense_fail"))
        for quality, target, expected in cases:
            battle.sfx_events.clear()
            battle.incoming_source = battle.enemies[0]
            battle.incoming_target = target
            battle.incoming_skill = battle.enemies[0].skills[0]
            battle._resolve_enemy_attack(quality)
            self.assertIn(expected, battle.sfx_events)

    def test_roar_starts_on_background_change_frame_once(self):
        battle = Battle(["A"], ENCOUNTER_ID)
        battle.phase = "boss_roar"
        battle.final_boss.started_at = 100.0
        impact = ROAR_IMPACT_FRAME / ROAR_FPS
        battle.update(100.0 + impact - 0.01)
        self.assertNotIn("boss_roar", battle.sfx_events)
        battle.update(100.0 + impact)
        self.assertEqual(battle.sfx_events.count("boss_roar"), 1)
        battle.update(100.0 + impact + 0.1)
        self.assertEqual(battle.sfx_events.count("boss_roar"), 1)


if __name__ == "__main__":
    unittest.main()
