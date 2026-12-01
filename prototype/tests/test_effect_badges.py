"""Status badges remain visible and separate when effects accumulate."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from final_boss import ENCOUNTER_ID
from ui import BattleScreen, EffectBadge


class EffectBadgeTest(unittest.TestCase):
    def test_buffs_and_debuffs_are_all_collected(self):
        battle = Battle(["D"], "floor3_hall")
        hero = battle.party[0]
        hero.statuses.apply("bleed", 2, 8)
        hero.statuses.apply("weak", amount=0.2)
        hero.statuses.apply("immunity", hits=1)
        battle._guard(hero, 0.3)
        hero.perfect_stacks = 2

        badges = BattleScreen._effect_badges(battle, hero)
        self.assertEqual(len(badges), 5)
        self.assertEqual([badge.beneficial for badge in badges], [False, False, True, True, True])
        self.assertTrue(any(badge.title == "방호 30%" for badge in badges))

    def test_wrapped_badges_do_not_overlap(self):
        badges = [EffectBadge(f"효과 {index} 2턴", "설명", index % 2 == 0) for index in range(12)]
        for width in (158, 192, 300):
            with self.subTest(width=width):
                placements = BattleScreen._layout_effect_badges(badges, 14, 450, width)
                self.assertEqual(len(placements), len(badges))
                for _, (left, bottom, right, top) in placements:
                    self.assertGreaterEqual(left, 14)
                    self.assertLessEqual(right, 14 + width)
                    self.assertLess(bottom, top)
                for index, (_, first) in enumerate(placements):
                    for _, second in placements[index + 1:]:
                        separated = (
                            first[2] <= second[0] or second[2] <= first[0]
                            or first[3] <= second[1] or second[3] <= first[1]
                        )
                        self.assertTrue(separated, (width, first, second))

    def test_bottom_rear_enemy_badges_remain_near_the_enemy(self):
        battle = Battle(["A"], "floor3_hall")
        enemy = battle.enemies[-1]
        badges = [EffectBadge(f"효과 {index} 2턴", "설명", False) for index in range(5)]
        enemy_x = 1298
        layout = BattleScreen._enemy_effect_layout(battle, enemy, enemy_x, 133, 1, badges)
        placements = BattleScreen._layout_effect_badges(
            badges, layout.left, layout.top, layout.width,
        )

        self.assertLessEqual(abs(layout.left + layout.width / 2 - enemy_x), 25)
        self.assertEqual(layout.top, 49)
        self.assertGreaterEqual(min(rect[1] for _, rect in placements), 12)

    def test_final_boss_badges_fit_below_stats_inside_hud(self):
        battle = Battle(["A"], ENCOUNTER_ID)
        for stage in (1, 2):
            with self.subTest(stage=stage):
                if stage == 2:
                    battle.enemies = battle.final_boss.start_second_stage(battle.round)
                    for support, card_index in zip(battle.enemies[1:], (1, 1, 0)):
                        battle.final_boss.support(support.skills[card_index], battle.round)
                boss = battle.final_boss.boss
                boss.statuses.apply("bleed", 2, 8)
                boss.statuses.apply("weak", amount=0.2)
                boss.statuses.apply("slow", 2, 10)
                boss.statuses.apply("vulnerable", hits=1, amount=0.2)
                badges = BattleScreen._effect_badges(battle, boss)
                hud_x, hud_top, hud_width = BattleScreen._final_boss_hud_geometry(battle)
                layout = BattleScreen._enemy_effect_layout(
                    battle, boss, hud_x, hud_top, 1.45, badges,
                )
                placements = BattleScreen._layout_effect_badges(
                    badges, layout.left, layout.top, layout.width,
                    direction=layout.direction, row_step=layout.row_step,
                    badge_height=layout.badge_height,
                )

                self.assertTrue(placements)
                for _, (left, bottom, right, top) in placements:
                    self.assertGreaterEqual(left, hud_x - hud_width / 2 + 9)
                    self.assertLessEqual(right, hud_x + hud_width / 2 - 9)
                    self.assertGreaterEqual(bottom, 9)
                    self.assertLess(top, hud_top - 58 * 1.45 - 10)


if __name__ == "__main__":
    unittest.main()
