"""Trait choice layout and mouse targets across level milestones."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from campaign_ui import CampaignScreen
from traits import TRAITS_BY_CHARACTER, available_traits
from units import create_party


class FakeImage:
    w = 1024
    h = 1536

    def draw(self, *args):
        pass


class TraitChoiceUiTest(unittest.TestCase):
    def test_acquired_cards_remain_visible_but_cannot_be_clicked(self):
        screen = CampaignScreen.__new__(CampaignScreen)
        screen.trait_choice_background = FakeImage()
        screen.trait_choice_portraits = {key: FakeImage() for key in "ABCD"}
        screen.trait_choice_confirm_rect = (1086, 110, 1309, 171)
        screen.trait_choice_rects = []
        screen.mouse_position = (0, 0)
        screen._trait_choice_image = lambda name: FakeImage()
        for name in ("_clear_page", "panel", "rect", "text", "line", "circle", "image", "image_stretched"):
            setattr(screen, name, lambda *args, **kwargs: None)

        with patch("campaign_ui.p2d.update_canvas"):
            for character_id in "ABCD":
                hero = create_party([character_id])[0]
                for level, acquired in ((3, 0), (5, 1), (7, 2)):
                    with self.subTest(character=character_id, level=level):
                        hero.level = level
                        hero.bonus_traits = {
                            trait.key for trait in TRAITS_BY_CHARACTER[character_id][:acquired]
                        }
                        options = available_traits(character_id, hero.bonus_traits)
                        screen.draw_trait_choice(hero, options, 0)
                        self.assertEqual(len(screen.trait_choice_rects), 3 - acquired)
                        for slot in range(3):
                            x = 441 + slot * 299 + 136
                            self.assertEqual(
                                screen.trait_choice_at(x, 470),
                                None if slot < acquired else slot - acquired,
                            )
                        self.assertTrue(screen.trait_choice_confirm_clicked(1198, 140))
                        self.assertFalse(screen.trait_choice_confirm_clicked(1198, 470))


if __name__ == "__main__":
    unittest.main()
