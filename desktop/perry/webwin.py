"""
webwin.py - Perry's own windows for his web pages (Board, Finance, Games, the
OpenScience journal, the meeting room...). Not a browser: a normal Perry window
that shows the page, using the WebView2 engine that is part of Windows.

It is its own process (`Perry.exe --app web URL`), because its window loop and
the HUD's can't share one. Only one runs: later requests reach it through a small
localhost doorbell and reuse the window that is already open.

What a page may ask of Perry (`Api`) works only for Perry Online's own address.
"""

from __future__ import annotations

import html
import http.server
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser

from perry import web

PORT = 47813                  # this process's doorbell, localhost only
PERRY_PORT = 47811            # the HUD process (see app.py), for the microphone
BG = "#05080f"
HANDOFF = web.BASE_URL + "desktop-data.html"
MAX_DATA = 64_000_000

# Runs in every Perry Online page: full screen for the whole window, and voice
# input through Perry's microphone (WebView2 has no speech recognition).
SHIM = """
(()=>{if(window.PerrySpeech||!window.pywebview)return;const api=()=>window.pywebview.api;
document.addEventListener('fullscreenchange',()=>api().fullscreen(!!document.fullscreenElement));
window.PerrySpeech=class{start(){if(this._on)throw new Error('already started');const me=this._on={};
 api().hear().then(r=>{if(this._on!==me)return;if(r.error)this.onerror&&this.onerror({error:r.error});
  else if(r.text){const a=[{transcript:r.text}];a.isFinal=true;this.onresult&&this.onresult({results:[a],resultIndex:0})}
  this._on=null;this.onend&&this.onend()})}
 stop(){this.abort()}abort(){if(!this._on)return;this._on=null;this.onend&&this.onend()}}})()
"""


def data_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "Perry", "web")


def _setup_file() -> str:
    return os.path.join(data_dir(), "setup-done")


def key_for(url: str) -> str | None:
    """Which window a page belongs in; None for addresses Perry doesn't show."""
    if url == web.BASE_URL or url.startswith((web.BASE_URL + "#", web.BASE_URL + "?")):
        return "online"
    p = urllib.parse.urlsplit(url)
    if p.scheme == "http" and p.hostname in ("127.0.0.1", "localhost"):
        return f"local:{p.port or 80}"
    return None


def title_for(url: str) -> str:
    if key_for(url) == "online":
        return "Perry - " + (web.label_for(url.partition("#")[2]) or "Home")
    return "Perry"


def ask_running(url: str) -> bool:
    """Hand the page to the window process if there is one."""
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.4) as s:
            s.sendall(json.dumps({"url": url}).encode() + b"\n")
            s.settimeout(3)
            return s.recv(8).startswith(b"ok")
    except OSError:
        return False


def hear(timeout: float = 12) -> dict:
    """One spoken phrase from the running Perry (he owns the microphone)."""
    try:
        with socket.create_connection(("127.0.0.1", PERRY_PORT), timeout=0.5) as s:
            s.sendall(b"hear\n")
            s.settimeout(timeout + 5)
            data = b""
            while not data.endswith(b"\n"):
                block = s.recv(4096)
                if not block:
                    break
                data += block
        return json.loads(data)
    except (OSError, ValueError):
        return {"error": "perry-off"}


# ------------------------------------------------- bringing browser data over
def keep(items: dict) -> dict:
    """Everything the pages stored, except sign-in sessions: those can't be shared."""
    return {k: v for k, v in items.items()
            if isinstance(k, str) and isinstance(v, str) and not k.startswith("sb-")}


class Receiver:
    """Takes one delivery from the hand-over page in the person's browser."""

    def __init__(self, on_data):
        self.key = secrets.token_urlsafe(24)
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_a):
                pass

            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                if self.headers.get("Host") != f"127.0.0.1:{outer.port}" or not 0 < n <= MAX_DATA:
                    return self._say(400, "That didn't work.")
                form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
                if not secrets.compare_digest(form.get("key", [""])[0].encode(), outer.key.encode()):
                    return self._say(403, "This link has expired. Start again from the Perry window.")
                try:
                    items = keep(json.loads(form.get("data", [""])[0]))
                except (ValueError, AttributeError):
                    return self._say(400, "That didn't work.")
                outer.key = secrets.token_urlsafe(24)       # one delivery only
                self._say(200, "Done. Your data is in the Perry app. You can close this tab.")
                threading.Thread(target=on_data, args=(items,), daemon=True).start()
                threading.Thread(target=outer.srv.shutdown, daemon=True).start()

            def _say(self, code, text):
                body = (f"<!DOCTYPE html><meta charset=utf-8><title>Perry</title><body style='background:{BG};"
                        f"color:#cfefff;font:18px Segoe UI,sans-serif;padding:3em'>{html.escape(text)}").encode()
                self.send_response(code)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.srv.server_port
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def link(self) -> str:
        return f"{HANDOFF}#port={self.port}&key={self.key}"


