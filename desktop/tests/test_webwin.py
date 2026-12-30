"""Perry's own web windows: routing, the hand-over of browser data, voice."""
import json
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from unittest import mock

from perry import bundled, web, webwin


class RoutingTests(unittest.TestCase):
    def test_only_perry_addresses_get_a_window(self):
        self.assertEqual(webwin.key_for(web.BASE_URL + "#board"), "online")
        self.assertEqual(webwin.key_for("http://127.0.0.1:8000/x"), "local:8000")
        for bad in ("https://example.com/", "file:///c:/x", "http://127.0.0.1.evil.test/",
                    "https://basgoncalves.github.io/perry.evil/", web.BASE_URL + "../other/"):
            self.assertIsNone(webwin.key_for(bad), bad)

    def test_sections_open_in_perry_not_the_browser(self):
        with mock.patch.object(webwin, "ask_running", return_value=False), \
                mock.patch.object(web.subprocess, "Popen") as popen, \
                mock.patch.object(web, "open_in_browser") as browser:
            web.open_section("board")
        self.assertEqual(popen.call_args.args[0][-1], web.BASE_URL + "#board")
        browser.assert_not_called()

    def test_an_open_window_is_reused(self):
        with mock.patch.object(webwin, "ask_running", return_value=True), \
                mock.patch.object(web.subprocess, "Popen") as popen:
            web.open_section("games")
        popen.assert_not_called()

    def test_installed_command(self):
        with mock.patch.object(bundled, "frozen", return_value=True):
            self.assertEqual(bundled.command("web")[1:], ["--app", "web"])


class HandOverTests(unittest.TestCase):
    def setUp(self):
        self.got, self.done = [], threading.Event()
        self.r = webwin.Receiver(lambda d: (self.got.append(d), self.done.set()))
        self.addCleanup(self.r.srv.server_close)

    def post(self, key, data):
        body = urllib.parse.urlencode({"key": key, "data": json.dumps(data)}).encode()
        return urllib.request.urlopen(f"http://127.0.0.1:{self.r.port}/", body, timeout=5).status

    def test_delivers_everything_but_sessions(self):
        self.assertEqual(self.post(self.r.key, {"pwb.b:Plan é": "{}", "sb-abc": "secret"}), 200)
        self.assertTrue(self.done.wait(3))
        self.assertEqual(self.got, [{"pwb.b:Plan é": "{}"}])

    def test_needs_the_right_key(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.post("guess", {"a": "b"})
        self.assertEqual(e.exception.code, 403)
        self.assertEqual(self.got, [])
        self.r.srv.shutdown()


class VoiceTests(unittest.TestCase):
    def test_no_perry_running(self):
        with mock.patch.object(webwin, "PERRY_PORT", 1):
            self.assertEqual(webwin.hear(), {"error": "perry-off"})

    def test_a_phrase_goes_to_the_page_that_is_listening(self):
        from perry.app import Perry
        p = Perry({"wake_phrase": "perry wake up", "require_claps": False}, chime_fn=lambda *_: 0,
                  **{k: mock.MagicMock() for k in ("hud", "sessions", "hub", "speaker", "claps", "listener")})
        p.wake = mock.MagicMock()
        out = []
        t = threading.Thread(target=lambda: out.append(p.hear_for_page(5)))
        t.start()
        while p._page_ear is None:
            pass
        p.on_phrase("how is my portfolio")
        t.join(3)
        self.assertEqual(out, [{"text": "how is my portfolio"}])
        p.on_phrase("perry wake up")
        p.wake.assert_called_once()
