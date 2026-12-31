"""Perry Online integration: URLs, voice routing, HUD balloon."""
import os
import unittest
from unittest import mock

from perry import web, commands


class WebTests(unittest.TestCase):
    def test_section_urls(self):
        self.assertEqual(web.url_for("port"), web.BASE_URL + "#port")
        self.assertEqual(web.url_for("nonsense"), web.BASE_URL)

    def test_voice_routes_to_sections(self):
        with mock.patch.object(web, "open_section", return_value="ok") as op:
            # VOICE lambdas look open_section up at call time
            for phrase, sec in [("Perry, open portfolio", "port"),
                                ("Perry, open spending", "spend"),
                                ("Perry, open market", "market"),
                                ("Perry online", "home"),
                                ("Perry, open whiteboard", "board"),
                                ("Perry, show the world map", "clock")]:
                commands.respond(phrase)
                self.assertEqual(op.call_args[0][0], sec, phrase)

    def test_office_still_wins(self):
        with mock.patch.object(commands, "open_office", return_value="x"):
            pass  # office trigger precedes web triggers in COMMANDS
        names = [h.__name__ for _, h in commands.COMMANDS]
        self.assertLess(names.index("open_office"), names.index("<lambda>"))

    def test_menu_is_read_from_the_website(self):
        page = ('<button data-tab="home" class="on">◉<span>Home</span></button>'
                '<button data-tab="spend" data-group="spend port">€<span>Finance</span></button>'
                '<button data-tab="new">★<span>New page</span></button>')
        self.assertEqual(web.parse_sections(page),
                         [("spend", "Finance", "€"), ("new", "New page", "★")])

    def test_builtin_menu_matches_the_website_source(self):
        """Only in the repository, where index.html sits next to desktop/."""
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        path = os.path.join(root, "index.html")
        if not os.path.exists(path):
            self.skipTest("website source not here")
        with open(path, encoding="utf-8") as f:
            self.assertEqual(web.parse_sections(f.read()), web.SECTIONS)

    def test_offline_keeps_the_menu(self):
        with mock.patch.object(web.urllib.request, "urlopen", side_effect=OSError):
            self.assertFalse(web.refresh_sections())
        self.assertGreaterEqual(len(web.sections()), 3)

    def test_ring_is_the_website_plus_this_pc(self):
        try:
            from perry.hud import PerryHUD
        except Exception:
            self.skipTest("no tkinter")
        hud = PerryHUD.__new__(PerryHUD)
        hud.custom, hud._ring, hud.muted = [], "web", False
        self.assertEqual([a for a, _, _ in hud.items()],
                         [f"web:{k}" for k, _, _ in web.sections()] + ["mute", "pc"])
        hud._ring = "pc"
        self.assertIn("vscode", [a for a, _, _ in hud.items()])
