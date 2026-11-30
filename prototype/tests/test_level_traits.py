"""Level trait selection and combat behavior."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle, TurnEntry
from cards import ultimate_card
from traits import available_traits
from units import create_party


class LevelTraitsTest(unittest.TestCase):
    def test_level_choices_are_unique_and_persist(self):
        hero = create_party(["A"])[0]
        for level in (2, 3, 4, 5, 6, 7):
            hero.level_up("attack", 5)
            self.assertEqual(hero.level, level)
            if level in (3, 5, 7):
                options = available_traits("A", hero.bonus_traits)
                self.assertEqual(len(options), 3 - len(hero.bonus_traits))
                hero.bonus_traits.add(options[0].key)
        self.assertFalse(available_traits("A", hero.bonus_traits))
        Battle(roster=[hero])._receive_hit(hero, 10)
        self.assertEqual(len(hero.bonus_traits), 3)

    def test_adeline_defense_perfect_and_team_attack(self):
        heroes = create_party(["A", "B"])
        heroes[0].bonus_traits.update(("adeline_armor", "adeline_perfect", "adeline_aura"))
        battle = Battle(roster=heroes)
        adeline, neira = battle.party
        self.assertAlmostEqual(battle.effective_attack(neira), neira.attack * 1.05)
        self.assertEqual(battle._receive_hit(adeline, 20), 18)
        adeline.alive = False
        self.assertEqual(battle.effective_attack(neira), neira.attack)
        adeline.alive = True
        battle.phase, battle.active = "player", adeline
        card = adeline.hand[0]
        target = battle.enemies[0]
        battle.begin_attack(adeline, card, target)
        expected = round(battle.effective_attack(adeline) * card.power * battle.PERFECT_MULTIPLIER + 10)
        battle._resolve_player_attack("PERFECT")
        self.assertEqual(battle.result_damage, expected)

    def test_neira_targeting_hitless_bonus_and_evasion_draw_limit(self):
        heroes = create_party(["A", "B", "C"])
        neira, lumiel = heroes[1:]
        neira.bonus_traits.update(("neira_aggro", "neira_unhit", "neira_draw"))
        lumiel.bonus_traits.add("lumiel_hidden")
        battle = Battle(roster=heroes)
        with patch.object(battle.rng, "choices", return_value=[neira]) as choices:
            battle._weighted_enemy_target(heroes)
            self.assertEqual(choices.call_args.kwargs["weights"], [1.0, 1.5, 0.7])
        battle._end_round()
        battle.round += 1
        self.assertAlmostEqual(battle.effective_attack(neira), neira.attack * 1.10)
        battle._receive_hit(neira, 10)
        battle._end_round()
        battle.round += 1
        self.assertEqual(battle.effective_attack(neira), neira.attack)
        battle.incoming_source = battle.enemies[0]
        battle.incoming_target = neira
        battle.incoming_skill = battle.enemies[0].skills[0]
        battle.neira_draw_round = 0
        hand_before = len(neira.hand)
        battle._resolve_enemy_attack("PERFECT")
        self.assertEqual(len(neira.hand), hand_before + 1)
        battle._resolve_enemy_attack("PERFECT")
        self.assertEqual(len(neira.hand), hand_before + 1)

    def test_lumiel_card_and_start_of_action_healing(self):
        heroes = create_party(["A", "C"])
        lumiel = heroes[1]
        lumiel.bonus_traits.update(("lumiel_healing", "lumiel_hand_heal"))
        battle = Battle(roster=heroes)
        heroes[0].hp -= 30
        lumiel.hp -= 30
        battle.order = [TurnEntry(lumiel, 1, lumiel.speed)]
        battle.order_index = 0
        battle._prepare_actor()
        self.assertEqual(heroes[0].hp, heroes[0].max_hp - 30 + len(lumiel.hand))
        battle._heal_lowest_party_member(5, source=lumiel)
        self.assertEqual(heroes[0].hp, heroes[0].max_hp - 30 + len(lumiel.hand) + 10)
        fallen = heroes[0]
        fallen.hp, fallen.alive = 0, False
        ultimate = ultimate_card("C")
        lumiel.hand.append(ultimate)
        self.assertTrue(battle.play_ultimate(lumiel, ultimate))
        self.assertEqual(fallen.hp, fallen.max_hp)

    def test_karmina_start_good_and_first_three_stacks(self):
        hero = create_party(["D"])[0]
        hero.bonus_traits.update(("karmina_start_stack", "karmina_keep_stack", "karmina_third_stack"))
        battle = Battle(roster=[hero])
        self.assertEqual(hero.perfect_stacks, 1)
        battle.order = [TurnEntry(hero, 1, hero.speed)]
        battle.order_index = 0
        battle.phase, battle.active = "player", hero
        card = hero.hand[0]
        battle.begin_attack(hero, card, battle.enemies[0])
        battle._resolve_player_attack("GOOD")
        self.assertEqual(hero.perfect_stacks, 1)
        hero.perfect_stacks = 2
        battle.phase = "player"
        card = hero.hand[0]
        battle.begin_attack(hero, card, battle.enemies[0])
        battle._resolve_player_attack("PERFECT")
        self.assertTrue(battle.karmina_third_stack_used)
        self.assertEqual(len(battle.order), 2)
        self.assertEqual(len(hero.hand), 2)
        battle._check_karmina_third_stack(hero)
        self.assertEqual(len(battle.order), 2)


if __name__ == "__main__":
    unittest.main()
