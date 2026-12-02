"""Combat deadlines remain paused while the exit dialog is open."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from battle import Battle


class ExitConfirmationTest(unittest.TestCase):
    def test_round_intro_resumes_after_dialog_time(self):
        battle = Battle(["A"], "corridor")
        self.assertEqual(battle.phase, "round_intro")
        original_deadline = battle.round_intro_until

        battle.resume_after_pause(5.0)
        battle.update(original_deadline + 4.9)
        self.assertEqual(battle.phase, "round_intro")

        battle.update(original_deadline + 5.1)
        self.assertNotEqual(battle.phase, "round_intro")


if __name__ == "__main__":
    unittest.main()
