"""
handmouse.py — move the mouse with your hand through the webcam.

Gestures (one hand, palm towards the camera):
  * Cursor          follows the knuckle at the base of your index finger,
                    which stays steady while your fingers move.
  * Click           a quick tap of the index finger (bend it down and back up).
  * Double-click    two quick index taps.
  * Hold / drag     close your thumb and index fingertips together (pinch) and
                    keep them closed: the left button stays pressed, so you can
                    drag a folder, select text or move a window. Open to drop.
  * Pause           make a fist for a moment: the cursor stops following until
                    you open your hand again.

A ring follows the pointer so you can watch the screen, not the camera window:
cyan while it follows your hand, closing as thumb and index come together,
amber while the button is held, grey when paused or when it can't see a hand.

Runs in its own process (`Perry.exe --hands` / `python . --hands`). Esc in the
camera window, or "Perry, stop hand control", turns it off.

The gesture logic (`Gestures`) is pure Python and takes landmark lists, so the
tests drive it with synthetic hands; only `run()` needs a camera, OpenCV and
MediaPipe.
"""

from __future__ import annotations

import math
import sys
import threading
import time
from dataclasses import dataclass, field

# MediaPipe hand landmark indices
WRIST, THUMB_TIP, INDEX_MCP, INDEX_PIP, INDEX_TIP = 0, 4, 5, 6, 8
MIDDLE_MCP, MIDDLE_TIP, RING_TIP, PINKY_MCP, PINKY_TIP = 9, 12, 16, 17, 20


