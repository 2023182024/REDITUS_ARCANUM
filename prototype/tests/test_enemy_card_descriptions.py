"""Enemy skill descriptions follow the side that uses the card."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cards import enemy_skills, player_reward_card


class EnemyCardDescriptionsTest(unittest.TestCase):
    def test_status_card_uses_defense_and_attack_conditions(self):
        enemy_card = enemy_skills("ember_stalker")[0]
        self.assertEqual(enemy_card.description, "방어 MISS로 체력 피해 시 출혈 2턴")
        self.assertEqual(enemy_card.player_description, "GOOD 이상 적중 시 출혈 2턴")

        player_card = player_reward_card(enemy_card)
        self.assertEqual(player_card.description, enemy_card.player_description)
        self.assertAlmostEqual(player_card.power, enemy_card.power * 0.5)
        self.assertEqual(player_card.status_key, enemy_card.status_key)

    def test_side_specific_effect_descriptions(self):
        examples = (
            ("pawn", "스톰", "방어 PERFECT", "GOOD 이상 적중"),
            ("barrel_jester", "엇박", "방어 PERFECT", "공격 MISS"),
            ("barrel_jester", "서프라이즈!", "다른 아군", "다른 적"),
            ("oracle_clock", "흘러버린 것", "모든 아군", "모든 적"),
            ("rune_reaper", "룬 붕괴", "다른 아군", "다른 적"),
            ("twin_guard", "밀치기", "방어 MISS 또는 GOOD", "GOOD 이상 적중"),
        )
        for enemy_id, card_name, enemy_phrase, player_phrase in examples:
            with self.subTest(card_name=card_name):
                card = next(card for card in enemy_skills(enemy_id) if card.name == card_name)
                self.assertIn(enemy_phrase, card.description)
                self.assertIn(player_phrase, card.player_description)
                self.assertEqual(player_reward_card(card).description, card.player_description)

    def test_unambiguous_card_keeps_description(self):
        card = enemy_skills("ember_stalker")[1]
        self.assertEqual(card.description, card.player_description)
        self.assertEqual(player_reward_card(card).description, card.description)


if __name__ == "__main__":
    unittest.main()
