"""Map reward selection and free character upgrade regressions."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from campaign_economy import MAP_REWARD_WEIGHTS, choose_map_reward_kind
from units import create_party


class FixedRandom:
    def __init__(self, roll: float, choice: str = "upgrade") -> None:
        self.roll = roll
        self.choice = choice

    def random(self) -> float:
        return self.roll

    def choices(self, population, weights, k):
        assert tuple(weights) == tuple(MAP_REWARD_WEIGHTS.values())
        assert k == 1 and self.choice in population
        return [self.choice]


class MapRewardsTest(unittest.TestCase):
    def test_regular_reward_weights_and_rare_ultimate_priority(self):
        self.assertEqual(MAP_REWARD_WEIGHTS, {
            "card": 37.5, "upgrade": 37.5, "relic": 15, "character": 10,
        })
        self.assertEqual(sum(MAP_REWARD_WEIGHTS.values()), 100)
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=True,
            rng=FixedRandom(0.5),
        ), "upgrade")
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=True,
            rng=FixedRandom(0.005),
        ), "ultimate")
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=False,
            rng=FixedRandom(0.005),
        ), "upgrade")

    def test_starred_reward_and_fallen_ally_upgrade(self):
        self.assertEqual(choose_map_reward_kind(
            starred=True, floor_number=3, ultimate_available=True,
            rng=FixedRandom(0.5),
        ), "ultimate")
        self.assertEqual(choose_map_reward_kind(
            starred=True, floor_number=3, ultimate_available=False,
            rng=FixedRandom(0.5),
        ), "card")
        hero = create_party(["A"])[0]
        hero.hp = 0
        hero.alive = False
        hero.level_up("attack", 5)
        self.assertEqual(hero.level, 2)
        self.assertEqual(hero.hp, 0)
        self.assertFalse(hero.alive)


if __name__ == "__main__":
    unittest.main()
