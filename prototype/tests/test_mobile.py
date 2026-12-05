"""Android input routing and writable progress location."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mobile import is_android, mobile_instruction, touch_timing_action
from progress import _progress_file, clear_turn_records, record_final_clear


class MobileTest(unittest.TestCase):
    def test_press_and_release_timing(self):
        self.assertEqual(touch_timing_action("attack_timing", pressed=True), "press")
        self.assertEqual(touch_timing_action("defense_timing", pressed=True), "press")
        self.assertEqual(touch_timing_action("hold_wait", pressed=True), "press")
        self.assertEqual(touch_timing_action("hold_timing", pressed=False), "release")
        self.assertIsNone(touch_timing_action("player", pressed=True))
        self.assertIsNone(touch_timing_action("hold_wait", pressed=False))

    def test_android_progress_uses_private_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.dict(os.environ, {"ANDROID_PRIVATE": directory}):
                self.assertTrue(is_android())
                self.assertEqual(_progress_file(Path("/bundled")), Path(directory) / "save" / "progress.json")
                record_final_clear(Path("/bundled"), 27)
                self.assertEqual(clear_turn_records(Path("/bundled")), [27])

    def test_tutorial_wording(self):
        self.assertEqual(mobile_instruction("스페이스바를 눌러 주세요."), "화면을 터치해 주세요.")


if __name__ == "__main__":
    unittest.main()
