import unittest
from unittest import mock
from perry import commands, capture


class CaptureTests(unittest.TestCase):
    def test_voice_routes(self):
        for phrase, name in [("Perry, take a screenshot", "screenshot"),
                             ("Perry, record the screen", "start_recording"),
                             ("Perry, stop recording", "stop_recording")]:
            with mock.patch.object(capture, name, return_value="ok") as fn:
                # COMMANDS holds the functions themselves, so patch the table entry
                saved = list(commands.COMMANDS)
                commands.COMMANDS[:] = [(t, (fn if h is getattr(capture, "__dict__").get(name, None) or h.__name__ == name else h))
                                        for t, h in saved]
                try:
                    commands.respond(phrase)
                    self.assertTrue(fn.called, phrase)
                finally:
                    commands.COMMANDS[:] = saved

    def test_stop_when_idle(self):
        self.assertEqual(capture.stop_recording(reveal=False), "I'm not recording.")


if __name__ == "__main__":
    unittest.main()
