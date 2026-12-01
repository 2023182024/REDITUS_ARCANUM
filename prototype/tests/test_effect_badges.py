"""Status badges remain visible and separate when effects accumulate."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from ui import BattleScreen, EffectBadge


class EffectBadgeTest(unittest.TestCase):
    def test_buffs_and_debuffs_are_all_collected(self):
        battle = Battle(["D"], "floor3_hall")
        hero = battle.party[0]
        hero.statuses.apply("bleed", 2, 8)
        hero.statuses.apply("weak", amount=0.2)
        hero.statuses.apply("immunity", hits=1)
        battle._guard(hero, 0.3)
        hero.perfect_stacks = 2

        badges = BattleScreen._effect_badges(battle, hero)
        self.assertEqual(len(badges), 5)
        self.assertEqual([badge.beneficial for badge in badges], [False, False, True, True, True])
        self.assertTrue(any(badge.title == "방호 30%" for badge in badges))

    def test_wrapped_badges_do_not_overlap(self):
        badges = [EffectBadge(f"효과 {index} 2턴", "설명", index % 2 == 0) for index in range(12)]
        for width in (158, 192, 300):
            with self.subTest(width=width):
                placements = BattleScreen._layout_effect_badges(badges, 14, 450, width)
                self.assertEqual(len(placements), len(badges))
                for _, (left, bottom, right, top) in placements:
                    self.assertGreaterEqual(left, 14)
                    self.assertLessEqual(right, 14 + width)
                    self.assertLess(bottom, top)
                for index, (_, first) in enumerate(placements):
                    for _, second in placements[index + 1:]:
                        separated = (
                            first[2] <= second[0] or second[2] <= first[0]
                            or first[3] <= second[1] or second[3] <= first[1]
                        )
                        self.assertTrue(separated, (width, first, second))


if __name__ == "__main__":
    unittest.main()
