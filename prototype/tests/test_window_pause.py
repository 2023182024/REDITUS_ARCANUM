"""Window interruptions must not consume combat or animation time."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle
from campaign_ui import CampaignScreen
from window_pause import WindowPause


class WindowPauseTest(unittest.TestCase):
    def test_focus_loss_and_resize_wait_until_window_is_stable(self):
        pause = WindowPause()
        self.assertFalse(pause.observe(10.0, focused=True, minimized=False, size=(1280, 720)).paused)

        lost = pause.observe(10.1, focused=False, minimized=False, size=(1280, 720))
        self.assertTrue(lost.paused)
        self.assertTrue(lost.started)
        self.assertTrue(pause.observe(12.0, focused=False, minimized=False, size=(1280, 720)).paused)
        restored = pause.observe(12.1, focused=True, minimized=False, size=(1280, 720))
        self.assertAlmostEqual(restored.resumed_after, 2.0)

        resized = pause.observe(12.2, focused=True, minimized=False, size=(1400, 800))
        self.assertTrue(resized.paused)
        self.assertTrue(pause.observe(12.4, focused=True, minimized=False, size=(1400, 800)).paused)
        settled = pause.observe(12.46, focused=True, minimized=False, size=(1400, 800))
        self.assertFalse(settled.paused)
        self.assertAlmostEqual(settled.resumed_after, 0.26)

    def test_blocked_event_loop_does_not_advance_combat_intro(self):
        pause = WindowPause()
        pause.observe(20.0, focused=True, minimized=False, size=(1280, 720))
        interruption = pause.observe(21.0, focused=True, minimized=False, size=(1280, 720))
        self.assertAlmostEqual(interruption.resumed_after, 1.0)

        battle = Battle(["A"], "corridor")
        deadline = battle.round_intro_until
        battle.resume_after_pause(interruption.resumed_after)
        battle.update(deadline + 0.9)
        self.assertEqual(battle.phase, "round_intro")
        battle.update(deadline + 1.1)
        self.assertNotEqual(battle.phase, "round_intro")

    def test_minimizing_window_holds_time_until_restored(self):
        pause = WindowPause()
        pause.observe(1.0, focused=True, minimized=False, size=(1280, 720))
        self.assertTrue(pause.observe(1.1, focused=True, minimized=True, size=(1280, 720)).paused)
        self.assertTrue(pause.observe(4.0, focused=False, minimized=True, size=(1280, 720)).paused)
        restored = pause.observe(4.1, focused=True, minimized=False, size=(1280, 720))
        self.assertAlmostEqual(restored.resumed_after, 3.0)

    def test_map_unroll_keeps_its_progress_after_pause(self):
        screen = CampaignScreen.__new__(CampaignScreen)
        screen._unroll_started_at = 50.0
        screen.card_animation_started_at = 0.0
        screen.card_hand_collapse_last_at = 50.0
        screen.card_hover_last_at = 50.0
        screen.turn_focus_last_at = 50.0
        screen.selected_card_motion = None
        screen.returning_card_motions = {}
        screen.card_description_scroll_since = {(1, ("card",)): 50.0}

        screen.resume_after_pause(2.0)
        self.assertEqual(screen._unroll_started_at, 52.0)
        self.assertEqual(screen.card_description_scroll_since[(1, ("card",))], 52.0)


if __name__ == "__main__":
    unittest.main()
