"""
bundled.py — start Perry's companion apps (OpenScience, the meeting room...).

From source each app is a folder with a Python file, run by Perry's own
interpreter. The installed Perry.exe has no python.exe to run them with, so the
folders travel inside the bundle and Perry starts a second copy of himself:
`Perry.exe --app openscience`.
"""

from __future__ import annotations

import os
import runpy
import sys

PERRY_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER_ROOT = os.path.dirname(PERRY_ROOT)

# name -> the file that starts it, relative to the folder that holds the app
APPS = {
    "openscience": os.path.join("openscience", "run.py"),
    "meeting": os.path.join("meeting", "__main__.py"),
    "dogs": None,                      # windows inside the perry package
    "web": None,
}

MODULES = {"dogs": "perry.dog_breeds", "web": "perry.webwin"}


def frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def script(name: str) -> str | None:
    """Full path of an app's start file, or None when it isn't here."""
    for root in (PERRY_ROOT, LAUNCHER_ROOT):
        path = os.path.join(root, APPS[name])
        if os.path.isfile(path):
            return path
    return None


def python() -> str:
    """This interpreter, without a console window when there is a choice."""
    w = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return w if os.path.exists(w) else sys.executable


def command(name: str) -> list[str] | None:
    """The command line that starts an app, or None when it isn't here."""
    if APPS[name] is None:
        return [sys.executable, "--app", name] if frozen() else [python(), "-m", MODULES[name]]
    path = script(name)
    if path is None:
        return None
    return [sys.executable, "--app", name] if frozen() else [python(), path]


def run_app(args: list[str]) -> int:
    """Perry.exe --app NAME [its own options]: become that app."""
    name = args[0] if args else ""
    if name not in APPS:
        print(f"[Perry] Unknown app {name!r}. Choose from: {', '.join(APPS)}")
        return 2
    if name == "dogs":
        from perry.dog_breeds import _run_window
        _run_window()
        return 0
    if name == "web":
        from perry.webwin import main
        return main(args[1:])
    path = script(name)
    if path is None:
        print(f"[Perry] {name} is not installed here.")
        return 1
    if frozen() and name == "openscience":
        # keep papers and accounts outside the program folder, so updates don't touch them
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        os.environ.setdefault("OPENSCI_DATA", os.path.join(base, "Perry", "openscience"))
    import webbrowser
    from perry import web, webwin
    real_open = webbrowser.open       # the app opens its page: show it in a Perry window
    webbrowser.open = lambda url, *a, **k: (web.open_window(url) or True) if webwin.key_for(url) else real_open(url, *a, **k)
    sys.argv = [path, *args[1:]]
    sys.path.insert(0, os.path.dirname(path))
    runpy.run_path(path, run_name="__main__")
    return 0