class Api:
    """What Perry Online's pages can call as window.pywebview.api.*"""

    def __init__(self, app: "Windows"):
        self._app = app

    def _trusted(self) -> bool:
        w = self._app.windows.get("online")
        return bool(w and str(w.get_current_url() or "").startswith(web.BASE_URL))

    def hear(self):
        return hear() if self._trusted() else {"error": "not-allowed"}

    def fullscreen(self, on):
        if self._trusted() and bool(on) != self._app.full:
            self._app.full = bool(on)
            self._app.windows["online"].toggle_fullscreen()

    def browsers(self):
        return [name for name, _ in web.browsers()] if self._trusted() else []

    def bring(self, name):
        """Open the hand-over page in the browser that holds the data."""
        exe = dict(web.browsers()).get(name)
        if not self._trusted() or not exe:
            return False
        if self._app.receiver:
            self._app.receiver.srv.shutdown()
        self._app.receiver = Receiver(self._app.import_data)
        subprocess.Popen([exe, self._app.receiver.link()])
        return True

    def later(self):
        if self._trusted():
            self._app.asked = True
            self._app.go_target()

    def fresh(self):
        if self._trusted():
            self._app.mark_done()
            self._app.go_target()


class Windows:
    def __init__(self, webview, first_url: str):
        self.webview, self.windows = webview, {}
        self.full = self.asked = False
        self.receiver, self.target = None, web.BASE_URL
        self.ready = threading.Event()
        self.lock = threading.Lock()
        self.api = Api(self)
        self.create(first_url)

    # ---- windows
    def create(self, url: str):
        key = key_for(url)
        start = url
        if key == "online" and not self.asked and not os.path.exists(_setup_file()):
            self.target, start = url, HANDOFF
        w = self.webview.create_window(
            title_for(url), start, width=1280, height=860, min_size=(480, 560),
            background_color=BG, text_select=True, js_api=self.api if key == "online" else None)
        self.windows[key] = w
        w.events.closed += lambda *_: self.windows.pop(key, None)
        w.events.shown += lambda *_: self._dark(w)
        if key == "online":
            w.events.loaded += lambda *_: self._loaded(w)
        return w

    def show(self, url: str) -> None:
        self.ready.wait(30)
        with self.lock:
            key = key_for(url)
            w = self.windows.get(key)
            if w is None:
                self.create(url)
                return
            if str(w.get_current_url() or "").startswith(HANDOFF):
                self.target = url                        # still on the first-run question
            elif key == "online" and "#" in url and str(w.get_current_url() or "").split("#")[0] == web.BASE_URL:
                w.evaluate_js("location.hash=" + json.dumps("#" + url.partition("#")[2]))
            else:
                w.load_url(url)
            w.set_title(title_for(url))
            w.restore()
            w.on_top = True                              # raise it, without keeping it there
            w.on_top = False

    def _loaded(self, w) -> None:
        if str(w.get_current_url() or "").startswith(web.BASE_URL):
            w.evaluate_js(SHIM)

    @staticmethod
    def _dark(w) -> None:
        try:
            import ctypes
            on = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                ctypes.c_void_p(w.native.Handle.ToInt64()), 20, ctypes.byref(on), 4)
        except Exception:
            pass

    # ---- first run
    def mark_done(self) -> None:
        os.makedirs(data_dir(), exist_ok=True)
        with open(_setup_file(), "w", encoding="utf-8") as f:
            f.write("1")

    def go_target(self) -> None:
        w = self.windows.get("online")
        if w:
            w.load_url(self.target)

    def import_data(self, items: dict) -> None:
        """Store what the browser sent, from a page that runs none of the app's code."""
        w = self.windows.get("online")
        if w is None:
            return
        text = json.dumps(items)
        w.evaluate_js("window.__in='';0")
        for i in range(0, len(text), 400_000):
            w.evaluate_js("window.__in+=" + json.dumps(text[i:i + 400_000]) + ";0")
        n = w.evaluate_js("(()=>{const d=JSON.parse(window.__in);let n=0;for(const k in d){"
                          "try{localStorage.setItem(k,d[k]);n++}catch(e){}}return n})()")
        if n == len(items):
            self.mark_done()
            self.go_target()
        else:
            w.evaluate_js("window.perryImportFailed&&window.perryImportFailed()")

    # ---- doorbell
    def serve(self, srv: socket.socket) -> None:
        while True:
            try:
                conn, _ = srv.accept()
                with conn:
                    conn.settimeout(2)
                    url = json.loads(conn.recv(4096)).get("url", "")
                    good = isinstance(url, str) and key_for(url) is not None
                    conn.sendall(b"ok\n" if good else b"no\n")
                if good:
                    threading.Thread(target=self.show, args=(url,), daemon=True).start()
            except (OSError, ValueError, AttributeError):
                continue