def _d(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


@dataclass
class Tuning:
    # pinch (thumb tip ↔ index tip, relative to palm size): hysteresis
    pinch_close: float = 0.28
    pinch_open: float = 0.42
    # index tap: fingertip-to-knuckle distance relative to palm size
    tap_bent: float = 0.55        # below this the index counts as bent down
    tap_straight: float = 0.75    # above this it counts as straight again
    tap_max_s: float = 0.45       # a bend longer than this is not a tap
    double_s: float = 0.55        # second tap within this → double-click
    freeze_s: float = 0.18        # cursor holds still this long after a tap
    # cursor mapping: the middle part of the camera image covers the screen
    margin: float = 0.18
    smooth: float = 0.35          # 0 = frozen, 1 = raw (exponential smoothing)
    deadzone_px: float = 2.0
    fist_s: float = 0.6           # fist held this long toggles pause


@dataclass
class Gestures:
    """Turns hand landmarks (x, y in 0..1 image coordinates) into mouse events.

    feed() returns a list of events: ("move", x, y), ("down",), ("up",),
    ("click",), ("double",), ("pause", bool).
    """
    screen_w: int
    screen_h: int
    mirror: bool = True
    t: Tuning = field(default_factory=Tuning)
    pinched: bool = False
    pinch: float = 1.0            # latest thumb-index gap, in palm sizes
    paused: bool = False
    _bent_at: float | None = None
    _last_tap: float = -1e9
    _freeze_until: float = 0.0
    _cx: float | None = None
    _cy: float | None = None
    _fist_since: float | None = None
    _fist_fired: bool = False

    def palm(self, lm) -> float:
        return max(1e-6, _d(lm[WRIST], lm[MIDDLE_MCP]))

    def is_fist(self, lm) -> bool:
        p = self.palm(lm)
        return all(_d(lm[tip], lm[WRIST]) < 1.05 * p for tip in (INDEX_TIP, MIDDLE_TIP, RING_TIP, PINKY_TIP))

    def lost(self) -> list:
        """Hand left the frame: release any held button."""
        self._bent_at = None
        self._fist_since = None
        if self.pinched:
            self.pinched = False
            return [("up",)]
        return []

    def feed(self, lm, now: float | None = None) -> list:
        now = time.monotonic() if now is None else now
        ev: list = []
        p = self.palm(lm)

        # --- pause: hold a fist ---
        if self.is_fist(lm):
            if self._fist_since is None:
                self._fist_since, self._fist_fired = now, False
            elif not self._fist_fired and now - self._fist_since >= self.t.fist_s:
                self._fist_fired = True
                self.paused = not self.paused
                if self.pinched:
                    self.pinched = False
                    ev.append(("up",))
                ev.append(("pause", self.paused))
            return ev
        self._fist_since = None
        if self.paused:
            return ev

        # --- hold / drag: thumb + index pinch ---
        pinch = self.pinch = _d(lm[THUMB_TIP], lm[INDEX_TIP]) / p
        if not self.pinched and pinch < self.t.pinch_close:
            self.pinched = True
            self._bent_at = None          # a pinch is not a tap
            ev.append(("down",))
        elif self.pinched and pinch > self.t.pinch_open:
            self.pinched = False
            ev.append(("up",))

        # --- index tap → click / double-click (only while not pinching) ---
        if not self.pinched and pinch > self.t.pinch_open:
            ext = _d(lm[INDEX_TIP], lm[INDEX_MCP]) / p
            if self._bent_at is None and ext < self.t.tap_bent:
                self._bent_at = now
            elif self._bent_at is not None and ext > self.t.tap_straight:
                if now - self._bent_at <= self.t.tap_max_s:
                    if now - self._last_tap <= self.t.double_s:
                        ev.append(("double",))
                        self._last_tap = -1e9
                    else:
                        ev.append(("click",))
                        self._last_tap = now
                    self._freeze_until = now + self.t.freeze_s
                self._bent_at = None

        # --- cursor: index knuckle, held still while a tap is under way ---
        if self._bent_at is None and now >= self._freeze_until:
            x, y = lm[INDEX_MCP][0], lm[INDEX_MCP][1]
            if self.mirror:
                x = 1 - x
            m = self.t.margin
            nx = min(1, max(0, (x - m) / (1 - 2 * m)))
            ny = min(1, max(0, (y - m) / (1 - 2 * m)))
            tx, ty = nx * (self.screen_w - 1), ny * (self.screen_h - 1)
            if self._cx is None:
                self._cx, self._cy = tx, ty
            else:
                a = self.t.smooth
                # move faster when the hand moves a lot, steadier when it's still
                gap = math.hypot(tx - self._cx, ty - self._cy)
                a = min(1.0, a + gap / 900)
                self._cx += (tx - self._cx) * a
                self._cy += (ty - self._cy) * a
            ev.append(("move", int(round(self._cx)), int(round(self._cy))))
        return ev


# ---------------------------------------------------------------- Windows mouse
class _Mouse:
    LEFTDOWN, LEFTUP = 0x0002, 0x0004

    def __init__(self):
        import ctypes
        self.u = ctypes.windll.user32
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
        self.w, self.h = self.u.GetSystemMetrics(0), self.u.GetSystemMetrics(1)
        self._last = None

    def move(self, x, y):
        if self._last and abs(self._last[0] - x) < 2 and abs(self._last[1] - y) < 2:
            return
        self._last = (x, y)
        self.u.SetCursorPos(int(x), int(y))

    def down(self):
        self.u.mouse_event(self.LEFTDOWN, 0, 0, 0, 0)

    def up(self):
        self.u.mouse_event(self.LEFTUP, 0, 0, 0, 0)

    def click(self):
        self.down(); self.up()

    def double(self):
        self.click(); time.sleep(0.04); self.click()


# ------------------------------------------------------------ ring on screen
@dataclass
class View:
    """What the tracking thread last saw, for the ring to draw."""
    x: int = 0
    y: int = 0
    state: str = "loading"        # loading, lost, tracking, holding, paused
    note: str = ""                # "click", "double-click"... shown briefly
    note_until: float = 0.0
    pinch: float = 1.0
    done: bool = False
    code: int = 0


def ring_look(v: View, now: float) -> tuple[str, float, str]:
    """(colour, radius, words) for the ring."""
    if now < v.note_until:
        return "#ffffff", 20.0, v.note
    if v.state == "holding":
        return "#f59e0b", 15.0, "holding"
    if v.state == "tracking":
        open_ = min(1.0, max(0.0, (v.pinch - 0.28) / 0.7))
        return "#22d3ee", 17.0 + 15.0 * open_, ""
    return "#9fb3bd", 32.0, {"loading": "Starting hand control...",
                             "lost": "Show me your hand",
                             "paused": "Paused - fist to resume"}.get(v.state, "")


class Ring:
    """A see-through, click-through window that rides on the pointer."""
    W, H, CX, CY = 240, 130, 120, 48
    KEY = "#000001"

    def __init__(self, view: View, screen_w: int, screen_h: int):
        import tkinter as tk
        self.v, self.sw, self.sh = view, screen_w, screen_h
        self.root = r = tk.Tk()
        r.withdraw()
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        r.configure(bg=self.KEY)
        try:
            r.attributes("-transparentcolor", self.KEY)
        except tk.TclError:
            pass                          # only Windows has it
        self.c = tk.Canvas(r, width=self.W, height=self.H, bg=self.KEY, highlightthickness=0)
        self.c.pack()
        r.update_idletasks()
        self._click_through()
        self._draw()
        r.deiconify()

    def _click_through(self) -> None:
        """Clicks must land on whatever is under the ring, never on the ring."""
        if sys.platform != "win32":
            return
        import ctypes
        u = ctypes.windll.user32
        u.GetParent.restype = ctypes.c_void_p
        hwnd = ctypes.c_void_p(u.GetParent(ctypes.c_void_p(self.root.winfo_id())))
        # layered | transparent to the mouse | no taskbar button | never focused
        flags = 0x00080000 | 0x00000020 | 0x00000080 | 0x08000000
        u.SetWindowLongW(hwnd, -20, u.GetWindowLongW(hwnd, -20) | flags)

    def _draw(self) -> None:
        c, v = self.c, self.v
        colour, rad, words = ring_look(v, time.monotonic())
        c.delete("all")
        for width, col in ((8, "#05090f"), (4, colour)):      # dark edge: visible on any background
            c.create_oval(self.CX - rad, self.CY - rad, self.CX + rad, self.CY + rad,
                          outline=col, width=width)
        if words:
            above = v.y > self.sh - self.H + self.CY          # no room under the pointer
            ty = self.CY + 54
            if above:
                ty = 8
            t = c.create_text(self.CX, ty, text=words, fill="#ffffff", font=("Segoe UI Semibold", 11))
            x0, y0, x1, y1 = c.bbox(t)
            c.tag_lower(c.create_rectangle(x0 - 8, y0 - 3, x1 + 8, y1 + 3, fill="#05090f",
                                           outline=colour), t)
        self.root.geometry(f"{self.W}x{self.H}+{v.x - self.CX}+{v.y - self.CY}")

    def _tick(self) -> None:
        if self.v.done:
            self.root.destroy()
            return
        self._draw()
        self.root.after(16, self._tick)

    def loop(self) -> None:
        self._tick()
        self.root.mainloop()


# ---------------------------------------------------------------- start-up
def _load_mediapipe():
    """MediaPipe without the parts hand tracking never touches.

    Its package always imports matplotlib (for a 3D plot) and its newer "tasks"
    API, which is most of the wait. Stand-ins skip both; if a future version
    really needs them, fall back to the ordinary import.
    """
    import types
    if "mediapipe" in sys.modules:
        return sys.modules["mediapipe"]
    names = ("matplotlib", "matplotlib.pyplot", "mediapipe.tasks", "mediapipe.tasks.python")
    fakes = {n: types.ModuleType(n) for n in names if n not in sys.modules}
    for n, m in fakes.items():
        m.__path__ = []
        parent, _, leaf = n.rpartition(".")
        if parent in fakes:
            setattr(fakes[parent], leaf, m)
    sys.modules.update(fakes)
    try:
        import mediapipe as mp
        mp.solutions.hands.Hands          # really there?
        return mp
    except Exception:
        for n in [n for n in sys.modules if n.split(".")[0] in ("mediapipe", "matplotlib")]:
            del sys.modules[n]
        import mediapipe as mp
        return mp
    finally:
        for n, m in fakes.items():
            if sys.modules.get(n) is m:
                del sys.modules[n]


def _open_camera(cv2, index: int):
    cap = cv2.VideoCapture(index, cv2.CAP_DSHOW) if sys.platform == "win32" else cv2.VideoCapture(index)
    if cap.isOpened():
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)      # newest frame, less lag
        cap.read()                               # the first frame is the slow one
    return cap


