"""Final boss defeat and persistent clear state."""

import sys
import tempfile
import unittest
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from final_boss import ENCOUNTER_ID, FINAL_DEATH_DURATION, FinalBoss
from progress import clear_turn_records, delete_clear_turn_records, final_clear_unlocked, record_final_clear


class FinalClearTest(unittest.TestCase):
    def test_second_phase_support_effects_show_contents_and_remaining_turns(self):
        boss = FinalBoss()
        boss.start_second_stage(6)
        boss.support(boss.enemies[1].skills[1], 6)  # 골라캅
        boss.support(boss.enemies[2].skills[1], 6)  # 가기엘
        boss.support(boss.enemies[3].skills[0], 6)  # 레갈리아

        active = boss.active_support_effects(6)
        self.assertEqual([name for name, _, _ in active], ["골라캅", "가기엘", "레갈리아"])
        self.assertIn("30%", active[0][1])
        self.assertIn("판정 게이지 속도 15%", active[1][1])
        self.assertEqual([turns for _, _, turns in active], [2, 2, 1])
        self.assertEqual([name for name, _, _ in boss.active_support_effects(7)], ["골라캅", "가기엘"])
        self.assertEqual(boss.active_support_effects(8), [])

    def test_second_phase_keeps_first_phase_supports_for_transition(self):
        boss = FinalBoss()
        old_supports = boss.enemies[1:].copy()
        old_supports[1].hp = 0
        old_supports[1].alive = False
        boss.start_second_stage(3)
        self.assertEqual(boss.phase_one_supports, old_supports)
        self.assertIs(boss.phase_one_supports[1], old_supports[1])
        self.assertFalse(boss.phase_one_supports[1].alive)
        self.assertTrue(all(support.alive for support in boss.enemies[1:]))

    def test_second_phase_defeat_waits_for_animation_and_confirmation(self):
        battle = Battle(["A"], ENCOUNTER_ID)
        battle.round = 2
        battle.enemies = battle.final_boss.start_second_stage(battle.round)
        battle.final_boss.boss.hp = 0
        battle.final_boss.boss.alive = False
        battle.final_boss.revive_at[battle.final_boss.enemies[1].unit_id] = battle.round + 1
        self.assertTrue(battle._check_battle_end())
        self.assertEqual(battle.phase, "boss_final_death")
        self.assertIn("boss_roar", battle.sfx_events)
        self.assertFalse(battle.final_boss.revive_at)
        self.assertTrue(all(not support.alive and support.hp == 0 for support in battle.final_boss.enemies[1:]))
        start = battle.final_boss.started_at
        battle.update(start + FINAL_DEATH_DURATION - 0.01)
        self.assertEqual(battle.phase, "boss_final_death")
        battle.update(start + FINAL_DEATH_DURATION)
        self.assertEqual(battle.phase, "boss_final_clear")
        battle.update(start + FINAL_DEATH_DURATION + 5)
        self.assertEqual(battle.phase, "boss_final_clear")

    def test_clear_unlock_survives_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.assertFalse(final_clear_unlocked(root))
            record_final_clear(root)
            self.assertTrue(final_clear_unlocked(root))

    def test_clear_turn_records_accumulate_and_legacy_save_still_loads(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "save" / "progress.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"final_clear": True}), encoding="utf-8")
            self.assertTrue(final_clear_unlocked(root))
            self.assertEqual(clear_turn_records(root), [])
            record_final_clear(root, 87)
            record_final_clear(root, 63)
            self.assertEqual(clear_turn_records(root), [87, 63])
            self.assertTrue(final_clear_unlocked(root))

    def test_deleting_records_keeps_clear_unlock_and_other_progress(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            record_final_clear(root, 42)
            path = root / "save" / "progress.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["other_setting"] = "keep"
            path.write_text(json.dumps(data), encoding="utf-8")
            delete_clear_turn_records(root)
            self.assertEqual(clear_turn_records(root), [])
            self.assertTrue(final_clear_unlocked(root))
            self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["other_setting"], "keep")


if __name__ == "__main__":
    unittest.main()
