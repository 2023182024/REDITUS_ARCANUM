"""Battle sprites drift slightly at rest outside the final boss encounter."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from final_boss import ENCOUNTER_ID
from ui import BattleScreen


class IdleBobTest(unittest.TestCase):
    def test_living_units_bob_within_a_small_range(self):
        battle = Battle(["A"], "corridor")
        for unit in (battle.party[0], battle.enemies[0]):
            with self.subTest(unit=unit.unit_id):
                offsets = [BattleScreen._idle_bob_offset(battle, unit, time / 20) for time in range(55)]
                self.assertGreaterEqual(max(offsets) - min(offsets), 4)
                self.assertLessEqual(max(map(abs, offsets)), 3)

    def test_final_boss_and_defeated_units_do_not_bob(self):
        battle = Battle(["A"], ENCOUNTER_ID)
        for unit in (battle.party[0], battle.enemies[0]):
            self.assertEqual(BattleScreen._idle_bob_offset(battle, unit, 1.0), 0)

        regular_battle = Battle(["A"], "corridor")
        defeated = regular_battle.enemies[0]
        defeated.hp = 0
        defeated.alive = False
        self.assertEqual(BattleScreen._idle_bob_offset(regular_battle, defeated, 1.0), 0)

    def test_attack_animation_pauses_the_bob(self):
        battle = Battle(["A"], "corridor")
        hero = battle.party[0]
        battle.attack_effect = SimpleNamespace(source_id=hero.unit_id, started_at=1.0)
        self.assertEqual(BattleScreen._idle_bob_offset(battle, hero, 1.1), 0)


if __name__ == "__main__":
    unittest.main()
