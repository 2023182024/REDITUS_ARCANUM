"""Ultimate acquisition and battle behavior regressions."""

import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from cards import (
    ULTIMATE_REWARD_CHANCE, available_ultimate_cards, normal_card_count,
    should_offer_ultimate, starter_deck, ultimate_card,
)
from units import create_party


class UltimateCardsTest(unittest.TestCase):
    def test_reward_pool_and_probability(self):
        decks = {key: starter_deck(key) for key in "ABC"}
        decks["A"].append(ultimate_card("A"))
        self.assertEqual([card.ultimate_owner_id for card in available_ultimate_cards(list("ABC"), decks)], ["B", "C"])
        self.assertFalse(should_offer_ultimate(starred=True, floor_number=3, available_count=0, random_value=lambda: 0))
        self.assertTrue(should_offer_ultimate(starred=True, floor_number=3, available_count=2, random_value=lambda: 1))
        self.assertFalse(should_offer_ultimate(starred=True, floor_number=2, available_count=2, random_value=lambda: 0))
        self.assertTrue(should_offer_ultimate(starred=False, floor_number=1, available_count=2, random_value=lambda: ULTIMATE_REWARD_CHANCE - 0.00001))
        self.assertFalse(should_offer_ultimate(starred=False, floor_number=1, available_count=2, random_value=lambda: ULTIMATE_REWARD_CHANCE))

    def test_opening_hand_excludes_ultimate_and_ignores_normal_limit(self):
        deck = starter_deck("A")
        deck.append(ultimate_card("A"))
        self.assertEqual(normal_card_count(deck), len(deck) - 1)
        random.seed(7)
        hero = create_party(["A"], {"A": deck})[0]
        self.assertFalse(any(card.ultimate_owner_id for card in hero.hand))
        self.assertTrue(any(card.ultimate_owner_id for card in hero.deck))

    def test_instant_use_and_return_next_battle(self):
        deck = starter_deck("A") + [ultimate_card("A")]
        battle = Battle(["A"], decks={"A": deck})
        hero = battle.party[0]
        ultimate = next(card for card in hero.deck if card.ultimate_owner_id)
        hero.deck.remove(ultimate)
        hero.hand.append(ultimate)
        battle.phase = "player"
        battle.active = hero
        self.assertTrue(battle.play_ultimate(hero, ultimate))
        self.assertEqual(battle.phase, "player")
        self.assertNotIn(ultimate, hero.hand + hero.deck + hero.discard)
        self.assertFalse(battle.play_ultimate(hero, ultimate))
        battle.phase = "attack_timing"
        self.assertEqual(battle._resolve_timing("MISS"), "PERFECT")
        battle.round += 2
        battle.phase = "attack_timing"
        self.assertEqual(battle._resolve_timing("MISS"), "MISS")
        next_battle = Battle(["A"], decks={"A": deck}, roster=battle.party)
        self.assertTrue(any(card.ultimate_owner_id for card in next_battle.party[0].deck))
        self.assertFalse(any(card.ultimate_owner_id for card in next_battle.party[0].hand))

    def test_evasion_revival_and_onslaught(self):
        decks = {key: starter_deck(key) + [ultimate_card(key)] for key in "BCD"}
        battle = Battle(list("BCD"), decks=decks)
        heroes = {hero.unit_id: hero for hero in battle.party}
        for key in "BCD":
            card = next(card for card in heroes[key].deck if card.ultimate_owner_id)
            heroes[key].deck.remove(card)
            heroes[key].hand.append(card)

        neira = heroes["B"]
        battle.phase, battle.active = "player", neira
        self.assertTrue(battle.play_ultimate(neira, next(card for card in neira.hand if card.ultimate_owner_id)))
        enemy_skill = battle.enemies[0].skills[0]
        self.assertEqual(battle._defend_against(neira, 20, enemy_skill, "GOOD"), 0)

        fallen = heroes["D"]
        fallen.hp, fallen.alive = 0, False
        lumiel = heroes["C"]
        battle.phase, battle.active = "player", lumiel
        self.assertTrue(battle.play_ultimate(lumiel, next(card for card in lumiel.hand if card.ultimate_owner_id)))
        self.assertTrue(fallen.alive)
        self.assertEqual(fallen.hp, round(fallen.max_hp * 0.5))

        battle.phase, battle.active = "player", fallen
        self.assertTrue(battle.play_ultimate(fallen, next(card for card in fallen.hand if card.ultimate_owner_id)))
        normal_card = fallen.hand[0]
        battle.begin_attack(fallen, normal_card, battle.enemies[0])
        self.assertEqual(fallen.perfect_stacks, 5)
        self.assertNotIn(fallen.unit_id, battle.pending_onslaught_ids)


if __name__ == "__main__":
    unittest.main()
