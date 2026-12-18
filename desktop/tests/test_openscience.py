"""OpenScience journal: ring bubble, voice command and launcher."""
import os
import unittest
from unittest import mock

from perry import bundled, commands


class OpenScienceTests(unittest.TestCase):
    def test_folder_exists_next_to_perry(self):
        self.assertTrue(os.path.isfile(bundled.script("openscience") or ""))

    def test_voice_routes_to_openscience(self):
        names = [h.__name__ for _, h in commands.COMMANDS]
        self.assertIn("open_openscience", names)
        norm = " " + commands.normalize("Perry, open science") + " "
        hit = next(h for t, h in commands.COMMANDS if any(" " + x + " " in norm for x in t))
        self.assertEqual(hit.__name__, "open_openscience")

    def test_launch_starts_run_py(self):
        with mock.patch.object(commands.subprocess, "Popen") as popen:
            reply = commands.open_openscience()
        self.assertEqual(reply, "Opening OpenScience.")
        cmd = popen.call_args.args[0]
        if bundled.frozen():
            self.assertEqual(cmd[1:], ["--app", "openscience"])
        else:
            self.assertTrue(cmd[1].endswith(os.path.join("openscience", "run.py")))

    def test_installed_app_starts_a_copy_of_itself(self):
        with mock.patch.object(bundled, "frozen", return_value=True), \
                mock.patch.object(commands.subprocess, "Popen") as popen:
            commands.open_openscience()
            commands.open_meeting()
            commands.open_dog_breeds()
        self.assertEqual([c.args[0][1:] for c in popen.call_args_list],
                         [["--app", "openscience"], ["--app", "meeting"], ["--app", "dogs"]])

    def test_meeting_and_screen_capture_both_have_commands(self):
        names = {h.__name__ for _, h in commands.COMMANDS}
        self.assertLessEqual({"open_meeting", "office_report", "open_dog_breeds", "open_sfx",
                              "screenshot", "start_recording", "start_hands"}, names)

    def test_hud_has_openscience_bubble(self):
        try:
            from perry.hud import PerryHUD
        except Exception:
            self.skipTest("no tkinter")
        self.assertIn("openscience", [a for a, _, _ in PerryHUD.BUILTIN])