def main(args: list[str]) -> int:
    url = args[0] if args and not args[0].startswith("--") else web.BASE_URL
    if key_for(url) is None:
        return 2
    srv = socket.socket()
    try:
        srv.bind(("127.0.0.1", PORT))
        srv.listen(8)
    except OSError:                       # another copy won the race: give it the page
        if not ask_running(url):
            web.open_in_browser(url)
        return 0
    try:
        import webview
        gui = webview.initialize("edgechromium")
        if gui.renderer != "edgechromium":
            raise RuntimeError("WebView2 is not installed")
    except Exception:
        srv.close()
        web.open_in_browser(url)          # an old PC without WebView2: as before
        return 0
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Basilio.Perry")
    except Exception:
        pass
    webview.settings["ALLOW_DOWNLOADS"] = True
    os.makedirs(data_dir(), exist_ok=True)
    app = Windows(webview, url)

    # links to local Perry apps get a Perry window; real websites go to the browser
    real_open = webbrowser.open

    def open_link(u, *a, **k):
        if key_for(u):
            threading.Thread(target=app.show, args=(u,), daemon=True).start()
            return True
        return real_open(u, *a, **k) if u.startswith(("https://", "http://", "mailto:")) else False

    webbrowser.open = open_link
    threading.Thread(target=app.serve, args=(srv,), daemon=True).start()

    def started():
        app.ready.set()
        out = os.environ.get("PERRY_WEB_SELFTEST")
        if out:
            _selftest(app, out)

    ico = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "perry.ico")
    webview.start(started, gui="edgechromium", private_mode=False, storage_path=data_dir(),
                  icon=ico if os.path.exists(ico) else None)
    return 0


def _selftest(app: Windows, out: str) -> None:
    """Used by the installer build: drive the real window and report what it shows."""
    res = {}
    try:
        w = app.windows["online"]
        js = w.evaluate_js

        def wait(cond, secs=60):
            end = time.time() + secs
            while time.time() < end:
                try:
                    if js(cond):
                        return True
                except Exception:
                    pass
                time.sleep(0.5)
            return False

        if not os.path.exists(_setup_file()):
            res["asks_first"] = wait("location.pathname.endsWith('desktop-data.html')&&!!document.querySelector('#ask:not([hidden]) button')")
            import urllib.request
            app.receiver = r = Receiver(app.import_data)
            body = urllib.parse.urlencode({"key": r.key, "data": json.dumps(
                {"perry.selftest": "x" * 900_000, "sb-session": "no"})}).encode()
            urllib.request.urlopen(f"http://127.0.0.1:{r.port}/", body, timeout=20).read()
        res["board"] = wait("!!document.querySelector('#tab-board.active iframe')&&!!document.querySelector('#board-frame').contentDocument?.querySelector('#cv')")
        res["kept"] = js("(localStorage.getItem('perry.selftest')||'').length")
        res["session_copied"] = js("localStorage.getItem('sb-session')!==null")
        res["voice"] = wait("typeof window.PerrySpeech==='function'", 15)
        res["title"], res["url"] = w.title, str(w.get_current_url())
        ask_running(web.BASE_URL + "#games")
        res["reused"] = wait("!!document.querySelector('#tab-games.active')", 15) and len(app.windows) == 1
        time.sleep(3)
    except Exception as e:
        res["error"] = repr(e)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f)
    time.sleep(4)                         # time for a screenshot
    for w in list(app.windows.values()):
        w.destroy()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
