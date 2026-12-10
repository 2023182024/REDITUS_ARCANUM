"""Android input routing and writable progress location."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mobile import (
    configure_android_sdl, configure_ios_sdl, is_android, is_ios, is_mobile,
    mobile_instruction, touch_timing_action,
)
from progress import _progress_file, clear_turn_records, record_final_clear


class MobileTest(unittest.TestCase):
    def test_android_sdl_uses_bootstrap_library_sonames(self):
        with patch("mobile.CDLL") as load, patch("mobile.ctypes_util.find_library", return_value=None) as find:
            with patch.dict(os.environ, {}, clear=True):
                configure_android_sdl()
                from ctypes import util as ctypes_util

                self.assertEqual(ctypes_util.find_library("SDL2"), "libSDL2.so")
                self.assertEqual(ctypes_util.find_library("SDL2_image"), "libSDL2_image.so")
                self.assertIsNone(ctypes_util.find_library("unknown"))
                self.assertEqual(os.environ["PYSDL2_DLL_PATH"], "system")
            self.assertEqual(load.call_count, 4)
            find.assert_called_once_with("unknown")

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

    def test_ios_uses_touch_and_persistent_documents(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(sys, "platform", "ios"), patch("progress.Path.home", return_value=Path(directory)):
                with patch.dict(os.environ, {}, clear=True):
                    self.assertTrue(is_ios())
                    self.assertTrue(is_mobile())
                    self.assertEqual(
                        _progress_file(Path("/bundled")),
                        Path(directory) / "Documents" / "save" / "progress.json",
                    )

    def test_ios_sdl_requires_and_loads_bundled_frameworks(self):
        with tempfile.TemporaryDirectory() as directory:
            app_bundle = Path(directory) / "Game.app"
            source = app_bundle / "YourApp"
            source.mkdir(parents=True)
            with self.assertRaisesRegex(RuntimeError, "SDL 프레임워크"):
                configure_ios_sdl(source)

            frameworks = app_bundle / "Frameworks"
            for name in ("SDL2", "SDL2_image", "SDL2_mixer", "SDL2_ttf"):
                binary = frameworks / f"{name}.framework" / name
                binary.parent.mkdir(parents=True)
                binary.touch()
            with patch("mobile.CDLL") as load, patch("mobile.ctypes_util.find_library", return_value=None) as find:
                with patch.dict(os.environ, {}, clear=True):
                    configure_ios_sdl(source)
                    from ctypes import util as ctypes_util

                    self.assertEqual(ctypes_util.find_library("SDL2"), str(frameworks / "SDL2.framework" / "SDL2"))
                    self.assertIsNone(ctypes_util.find_library("unknown"))
                    self.assertEqual(os.environ["PYSDL2_DLL_PATH"], "system")
                self.assertEqual(load.call_count, 4)
                find.assert_called_once_with("unknown")

    def test_frozen_windows_progress_uses_user_data(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(sys, "frozen", True, create=True):
                with patch.dict(os.environ, {"LOCALAPPDATA": directory}, clear=True):
                    self.assertEqual(
                        _progress_file(Path("/bundled")),
                        Path(directory) / "REDITUS_ARCANUM" / "save" / "progress.json",
                    )

    def test_tutorial_wording(self):
        self.assertEqual(mobile_instruction("스페이스바를 눌러 주세요."), "화면을 터치해 주세요.")


if __name__ == "__main__":
    unittest.main()
