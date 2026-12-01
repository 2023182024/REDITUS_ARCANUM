"""Card descriptions remain readable when they exceed the frame viewport."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from card_text import card_scroll_offset, wrap_card_lines
from cards import SkillCard
from ui import BattleScreen


class CardTextTest(unittest.TestCase):
    def test_long_description_is_wrapped_without_discarding_its_end(self):
        description = "피해를 입히고 다음 턴에 공격력이 증가하며 추가 공격 기회를 얻습니다"
        card = SkillCard("긴 카드", description)
        paragraphs = BattleScreen._card_description_lines(card)
        lines = wrap_card_lines(paragraphs, 10, len)
        self.assertGreater(len(lines), 2)
        self.assertTrue(all(len(line) <= 10 for line in lines))
        self.assertEqual("".join("".join(lines).split()), "".join(description.split()))

    def test_scroll_reaches_final_line_and_cycles(self):
        content_height, viewport_height = 90, 36
        self.assertEqual(card_scroll_offset(content_height, viewport_height, 0.5), 0)
        self.assertAlmostEqual(card_scroll_offset(content_height, viewport_height, 100),
                               card_scroll_offset(content_height, viewport_height, 100 % (2 + 54 / 14)))
        self.assertEqual(card_scroll_offset(content_height, viewport_height, 1 + 54 / 14), 54)
        self.assertEqual(card_scroll_offset(30, viewport_height, 10), 0)


if __name__ == "__main__":
    unittest.main()
