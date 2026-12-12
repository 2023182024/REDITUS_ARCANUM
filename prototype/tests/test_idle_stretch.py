"""Battle sprites stretch upward at rest outside the final boss encounter."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from final_boss import ENCOUNTER_ID
from ui import BattleScreen


class IdleStretchTest(unittest.TestCase):
    def test_living_units_stretch_within_a_small_range(self):
        battle = Battle(["A"], "corridor")
        for unit in (battle.party[0], battle.enemies[0]):
            with self.subTest(unit=unit.unit_id):
                offsets = [BattleScreen._idle_stretch(battle, unit, time / 20) for time in range(33)]
                self.assertGreaterEqual(max(offsets) - min(offsets), 3)
                self.assertLessEqual(max(map(abs, offsets)), 1.6)
                self.assertAlmostEqual(offsets[0], offsets[-1], places=6)

    def test_lower_edge_remains_fixed_while_upper_edge_moves(self):
        battle = Battle(["A"], "corridor")
        hero = battle.party[0]
        screen = BattleScreen.__new__(BattleScreen)
        screen.unit_poses = {}
        poses = []
        for stretch in (-1.6, 0, 1.6):
            screen._draw_unit_body(hero, None, 200, 400, 110, 165, 1.0, hidden=True, idle_stretch=stretch)
            poses.append(screen.unit_poses[hero.unit_id])
        self.assertEqual(len({pose.y - pose.height / 2 for pose in poses}), 1)
        self.assertEqual(len({pose.y + pose.height / 2 for pose in poses}), 3)

    def test_final_boss_and_defeated_units_do_not_stretch(self):
        battle = Battle(["A"], ENCOUNTER_ID)
        for unit in (battle.party[0], battle.enemies[0]):
            self.assertEqual(BattleScreen._idle_stretch(battle, unit, 1.0), 0)

        regular_battle = Battle(["A"], "corridor")
        defeated = regular_battle.enemies[0]
        defeated.hp = 0
        defeated.alive = False
        self.assertEqual(BattleScreen._idle_stretch(regular_battle, defeated, 1.0), 0)

    def test_attack_animation_pauses_the_stretch(self):
        battle = Battle(["A"], "corridor")
        hero = battle.party[0]
        battle.attack_effect = SimpleNamespace(source_id=hero.unit_id, started_at=1.0)
        self.assertEqual(BattleScreen._idle_stretch(battle, hero, 1.1), 0)


if __name__ == "__main__":
    unittest.main()
