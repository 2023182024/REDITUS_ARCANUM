"""Guided tutorial phases and their protected practice rules."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bgm import scene_track
from tutorial import TutorialBattle, TutorialGuide


class TutorialTest(unittest.TestCase):
    @staticmethod
    def close_pages(guide: TutorialGuide) -> None:
        while guide.open:
            guide.next()

    def test_first_turn_perfect_also_advances(self):
        battle = TutorialBattle()
        battle.update(battle.round_intro_until + 0.01)
        hero = battle.active
        card = hero.hand[0]
        battle.select_card(hero, card)
        battle.begin_attack(hero, card, battle.enemies[0])
        battle._resolve_timing("PERFECT")
        battle.update(battle.result_until + 0.01)
        self.assertEqual((battle.round, battle.phase), (2, "round_intro"))
        guide = TutorialGuide(battle)
        self.assertIn("첫 공격부터 PERFECT", guide.text)

    def test_timing_lessons_repeat_until_required_results(self):
        battle = TutorialBattle()
        guide = TutorialGuide(battle)
        self.assertEqual(scene_track("battle", 1, encounter_id="tutorial"), "winter")
        self.assertEqual((battle.enemies[0].hp, battle.enemies[0].attack, battle.enemies[0].speed),
                         (380, 10, 90))
        self.assertEqual([hero.unit_id for hero in battle.party], ["A"])
        self.close_pages(guide)
        battle.update(battle.round_intro_until + 0.01)
        self.assertEqual(battle.phase, "player")
        battle.rest(battle.active)
        self.assertEqual(battle.phase, "player")

        def strike(quality: str) -> None:
            hero = battle.active
            card = hero.hand[0]
            battle.select_card(hero, card)
            battle.begin_attack(hero, card, battle.enemies[0])
            battle._resolve_timing(quality)
            battle.update(battle.result_until + 0.01)

        strike("MISS")
        self.assertEqual((battle.round, battle.phase, len(battle.active.hand)), (1, "player", 1))
        guide.sync()
        self.close_pages(guide)
        strike("GOOD")
        self.assertEqual(battle.round, 2)
        self.assertEqual(battle.phase, "round_intro")
        guide.sync()
        self.assertNotIn("첫 공격부터 PERFECT", guide.text)
        self.close_pages(guide)
        battle.update(battle.round_intro_until + 0.01)
        strike("GOOD")
        self.assertEqual((battle.round, battle.phase), (2, "player"))
        guide.sync()
        self.close_pages(guide)
        strike("PERFECT")
        self.assertEqual(battle.phase, "enemy_skill_reveal")
        battle.update(battle.enemy_skill_reveal_started_at + battle.ENEMY_SKILL_REVEAL_DURATION + 0.01)
        self.assertEqual(battle.phase, "defense_timing")
        battle._resolve_timing("MISS")
        battle.update(battle.result_until + 0.01)
        self.assertEqual((battle.round, battle.phase), (2, "defense_timing"))
        guide.sync()
        self.close_pages(guide)
        battle._resolve_timing("GOOD")
        battle.update(battle.result_until + 0.01)
        self.assertEqual(battle.round, 3)
        self.assertTrue(battle.order_highlight_pending)

    def test_order_rest_traits_and_free_battle(self):
        battle = TutorialBattle()
        battle.round = 3
        battle._begin_round()
        self.assertEqual([entry.actor.unit_id for entry in battle.order], ["A", "iron_watcher", "C"])
        self.assertEqual([hero.unit_id for hero in battle.party], ["A", "C"])
        guide = TutorialGuide(battle)
        self.assertTrue(guide.open)
        battle.update(battle.round_intro_until + 10)
        self.assertIsNone(battle.order_highlight_until)
        self.close_pages(guide)
        highlight_start = battle.round_intro_until + 10
        battle.update(highlight_start)
        self.assertEqual(battle.phase, "round_intro")
        self.assertTrue(battle.order_highlight_pending)
        battle.update(highlight_start + 1.59)
        self.assertTrue(battle.order_highlight_pending)
        battle.update(highlight_start + 1.61)
        self.assertFalse(battle.order_highlight_pending)
        battle.update(battle.round_intro_until + 0.01)
        self.assertEqual(battle.phase, "player")
        battle.order_index = len(battle.order)
        battle._prepare_actor()
        self.assertEqual(battle.round, 4)
        battle.update(battle.round_intro_until + 0.01)
        hero = battle.active
        battle.select_card(hero, hero.hand[0])
        self.assertIsNone(battle.selected_card)
        battle.rest(hero)
        self.assertTrue(battle.rest_lesson_passed)
        battle.order_index = len(battle.order)
        battle._prepare_actor()
        self.assertEqual(battle.round, 5)
        self.assertEqual([entry.actor.unit_id for entry in battle.order],
                         ["A", "iron_watcher", "B", "C", "D"])
        battle.update(battle.round_intro_until + 0.01)
        self.assertEqual(battle.active.unit_id, "A")
        battle.order_index = 1
        battle._prepare_actor()
        self.assertEqual(battle.phase, "enemy_skill_reveal")
        self.assertEqual(battle.incoming_target.unit_id, "B")
        for hero in battle.party:
            battle._receive_hit(hero, 9999)
            self.assertEqual(hero.hp, 1)
            self.assertTrue(hero.alive)
        battle._receive_hit(battle.enemies[0], 9999)
        self.assertEqual(battle.enemies[0].hp, 1)
        battle.enemies[0].statuses.apply("bleed", 1, 10)
        battle._end_round()
        self.assertTrue(battle.enemies[0].alive)
        self.assertGreaterEqual(battle.enemies[0].hp, 1)
        battle.order_index = len(battle.order)
        battle._prepare_actor()
        self.assertEqual(battle.round, 6)
        self.assertEqual([hero.speed for hero in battle.party], [100, 105, 80, 120])
        self.assertTrue(all(hero.hp == hero.max_hp for hero in battle.party))
        self.assertEqual(battle.enemies[0].hp, 380)
        self.assertEqual(len(battle.enemies[0].skills), 2)


if __name__ == "__main__":
    unittest.main()
