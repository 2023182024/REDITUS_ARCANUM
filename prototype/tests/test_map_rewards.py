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
        self.population = None
        self.weights = None

    def random(self) -> float:
        return self.roll

    def choices(self, population, weights, k):
        assert k == 1 and self.choice in population
        self.population = tuple(population)
        self.weights = tuple(weights)
        return [self.choice]


class MapRewardsTest(unittest.TestCase):
    def test_regular_reward_weights_and_rare_ultimate_priority(self):
        self.assertEqual(MAP_REWARD_WEIGHTS, {
            "card": 37.5, "upgrade": 37.5, "relic": 15, "character": 10,
        })
        self.assertEqual(sum(MAP_REWARD_WEIGHTS.values()), 100)
        normal_rng = FixedRandom(0.5)
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=True,
            rng=normal_rng,
        ), "upgrade")
        self.assertEqual(normal_rng.population, tuple(MAP_REWARD_WEIGHTS))
        self.assertEqual(normal_rng.weights, tuple(MAP_REWARD_WEIGHTS.values()))
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=True,
            rng=FixedRandom(0.005),
        ), "ultimate")
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=False,
            rng=FixedRandom(0.005),
        ), "upgrade")

    def test_unavailable_recruitment_and_relic_are_not_drawn(self):
        rng = FixedRandom(0.5, "card")
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=False,
            recruit_available=False, rng=rng,
        ), "card")
        self.assertEqual(rng.population, ("card", "upgrade", "relic"))
        self.assertEqual(rng.weights, (37.5, 37.5, 15))

        rng = FixedRandom(0.5)
        self.assertEqual(choose_map_reward_kind(
            starred=False, floor_number=2, ultimate_available=False,
            recruit_available=False, relic_available=False, rng=rng,
        ), "upgrade")
        self.assertEqual(rng.population, ("card", "upgrade"))
        self.assertEqual(rng.weights, (37.5, 37.5))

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
