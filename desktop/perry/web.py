"""
web.py — Perry Online (https://basgoncalves.github.io/perry/) inside desktop Perry.

Each section opens in Perry's own window (webwin.py), not in a browser. The
pages keep their data in that window's own storage, %LOCALAPPDATA%\\Perry\\web.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import webbrowser

BASE_URL = "https://basgoncalves.github.io/perry/"

# (hash, label, glyph) - used until the website has been read once. After that
# the ring follows the site's own menu, so a page added online appears here too.
SECTIONS = [
    ("perry",   "Chat",     "◎"),
    ("spend",   "Finance",  "€"),
    ("market",  "Market",   "▦"),
    ("biz",     "Biz",      "✚"),
    ("office",  "Office",   "⌂"),
    ("games",   "Games",    "♣"),
    ("clock",   "Clock",    "◷"),
    ("quantum", "Quantum",  "⚛"),
    ("opensci", "Science",  "⚗"),
    ("board",   "Board",    "✎"),
    ("set",     "Settings", "⚙"),
]
# reachable by voice, but not balloons of their own (Home is the ring itself)
_EXTRA = {"home": "Home", "port": "Portfolio", "goals": "Goals", "invest": "Invest"}
CACHE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "web_sections.json")
_TAB = re.compile(r'<button data-tab="([a-z0-9_-]{1,20})"[^>]*>([^<]{1,4})<span>([^<]{1,16})</span>')
_live: list[tuple[str, str, str]] | None = None


def parse_sections(page: str) -> list[tuple[str, str, str]]:
    """The website's menu, in its order, without Home (as in its own ring)."""
    return [(k, html.unescape(l).strip(), html.unescape(g).strip())
            for k, g, l in _TAB.findall(page) if k != "home"]


def sections() -> list[tuple[str, str, str]]:
    """The live menu if we have it, else the last one seen, else the built-in."""
    global _live
    if _live is None:
        try:
            with open(CACHE_PATH, encoding="utf-8") as f:
                _live = [(str(k), str(l), str(g)) for k, l, g in json.load(f)]
        except (OSError, ValueError, TypeError):
            _live = []
    return _live or SECTIONS


def refresh_sections() -> bool:
    """Read the menu from the website. Offline or unreadable: keep what we have."""
    global _live
    try:
        with urllib.request.urlopen(BASE_URL, timeout=8) as r:
            found = parse_sections(r.read(2_000_000).decode("utf-8", "replace"))
    except (OSError, ValueError):
        return False
    if len(found) < 3:          # the page changed shape: don't empty the ring
        return False
    _live = found
    try:
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(found, f, ensure_ascii=False)
    except OSError:
        pass
    return True


def label_for(section: str) -> str | None:
    return {**{k: l for k, l, _ in sections()}, **_EXTRA}.get(section)


_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def url_for(section: str = "perry") -> str:
    return BASE_URL + ("#" + section if label_for(section) else "")


def browsers() -> list[tuple[str, str]]:
    """(name, path) of Edge and Chrome, whichever are installed."""
    roots = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
    out = []
    for name, cmd, sub in (("Edge", "msedge", r"Microsoft\Edge\Application\msedge.exe"),
                           ("Chrome", "chrome", r"Google\Chrome\Application\chrome.exe")):
        p = shutil.which(cmd) or next((q for q in (os.path.join(r, sub) for r in roots if r)
                                       if os.path.exists(q)), None)
        if p:
            out.append((name, p))
    return out


def open_in_browser(url: str) -> None:
    """The way out: right-click a balloon, or a PC without WebView2."""
    found = browsers()
    try:
        if found:
            subprocess.Popen([found[0][1], f"--app={url}", "--window-size=1280,860"],
                             creationflags=_NO_WINDOW,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
    except OSError:
        pass
    webbrowser.open(url)


def open_window(url: str) -> None:
    """Show a page in Perry's own window (perry/webwin.py)."""
    from perry import bundled, webwin
    if webwin.ask_running(url):
        return
    try:
        subprocess.Popen(bundled.command("web") + [url], creationflags=_NO_WINDOW,
                         cwd=bundled.PERRY_ROOT,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        open_in_browser(url)


def open_section(section: str = "perry") -> str:
    open_window(url_for(section))
    return f"Opening {label_for(section) or 'Home'}."


def _opener(section):
    return lambda _text="": open_section(section)   # looked up at call time


# Voice triggers (normalized text). Added to commands.COMMANDS.
VOICE = [
    (("perry online", "open online", "open the website", "open web perry"), _opener("home")),
    (("open spending", "my spending", "open spend", "open budget", "show spending"), _opener("spend")),
    (("open portfolio", "my portfolio", "show portfolio", "open stocks"), _opener("port")),
    (("open market", "show the market", "market heatmap", "how is the market"), _opener("market")),
    (("open goals", "savings goals", "my goals"), _opener("goals")),
    (("open invest", "investment options", "open investments"), _opener("invest")),
    (("open biz", "open business", "open bookings"), _opener("biz")),
    (("open whiteboard", "whiteboard", "open board", "mind map", "new mind map"), _opener("board")),
    (("open games", "play a game", "games"), _opener("games")),
    (("world clock", "world map", "open clock", "time zones", "world times"), _opener("clock")),
    (("open quantum", "quantum computer"), _opener("quantum")),
    (("open office online", "online office"), _opener("office")),
]
