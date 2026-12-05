"""Hidden enemy card counts, resting, and scripted finishers."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from final_boss import BASILEUS_ID, COMMON, ENCOUNTER_ID, REVIVAL_DURATION


class EnemyHandTest(unittest.TestCase):
    def test_capacity_follows_floor_and_encounter_tier(self):
        for encounter, capacity in (
            ("corridor", 2),
            ("floor1_elite", 3),
            ("floor2_boss", 3),
            ("floor3_hall", 3),
            ("floor3_clock", 4),
            ("floor3_rematch_1", 4),
            (ENCOUNTER_ID, 4),
        ):
            with self.subTest(encounter=encounter):
                battle = Battle(["A"], encounter)
                counted_enemies = [
                    enemy for enemy in battle.enemies
                    if not (battle.final_boss and enemy is battle.final_boss.boss)
                ]
                self.assertTrue(all(
                    enemy.hand_capacity == capacity and enemy.hand_count == capacity
                    for enemy in counted_enemies
                ))
                if battle.final_boss:
                    self.assertEqual(battle.final_boss.boss.hand_count, 0)

    def test_card_use_and_loss_deplete_hand_then_rest_refills_it(self):
        battle = Battle(["A"], "corridor")
        enemy = battle.enemies[0]
        battle.order_index = next(
            index for index, entry in enumerate(battle.order) if entry.actor is enemy
        )
        self.assertTrue(battle._enemy_action(enemy))
        self.assertEqual(enemy.hand_count, 1)
        battle._lose_cards(enemy, 1)
        self.assertEqual(enemy.hand_count, 0)
        self.assertFalse(battle._enemy_action(enemy))
        self.assertEqual(enemy.hand_count, 2)
        self.assertFalse(enemy.unavailable_skills)
        self.assertTrue(battle._enemy_action(enemy))
        self.assertEqual(enemy.hand_count, 1)

    def test_voluntary_enemy_rest_also_refills_hand(self):
        battle = Battle(["A"], "floor1_elite")
        enemy = battle.enemies[0]
        enemy.hand_count = 1
        battle.order_index = next(
            index for index, entry in enumerate(battle.order) if entry.actor is enemy
        )
        battle.rng.random = lambda: 0.0
        battle._prepare_actor()
        self.assertEqual(enemy.hand_count, enemy.hand_capacity)

    def test_phase_two_hands_and_scripted_detonation(self):
        battle = Battle(["A"], ENCOUNTER_ID)
        battle.phase = "boss_revival"
        battle.round = 5
        battle.final_boss.started_at = 0
        battle.update(REVIVAL_DURATION + 0.01)
        self.assertEqual(battle.final_boss.stage, 2)
        self.assertEqual(battle.final_boss.boss.hand_count, 0)
        self.assertTrue(all(enemy.hand_count == 4 for enemy in battle.enemies[1:]))

        battle.round = 10
        battle._begin_round()
        basileus = next(enemy for enemy in battle.enemies if enemy.unit_id == BASILEUS_ID)
        basileus.hand_count = 0
        battle.order_index = next(
            index for index, entry in enumerate(battle.order) if entry.actor is basileus
        )
        self.assertTrue(battle._enemy_action(basileus))
        self.assertEqual(battle.incoming_skill.effect_key, "swan_versailles")

    def test_final_boss_never_rests_and_common_cards_keep_five_round_schedule(self):
        battle = Battle(["A", "B"], ENCOUNTER_ID)

        def boss_actions() -> list[str]:
            boss = battle.final_boss.boss
            used = []
            for index, entry in enumerate(battle.order):
                if entry.actor is boss:
                    battle.order_index = index
                    self.assertTrue(battle._enemy_action(boss))
                    used.append(battle.incoming_skill.effect_key)
            self.assertEqual(boss.hand_count, 0)
            return used

        self.assertEqual(boss_actions()[-1], COMMON[0].effect_key)
        battle.round = 2
        battle.enemies = battle.final_boss.start_second_stage(battle.round)
        battle._initialize_enemy_hands()
        for round_number in range(2, 7):
            battle.round = round_number
            battle._begin_round()
            used = boss_actions()
            self.assertEqual(len(used), 3)
            if round_number == 6:
                self.assertEqual(used[-1], COMMON[1].effect_key)
            else:
                self.assertFalse(any(key in {card.effect_key for card in COMMON} for key in used))

    def test_revived_support_returns_with_full_hand(self):
        battle = Battle(["A"], ENCOUNTER_ID)
        support = battle.enemies[1]
        support.hp = 0
        support.alive = False
        support.hand_count = 0
        battle.final_boss.revive_at[support.unit_id] = 2
        battle.round = 2
        battle._begin_round()
        self.assertTrue(support.alive)
        self.assertEqual(support.hand_count, support.hand_capacity)

    def test_pawn_promotion_stays_on_schedule_with_empty_hand(self):
        battle = Battle(["A"], "floor3_pieces")
        pawn = next(enemy for enemy in battle.enemies if enemy.sprite_id == "pawn")
        pawn.hand_count = 0
        battle.promotion_rounds[pawn.unit_id] = battle.round
        battle.order_index = next(
            index for index, entry in enumerate(battle.order) if entry.actor is pawn
        )
        self.assertTrue(battle._enemy_action(pawn))
        self.assertEqual(battle.incoming_skill.effect_key, "promotion")


if __name__ == "__main__":
    unittest.main()
