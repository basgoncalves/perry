"""Perry Meeting Room: talk to several Claude agents like a team call.

Run:  python meeting      (from the Perry folder)  -> opens http://127.0.0.1:8765
Needs an Anthropic API key in env var ANTHROPIC_API_KEY or in meeting/api_key.txt.
Standard library only.
"""
import json, os, re, sys, threading, urllib.request, urllib.error, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
CFG = json.load(open(os.path.join(HERE, "agents.json"), encoding="utf-8"))
MODEL = CFG.get("model", "claude-sonnet-5-5")
ROUTER_MODEL = CFG.get("router_model", "claude-haiku-5-5")
AGENTS = {a["name"]: a for a in CFG["agents"]}

TEAM = "\n".join(f"- {a['name']}: {a['role']}" for a in CFG["agents"])
COMMON = (
    "You are in a live voice meeting with Bas (the boss) and these teammates:\n" + TEAM +
    "\nReplies are read aloud: keep them short and spoken (2-4 sentences, no markdown, no lists) "
    "unless asked for a written deliverable. To hand work to a teammate, end with a line "
    "'HANDOFF: <Name>: <what they should do>'. Never claim you sent, bought or posted anything."
)


def api_key():
    k = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    p = os.path.join(HERE, "api_key.txt")
    if not k and os.path.exists(p):
        k = open(p, encoding="utf-8").read().strip()
    return k


def call_claude(model, system, messages, tools=None, max_tokens=1024):
    body = {"model": model, "max_tokens": max_tokens, "system": system, "messages": messages}
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages", data=json.dumps(body).encode(),
        headers={"x-api-key": api_key(), "anthropic-version": "2023-06-01",
                 "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"API error {e.code}: {e.read().decode()[:300]}")
    text = "".join(b.get("text", "") for b in data["content"] if b["type"] == "text").strip()
    u = data.get("usage", {})
    return text, u.get("input_tokens", 0), u.get("output_tokens", 0)


def route(message):
    low = message.lower()
    for name in AGENTS:
        if re.search(r"\b" + re.escape(name.lower()) + r"\b", low):
            return name
    sys_p = "Pick which teammate should answer. Reply with only the name.\n" + TEAM
    try:
        out, *_ = call_claude(ROUTER_MODEL, sys_p, [{"role": "user", "content": message}], max_tokens=10)
        for name in AGENTS:
            if name.lower() in out.lower():
                return name
    except Exception:
        pass
    return CFG["agents"][0]["name"]


def ask_agent(name, transcript, instruction):
    a = AGENTS[name]
    convo = "\n".join(f"{t['who']}: {t['text']}" for t in transcript[-30:])
    msg = f"Meeting so far:\n{convo}\n\nNow, {name}, respond to: {instruction}"
    tools = [{"type": "web_search_20250305", "name": "web_search", "max_uses": 3}] if a.get("web_search") else None
    text, i, o = call_claude(MODEL, COMMON + "\n\nYou are " + name + ". " + a["prompt"],
                             [{"role": "user", "content": msg}], tools)
    return text, i, o


def run_turn(transcript, message):
    """Route the boss's message, then follow up to 2 handoffs."""
    replies, tin, tout = [], 0, 0
    who, todo = route(message), message
    convo = list(transcript) + [{"who": "Bas", "text": message}]
    for _ in range(3):
        text, i, o = ask_agent(who, convo, todo)
        tin += i; tout += o
        m = re.search(r"HANDOFF:\s*([^:\n]+?)\s*:\s*(.+)", text)
        spoken = re.sub(r"\n?HANDOFF:.*", "", text).strip()
        draft = None
        d = re.search(r"<email>(.*?)</email>", spoken, re.S)
        if d:
            try:
                draft = json.loads(d.group(1))
            except Exception:
                pass
            spoken = spoken.replace(d.group(0), "").strip() or "Draft is ready for you to check."
        replies.append({"who": who, "text": spoken, "email": draft})
        convo.append({"who": who, "text": spoken})
        if not m or m.group(1) not in AGENTS or m.group(1) == who:
            break
        who, todo = m.group(1), m.group(2)
    return {"replies": replies, "usage": {"input": tin, "output": tout}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/agents":
            return self._send(200, {"agents": CFG["agents"], "has_key": bool(api_key())})
        with open(os.path.join(HERE, "meeting.html"), "rb") as f:
            self._send(200, f.read(), "text/html; charset=utf-8")

    def do_POST(self):
        if self.path != "/api/say":
            return self._send(404, {"error": "not found"})
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not api_key():
            return self._send(400, {"error": "No API key. Put it in " + os.path.join(HERE, "api_key.txt")})
        try:
            self._send(200, run_turn(req.get("transcript", []), req["message"]))
        except Exception as e:
            self._send(500, {"error": str(e)})


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    url = f"http://127.0.0.1:{PORT}"
    print("Perry Meeting Room on", url)
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    srv.serve_forever()
