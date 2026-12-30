"""
updater.py - keeps the installed Perry.exe up to date by itself.

While Perry runs he looks at the project's latest GitHub release now and then.
A newer installer is downloaded quietly and checked against the SHA-256 that
GitHub publishes for it. Nothing is replaced while you are using Perry: the next
time he starts he runs the installer (a small progress window), which opens the
new version again. Settings are kept.

Only the installed app does this; from source, `git pull` is the update.
Turn it off with "auto_update": false in config.json.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

LATEST = "https://api.github.com/repos/basgoncalves/perry/releases/latest"
DOWNLOADS = "https://github.com/basgoncalves/perry/releases/download/"
ASSET = "PerrySetup.exe"
CHECK_EVERY_S = 6 * 3600
MAX_TRIES = 2                 # an installer that keeps failing is left alone
MAX_BYTES = 1_000_000_000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def folder() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Perry", "update")


def _pending_path() -> str:
    return os.path.join(folder(), "pending.json")


def current_version() -> str:
    """Written by the build; empty when running from source."""
    try:
        with open(os.path.join(ROOT, "version.txt"), encoding="utf-8-sig") as f:
            return f.read().strip()
    except OSError:
        return ""


def _parts(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(p) for p in version.split("."))
    except ValueError:
        return ()


def newer(candidate: str, than: str) -> bool:
    a, b = _parts(candidate), _parts(than)
    return bool(a and b and a > b)


def enabled(cfg: dict) -> bool:
    return bool(getattr(sys, "frozen", False) and sys.platform == "win32"
                and cfg.get("auto_update", True) and current_version())


def parse_release(data: dict) -> dict | None:
    """The version, address and checksum of a release's installer, if all are sound."""
    version = str(data.get("tag_name", "")).removeprefix("desktop-v")
    if not _parts(version):
        return None
    for a in data.get("assets", []):
        url, digest = str(a.get("browser_download_url", "")), str(a.get("digest") or "")
        if a.get("name") == ASSET and url.startswith(DOWNLOADS) and digest.startswith("sha256:"):
            return {"version": version, "url": url, "sha256": digest[7:].lower()}
    return None


def _read_pending() -> dict | None:
    try:
        with open(_pending_path(), encoding="utf-8-sig") as f:
            p = json.load(f)
        return p if isinstance(p, dict) and p.get("version") else None
    except (OSError, ValueError):
        return None


def _write_pending(p: dict) -> None:
    tmp = _pending_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(p, f)
    os.replace(tmp, _pending_path())


def _setup_path(p: dict) -> str:
    return os.path.join(folder(), f"PerrySetup-{'.'.join(map(str, _parts(p['version'])))}.exe")


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _clean(keep: str = "") -> None:
    """Drop installers that are done with (each is about 200 MB)."""
    try:
        for name in os.listdir(folder()):
            path = os.path.join(folder(), name)
            if name.startswith("PerrySetup-") and path != keep:
                os.remove(path)
    except OSError:
        pass


def check_and_download() -> str | None:
    """Fetch a newer installer if there is one. Returns its version once ready."""
    with urllib.request.urlopen(urllib.request.Request(
            LATEST, headers={"User-Agent": "Perry", "Accept": "application/vnd.github+json"}),
            timeout=20) as r:
        rel = parse_release(json.load(r))
    if rel is None or not newer(rel["version"], current_version()):
        return None
    old = _read_pending()
    if old and old["version"] == rel["version"]:
        if old.get("tries", 0) >= MAX_TRIES:
            return None
        if os.path.exists(_setup_path(old)):
            return old["version"]
    os.makedirs(folder(), exist_ok=True)
    _clean()
    path, part = _setup_path(rel), _setup_path(rel) + ".part"
    h, size = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(rel["url"], timeout=60) as r, open(part, "wb") as f:
            for block in iter(lambda: r.read(1 << 20), b""):
                size += len(block)
                if size > MAX_BYTES:
                    raise ValueError("installer is implausibly large")
                h.update(block)
                f.write(block)
        if h.hexdigest() != rel["sha256"]:
            raise ValueError("installer does not match its checksum")
        os.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
    _write_pending({"version": rel["version"], "sha256": rel["sha256"], "tries": 0})
    return rel["version"]


def install_command(path: str, hidden: bool) -> list[str]:
    return [path, "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-",
            "/REOPEN=" + ("hidden" if hidden else "show")]


def apply_pending(cfg: dict, hidden: bool) -> bool:
    """At start-up: hand over to a downloaded installer. True means "exit now"."""
    if not enabled(cfg):
        return False
    p = _read_pending()
    if p is None:
        return False
    path = _setup_path(p)
    if not newer(p["version"], current_version()):      # already installed
        _clean()
        try:
            os.remove(_pending_path())
        except OSError:
            pass
        return False
    if p.get("tries", 0) >= MAX_TRIES or not os.path.exists(path):
        return False
    try:
        # count the try first, so a broken installer can't loop
        _write_pending({**p, "tries": p.get("tries", 0) + 1})
        if _sha256(path) != p.get("sha256"):
            os.remove(path)
            return False
        import ctypes
        ctypes.windll.kernel32.SetDllDirectoryW(None)   # don't lend Setup our DLLs
        subprocess.Popen(install_command(path, hidden), cwd=folder(), close_fds=True)
        return True
    except OSError:
        return False


def watch(cfg: dict, on_ready, sleep=time.sleep) -> None:
    """Background loop: look for an update now and every few hours."""
    if not enabled(cfg):
        return
    told = None
    sleep(20)                 # let Perry finish starting
    while True:
        try:
            version = check_and_download()
            if version and version != told:
                told = version
                on_ready(version)
        except Exception:
            pass              # offline, rate-limited...: try again later
        sleep(CHECK_EVERY_S)
