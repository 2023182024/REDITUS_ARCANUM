"""BGM routing, ending cuts, and the final boss handoff."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from bgm import BgmDirector, TRACKS, scene_track
from final_boss import ENCOUNTER_ID


class FakeMusic:
    def __init__(self, filename):
        self.filename = filename
        self.played = []
        self.stopped = False
        self.paused = False

    def set_volume(self, value):
        self.volume = value

    def play(self, repeats):
        self.played.append(repeats)

    def repeat_play(self):
        self.played.append("repeat")

    def stop(self):
        self.stopped = True

    def pause(self):
        self.paused = True

    def resume(self):
        self.paused = False


class FakeMixer:
    def __init__(self):
        self.loaded = []
        self.playing = True

    def load_music(self, filename):
        music = FakeMusic(filename)
        self.loaded.append(music)
        return music

    def Mix_PlayingMusic(self):
        return self.playing


class BgmTest(unittest.TestCase):
    def test_pause_preserves_loop_cutoff(self):
        mixer = FakeMixer()
        director = BgmDirector(Path("project"), mixer=mixer)
        director.update("title", now=100.0)
        director.pause()
        self.assertTrue(mixer.loaded[-1].paused)
        director.resume_after_pause(5.0)
        self.assertFalse(mixer.loaded[-1].paused)
        director.update("title", now=105.0 + TRACKS["title"].loop_end - 0.1)
        self.assertEqual(len(mixer.loaded), 1)

    def test_scene_routes(self):
        self.assertEqual(scene_track("select"), "title")
        self.assertEqual(scene_track("records"), "title")
        self.assertEqual(scene_track("title", title_cleared=True), "cleared_title")
        self.assertEqual(scene_track("records", title_cleared=True), "cleared_title")
        self.assertEqual(scene_track("select", title_cleared=True), "cleared_title")
        self.assertEqual(scene_track("map", 2), "map")
        self.assertEqual(scene_track("map", 3), "vehicle")
        self.assertEqual(scene_track("battle", 1, "battle"), "winter")
        self.assertEqual(scene_track("battle", 2, "elite"), "vehicle")
        self.assertEqual(scene_track("battle", 2, "boss"), "vehicle")
        self.assertEqual(scene_track("battle", 3, "elite"), "battle3")
        self.assertEqual(scene_track("battle", 3, "boss", ENCOUNTER_ID, 1), "final1")
        self.assertEqual(scene_track("battle", 3, "boss", ENCOUNTER_ID, 1, "boss_false_victory"), "final1")
        self.assertEqual(scene_track("battle", 3, "boss", ENCOUNTER_ID, 1, "boss_revival"), "final2")
        self.assertEqual(scene_track("battle", 3, "boss", ENCOUNTER_ID, 2), "final2")
        self.assertEqual(scene_track("battle", 3, "boss", ENCOUNTER_ID, 2, "boss_final_clear"), "final_clear")
        self.assertEqual(scene_track("final_credits"), "final_clear")

    def test_cutoff_and_phase_two_handoff(self):
        mixer = FakeMixer()
        director = BgmDirector(Path("project"), mixer=mixer)
        director.update("title", now=0)
        self.assertEqual(mixer.loaded[-1].played, [0])
        director.update("select", now=TRACKS["title"].loop_end - 0.1)
        self.assertEqual(len(mixer.loaded), 1)
        director.update("select", now=TRACKS["title"].loop_end)
        self.assertEqual(len(mixer.loaded), 2)
        self.assertTrue(mixer.loaded[0].stopped)

        director.update("battle", 3, "boss", ENCOUNTER_ID, 1, now=199, battle_phase="boss_false_victory")
        self.assertTrue(mixer.loaded[-1].filename.endswith("Heart of Machine.mp3"))
        director.update("battle", 3, "boss", ENCOUNTER_ID, 1, now=200, battle_phase="boss_revival")
        self.assertTrue(mixer.loaded[-1].filename.endswith("boss_battle_#2_metal_loop.wav"))
        self.assertEqual(mixer.loaded[-1].played, [0])
        intro_count = len(mixer.loaded)
        director.update("battle", 3, "boss", ENCOUNTER_ID, 2, now=201, battle_phase="boss_roar")
        self.assertEqual(len(mixer.loaded), intro_count)
        mixer.playing = False
        director.update("battle", 3, "boss", ENCOUNTER_ID, 2, now=240)
        self.assertTrue(mixer.loaded[-1].filename.endswith("boss_battle_#2_metal_opening.wav"))
        self.assertEqual(mixer.loaded[-1].played, ["repeat"])
        director.update("battle", 3, "boss", ENCOUNTER_ID, 2, now=250, battle_phase="boss_final_clear")
        self.assertTrue(mixer.loaded[-1].filename.endswith("hero_reprise.wav"))
        self.assertEqual(mixer.loaded[-1].played, [0])
        clear_count = len(mixer.loaded)
        director.update("final_credits", 3, now=251)
        self.assertEqual(len(mixer.loaded), clear_count)
        director.update("title", now=252, title_cleared=True)
        self.assertTrue(mixer.loaded[-1].filename.endswith("Harp.mp3"))
        self.assertEqual(mixer.loaded[-1].played, ["repeat"])
        self.assertTrue(mixer.loaded[-2].stopped)
        cleared_title_count = len(mixer.loaded)
        director.update("select", now=253, title_cleared=True)
        self.assertEqual(len(mixer.loaded), cleared_title_count)
        director.stop()
        self.assertTrue(mixer.loaded[-1].stopped)


if __name__ == "__main__":
    unittest.main()
