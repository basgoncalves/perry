"""
capture.py — screenshots and screen recordings for Perry.

Screenshots: all monitors, saved as PNG in Pictures\\Perry.
Recordings:  the whole desktop at 30 fps, saved as MP4 in Videos\\Perry.
             Recording uses the ffmpeg build bundled by imageio-ffmpeg, so
             nothing extra has to be installed. Toggle on, toggle off.
"""

from __future__ import annotations

import datetime as _dt
import os
import subprocess
import sys
import threading
import time

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_rec: subprocess.Popen | None = None
_rec_path: str | None = None
_rec_start = 0.0
_lock = threading.Lock()


def _folder(kind: str) -> str:
    home = os.path.expanduser("~")
    d = os.path.join(home, "Pictures" if kind == "shot" else "Videos", "Perry")
    os.makedirs(d, exist_ok=True)
    return d


def _stamp() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _reveal(path: str) -> None:
    if sys.platform == "win32":
        try:
            subprocess.Popen(["explorer", "/select,", path], creationflags=_NO_WINDOW)
        except Exception:
            pass


def screenshot(_text: str = "", delay: float = 0.6, reveal: bool = True) -> str:
    """Grab every monitor. The short delay lets Perry's ring close first."""
    from PIL import ImageGrab
    time.sleep(delay)
    img = ImageGrab.grab(all_screens=True)
    path = os.path.join(_folder("shot"), f"Screenshot_{_stamp()}.png")
    img.save(path, "PNG")
    if reveal:
        _reveal(path)
    return "Screenshot saved to Pictures, Perry."


def is_recording() -> bool:
    return _rec is not None and _rec.poll() is None


def _ffmpeg() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def start_recording(_text: str = "") -> str:
    global _rec, _rec_path, _rec_start
    with _lock:
        if is_recording():
            return "Already recording. Say stop recording when you're done."
        _rec_path = os.path.join(_folder("rec"), f"Recording_{_stamp()}.mp4")
        cmd = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
               "-f", "gdigrab", "-framerate", "30", "-draw_mouse", "1", "-i", "desktop",
               "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", _rec_path]
        _rec = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                stderr=subprocess.PIPE, creationflags=_NO_WINDOW)
        _rec_start = time.time()
        time.sleep(0.8)
        if _rec.poll() is not None:
            err = (_rec.stderr.read() or b"").decode(errors="ignore").strip()[-160:]
            _rec = None
            return f"Recording didn't start: {err or 'ffmpeg exited'}"
        return "Recording the screen. Click record again, or say stop recording."


def stop_recording(_text: str = "", reveal: bool = True) -> str:
    global _rec
    with _lock:
        if not is_recording():
            _rec = None
            return "I'm not recording."
        p, _rec = _rec, None
        try:
            p.stdin.write(b"q")          # ffmpeg finishes the file cleanly on 'q'
            p.stdin.flush()
            p.wait(timeout=15)
        except Exception:
            p.kill()
        secs = int(time.time() - _rec_start)
        if reveal and _rec_path and os.path.exists(_rec_path):
            _reveal(_rec_path)
        return f"Recording saved, {secs // 60} minutes {secs % 60} seconds, in Videos, Perry."


def toggle_recording(_text: str = "") -> str:
    return stop_recording() if is_recording() else start_recording()


VOICE = [
    (("stop recording", "stop the recording", "end recording", "stop screen recording"), stop_recording),
    (("record the screen", "record screen", "start recording", "screen record", "screen recording",
      "record my screen"), start_recording),
    (("take a screenshot", "screenshot", "screen shot", "capture the screen", "print screen"), screenshot),
]