# ---------------------------------------------------------------- camera loop
def run(camera_index: int = 0, show: bool = True) -> int:
    mouse = _Mouse()
    view = View(x=mouse.w // 2, y=mouse.h // 2)
    try:
        ring = Ring(view, mouse.w, mouse.h)      # on screen before the slow imports
    except Exception:
        ring = None                              # hand control still works without it
    if ring is None:
        return _track(mouse, view, camera_index, show)

    def work():
        view.code = 1
        try:
            view.code = _track(mouse, view, camera_index, show)
        except Exception as e:
            _message(f"Hand control stopped: {e}")
        finally:
            view.done = True

    threading.Thread(target=work, daemon=True, name="hand-tracking").start()
    ring.loop()
    return view.code


def _track(mouse, view: View, camera_index: int, show: bool) -> int:
    try:
        import cv2
        # the camera and the hand model each take a while: load them side by side
        box: dict = {}
        opener = threading.Thread(target=lambda: box.update(cap=_open_camera(cv2, camera_index)),
                                  daemon=True)
        opener.start()
        mp = _load_mediapipe()
    except Exception as e:  # pragma: no cover - depends on the machine
        _message("Hand control needs OpenCV and MediaPipe: " + str(e))
        return 1
    hands = mp.solutions.hands.Hands(max_num_hands=1, model_complexity=0,
                                     min_detection_confidence=0.6, min_tracking_confidence=0.5)
    opener.join()
    cap = box.get("cap")
    if cap is None or not cap.isOpened():
        _message("I can't open the webcam. Is another app using it?")
        return 1
    g = Gestures(mouse.w, mouse.h)
    draw = mp.solutions.drawing_utils
    title = "Perry hand control - Esc to stop"
    view.state = "lost"

    def note(text, now, secs=0.6):
        view.note, view.note_until = text, now + secs

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.02)
                continue
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = hands.process(rgb)
            now = time.monotonic()
            if res.multi_hand_landmarks:
                h = res.multi_hand_landmarks[0]
                lm = [(p.x, p.y) for p in h.landmark]
                for e in g.feed(lm, now):
                    k = e[0]
                    if k == "move":
                        mouse.move(e[1], e[2])
                        view.x, view.y = e[1], e[2]
                    elif k == "down":
                        mouse.down()
                    elif k == "up":
                        mouse.up()
                    elif k == "click":
                        mouse.click(); note("click", now)
                    elif k == "double":
                        # the first tap already clicked; one more click at the
                        # same frozen spot makes Windows see a double-click
                        mouse.click(); note("double-click", now, 0.8)
                view.pinch = g.pinch
                view.state = "paused" if g.paused else "holding" if g.pinched else "tracking"
                if show:
                    draw.draw_landmarks(frame, h, mp.solutions.hands.HAND_CONNECTIONS)
            else:
                for e in g.lost():
                    if e[0] == "up":
                        mouse.up()
                view.state = "paused" if g.paused else "lost"
            if show:
                shown = cv2.flip(frame, 1)
                label = view.note if now < view.note_until else view.state
                cv2.rectangle(shown, (0, 0), (shown.shape[1], 30), (15, 18, 30), -1)
                cv2.putText(shown, label, (10, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                            (159, 211, 56) if not g.paused else (0, 160, 255), 2)
                small = cv2.resize(shown, (320, 240))
                cv2.imshow(title, small)
                cv2.setWindowProperty(title, cv2.WND_PROP_TOPMOST, 1)
                key = cv2.waitKey(1) & 0xFF
                if key == 27 or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                    break
    finally:
        if g.pinched:
            mouse.up()
        cap.release()
        try:
            cv2.destroyAllWindows()
        except Exception:
            pass
    return 0


def _message(text: str) -> None:
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text, "Perry hand control", 0x40)
    except Exception:
        print(text, file=sys.stderr)


def main(args: list[str] | None = None) -> int:
    args = args or []
    cam = 0
    for a in args:
        if a.startswith("--camera="):
            cam = int(a.split("=", 1)[1])
    return run(cam, show="--no-preview" not in args)
