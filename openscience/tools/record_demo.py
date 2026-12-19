"""Record OpenScience's real pages into ../opensci-demo.json, the data behind the demo in Perry Online.

    python tools/record_demo.py          (from the openscience folder; uses a throwaway database)

It starts the real server code on a spare port, plays one paper through peer review, and saves what
each demo user sees at every stage. Run it again whenever the pages change.
"""
import http.cookiejar
import json
import os
import re
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(os.path.dirname(ROOT), "opensci-demo.json")
TMP = tempfile.mkdtemp()
os.environ["OPENSCI_DATA"] = TMP
sys.path.insert(0, ROOT)

from opensci import web  # noqa: E402
from opensci.db import DEFAULT_DB, UPLOAD_DIR, connect  # noqa: E402
from opensci.seed import seed  # noqa: E402

PERSONAS = {"visitor": None, "alice": "Alice Author", "bob": "Bob Author", "sam": "Sam Reviewer",
            "elena": "Elena Editor", "ada": "Ada Admin"}
REVIEW = "Clear question and careful methods. The shared data make the analysis easy to follow."
SKIP = re.compile(r"^/(files|templates|api|login|register|logout|switch|verify)")

web.make_handler.__globals__["print"] = lambda *a, **k: None    # no request log
db = connect(DEFAULT_DB)
seed(db, UPLOAD_DIR)
httpd = web.serve(db, "127.0.0.1", 0)
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{httpd.server_address[1]}"
IDS = {r["name"]: r["id"] for r in db.execute("SELECT id, name FROM users")}
PAPER = db.execute("SELECT id FROM submissions WHERE status='in_review' ORDER BY id DESC").fetchone()[0]


def browser(name):
    o = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                    urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    if name:
        post(o, "/switch", user_id=IDS[name])
    return o


def get(o, path):
    with o.open(BASE + path) as r:
        return r.geturl()[len(BASE):], r.read().decode()


def post(o, path, **form):
    with o.open(BASE + path, data=urllib.parse.urlencode(form).encode()) as r:
        return r.read().decode()


chunks, index, pages, headers, css = [], {}, {}, {}, ""


def store(html):
    if html not in index:
        index[html] = len(chunks)
        chunks.append(html)
    return index[html]


def record(stage):
    global css
    for key, name in PERSONAS.items():
        o = browser(name)
        todo, seen = ["/", "/explore", "/board", "/dashboard", "/submit", "/reviews", "/points", "/admin"], set()
        while todo:
            path = todo.pop(0)
            if path in seen:
                continue
            seen.add(path)
            try:
                final, html = get(o, path)
            except urllib.error.HTTPError:
                continue
            if urllib.parse.urlparse(final).path != urllib.parse.urlparse(path).path:
                continue                                    # sent to the login page
            css = re.search(r"<style>(.*?)</style>", html, re.S).group(1)
            head = re.search(r"<header>(.*?)</header>", html, re.S).group(1)
            head = re.sub(r'<form method="post" action="/(switch|logout)".*?</form>', "", head, flags=re.S)
            if path == "/":
                headers[f"{stage}:{key}"] = store(head)
            body = html[html.index("</header>") + 9:html.index("</body>")]
            pages[f"{stage}:{key}:{path}"] = store(body)
            for link in re.findall(r"href=[\"'](/[^\"'#]*)", body):
                link = link.replace("&amp;", "&")
                if not SKIP.match(link):
                    todo.append(link)


def invitation(name):
    return db.execute("SELECT id FROM invitations WHERE submission_id=? AND reviewer_id=?",
                      (PAPER, IDS[name])).fetchone()[0]


def review(name, text):
    o, inv = browser(name), invitation(name)
    if name != "Sam Reviewer":
        post(o, f"/invitation/{inv}/respond", accept=1)
    _, html = get(o, f"/invitation/{inv}/review")

    post(o, f"/invitation/{inv}/review", recommendation="accept", originality=4, rigor=4, clarity=4,
         to_author=text, to_editor="", signed=1)


def status():
    return db.execute("SELECT status FROM submissions WHERE id=?", (PAPER,)).fetchone()[0]


record(0)
sam, elena = browser("Sam Reviewer"), browser("Elena Editor")
_, html = get(sam, "/reviews")

post(sam, f"/invitation/{invitation('Sam Reviewer')}/respond", accept=1)
record(1)
review("Sam Reviewer", REVIEW)
review("Rita Reviewer", "Well designed study. A short note on electrode placement would help other labs repeat it.")
assert status() == "decision_pending", status()
record(2)
rated = db.execute("SELECT id FROM reviews WHERE submission_id=? AND reviewer_id=?", (PAPER, IDS["Sam Reviewer"])).fetchone()[0]
post(elena, f"/submission/{PAPER}/rate/{rated}", stars=5)
record(3)
post(elena, f"/submission/{PAPER}/decide", decision="accept", letter="Congratulations, both reviewers recommend publication.")
assert status() == "published", status()
record(4)
_, html = get(sam, "/points")
offer = re.search(r'action="/redeem/(\d+)"><button(?! *disabled)[^>]*>', html)
assert offer, "Sam cannot afford a reward"
post(sam, f"/redeem/{offer.group(1)}")
record(5)

# later stages keep only what changed
latest, small = {}, {}
for k, v in pages.items():
    stage, rest = k.split(":", 1)
    if latest.get(rest) != v:
        latest[rest] = small[k] = v
data = {"paper": PAPER, "invitation": invitation("Sam Reviewer"), "rating": rated, "offer": int(offer.group(1)),
        "review": REVIEW, "css": css, "headers": headers, "pages": small, "html": chunks}
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
print(len(pages), "pages,", len(chunks), "different,", os.path.getsize(OUT) // 1024, "KB")
