"""The Mute button: microphone closed, remembered, and safe to click quickly."""
import threading
import time
import unittest
from unittest import mock

from perry import app as app_module, audio_hub, voice
from tests.fakes import FakeHub, FakeHUD, FakeListener, FakeSessions, FakeSpeaker


def perry(**cfg):
    claps = mock.MagicMock(available=False)
    return app_module.Perry({"wake_phrase": "perry wake up", "require_claps": False, "phone_link_enabled": False,
                             "auto_update": False, "task_manager_on_start": False, **cfg},
                            hud=FakeHUD(), sessions=FakeSessions(), hub=FakeHub(), speaker=FakeSpeaker(),
                            claps=claps, listener=FakeListener(), chime_fn=lambda *_: None)


class MuteTests(unittest.TestCase):
    def setUp(self):
        self.saved = {}
        for name, fn in (("load", lambda *_: {"custom_actions": ["mine"]}), ("save", lambda c, *_: self.saved.update(c))):
            p = mock.patch.object(app_module.config_module, name, fn)
            p.start()
            self.addCleanup(p.stop)

    def settle(self, p):
        time.sleep(0.05)
        with p._ears_lock:
            pass

    def test_mute_closes_the_microphone_and_unmute_opens_it(self):
        p = perry()
        p._open_ears()
        p.on_action("mute")
        self.settle(p)
        self.assertFalse(p.hub.started or p.listener.running or p.hud.listening)
        self.assertTrue(p.hud.muted)
        self.assertEqual(self.saved, {"custom_actions": ["mine"], "muted": True})
        p.on_action("mute")
        self.settle(p)
        self.assertTrue(p.hub.started and p.listener.running)
        self.assertFalse(self.saved["muted"])

    def test_starts_muted_if_left_muted(self):
        p = perry(muted=True)
        with mock.patch.object(p, "register_hotkey"):
            p._start_background()
        self.assertFalse(p.hub.started)
        self.assertEqual(p.hud.status, "Muted")

    def test_quick_clicks_end_in_the_last_state(self):
        p = perry()
        for _ in range(7):
            p.toggle_mute()
        self.settle(p)
        self.assertTrue(p.muted)
        self.assertFalse(p.hub.started)

    def test_by_voice_only_when_named(self):
        p = perry()
        p.hud.visible = True
        p.on_phrase("the mute button is broken")
        self.assertFalse(p.muted)
        p.on_phrase("Perry, stop listening")
        self.assertTrue(p.muted)

    def test_a_page_is_told(self):
        self.assertEqual(perry(muted=True).hear_for_page(1), {"error": "muted"})


class DeviceTests(unittest.TestCase):
    def test_device_is_not_closed_during_a_read(self):
        hub = audio_hub.AudioHub()
        busy, closed_while_busy = threading.Event(), []

        class Stream:
            def read(self, *_a, **_k):
                busy.set(); time.sleep(0.05); busy.clear()
                return b"\0" * 1024

            def stop_stream(self): closed_while_busy.append(busy.is_set())
            def close(self): pass

        hub.available, hub._open = True, lambda: setattr(hub, "_stream", Stream()) or True
        for _ in range(3):
            self.assertTrue(hub.start())
            busy.wait(1)
            hub.stop()
        self.assertEqual(closed_while_busy, [False] * 3)

    @unittest.skipIf(voice.sr is None, "SpeechRecognition not installed")
    def test_words_from_before_the_mute_are_dropped(self):
        got, release = [], threading.Event()

        class Rec:
            n = 0
            def __init__(self): Rec.n += 1; self.me = Rec.n; self.sent = False
            def adjust_for_ambient_noise(self, *_a, **_k): pass
            def listen(self, *_a, **_k):
                if self.sent: time.sleep(0.02); raise voice.sr.WaitTimeoutError()
                self.sent = True; return self.me
            def recognize_google(self, audio):
                if audio == 1: release.wait(2)
                return f"run {audio}"

        with mock.patch.object(voice.sr, "Recognizer", Rec):
            v = voice.VoiceListener(mock.MagicMock(available=True), got.append)
            v.start(); time.sleep(0.1); v.stop(); v.start(); release.set(); time.sleep(0.8); v.stop()
        self.assertEqual(got, ["run 2"])
