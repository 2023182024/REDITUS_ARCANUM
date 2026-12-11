"""Retry restores the party as it was when the encounter began."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from ui import BattleScreen, DEFEAT_RETRY_RECT, DEFEAT_TITLE_RECT
from units import create_party


class BattleRetryTest(unittest.TestCase):
    def test_retry_restores_prebattle_hp_progress_and_deck(self):
        roster = create_party(["A", "B"])
        roster[0].level_up("attack", 5)
        roster[0].bonus_traits.add("adeline_armor")
        roster[0].hp = 37
        roster[1].hp = 0
        roster[1].alive = False
        original_cards = sum(len(zone) for zone in (roster[0].deck, roster[0].hand, roster[0].discard))

        battle = Battle(encounter_id="floor3_hall", roster=roster, relic_ids=["fortune_coin"])
        battle.party[0].hp = 0
        battle.party[0].alive = False
        battle.party[0].attack = 999
        battle.party[0].statuses.apply("bleed", turns=2, amount=7)
        battle.party[0].bonus_traits.clear()
        battle.party[0].hand.clear()
        battle.phase = "defeat"

        retried = battle.retry()
        self.assertIsNot(retried, battle)
        self.assertEqual(retried.encounter_id, "floor3_hall")
        self.assertEqual(retried.relic_ids, ["fortune_coin"])
        self.assertEqual(retried.party[0].hp, 37)
        self.assertEqual(retried.party[0].level, 2)
        self.assertNotEqual(retried.party[0].attack, 999)
        self.assertFalse(retried.party[0].statuses.has("bleed"))
        self.assertIn("adeline_armor", retried.party[0].bonus_traits)
        self.assertEqual(sum(len(zone) for zone in (
            retried.party[0].deck, retried.party[0].hand, retried.party[0].discard,
        )), original_cards)
        self.assertEqual(retried.party[1].hp, 0)
        self.assertFalse(retried.party[1].alive)
        self.assertEqual(retried.round, 1)

        retried.party[0].hp = 1
        self.assertEqual(battle.retry().party[0].hp, 37)

    def test_retry_also_works_for_first_battle_without_a_roster(self):
        battle = Battle(["A"], "corridor")
        battle.party[0].hp = 0
        battle.party[0].alive = False
        battle.phase = "defeat"

        retried = battle.retry()
        self.assertEqual(retried.party[0].hp, retried.party[0].max_hp)
        self.assertEqual(retried.round, 1)
        self.assertEqual(retried.encounter_id, "corridor")

    def test_defeat_buttons_have_distinct_hit_areas(self):
        screen = BattleScreen.__new__(BattleScreen)
        for index, rect in enumerate((DEFEAT_RETRY_RECT, DEFEAT_TITLE_RECT)):
            x = (rect[0] + rect[2]) // 2
            y = (rect[1] + rect[3]) // 2
            self.assertEqual(screen.defeat_choice_at(x, y), index)
        self.assertIsNone(screen.defeat_choice_at(720, 416))


if __name__ == "__main__":
    unittest.main()
