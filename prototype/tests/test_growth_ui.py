"""Upgrade previews must match the actual level-up calculation."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from campaign_ui import CampaignScreen
from units import create_party


class GrowthUiTest(unittest.TestCase):
    def test_stat_preview_matches_low_and_high_roulette_results(self):
        for character_id in "ABCD":
            hero = create_party([character_id])[0]
            hero.level_up("attack", 5)
            for stat in ("hp", "attack", "speed"):
                with self.subTest(character=character_id, stat=stat):
                    current, low, high = CampaignScreen._growth_preview(hero, stat)
                    actual_current = hero.max_hp if stat == "hp" else getattr(hero, stat)
                    self.assertEqual(current, actual_current)
                    for roll, expected in ((hero.level_up_roll_range(stat)[0], low),
                                           (hero.level_up_roll_range(stat)[1], high)):
                        leveled = copy.deepcopy(hero)
                        leveled.level_up(stat, roll)
                        actual = leveled.max_hp if stat == "hp" else getattr(leveled, stat)
                        self.assertEqual(expected, actual)


if __name__ == "__main__":
    unittest.main()
