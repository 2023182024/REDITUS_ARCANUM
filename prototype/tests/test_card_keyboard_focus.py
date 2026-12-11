"""Keyboard card navigation shares mouse hover feedback."""

import sys
import unittest
from pathlib import Path

import pico2d as p2d

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from ui import BattleScreen


class CardKeyboardFocusTest(unittest.TestCase):
    def test_q_returns_to_card_selection_after_choosing_a_card(self):
        battle = Battle(["A"])
        battle.phase = "player"
        battle.active = battle.party[0]
        card = battle.active.hand[0]
        battle.select_card(battle.active, card)
        self.assertIs(battle.selected_card, card)
        screen = BattleScreen.__new__(BattleScreen)
        screen._sync_focus = lambda _: None

        screen.handle_key(battle, p2d.SDLK_q)

        self.assertIsNone(battle.selected_card)
        self.assertEqual(battle.phase, "player")
        self.assertIn(card, battle.active.hand)

    def test_navigation_animates_cards_and_only_sounds_on_new_card(self):
        battle = Battle(["A"])
        battle.phase = "player"
        battle.active = battle.party[0]
        screen = BattleScreen.__new__(BattleScreen)
        screen._sync_focus = lambda _: None
        screen._card_animation_complete = lambda _: True
        screen.action_cursor = 0
        screen.hovered_card_index = None
        screen.sfx_events = []

        screen.handle_key(battle, p2d.SDLK_LEFT)
        self.assertEqual((screen.action_cursor, screen.hovered_card_index), (0, 0))
        self.assertEqual(screen.sfx_events, ["card_hover"])

        screen.handle_key(battle, p2d.SDLK_RIGHT)
        self.assertEqual((screen.action_cursor, screen.hovered_card_index), (1, 1))
        self.assertEqual(len(screen.sfx_events), 2)

        screen.handle_key(battle, p2d.SDLK_LEFT)
        screen.handle_key(battle, p2d.SDLK_LEFT)
        self.assertEqual((screen.action_cursor, screen.hovered_card_index), (0, 0))
        self.assertEqual(len(screen.sfx_events), 3)

        screen.handle_key(battle, p2d.SDLK_DOWN)
        self.assertEqual((screen.action_cursor, screen.hovered_card_index), (2, 2))
        screen.handle_key(battle, p2d.SDLK_DOWN)
        self.assertEqual((screen.action_cursor, screen.hovered_card_index), (5, None))
        self.assertEqual(len(screen.sfx_events), 4)

        screen.handle_key(battle, p2d.SDLK_UP)
        self.assertEqual((screen.action_cursor, screen.hovered_card_index), (2, 2))
        self.assertEqual(len(screen.sfx_events), 5)


if __name__ == "__main__":
    unittest.main()
