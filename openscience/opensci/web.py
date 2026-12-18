"""HTTP server and HTML pages. Standard library only, so it runs on any Python 3.9+."""
import html
import json
import os
import re
import secrets
import threading
import traceback
from datetime import datetime
from email.parser import BytesParser
from email.policy import default as email_policy
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlparse

from . import config as C
from . import documents as D
from . import pipeline as P
from .db import UPLOAD_DIR, advance_clock, check_password, clock_offset_days, now, now_dt

from . import __version__ as VERSION  # noqa: E402
e = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
DB_LOCK = threading.Lock()
SHUTDOWN_TOKEN = ""   # set by run.py at start


class Redirect(Exception):
    def __init__(self, location, flash=None):
        self.location, self.flash = location, flash


class HttpError(Exception):
    def __init__(self, code, message):
        self.code, self.message = code, message


# ---------------------------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------------------------

CSS = """
*{box-sizing:border-box} body{margin:0;font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;
background:#f5f6f8;color:#1d2330} a{color:#1f5fbf;text-decoration:none} a:hover{text-decoration:underline}
header{background:#14213d;color:#fff;padding:6px 24px;display:flex;align-items:center;gap:18px;flex-wrap:wrap;
position:sticky;top:0;z-index:50} header a{color:#fff} header .brand{font-weight:700;font-size:18px}
header nav{display:flex;gap:4px;flex:1;justify-content:center} header .right{display:flex;align-items:center;gap:4px}
.ic{position:relative;display:inline-flex;align-items:center;justify-content:center;min-width:44px;height:44px;
border-radius:10px;font-size:21px;background:none;border:0;padding:0 8px;color:#fff;cursor:pointer}
.ic:hover,.ic.on{background:rgba(255,255,255,.12);text-decoration:none} .ic.on{box-shadow:inset 0 -3px 0 #f59e0b}
[data-tip]{position:relative} [data-tip]:hover::after{content:attr(data-tip);position:absolute;top:calc(100% + 6px);
left:50%;transform:translateX(-50%);background:#0b1324;color:#fff;font-size:12.5px;font-weight:500;padding:5px 9px;
border-radius:6px;white-space:nowrap;pointer-events:none;z-index:60;box-shadow:0 4px 12px rgba(0,0,0,.25)}
.badge{position:absolute;top:4px;right:4px;background:#f04438;color:#fff;font-size:10.5px;font-weight:700;
border-radius:99px;padding:0 5px;line-height:16px} .ic.pts{font-size:14px;font-weight:700;color:#fcd34d}
.ic.pts::before{content:"🏅";margin-right:4px;font-size:18px} .textlink{padding:0 8px}
select.switch{width:auto;margin:0 6px 0 0;padding:4px;font-size:13px;background:#24345a;color:#fff;border:0}
.av{display:inline-flex;align-items:center;justify-content:center;border-radius:50%;color:#fff;font-weight:700;flex:none}
header form{margin:0} .wrap{max-width:1000px;margin:24px auto;padding:0 16px}
.card{background:#fff;border:1px solid #e1e4ea;border-radius:10px;padding:18px 20px;margin-bottom:16px}
h1{font-size:24px;margin:0 0 12px} h2{font-size:19px;margin:0 0 10px} h3{font-size:16px;margin:12px 0 6px}
.muted{color:#667085;font-size:13px} .pill{display:inline-block;padding:2px 9px;border-radius:99px;font-size:12px;
background:#eef2f7;color:#344054;margin-right:4px} .st-published{background:#dcfae6;color:#067647}
.st-rejected,.st-triage_failed{background:#fee4e2;color:#b42318} .st-decision_pending{background:#fef0c7;color:#93370d}
.st-revision_requested{background:#ebe9fe;color:#5925dc} .st-in_review{background:#d1e9ff;color:#175cd3}
input[type=text],input[type=email],input[type=password],input[type=number],textarea,select{width:100%;padding:8px 10px;
border:1px solid #d0d5dd;border-radius:6px;font:inherit;margin:3px 0 10px} textarea{min-height:90px}
label{font-weight:600;font-size:13px} button,.btn{background:#1f5fbf;color:#fff;border:0;border-radius:6px;
padding:7px 14px;font:inherit;cursor:pointer;display:inline-block} button.secondary{background:#e9edf3;color:#1d2330}
button.danger{background:#d92d20} .row{display:flex;gap:12px;flex-wrap:wrap} .row>*{flex:1;min-width:200px}
table{width:100%;border-collapse:collapse} td,th{padding:6px 8px;border-bottom:1px solid #eef0f3;text-align:left;
vertical-align:top;font-size:14px} .flash{background:#fffaeb;border:1px solid #fedf89;padding:10px 14px;
border-radius:8px;margin-bottom:16px} .ok{color:#067647} .bad{color:#b42318} .inline{display:inline}
.points{font-size:28px;font-weight:700;color:#067647} .timeline li{margin-bottom:4px}
.paper-title{font-size:18px;font-weight:600} .review{border-left:3px solid #d0d5dd;padding-left:12px;margin:10px 0}

.hero{background:linear-gradient(135deg,#14213d 0%,#1f3b73 55%,#2563eb 100%);color:#fff;padding:48px 16px 40px}
.hero-in{max-width:1100px;margin:auto;padding:0 16px} .hero h1{font-size:34px;line-height:1.2;margin:0 0 10px;max-width:720px}
.hero p{font-size:17px;opacity:.9;max-width:680px;margin:0 0 20px}
.hero-search{display:flex;gap:8px;max-width:620px} .hero-search input{margin:0;padding:11px 14px;border:0;font-size:15px}
.hero-search button{padding:0 20px;background:#f59e0b;color:#14213d;font-weight:600}
.hero-actions{margin-top:16px;display:flex;gap:10px} .btn.light{background:#fff;color:#14213d;font-weight:600}
.btn.ghost{background:transparent;border:1px solid rgba(255,255,255,.6);color:#fff} .hero a:hover{text-decoration:none}
.stats{display:flex;gap:36px;margin-top:28px;flex-wrap:wrap} .stats div{font-size:13px;opacity:.85}
.stats b{display:block;font-size:26px;opacity:1}
.wrap{max-width:1100px} h2.section{font-size:20px;margin:8px 0 14px}
.topics{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin-bottom:28px}
@media(max-width:760px){.topics{grid-template-columns:repeat(2,1fr)}}
.topic{background:#fff;border:1px solid #e1e4ea;border-top:4px solid var(--c);border-radius:10px;padding:14px;
display:flex;flex-direction:column;gap:3px;color:#1d2330;transition:transform .12s,box-shadow .12s}
.topic:hover{text-decoration:none;transform:translateY(-2px);box-shadow:0 6px 16px rgba(20,33,61,.1)}
.topic.active{background:color-mix(in srgb,var(--c) 9%,#fff);box-shadow:0 0 0 2px var(--c)}
.ticon{font-size:24px} .tname{font-weight:700} .tdesc{font-size:12.5px;color:#667085;flex:1} .tcount{font-size:12px;color:var(--c);font-weight:600}
.cols{display:grid;grid-template-columns:1fr 300px;gap:20px} @media(max-width:860px){.cols{grid-template-columns:1fr}}
.mainhead{display:flex;justify-content:space-between;align-items:center} .clear{font-size:13px;font-weight:400;margin-left:8px}
.tabs a{padding:4px 12px;border-radius:99px;font-size:13px;color:#344054} .tabs a.on{background:#14213d;color:#fff}
.card.paper{border-left:4px solid var(--c)} .chip{font-size:12px;font-weight:600;color:var(--c);display:inline-block;margin-bottom:4px}
aside h3{margin-top:0} .steps{padding-left:18px;margin:0} .steps li{margin-bottom:6px;font-size:13.5px} .steps b{display:block}
ul.plain{list-style:none;padding:0;margin:0 0 8px} ul.plain li{display:flex;justify-content:space-between;padding:4px 0;
border-bottom:1px solid #f0f2f5;font-size:14px} ul.plain span{color:#667085;font-size:12.5px}
a.pill:hover{text-decoration:none;background:#dfe6f0}
.member{display:flex;gap:18px;align-items:flex-start} .avatar{width:72px;height:72px;border-radius:50%;color:#fff;
display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:700;flex:none}
.role{color:#b45309;font-weight:600;font-size:14px}
.tmplbar{display:flex;justify-content:space-between;align-items:center;gap:16px;background:#eff4ff;border:1px solid #c7d7fe;
border-radius:10px;padding:16px 18px;margin:6px 0 18px;flex-wrap:wrap} .btn.big{padding:12px 22px;font-size:16px;font-weight:600}
.docbox{border:2px dashed #d0d5dd;border-radius:10px;padding:14px 16px;margin-bottom:12px;background:#fcfcfd}
.docbox.pass{border:2px solid #17b26a;background:#f6fef9} .docbox.fail{border:2px solid #f04438;background:#fffbfa}
.docbox.busy{opacity:.7} .dhead{display:flex;gap:12px;align-items:flex-start;margin-bottom:8px} .dhead>div{flex:1}
.dnum{width:28px;height:28px;border-radius:50%;background:#14213d;color:#fff;display:flex;align-items:center;
justify-content:center;font-weight:700;flex:none} .req{font-size:11px;background:#fee4e2;color:#b42318;padding:1px 7px;
border-radius:99px} .opt{font-size:11px;background:#eef2f7;color:#475467;padding:1px 7px;border-radius:99px}
.tmpl{font-size:13px;white-space:nowrap} ul.checks{list-style:none;padding:0;margin:8px 0 0;font-size:14px}
ul.checks li{padding:2px 0} .submitbar{display:flex;align-items:center;gap:12px;margin-top:8px}
button:disabled{background:#98a2b3;cursor:not-allowed}
.social{display:grid;grid-template-columns:250px minmax(0,1fr) 290px;gap:20px;align-items:start}
@media(max-width:1050px){.social{grid-template-columns:minmax(0,1fr) 280px}.social .left{display:none}}
@media(max-width:760px){.social{grid-template-columns:1fr}.social .rightcol{display:none}}
.social aside{position:sticky;top:76px} .wrap{max-width:1240px}
.mecard{text-align:center;padding-top:0;overflow:hidden} .mebg{height:56px;margin:0 -20px 0;background:linear-gradient(135deg,#14213d,#2563eb)}
.mecard .av{margin-top:-32px;border:3px solid #fff} .mecard>b,.mecard>a>b{display:block;margin-top:6px}
.mestats{display:flex;justify-content:space-around;margin:12px 0;font-size:12px;color:#667085} .mestats b{display:block;font-size:17px;color:#1d2330}
.mepts{display:block;padding:7px;border-top:1px solid #f0f2f5;font-weight:600;font-size:14px}
.topics-list a{display:flex;gap:10px;padding:6px 4px;border-radius:6px;color:#1d2330;font-size:14px}
.topics-list a:hover{background:#f2f4f7;text-decoration:none}
.composer form{display:flex;gap:12px;align-items:flex-start} .composer textarea{min-height:56px;margin:0}
.crow{display:flex;justify-content:space-between;align-items:center;margin-top:8px}
.ftabs{display:flex;gap:6px;margin:0 0 12px} .ftabs a{flex:1;text-align:center;padding:9px;border-radius:8px;
background:#fff;border:1px solid #e1e4ea;color:#344054;font-weight:600} .ftabs a.on{background:#14213d;color:#fff;border-color:#14213d}
.ftabs a:hover{text-decoration:none}
article.post{background:#fff;border:1px solid #e1e4ea;border-radius:12px;margin-bottom:14px;overflow:hidden}
.phead{display:flex;gap:10px;padding:14px 16px 6px;align-items:flex-start} .phead>div{flex:1}
.pbody{padding:4px 16px 10px;font-size:15px} .pbody.pub{border-left:4px solid var(--c);margin:6px 16px 10px;
padding:8px 14px;background:#fafbfc;border-radius:0 8px 8px 0} .pbody.pub p{margin:6px 0}
.ptitle{font-size:17px;font-weight:700;color:#14213d}
.mini{display:flex;flex-direction:column;gap:4px;border:1px solid #e1e4ea;border-left:4px solid var(--c);border-radius:8px;
padding:10px 12px;margin-top:10px;color:#1d2330} .mini:hover{text-decoration:none;background:#fafbfc}
.acts{display:flex;gap:6px;align-items:center;padding:4px 12px;border-top:1px solid #f0f2f5;flex-wrap:wrap}
.act,.share summary{background:none;border:0;color:#475467;padding:6px 10px;border-radius:6px;cursor:pointer;font-size:14px;
font-weight:600;list-style:none} .act:hover,.share summary:hover{background:#f2f4f7} .act.liked{color:#e11d48}
.share{display:inline-block} .share[open] form{display:flex;gap:6px;padding:6px 0} .share input{margin:0}
.cmts{background:#fafbfc;border-top:1px solid #f0f2f5;padding:6px 16px} .cmt{display:flex;gap:8px;padding:5px 0;font-size:14px}
.cform{display:flex;gap:8px;align-items:center;padding:6px 0} .cform input[type=text]{margin:0;padding:6px 10px;border-radius:99px}
.who{display:flex;gap:10px;align-items:center;padding:6px 0} .who>div{flex:1;font-size:14px} button.small{padding:4px 10px;font-size:13px}
.trend{display:flex;justify-content:space-between;padding:6px 0;font-weight:600;font-size:14px}
.trend span{color:#667085;font-weight:400;font-size:12px} .del{margin-left:auto} .del .ic{font-size:15px;height:30px;min-width:30px;color:#667085}

"""


NAV = [  # (path, icon, label, needs login)
    ("/", "🏠", "Feed", False),
    ("/explore", "🔍", "Search & explore", False),
    ("/board", "🏛️", "Editorial Board", False),
    ("/submit", "📤", "Submit a paper", True),
    ("/reviews", "📝", "My reviews", True),
    ("/dashboard", "📊", "Dashboard", True),
    ("/points", "🏅", "Science Points", True),
]


def avatar(name, uid, size=40):
    initials = "".join(w[0] for w in (name or "?").split()[:2]).upper()
    hue = (uid or 0) * 47 % 360
    return (f'<span class="av" style="width:{size}px;height:{size}px;font-size:{size * 0.4:.0f}px;'
            f'background:hsl({hue},55%,45%)">{e(initials)}</span>')


def layout(req, title, body, hero=""):
    u = req.user
    path = req.path

    def item(href, icon, label, extra=""):
        on = " on" if (href == path or (href != "/" and path.startswith(href))) else ""
        return f'<a class="ic{on}" href="{href}" data-tip="{e(label)}" aria-label="{e(label)}">{icon}{extra}</a>'

    nav = "".join(item(href, icon, label) for href, icon, label, private in NAV if u or not private)
    if u and u["is_admin"]:
        nav += item("/admin", "⚙️", "Admin")
    if u:
        unread = req.db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",
                                (u["id"],)).fetchone()[0]
        badge = f'<span class="badge">{unread}</span>' if unread else ""
        right = (item("/dashboard#notifications", "🔔", f"{unread} new notifications", badge)
                 + f'<a class="ic pts" href="/points" data-tip="Your Science Points">{P.balance(req.db, u["id"])}</a>'
                 + f'<a class="ic me" href="/user/{u["id"]}" data-tip="{e(u["name"])}: my profile">{avatar(u["name"], u["id"], 32)}</a>'
                 + '<form method="post" action="/logout" class="inline"><button class="ic" data-tip="Log out" '
                   'aria-label="Log out">🚪</button></form>')
    else:
        right = '<a class="textlink" href="/login">Log in</a><a class="textlink" href="/register">Join</a>'
    users = req.db.execute("SELECT id, name, is_editor, is_admin FROM users ORDER BY id").fetchall()
    opts = "".join(f'<option value="{x["id"]}" {"selected" if u and u["id"] == x["id"] else ""}>'
                   f'{e(x["name"])}{" (editor)" if x["is_editor"] else ""}{" (admin)" if x["is_admin"] else ""}</option>'
                   for x in users)
    switcher = (f'<form method="post" action="/switch" class="inline" data-tip="Demo only: act as another user">'
                f'<select name="user_id" onchange="this.form.submit()" class="switch">'
                f'<option value="">Demo: switch user…</option>{opts}</select></form>')
    flash = f'<div class="flash">{e(req.flash)}</div>' if req.flash else ""
    offset = clock_offset_days(req.db)
    clock = f'<div class="muted" style="text-align:right">Simulated clock: +{offset} days</div>' if offset else ""
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>{e(title)} · OpenScience</title>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head><body>"
            f"<header><a class='brand' href='/' data-tip='OpenScience v{VERSION}'>🔬 OpenScience</a><nav>{nav}</nav>"
            f"<div class='right'>{switcher}{right}</div></header>"
            f"{hero}<div class='wrap'>{clock}{flash}{body}</div></body></html>")


def status_pill(status):
    return f'<span class="pill st-{e(status)}">{e(P.STATUS_LABEL.get(status, status))}</span>'


def fmt_date(ts):
    return e((ts or "")[:10])


def user_link(conn, uid):
    u = conn.execute("SELECT id, name FROM users WHERE id=?", (uid,)).fetchone()
    return f'<a href="/user/{u["id"]}">{e(u["name"])}</a>' if u else "—"


def authors_html(conn, sub):
    if sub["author_list"]:
        parts = []
        for a in json.loads(sub["author_list"]):
            cu = P.user_by_email(conn, a.get("email", "")) if a.get("email") else None
            parts.append(f'<a href="/user/{cu["id"]}">{e(a["name"])}</a>' if cu else e(a["name"]))
        return ", ".join(parts)
    parts = [user_link(conn, sub["author_id"])]
    for email in P.split_list(sub["coauthors"]):
        cu = P.user_by_email(conn, email)
        parts.append(user_link(conn, cu["id"]) if cu else e(email))
    return ", ".join(parts)


def paper_card(conn, sub, user=None):
    likes = conn.execute("SELECT COUNT(*) FROM likes WHERE submission_id=?", (sub["id"],)).fetchone()[0]
    ncom = conn.execute("SELECT COUNT(*) FROM comments WHERE submission_id=?", (sub["id"],)).fetchone()[0]
    kws = "".join(f'<span class="pill">{e(k)}</span>' for k in P.split_list(sub["keywords"]))
    abstract = sub["abstract"] if len(sub["abstract"]) < 320 else sub["abstract"][:320] + "…"
    icon, color = next(((t[1], t[2]) for t in C.TOPICS if t[0] == sub["field"]), ("🔬", "#1f5fbf"))
    return (f'<div class="card paper" style="--c:{color}"><a class="chip" href="/explore?field={quote(sub["field"])}">'
            f'{icon} {e(sub["field"])}</a><div class="paper-title"><a href="/paper/{sub["id"]}">{e(sub["title"])}</a></div>'
            f'<div class="muted">{authors_html(conn, sub)} · {fmt_date(sub["published_at"])}'
            f' · DOI {e(sub["doi"])}</div><p>{e(abstract)}</p><div>{kws}</div>'
            f'<div class="muted" style="margin-top:6px">♥ {likes} · 💬 {ncom}</div></div>')


def field_options(selected=""):
    return "".join(f'<option {"selected" if t[0] == selected else ""}>{e(t[0])}</option>' for t in C.TOPICS)


# ---------------------------------------------------------------------------------------------
# Routing
# ---------------------------------------------------------------------------------------------

ROUTES = []


def route(method, pattern):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), fn))
        return fn
    return deco


def require_login(req):
    if not req.user:
        raise Redirect("/login?next=" + quote(req.path), "Please log in first.")
    return req.user


# --- auth ------------------------------------------------------------------------------------

@route("GET", "/login")
def login_page(req):
    nxt = e(req.query.get("next", "/dashboard"))
    return layout(req, "Log in", f"""<div class="card" style="max-width:420px;margin:auto"><h1>Log in</h1>
      <form method="post" action="/login"><input type="hidden" name="next" value="{nxt}">
      <label>Email</label><input type="email" name="email" required>
      <label>Password</label><input type="password" name="password" required>
      <button>Log in</button></form>
      <p class="muted">Every demo account uses the password <b>{e(C.DEMO_PASSWORD)}</b>, e.g. alice@opensci.local.
      You can also switch user from the menu at the top.</p></div>""")


@route("POST", "/login")
def login(req):
    u = P.user_by_email(req.db, req.form.get("email", ""))
    if not u or not check_password(req.form.get("password", ""), u["pw_hash"]):
        raise Redirect("/login", "Wrong email or password.")
    req.start_session(u["id"])
    nxt = req.form.get("next") or "/dashboard"
    raise Redirect(nxt if nxt.startswith("/") else "/dashboard", f"Welcome, {u['name']}.")


@route("POST", "/switch")
def switch(req):
    # Demo convenience: log in as anyone without a password. Remove before any real deployment.
    uid = req.form.get("user_id")
    if uid:
        u = req.db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if u:
            req.start_session(u["id"])
            raise Redirect("/dashboard", f"Now acting as {u['name']}.")
    raise Redirect("/")


@route("POST", "/logout")
def logout(req):
    req.end_session()
    raise Redirect("/", "Logged out.")


@route("GET", "/register")
def register_page(req):
    return layout(req, "Register", f"""<div class="card" style="max-width:560px;margin:auto"><h1>Join OpenScience</h1>
      <form method="post"><label>Name</label><input type="text" name="name" required>
      <label>Email</label><input type="email" name="email" required>
      <label>Password</label><input type="password" name="password" required>
      <label>Affiliation</label><input type="text" name="affiliation">
      <label>Main field</label><select name="field">{field_options()}</select>
      <label>Expertise keywords (comma separated, used to match you with papers to review)</label>
      <input type="text" name="expertise" placeholder="gait, emg, motor control">
      <label><input type="checkbox" name="reviewer_opt_in" value="1" checked> I want to review and earn Science Points</label><br><br>
      <button>Create account</button></form></div>""")


@route("POST", "/register")
def register(req):
    f = req.form
    if len(f.get("password", "")) < 4:
        raise Redirect("/register", "Password must be at least 4 characters.")
    uid = P.create_user(req.db, f.get("email", ""), f.get("name", ""), f.get("password", ""), f.get("affiliation", ""),
                        f.get("field", ""), f.get("expertise", ""), reviewer_opt_in=bool(f.get("reviewer_opt_in")))
    req.start_session(uid)
    raise Redirect("/dashboard", "Account created.")


# --- public feed & papers ---------------------------------------------------------------------

# --- social feed (home) ---------------------------------------------------------------------

def time_ago(ts, ref):
    try:
        secs = (ref - datetime.fromisoformat(ts)).total_seconds()
    except (TypeError, ValueError):
        return ""
    for unit, n in (("d", 86400), ("h", 3600), ("m", 60)):
        if secs >= n:
            return f"{int(secs // n)}{unit}"
    return "now"


def topic_of(field):
    return next(((t[1], t[2]) for t in C.TOPICS if t[0] == field), ("🔬", "#1f5fbf"))


def linkify(text):
    """Escape, then turn #tags into search links and keep line breaks."""
    out = e(text)
    out = re.sub(r"(?<![\w&])#(\w[\w-]{1,40})", lambda m: f'<a href="/explore?q={quote(m.group(1))}">#{m.group(1)}</a>', out)
    return out.replace("\n", "<br>")


def comment_block(db, rows, action, next_url, user, anchor):
    items = "".join(f'<div class="cmt">{avatar(c["name"], c["user_id"], 28)}<div><a href="/user/{c["user_id"]}"><b>'
                    f'{e(c["name"])}</b></a> {linkify(c["body"])}</div></div>' for c in rows)
    form = ""
    if user:
        form = (f'<form method="post" action="{action}" class="cform">{avatar(user["name"], user["id"], 28)}'
                f'<input type="hidden" name="next" value="{e(next_url)}#{anchor}">'
                f'<input type="text" name="body" placeholder="Write a comment…" required><button class="secondary">Send</button></form>')
    return f'<div class="cmts">{items}{form}</div>'


def mini_paper(db, sub):
    icon, color = topic_of(sub["field"])
    return (f'<a class="mini" href="/paper/{sub["id"]}" style="--c:{color}"><span class="chip">{icon} {e(sub["field"])}</span>'
            f'<b>{e(sub["title"])}</b><span class="muted">{e(sub["abstract"][:180])}…</span>'
            f'<span class="muted">DOI {e(sub["doi"])}</span></a>')


def action_bar(liked, n_likes, n_comments, like_action, next_url, anchor, share_sid=None, user=None):
    if not user:
        return (f'<div class="acts"><span>♡ {n_likes}</span><span>💬 {n_comments}</span>'
                f'<a href="/login">Log in to interact</a></div>')
    share = ""
    if share_sid:
        share = (f'<details class="share"><summary>↗ Share</summary><form method="post" action="/post">'
                 f'<input type="hidden" name="submission_id" value="{share_sid}"><input type="hidden" name="next" value="/">'
                 f'<input type="text" name="body" placeholder="Add a comment (optional)"><button>Share to my feed</button>'
                 f'</form></details>')
    return (f'<div class="acts"><form method="post" action="{like_action}" class="inline">'
            f'<input type="hidden" name="next" value="{e(next_url)}#{anchor}"><button class="act{" liked" if liked else ""}">'
            f'{"♥" if liked else "♡"} {n_likes}</button></form>'
            f'<label class="act" for="c-{anchor}">💬 {n_comments}</label>{share}</div>')


def render_paper_item(db, sub, user, ref):
    sid = sub["id"]
    icon, color = topic_of(sub["field"])
    likes = db.execute("SELECT COUNT(*) FROM likes WHERE submission_id=?", (sid,)).fetchone()[0]
    liked = user and db.execute("SELECT 1 FROM likes WHERE submission_id=? AND user_id=?", (sid, user["id"])).fetchone()
    comments = db.execute("SELECT c.*, u.name FROM comments c JOIN users u ON u.id=c.user_id WHERE submission_id=? "
                          "ORDER BY c.id DESC LIMIT 3", (sid,)).fetchall()[::-1]
    n_com = db.execute("SELECT COUNT(*) FROM comments WHERE submission_id=?", (sid,)).fetchone()[0]
    n_rev = db.execute("SELECT COUNT(*) FROM reviews WHERE submission_id=?", (sid,)).fetchone()[0]
    author = db.execute("SELECT id, name, affiliation FROM users WHERE id=?", (sub["author_id"],)).fetchone()
    anchor = f"paper-{sid}"
    kws = "".join(f'<a class="pill" href="/explore?q={quote(k)}">#{e(k)}</a>' for k in P.split_list(sub["keywords"])[:5])
    cmts = comment_block(db, comments, f"/paper/{sid}/comment", "/", user, anchor).replace(
        'name="body"', f'name="body" id="c-{anchor}"', 1)
    return (f'<article class="post" id="{anchor}" style="--c:{color}"><div class="phead">{avatar(author["name"], author["id"])}'
            f'<div><a href="/user/{author["id"]}"><b>{e(author["name"])}</b></a> published a paper '
            f'<div class="muted">{e(author["affiliation"])} · {time_ago(sub["published_at"], ref)} · '
            f'<a class="chip" href="/explore?field={quote(sub["field"])}">{icon} {e(sub["field"])}</a></div></div></div>'
            f'<div class="pbody pub"><a class="ptitle" href="/paper/{sid}">{e(sub["title"])}</a>'
            f'<p>{e(sub["abstract"][:300])}{"…" if len(sub["abstract"]) > 300 else ""}</p><div>{kws}</div>'
            f'<div class="muted">📄 Open access · ✅ {n_rev} open review{"s" if n_rev != 1 else ""} · DOI {e(sub["doi"])}</div></div>'
            f'{action_bar(liked, likes, n_com, f"/paper/{sid}/like", "/", anchor, sid, user)}{cmts}</article>')


def render_post_item(db, post, user, ref):
    pid = post["id"]
    author = db.execute("SELECT id, name, affiliation FROM users WHERE id=?", (post["user_id"],)).fetchone()
    likes = db.execute("SELECT COUNT(*) FROM post_likes WHERE post_id=?", (pid,)).fetchone()[0]
    liked = user and db.execute("SELECT 1 FROM post_likes WHERE post_id=? AND user_id=?", (pid, user["id"])).fetchone()
    comments = db.execute("SELECT c.*, u.name FROM post_comments c JOIN users u ON u.id=c.user_id WHERE post_id=? "
                          "ORDER BY c.id DESC LIMIT 3", (pid,)).fetchall()[::-1]
    n_com = db.execute("SELECT COUNT(*) FROM post_comments WHERE post_id=?", (pid,)).fetchone()[0]
    anchor = f"post-{pid}"
    shared = ""
    verb = ""
    if post["submission_id"]:
        sub = db.execute("SELECT * FROM submissions WHERE id=?", (post["submission_id"],)).fetchone()
        if sub:
            shared = mini_paper(db, sub)
            verb = " shared a paper"
    delete = ""
    if user and (user["id"] == post["user_id"] or user["is_admin"]):
        delete = (f'<form method="post" action="/post/{pid}/delete" class="inline del"><button class="ic" '
                  f'data-tip="Delete post">🗑️</button></form>')
    cmts = comment_block(db, comments, f"/post/{pid}/comment", "/", user, anchor).replace(
        'name="body"', f'name="body" id="c-{anchor}"', 1)
    return (f'<article class="post" id="{anchor}"><div class="phead">{avatar(author["name"], author["id"])}'
            f'<div><a href="/user/{author["id"]}"><b>{e(author["name"])}</b></a>{verb}'
            f'<div class="muted">{e(author["affiliation"])} · {time_ago(post["created_at"], ref)}</div></div>{delete}</div>'
            f'<div class="pbody">{linkify(post["body"])}{shared}</div>'
            f'{action_bar(liked, likes, n_com, f"/post/{pid}/like", "/", anchor, None, user)}{cmts}</article>')


@route("GET", "/")
def feed(req):
    db = req.db
    u = req.user
    tab = req.query.get("tab", "all")
    ref = now_dt(db)
    follow_ids = None
    if tab == "following" and u:
        follow_ids = {r[0] for r in db.execute("SELECT followee_id FROM follows WHERE follower_id=?", (u["id"],))}
        follow_ids.add(u["id"])
    items = []
    for sub in db.execute("SELECT * FROM submissions WHERE status='published' ORDER BY published_at DESC LIMIT 60"):
        if follow_ids is None or sub["author_id"] in follow_ids:
            items.append((sub["published_at"], "paper", sub))
    for post in db.execute("SELECT * FROM posts ORDER BY created_at DESC LIMIT 60"):
        if follow_ids is None or post["user_id"] in follow_ids:
            items.append((post["created_at"], "post", post))
    items.sort(key=lambda x: x[0], reverse=True)
    stream = "".join(render_paper_item(db, it, u, ref) if kind == "paper" else render_post_item(db, it, u, ref)
                     for _, kind, it in items[:50])
    if not stream:
        stream = ('<div class="card muted">Nothing here yet. Follow researchers from the right-hand column, '
                  'or switch to <a href="/">For you</a>.</div>')

    composer = ""
    if u:
        composer = (f'<div class="card composer"><form method="post" action="/post">{avatar(u["name"], u["id"])}'
                    f'<div style="flex:1"><textarea name="body" rows="2" maxlength="{P.MAX_POST_CHARS}" required placeholder='
                    f'"Share an update, a preprint idea, a question for the community… use #tags"></textarea>'
                    f'<div class="crow"><span class="muted">Visible to everyone · #tags become links</span>'
                    f'<button>Post</button></div></div></form></div>')
    tabs = (f'<div class="ftabs"><a class="{"on" if tab != "following" else ""}" href="/">For you</a>'
            f'<a class="{"on" if tab == "following" else ""}" href="/?tab=following">Following</a></div>') if u else ""

    # left column: me + topics
    if u:
        n_followers = db.execute("SELECT COUNT(*) FROM follows WHERE followee_id=?", (u["id"],)).fetchone()[0]
        n_following = db.execute("SELECT COUNT(*) FROM follows WHERE follower_id=?", (u["id"],)).fetchone()[0]
        n_papers = db.execute("SELECT COUNT(*) FROM submissions WHERE author_id=? AND status='published'",
                              (u["id"],)).fetchone()[0]
        n_tasks = db.execute("SELECT COUNT(*) FROM invitations WHERE reviewer_id=? AND status IN ('invited','accepted')",
                             (u["id"],)).fetchone()[0]
        me = (f'<div class="card mecard"><div class="mebg"></div>{avatar(u["name"], u["id"], 64)}'
              f'<a href="/user/{u["id"]}"><b>{e(u["name"])}</b></a><div class="muted">{e(u["affiliation"])}</div>'
              f'<div class="mestats"><div><b>{n_papers}</b>papers</div><div><b>{n_followers}</b>followers</div>'
              f'<div><b>{n_following}</b>following</div></div>'
              f'<a class="mepts" href="/points">🏅 {P.balance(db, u["id"])} Science Points</a>'
              + (f'<a class="mepts" href="/reviews">📝 {n_tasks} review task{"s" if n_tasks != 1 else ""} waiting</a>'
                 if n_tasks else "")
              + '</div>')
    else:
        me = ('<div class="card mecard"><div class="mebg"></div><b>Welcome to OpenScience</b>'
              '<p class="muted">Free open access publishing, open peer review, and Science Points for reviewers.</p>'
              '<a class="btn" href="/register">Join</a> <a href="/login">Log in</a></div>')
    topics = "".join(f'<a href="/explore?field={quote(t[0])}"><span>{t[1]}</span>{e(t[0])}</a>' for t in C.TOPICS)
    left = f'<aside class="left">{me}<div class="card topics-list"><h3>Topics</h3>{topics}</div></aside>'

    # right column: who to follow, trending, board
    if u:
        sugg = db.execute("SELECT u.* FROM users u WHERE u.is_admin=0 AND u.id<>? AND u.id NOT IN (SELECT followee_id FROM follows "
                          "WHERE follower_id=?) ORDER BY (u.field=?) DESC, (SELECT COUNT(*) FROM submissions s WHERE "
                          "s.author_id=u.id AND s.status='published') DESC, u.id LIMIT 4",
                          (u["id"], u["id"], u["field"])).fetchall()
    else:
        sugg = db.execute("SELECT u.* FROM users u WHERE u.is_admin=0 ORDER BY (SELECT COUNT(*) FROM submissions s WHERE s.author_id=u.id "
                          "AND s.status='published') DESC, u.id LIMIT 4").fetchall()
    who = "".join(f'<div class="who">{avatar(x["name"], x["id"], 36)}<div><a href="/user/{x["id"]}"><b>{e(x["name"])}</b></a>'
                  f'<div class="muted">{e(x["field"])}</div></div>'
                  + (f'<form method="post" action="/user/{x["id"]}/follow"><input type="hidden" name="next" value="/">'
                     f'<button class="secondary small">Follow</button></form>' if u else "") + '</div>' for x in sugg)
    kwc = {}
    for r in db.execute("SELECT keywords FROM submissions WHERE status='published'"):
        for k in P.split_list(r["keywords"]):
            kwc[k.lower()] = kwc.get(k.lower(), 0) + 1
    for r in db.execute("SELECT body FROM posts"):
        for k in re.findall(r"#(\w[\w-]{1,40})", r["body"]):
            kwc[k.lower()] = kwc.get(k.lower(), 0) + 1
    trending = "".join(f'<a class="trend" href="/explore?q={quote(k)}">#{e(k)}<span>{n} post{"s" if n != 1 else ""}</span></a>'
                       for k, n in sorted(kwc.items(), key=lambda x: (-x[1], x[0]))[:6])
    right = (f'<aside class="rightcol"><div class="card"><h3>Who to follow</h3>{who}</div>'
             f'<div class="card"><h3>Trending</h3>{trending}<a href="/explore">Search & explore →</a></div>'
             f'<div class="card"><h3>Submit your work</h3><p class="muted">Free, open access, reviewed in the open.</p>'
             + (f'<a class="btn" href="/submit">📤 Submit a paper</a>' if u else
                '<a class="btn" href="/register">Join to submit</a> <a href="/login">Log in</a>') + '</div></aside>')
    center = f'<main class="center">{composer}{tabs}{stream}</main>'
    return layout(req, "Feed", f'<div class="social">{left}{center}{right}</div>')


@route("POST", "/post")
def post_create(req):
    u = require_login(req)
    sid = req.form.get("submission_id")
    P.create_post(req.db, u["id"], req.form.get("body", ""), int(sid) if sid and sid.isdigit() else None)
    raise Redirect(back(req, "/"), "Shared to your feed." if sid else "Posted.")


@route("POST", r"/post/(\d+)/like")
def post_like(req, pid):
    P.toggle_post_like(req.db, require_login(req)["id"], int(pid))
    raise Redirect(back(req, "/"))


@route("POST", r"/post/(\d+)/comment")
def post_comment(req, pid):
    P.add_post_comment(req.db, require_login(req)["id"], int(pid), req.form.get("body", ""))
    raise Redirect(back(req, "/"))


@route("POST", r"/post/(\d+)/delete")
def post_delete(req, pid):
    P.delete_post(req.db, require_login(req)["id"], int(pid))
    raise Redirect("/", "Post deleted.")


@route("GET", "/explore")
def explore(req):
    db = req.db
    q = req.query.get("q", "").strip()
    field = req.query.get("field", "")
    tab = req.query.get("tab", "all")
    sql, args = "SELECT * FROM submissions WHERE status='published'", []
    if q:
        sql += " AND (title LIKE ? OR abstract LIKE ? OR keywords LIKE ?)"
        args += [f"%{q}%"] * 3
    if field:
        sql += " AND field=?"
        args.append(field)
    if tab == "following" and req.user:
        sql += " AND author_id IN (SELECT followee_id FROM follows WHERE follower_id=?)"
        args.append(req.user["id"])
    papers = db.execute(sql + " ORDER BY published_at DESC, id DESC", args).fetchall()
    stats = db.execute("SELECT (SELECT COUNT(*) FROM submissions WHERE status='published'),"
                       "(SELECT COUNT(*) FROM reviews),(SELECT COUNT(*) FROM users),"
                       "(SELECT COALESCE(SUM(delta),0) FROM points_ledger WHERE delta>0)").fetchone()
    counts = {r["field"]: r["n"] for r in db.execute(
        "SELECT field, COUNT(*) AS n FROM submissions WHERE status='published' GROUP BY field")}

    # hero
    hero = f"""<section class="hero"><div class="hero-in">
      <h1>Open science, published by the community.</h1>
      <p>Free to read. Free to publish. Transparent peer review, and reviewers rewarded with Science Points
      they can spend on conferences.</p>
      <form method="get" action="/explore" class="hero-search"><input type="text" name="q" value="{e(q)}"
        placeholder="Search papers, keywords, methods…"><button>Search</button></form>
      <div class="hero-actions"><a class="btn light" href="{"/submit" if req.user else "/register"}">{"Submit a paper" if req.user else "Join to submit"}</a>
        <a class="btn ghost" href="/board">Meet the editorial board</a></div>
      <div class="stats"><div><b>{stats[0]}</b>papers</div><div><b>{stats[1]}</b>open reviews</div>
        <div><b>{stats[2]}</b>researchers</div><div><b>{stats[3]}</b>Science Points earned</div></div>
    </div></section>"""

    # topic tiles
    tiles = ""
    for name, icon, color, desc in C.TOPICS:
        active = " active" if field == name else ""
        tiles += (f'<a class="topic{active}" style="--c:{color}" href="/explore?field={quote(name)}">'
                  f'<span class="ticon">{icon}</span><span class="tname">{e(name)}</span>'
                  f'<span class="tdesc">{e(desc)}</span><span class="tcount">{counts.get(name, 0)} paper{"" if counts.get(name, 0) == 1 else "s"}</span></a>')
    topics = f'<h2 class="section">Explore by topic</h2><div class="topics">{tiles}</div>'

    # main column
    heading = "Latest papers"
    if field or q:
        bits = [x for x in (field, f'"{q}"' if q else "") if x]
        heading = f'{len(papers)} result{"s" if len(papers) != 1 else ""} for {e(" · ".join(bits))} <a class="clear" href="/explore">clear</a>'
    tabs = (f'<div class="tabs"><a class="{"on" if tab != "following" else ""}" href="/explore">All</a>'
            f'<a class="{"on" if tab == "following" else ""}" href="/explore?tab=following">Following</a></div>') if req.user else ""
    cards = "".join(paper_card(db, p) for p in papers) or \
        '<div class="card muted">No papers here yet. Be the first to <a href="/submit">submit one</a>.</div>'

    # sidebar
    kwc = {}
    for r in db.execute("SELECT keywords FROM submissions WHERE status='published'"):
        for k in P.split_list(r["keywords"]):
            kwc[k.lower()] = kwc.get(k.lower(), 0) + 1
    trending = "".join(f'<a class="pill" href="/explore?q={quote(k)}">#{e(k)}</a>'
                       for k, _ in sorted(kwc.items(), key=lambda x: (-x[1], x[0]))[:14])
    board = db.execute("SELECT u.id, u.name, SUM(CASE WHEN delta>0 THEN delta ELSE 0 END) AS earned FROM points_ledger l "
                       "JOIN users u ON u.id=l.user_id GROUP BY u.id ORDER BY earned DESC LIMIT 5").fetchall()
    top = "".join(f'<li><a href="/user/{b["id"]}">{e(b["name"])}</a><span>{b["earned"]} pts</span></li>' for b in board)
    eds = "".join(f'<li><b>{e(m["name"])}</b><span>{e(m["role"])}</span></li>' for m in C.EDITORIAL_BOARD)
    side = f"""<aside>
      <div class="card"><h3>How it works</h3><ol class="steps">
        <li><b>Submit</b> automatic checks run in seconds</li>
        <li><b>Matched</b> editor and reviewers assigned by expertise</li>
        <li><b>Reviewed</b> openly, reviewers earn Science Points</li>
        <li><b>Published</b> free, CC BY, with the reviews</li></ol></div>
      <div class="card"><h3>Trending keywords</h3><div>{trending or '<span class="muted">None yet.</span>'}</div></div>
      <div class="card"><h3>Top reviewers</h3><ul class="plain">{top or '<li class="muted">None yet.</li>'}</ul>
        <a href="/points">Science Points →</a></div>
      <div class="card"><h3>Editorial board</h3><ul class="plain">{eds}</ul><a href="/board">Full board →</a></div>
    </aside>"""
    body = (f'{topics}<div class="cols"><main><div class="mainhead"><h2 class="section">{heading}</h2>{tabs}</div>'
            f'{cards}</main>{side}</div>')
    return layout(req, "Search & explore", body, hero=hero)


@route("GET", "/board")
def board_page(req):
    color = {t[0]: (t[1], t[2]) for t in C.TOPICS}
    cards = ""
    for m in C.EDITORIAL_BOARD:
        initials = "".join(w[0] for w in m["name"].split()[:2]).upper()
        icon, c = color.get(m.get("field", ""), ("🔬", "#1f5fbf"))
        links = " · ".join(f'<a href="{e(u)}">{e(t)}</a>' for t, u in m.get("links", []) if str(u).startswith("https://"))
        cards += (f'<div class="card member"><div class="avatar" style="background:{c}">{e(initials)}</div><div>'
                  f'<div class="paper-title">{e(m["name"])}</div><div class="role">{e(m["role"])}</div>'
                  f'<div class="muted">{icon} {e(m.get("field", ""))}{" · " + e(m["affiliation"]) if m.get("affiliation") else ""}</div>'
                  f'<p>{e(m.get("bio", ""))}</p>{links}</div></div>')
    return layout(req, "Editorial Board", f"""<div class="card"><h1>Editorial Board</h1>
      <p class="muted">The board sets the journal's scope and policies and oversees peer review. Handling editors
      are assigned to each paper automatically by topic. Interested in joining? Get in touch with the
      Editor-in-Chief.</p></div>{cards}""")


@route("GET", r"/paper/(\d+)")
def paper(req, sid):
    db = req.db
    sub = P.get_submission(db, int(sid))
    if sub["status"] != "published":
        raise Redirect(f"/submission/{sid}")
    likes = db.execute("SELECT COUNT(*) FROM likes WHERE submission_id=?", (sub["id"],)).fetchone()[0]
    liked = req.user and db.execute("SELECT 1 FROM likes WHERE submission_id=? AND user_id=?",
                                    (sub["id"], req.user["id"])).fetchone()
    comments = db.execute("SELECT c.*, u.name FROM comments c JOIN users u ON u.id=c.user_id WHERE submission_id=? "
                          "ORDER BY c.id", (sub["id"],)).fetchall()
    chtml = "".join(f'<div class="review"><b><a href="/user/{c["user_id"]}">{e(c["name"])}</a></b> '
                    f'<span class="muted">{fmt_date(c["created_at"])}</span><br>{e(c["body"])}</div>' for c in comments)
    reviews_html = ""
    if C.OPEN_PEER_REVIEW:
        for r in db.execute("SELECT r.*, u.name FROM reviews r JOIN users u ON u.id=r.reviewer_id WHERE submission_id=?"
                            " ORDER BY round, r.id", (sub["id"],)):
            who = f'<a href="/user/{r["reviewer_id"]}">{e(r["name"])}</a>' if r["signed"] else "Anonymous reviewer"
            reviews_html += (f'<div class="review"><b>Round {r["round"]} · {who}</b> · {e(P.REC_LABEL[r["recommendation"]])}'
                             f' · originality {r["originality"]}/5, rigor {r["rigor"]}/5, clarity {r["clarity"]}/5'
                             f'<br>{e(r["to_author"])}</div>')
        reviews_html = f'<div class="card"><h2>Open peer review</h2>{reviews_html or "<p class=muted>None.</p>"}</div>'
    pdf = f' · <a href="/files/{sub["id"]}">Download PDF</a>' if sub["file_name"] else ""
    docs = files_list(req, sub)
    docs = f'<h3>Downloads</h3><ul class="plain">{docs}</ul>' if docs else ""
    decl = json.loads(sub["declarations"]) if sub["declarations"] else {}
    decl_html = "".join(f'<h3>{e(k)}</h3><p>{e(v)}</p>' for k, v in decl.items() if v)
    affils = ""
    if sub["author_list"]:
        affils = "<br>".join(f'{e(a["name"])}: {e(a["affiliation"])}' + (f' · ORCID {e(a["orcid"])}' if a.get("orcid") else "")
                             for a in json.loads(sub["author_list"]))
        affils = f'<div class="muted" style="margin-top:6px">{affils}</div>'
    like_btn = (f'<form method="post" action="/paper/{sub["id"]}/like" class="inline"><button class="secondary">'
                f'{"♥ Liked" if liked else "♡ Like"} ({likes})</button></form>') if req.user else f"♥ {likes}"
    comment_form = (f'<form method="post" action="/paper/{sub["id"]}/comment"><textarea name="body" '
                    f'placeholder="Join the discussion"></textarea><button>Comment</button></form>'
                    if req.user else '<p class="muted"><a href="/login">Log in</a> to comment.</p>')
    body_html = f'<h3>Full text</h3><div style="white-space:pre-wrap">{e(sub["body"])}</div>' if sub["body"] else ""
    return layout(req, sub["title"], f"""
      <div class="card"><h1>{e(sub["title"])}</h1>
      <div class="muted">{authors_html(db, sub)} · {e(sub["field"])} · Published {fmt_date(sub["published_at"])}
      · DOI {e(sub["doi"])} · CC BY 4.0{pdf}</div>{affils}{docs}
      <h3>Abstract</h3><p>{e(sub["abstract"])}</p>
      <div>{"".join(f'<span class="pill">{e(k)}</span>' for k in P.split_list(sub["keywords"]))}</div>
      <h3>Data availability</h3><p>{e(sub["data_statement"])}</p>
      <h3>Competing interests</h3><p>{e(sub["coi_statement"])}</p>{decl_html}{body_html}
      <div style="margin-top:12px">{like_btn}</div></div>
      {reviews_html}
      <div class="card"><h2>Discussion</h2>{chtml or '<p class="muted">No comments yet.</p>'}{comment_form}</div>""")


def back(req, default):
    nxt = req.form.get("next", "")
    return nxt if nxt.startswith("/") and not nxt.startswith("//") else default


@route("POST", r"/paper/(\d+)/like")
def like(req, sid):
    P.toggle_like(req.db, require_login(req)["id"], int(sid))
    raise Redirect(back(req, f"/paper/{sid}"))


@route("POST", r"/paper/(\d+)/comment")
def comment(req, sid):
    P.add_comment(req.db, require_login(req)["id"], int(sid), req.form.get("body", ""))
    raise Redirect(back(req, f"/paper/{sid}"))


@route("GET", r"/files/(\d+)")
def download(req, sid):
    sub = P.get_submission(req.db, int(sid))
    if sub["status"] != "published":
        _access(req, sub)
    if not sub["file_name"]:
        raise HttpError(404, "No file.")
    path = os.path.join(UPLOAD_DIR, sub["file_name"])
    if not os.path.exists(path):
        raise HttpError(404, "File missing.")
    with open(path, "rb") as fh:
        return ("file", fh.read(), "application/pdf")


@route("GET", r"/user/(\d+)")
def profile(req, uid):
    db = req.db
    u = db.execute("SELECT * FROM users WHERE id=?", (int(uid),)).fetchone()
    if not u:
        raise HttpError(404, "User not found.")
    papers = db.execute("SELECT * FROM submissions WHERE status='published' AND author_id=? ORDER BY published_at DESC",
                        (u["id"],)).fetchall()
    n_reviews = db.execute("SELECT COUNT(*) FROM reviews WHERE reviewer_id=?", (u["id"],)).fetchone()[0]
    followers = db.execute("SELECT COUNT(*) FROM follows WHERE followee_id=?", (u["id"],)).fetchone()[0]
    following = req.user and db.execute("SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
                                        (req.user["id"], u["id"])).fetchone()
    btn = ""
    if req.user and req.user["id"] != u["id"]:
        btn = (f'<form method="post" action="/user/{u["id"]}/follow"><button class="secondary">'
               f'{"Unfollow" if following else "Follow"}</button></form>')
    roles = " ".join(p for p, flag in (("Editor", u["is_editor"]), ("Admin", u["is_admin"]),
                                       ("Reviewer", u["reviewer_opt_in"])) if flag)
    return layout(req, u["name"], f"""
      <div class="card"><h1>{e(u["name"])}</h1><div class="muted">{e(u["affiliation"])} · {e(u["field"])} · {e(roles)}</div>
      <p>{e(u["bio"])}</p><div>{"".join(f'<span class="pill">{e(k)}</span>' for k in P.split_list(u["expertise"]))}</div>
      <p>{len(papers)} papers · {n_reviews} reviews · {followers} followers · {P.balance(db, u["id"])} Science Points</p>{btn}</div>
      <h2>Papers</h2>{"".join(paper_card(db, p) for p in papers) or '<div class="card muted">No papers yet.</div>'}""")


@route("POST", r"/user/(\d+)/follow")
def follow(req, uid):
    P.toggle_follow(req.db, require_login(req)["id"], int(uid))
    raise Redirect(back(req, f"/user/{uid}"))


# --- dashboard ---------------------------------------------------------------------------------

@route("GET", "/dashboard")
def dashboard(req):
    u = require_login(req)
    db = req.db
    notes = db.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 15", (u["id"],)).fetchall()
    db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (u["id"],))
    db.commit()
    nhtml = "".join(f'<tr><td>{"🆕 " if not n["is_read"] else ""}<a href="{e(n["link"])}">{e(n["message"])}</a></td>'
                    f'<td class="muted">{fmt_date(n["created_at"])}</td></tr>' for n in notes)
    mine = db.execute("SELECT * FROM submissions WHERE author_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    mhtml = "".join(f'<tr><td><a href="/submission/{s["id"]}">{e(s["title"])}</a></td><td>{status_pill(s["status"])}</td>'
                    f'<td class="muted">round {s["round"]}</td></tr>' for s in mine)
    ed_html = ""
    if u["is_editor"] or u["is_admin"]:
        q = "SELECT * FROM submissions WHERE status NOT IN ('published','rejected','triage_failed')"
        rows = db.execute(q + ("" if u["is_admin"] else " AND editor_id=?") + " ORDER BY status, id",
                          () if u["is_admin"] else (u["id"],)).fetchall()
        ed_html = "".join(f'<tr><td><a href="/submission/{s["id"]}">{e(s["title"])}</a></td><td>{status_pill(s["status"])}</td>'
                          f'<td class="muted">round {s["round"]}</td></tr>' for s in rows)
        ed_html = (f'<div class="card"><h2>Editor queue</h2><table>{ed_html or "<tr><td class=muted>Nothing to handle.</td></tr>"}'
                   f'</table></div>')
    pending = db.execute("SELECT COUNT(*) FROM invitations WHERE reviewer_id=? AND status IN ('invited','accepted')",
                         (u["id"],)).fetchone()[0]
    return layout(req, "Dashboard", f"""
      <h1>Hello, {e(u["name"])}</h1>
      <div class="row"><div class="card"><h2>Science Points</h2><div class="points">{P.balance(db, u["id"])}</div>
      <a href="/points">Ledger and rewards →</a></div>
      <div class="card"><h2>Review tasks</h2><div class="points" style="color:#175cd3">{pending}</div>
      <a href="/reviews">Open my review invitations →</a></div></div>
      {ed_html}
      <div class="card"><h2>My submissions</h2><table>{mhtml or "<tr><td class=muted>None yet. <a href='/submit'>Submit a paper</a>.</td></tr>"}</table></div>
      <div class="card" id="notifications"><h2>Notifications</h2><table>{nhtml or "<tr><td class=muted>None.</td></tr>"}</table></div>""")


# --- submission ----------------------------------------------------------------------------------

DOC_JS = """
<script>
(function(){
  const form = document.querySelector('form.docs');
  if (!form) return;
  const btn = form.querySelector('button[type=submit]');
  const state = {};
  function render(box, res){
    const out = box.querySelector('.checks');
    out.innerHTML = '';
    (res.checks || []).forEach(function(c){
      const li = document.createElement('li');
      li.className = c.ok ? 'ok' : 'bad';
      li.textContent = (c.ok ? '\\u2714 ' : '\\u2718 ') + c.section + ': ' + c.msg;
      out.appendChild(li);
    });
    if (res.preview){ const li=document.createElement('li'); li.className='muted'; li.textContent=res.preview; out.appendChild(li); }
    box.classList.remove('pass','fail','busy');
    box.classList.add(res.ok ? 'pass' : 'fail');
  }
  function update(){
    let ok = true;
    form.querySelectorAll('.docbox').forEach(function(b){
      const k = b.dataset.kind, req = b.dataset.required === '1';
      if (state[k] === false || (req && state[k] !== true)) ok = false;
    });
    btn.disabled = !ok;
    const note = form.querySelector('.submit-note');
    if (note) note.textContent = ok ? 'All required documents passed the checks.' :
      'Upload every required document; the button unlocks when all checks pass.';
  }
  form.querySelectorAll('.docbox').forEach(function(box){
    const input = box.querySelector('input[type=file]');
    const k = box.dataset.kind;
    input.addEventListener('change', function(){
      if (!input.files.length){ delete state[k]; box.classList.remove('pass','fail'); box.querySelector('.checks').innerHTML=''; update(); return; }
      const fd = new FormData(); fd.append('file', input.files[0]);
      box.classList.add('busy'); box.querySelector('.checks').innerHTML = '<li class="muted">Checking\\u2026</li>';
      fetch('/api/check/' + k, {method:'POST', body: fd, credentials:'same-origin'})
        .then(function(r){ return r.json(); })
        .then(function(res){ state[k] = res.ok; render(box, res); update(); })
        .catch(function(){ state[k] = false; render(box, {ok:false, checks:[{ok:false, section:'File', msg:'could not be checked'}]}); update(); });
    });
  });
  update();
})();
</script>
"""


def _preview(kind, values):
    if kind == "title_page" and values.get("title"):
        n = len(values.get("authors", []))
        return f"Detected: \u201c{values['title']}\u201d \u00b7 {values.get('field', '')} \u00b7 {n} author{'s' if n != 1 else ''}"
    if kind == "manuscript" and values.get("abstract"):
        return "Abstract starts: \u201c" + values["abstract"][:110] + "\u2026\u201d"
    return ""


def documents_form(action, kinds=None, require=None, button="Submit manuscript", results=None, extra=""):
    kinds = kinds or D.ORDER
    results = results or {}
    boxes = ""
    for i, kind in enumerate(kinds, 1):
        spec = D.DOCS[kind]
        required = spec["required"] if require is None else kind in require
        accept = ",".join(spec.get("any_type", (".docx",)))
        res = results.get(kind)
        cls, checks = "", ""
        if res and not res.get("empty"):
            cls = " pass" if res["ok"] else " fail"
        if res and res.get("checks"):
            checks = "".join(f'<li class="{"ok" if c["ok"] else "bad"}">{"✔" if c["ok"] else "✘"} '
                             f'{e(c["section"])}: {e(c["msg"])}</li>' for c in res["checks"])
            if not res.get("empty"):
                checks += ('<li class="muted">Choose the file again: browsers clear file boxes after a page reload.</li>'
                           if res["ok"] else '<li class="muted">Fix the sections above, save, and choose the file again.</li>')
        tmpl = (f'<a class="tmpl" href="/templates/{kind}.docx">⬇ {e(spec["file"])}</a>' if spec["file"] else "")
        badge = '<span class="req">Required</span>' if required else '<span class="opt">Optional</span>'
        boxes += (f'<div class="docbox{cls}" data-kind="{kind}" data-required="{1 if required else 0}">'
                  f'<div class="dhead"><span class="dnum">{i}</span><div><b>{e(spec["label"])}</b> {badge}'
                  f'<div class="muted">{e(spec["help"])}</div></div>{tmpl}</div>'
                  f'<input type="file" name="{kind}" accept="{accept}"><ul class="checks">{checks}</ul></div>')
    return (f'<form class="docs" method="post" action="{action}" enctype="multipart/form-data">{boxes}{extra}'
            f'<div class="submitbar"><button type="submit">{e(button)}</button> <span class="muted submit-note"></span>'
            f'</div></form>{DOC_JS}')


def uploaded(req, kinds):
    return {k: req.files[k] for k in kinds if k in req.files and req.files[k][1]}


def templates_banner():
    return (f'<div class="tmplbar"><div><b>Step 1.</b> Download the templates, fill them in Word (or LibreOffice / '
            f'Google Docs, saved as .docx).<div class="muted">Version {e(C.TEMPLATE_VERSION)} · title page, manuscript, '
            f'declarations, cover letter and author guidelines</div></div>'
            f'<a class="btn big" href="/templates/latest.zip">⬇ Download Latest Templates</a></div>')


def submit_body(req, results=None):
    return f"""<div class="card"><h1>Submit a manuscript</h1>{templates_banner()}
      <p><b>Step 2.</b> Upload each document into its box. Each file is checked as soon as you choose it, and every
      section that needs fixing is listed. The submit button unlocks when all required documents pass.</p>
      <p class="muted">After submission an editor and reviewers are assigned automatically. Publishing is free and every
      accepted paper is open access (CC BY 4.0).</p>
      {documents_form("/submit", results=results)}</div>"""


@route("GET", "/submit")
def submit_page(req):
    require_login(req)
    return layout(req, "Submit", submit_body(req))


@route("GET", "/templates/latest.zip")
def templates_download(req):
    return ("file", D.templates_zip(), "application/zip", f"OpenScience_Templates_v{C.TEMPLATE_VERSION}.zip")


@route("GET", r"/templates/(\w+)\.docx")
def template_download(req, kind):
    if kind not in D.DOCS or not D.DOCS[kind]["file"]:
        raise HttpError(404, "No such template.")
    return ("file", D.template_docx(kind), DOCX_MIME, D.DOCS[kind]["file"])


@route("POST", r"/api/check/(\w+)")
def api_check(req, kind):
    u = require_login(req)
    if kind not in D.DOCS:
        raise HttpError(404, "Unknown document.")
    fname, blob = req.files.get("file", ("", b""))
    res = D.check_document(kind, fname, blob, {"user_email": u["email"]})
    res["preview"] = _preview(kind, res.get("values", {}))
    res.pop("values", None)
    return ("json", res)


@route("POST", "/submit")
def submit_post(req):
    u = require_login(req)
    files = uploaded(req, D.ORDER)
    ok, results, data = D.check_package(files, {"user_email": u["email"]})
    if not ok:
        req.flash = "Not submitted: some documents need fixing. See the notes under each box."
        return layout(req, "Submit", submit_body(req, results))
    sid = P.submit(req.db, u["id"], data)
    D.store_files(req.db, UPLOAD_DIR, sid, 1, files, now(req.db))
    raise Redirect(f"/submission/{sid}", "Submitted. See the automatic check results below.")


@route("GET", r"/files/(\d+)/(\d+)")
def download_doc(req, sid, fid):
    sub = P.get_submission(req.db, int(sid))
    f = req.db.execute("SELECT * FROM submission_files WHERE id=? AND submission_id=?", (int(fid), sub["id"])).fetchone()
    if not f:
        raise HttpError(404, "No such file.")
    public = sub["status"] == "published" and f["kind"] in PUBLIC_KINDS
    if not public:
        roles = _access(req, sub)
        if f["kind"] == "cover_letter" and not roles & {"author", "editor", "admin"}:
            raise HttpError(403, "Only the editor can see the cover letter.")
    path = os.path.join(UPLOAD_DIR, f["stored_name"])
    if not os.path.exists(path):
        raise HttpError(404, "File missing on disk.")
    with open(path, "rb") as fh:
        return ("file", fh.read(), MIME.get(os.path.splitext(f["file_name"])[1].lower(), "application/octet-stream"),
                f["file_name"])


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MIME = {".docx": DOCX_MIME, ".pdf": "application/pdf", ".zip": "application/zip", ".csv": "text/csv",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}
PUBLIC_KINDS = {"manuscript", "supplementary", "declarations", "title_page"}


def files_list(req, sub, roles=None):
    rows = D.latest_files(req.db, sub["id"])
    if roles is not None and not roles & {"author", "editor", "admin"}:
        rows = [r for r in rows if r["kind"] != "cover_letter"]
    if roles is None:
        rows = [r for r in rows if r["kind"] in PUBLIC_KINDS]
    return "".join(f'<li><a href="/files/{sub["id"]}/{r["id"]}">⬇ {e(D.DOCS[r["kind"]]["label"])}</a> '
                   f'<span class="muted">{e(r["file_name"])} · {max(1, r["size"] // 1024)} KB · round {r["round"]}</span></li>'
                   for r in rows)


def _access(req, sub):
    """Return the viewer's roles on a submission, or refuse access."""
    u = require_login(req)
    roles = set()
    if u["id"] in P.author_ids(req.db, sub):
        roles.add("author")
    if sub["editor_id"] == u["id"]:
        roles.add("editor")
    if u["is_admin"]:
        roles.add("admin")
    inv = req.db.execute("SELECT * FROM invitations WHERE submission_id=? AND reviewer_id=? ORDER BY id DESC",
                         (sub["id"], u["id"])).fetchone()
    if inv:
        roles.add("reviewer")
    if not roles:
        raise HttpError(403, "You do not have access to this submission.")
    return roles


@route("GET", r"/submission/(\d+)")
def submission_view(req, sid):
    db = req.db
    sub = P.get_submission(db, int(sid))
    roles = _access(req, sub)
    u = req.user
    is_ed = bool(roles & {"editor", "admin"})
    is_author = "author" in roles
    parts = []

    pub = f' · <a href="/paper/{sub["id"]}">Public page</a>' if sub["status"] == "published" else ""
    pdf = f' · <a href="/files/{sub["id"]}">PDF</a>' if sub["file_name"] else ""
    flist = files_list(req, sub, roles)
    editor = user_link(db, sub["editor_id"]) if sub["editor_id"] else "not assigned"
    parts.append(f"""<div class="card"><h1>{e(sub["title"])}</h1>
      <div>{status_pill(sub["status"])} <span class="muted">Round {sub["round"]} · {e(sub["field"])} ·
      Editor: {editor} · Your role: {e(", ".join(sorted(roles)))}{pub}{pdf}</span></div>
      <div class="muted">Authors: {authors_html(db, sub)}</div>
      <h3>Abstract</h3><p>{e(sub["abstract"])}</p>
      <div>{"".join(f'<span class="pill">{e(k)}</span>' for k in P.split_list(sub["keywords"]))}</div>
      {f'<h3>Documents</h3><ul class="plain">{flist}</ul>' if flist else ""}
      {f'<h3>Manuscript</h3><div style="white-space:pre-wrap">{e(sub["body"])}</div>' if sub["body"] and (is_ed or is_author or "reviewer" in roles) else ""}
      </div>""")

    # automatic check report
    if sub["triage_report"] and (is_author or is_ed):
        rows = "".join(f'<li class="{"ok" if c["ok"] else "bad"}">{"✔" if c["ok"] else "✘"} {e(c["check"])}</li>'
                       for c in json.loads(sub["triage_report"]))
        parts.append(f'<div class="card"><h2>Automatic editorial checks</h2><ul>{rows}</ul></div>')
    if sub["status"] == "triage_failed" and is_author:
        parts.append('<div class="card"><h2>Fix and resubmit</h2><p>Upload the corrected documents. Each is checked '
                     'as soon as you choose it.</p>' + templates_banner() +
                     documents_form("/submission/%d/fix" % sub["id"], button="Run checks again") + '</div>')

    # reviews
    reviews = db.execute("SELECT r.*, u.name AS rname FROM reviews r JOIN users u ON u.id=r.reviewer_id "
                         "WHERE submission_id=? ORDER BY round, r.id", (sub["id"],)).fetchall()
    decided_rounds = {d["round"] for d in db.execute("SELECT round FROM decisions WHERE submission_id=?", (sub["id"],))}
    rhtml = ""
    for r in reviews:
        if not (is_ed or (is_author and r["round"] in decided_rounds) or (u["id"] == r["reviewer_id"])):
            continue
        name = e(r["rname"]) if (is_ed or r["signed"] or u["id"] == r["reviewer_id"]) else "Anonymous reviewer"
        rate = ""
        if is_ed:
            rate = f' · editor rating {r["editor_rating"]}/5' if r["editor_rating"] else (
                f'<form method="post" action="/submission/{sub["id"]}/rate/{r["id"]}" class="inline"> · rate: '
                f'<select name="stars" style="width:auto;margin:0">{"".join(f"<option>{i}</option>" for i in range(5, 0, -1))}</select>'
                f' <button class="secondary">Rate (awards points)</button></form>')
        to_ed = f'<br><i>Confidential to editor:</i> {e(r["to_editor"])}' if is_ed and r["to_editor"] else ""
        rhtml += (f'<div class="review"><b>Round {r["round"]} · {name}</b> · {e(P.REC_LABEL[r["recommendation"]])} · '
                  f'O{r["originality"]}/R{r["rigor"]}/C{r["clarity"]}{rate}<br>{e(r["to_author"])}{to_ed}</div>')
    if rhtml:
        parts.append(f'<div class="card"><h2>Reviews</h2>{rhtml}</div>')

    # decisions
    decs = db.execute("SELECT * FROM decisions WHERE submission_id=? ORDER BY id", (sub["id"],)).fetchall()
    if decs and (is_author or is_ed):
        dh = "".join(f'<div class="review"><b>Round {d["round"]}: {e(P.REC_LABEL[d["decision"]])}</b>'
                     f'{" (automatic)" if d["automatic"] else ""} <span class="muted">{fmt_date(d["created_at"])}</span>'
                     f'<br>{e(d["letter"])}</div>' for d in decs)
        parts.append(f'<div class="card"><h2>Decisions</h2>{dh}</div>')

    # editor tools
    if is_ed:
        invs = db.execute("SELECT i.*, u.name FROM invitations i JOIN users u ON u.id=i.reviewer_id WHERE submission_id=?"
                          " ORDER BY round, i.id", (sub["id"],)).fetchall()
        ih = "".join(f'<tr><td>{i["round"]}</td><td>{e(i["name"])}</td><td>{e(i["status"])}</td><td>{i["match_score"]:.2f}</td>'
                     f'<td class="muted">due {fmt_date(i["due_at"] or i["respond_by"])}</td></tr>' for i in invs)
        tools = f'<div class="card"><h2>Reviewer invitations</h2><table><tr><th>Round</th><th>Reviewer</th>' \
                f'<th>Status</th><th>Match</th><th>Deadline</th></tr>{ih}</table>'
        if sub["status"] == "in_review":
            cands = P.match_reviewers(db, sub["id"])[:8]
            opts = "".join(f'<option value="{c["id"]}">{e(c["name"])} — match {s:.2f} ({e(", ".join(ov))})</option>'
                           for c, s, ov in cands)
            tools += (f'<h3>Invite another reviewer</h3><form method="post" action="/submission/{sub["id"]}/invite" class="row">'
                      f'<select name="reviewer_id">{opts or "<option value=>No eligible matches</option>"}</select>'
                      f'<div style="flex:0"><button>Invite</button></div></form>')
        tools += "</div>"
        parts.append(tools)
        if sub["status"] == "decision_pending":
            recs = [r["recommendation"] for r in P.round_reviews(db, sub["id"], sub["round"])]
            sug = P.suggest_decision(recs)
            opts = "".join(f'<option value="{k}" {"selected" if k == sug else ""}>{v}</option>' for k, v in P.REC_LABEL.items())
            parts.append(f"""<div class="card"><h2>Make a decision</h2>
              <p>Reviewer recommendations: {e(", ".join(P.REC_LABEL[r] for r in recs))}. Suggested: <b>{e(P.REC_LABEL[sug])}</b>.</p>
              <form method="post" action="/submission/{sub["id"]}/decide"><select name="decision">{opts}</select>
              <label>Letter to the author</label><textarea name="letter">Dear author, thank you for your submission. Please see the reviewers' comments below.</textarea>
              <button>Send decision</button></form>
              <p class="muted">Accept publishes the paper at once on the public feed.</p></div>""")

    # author revision
    if is_author and sub["status"] == "revision_requested" and sub["author_id"] == u["id"]:
        extra = ('<div class="docbox"><div class="dhead"><span class="dnum">✎</span><div><b>Response to reviewers</b> '
                 '<span class="req">Required</span><div class="muted">Explain how you addressed each comment.</div></div></div>'
                 '<textarea name="response" rows="6" required></textarea></div>')
        parts.append('<div class="card"><h2>Submit revised version</h2><p>Upload the revised manuscript (required) and, if '
                     'they changed, the title page, declarations or supplementary file. Unchanged documents are kept.</p>'
                     + documents_form("/submission/%d/revise" % sub["id"], D.REVISION_KINDS, {"manuscript"},
                                      "Submit revision", extra=extra) + '</div>')

    # timeline
    if is_author or is_ed:
        ev = db.execute("SELECT * FROM events WHERE submission_id=? ORDER BY id", (sub["id"],)).fetchall()
        th = "".join(f'<li><span class="muted">{e(x["created_at"][:16].replace("T", " "))}</span> {e(x["message"])}</li>'
                     for x in ev)
        parts.append(f'<div class="card"><h2>Timeline</h2><ul class="timeline">{th}</ul></div>')
    return layout(req, sub["title"], "".join(parts))


@route("POST", r"/submission/(\d+)/fix")
def fix(req, sid):
    u = require_login(req)
    files = uploaded(req, D.ORDER)
    ok, results, data = D.check_package(files, {"user_email": u["email"]})
    if not ok:
        bad = "; ".join(f'{D.DOCS[k]["label"]}: ' + ", ".join(f'{c["section"]} {c["msg"]}' for c in r["checks"] if not c["ok"])
                        for k, r in results.items() if not r["ok"])
        raise Redirect(f"/submission/{sid}", "Not resubmitted. " + bad)
    P.resubmit_after_triage(req.db, int(sid), u["id"], data)
    D.store_files(req.db, UPLOAD_DIR, int(sid), P.get_submission(req.db, int(sid))["round"], files, now(req.db))
    raise Redirect(f"/submission/{sid}", "Checks run again.")


@route("POST", r"/submission/(\d+)/revise")
def revise(req, sid):
    u = require_login(req)
    files = uploaded(req, D.REVISION_KINDS)
    ok, results, data = D.check_package(files, {"user_email": u["email"]}, D.REVISION_KINDS, {"manuscript"})
    if not ok:
        bad = "; ".join(f'{D.DOCS[k]["label"]}: ' + ", ".join(f'{c["section"]} {c["msg"]}' for c in r["checks"] if not c["ok"])
                        for k, r in results.items() if not r["ok"])
        raise Redirect(f"/submission/{sid}", "Revision not submitted. " + bad)
    data["response"] = req.form.get("response", "")
    P.submit_revision(req.db, int(sid), u["id"], data)
    D.store_files(req.db, UPLOAD_DIR, int(sid), P.get_submission(req.db, int(sid))["round"], files, now(req.db))
    raise Redirect(f"/submission/{sid}", "Revision submitted and sent back to reviewers.")


@route("POST", r"/submission/(\d+)/decide")
def decide(req, sid):
    u = require_login(req)
    P.make_decision(req.db, int(sid), u["id"], req.form.get("decision", ""), req.form.get("letter", ""))
    raise Redirect(f"/submission/{sid}", "Decision sent.")


@route("POST", r"/submission/(\d+)/invite")
def invite(req, sid):
    u = require_login(req)
    try:
        rid = int(req.form.get("reviewer_id", ""))
    except ValueError:
        raise Redirect(f"/submission/{sid}", "Pick a reviewer.")
    P.editor_invite(req.db, int(sid), u["id"], rid)
    raise Redirect(f"/submission/{sid}", "Reviewer invited.")


@route("POST", r"/submission/(\d+)/rate/(\d+)")
def rate(req, sid, rid):
    u = require_login(req)
    P.rate_review(req.db, int(rid), u["id"], req.form.get("stars", "0"))
    raise Redirect(f"/submission/{sid}", "Review rated. Points awarded to the reviewer.")


# --- reviewer workspace -------------------------------------------------------------------------------

@route("GET", "/reviews")
def reviews_page(req):
    u = require_login(req)
    db = req.db
    rows = db.execute("SELECT i.*, s.title, s.abstract, s.keywords FROM invitations i JOIN submissions s "
                      "ON s.id=i.submission_id WHERE reviewer_id=? ORDER BY i.id DESC", (u["id"],)).fetchall()
    out = ""
    for i in rows:
        actions = ""
        if i["status"] == "invited":
            actions = (f'<form method="post" action="/invitation/{i["id"]}/respond" class="inline">'
                       f'<button name="accept" value="1">Accept</button> <button name="accept" value="0" class="secondary">'
                       f'Decline</button></form> <span class="muted">respond by {fmt_date(i["respond_by"])}</span>')
        elif i["status"] == "accepted":
            actions = (f'<a class="btn" href="/invitation/{i["id"]}/review">Write review</a> '
                       f'<span class="muted">due {fmt_date(i["due_at"])}</span>')
        out += (f'<div class="card"><div class="paper-title"><a href="/submission/{i["submission_id"]}">{e(i["title"])}</a></div>'
                f'<div class="muted">Round {i["round"]} · status: <b>{e(i["status"])}</b> · match {i["match_score"]:.2f}</div>'
                f'<p>{e(i["abstract"][:400])}</p>{actions}</div>')
    return layout(req, "Reviews", f"""<h1>My review invitations</h1>
      <p class="muted">Each completed review earns {C.POINTS_REVIEW_COMPLETED} points, plus {C.POINTS_ON_TIME_BONUS} if on
      time, plus up to {5*C.POINTS_PER_QUALITY_STAR} for the editor's quality rating, plus {C.POINTS_PUBLISHED_REVIEW_SIGNED}
      if you sign it and the paper is published.</p>{out or '<div class="card muted">No invitations yet. Make sure your expertise keywords are filled in.</div>'}""")


@route("POST", r"/invitation/(\d+)/respond")
def respond(req, iid):
    u = require_login(req)
    accept = req.form.get("accept") == "1"
    P.respond_invitation(req.db, int(iid), u["id"], accept)
    if accept:
        raise Redirect(f"/invitation/{iid}/review", "Thanks for accepting!")
    raise Redirect("/reviews", "Invitation declined. Another reviewer will be invited automatically.")


@route("GET", r"/invitation/(\d+)/review")
def review_form(req, iid):
    u = require_login(req)
    inv = P._get_invitation(req.db, int(iid), u["id"])
    sub = P.get_submission(req.db, inv["submission_id"])
    scores = "".join(f'<div><label>{k.title()} (1-5)</label><select name="{k}">'
                     f'{"".join(f"<option>{i}</option>" for i in range(5, 0, -1))}</select></div>'
                     for k in ("originality", "rigor", "clarity"))
    recs = "".join(f'<option value="{k}">{v}</option>' for k, v in P.REC_LABEL.items())
    pdf = f'<p><a href="/files/{sub["id"]}">Download PDF</a></p>' if sub["file_name"] else ""
    flist = files_list(req, sub, {"reviewer"})
    pdf += f'<h3>Documents</h3><ul class="plain">{flist}</ul>' if flist else ""
    return layout(req, "Review", f"""<div class="card"><h1>Review: {e(sub["title"])}</h1>
      <div class="muted">Round {inv["round"]} · due {fmt_date(inv["due_at"])}</div>
      <h3>Abstract</h3><p>{e(sub["abstract"])}</p>{pdf}
      {f'<h3>Manuscript</h3><div style="white-space:pre-wrap">{e(sub["body"])}</div>' if sub["body"] else ""}
      <h3>Data availability</h3><p>{e(sub["data_statement"])}</p></div>
      <div class="card"><h2>Your review</h2><form method="post"><div class="row">{scores}</div>
      <label>Recommendation</label><select name="recommendation">{recs}</select>
      <label>Comments to the author (published if the paper is accepted)</label><textarea name="to_author" rows="8" required></textarea>
      <label>Confidential comments to the editor</label><textarea name="to_editor"></textarea>
      <label><input type="checkbox" name="signed" value="1"> Sign my review with my name (+{C.POINTS_PUBLISHED_REVIEW_SIGNED} points if published)</label><br><br>
      <button>Submit review</button></form></div>""")


@route("POST", r"/invitation/(\d+)/review")
def review_post(req, iid):
    u = require_login(req)
    P.submit_review(req.db, int(iid), u["id"], req.form)
    raise Redirect("/reviews", "Review submitted. Science Points added to your balance.")


# --- Science Points ---------------------------------------------------------------------------------------

@route("GET", "/points")
def points(req):
    u = require_login(req)
    db = req.db
    bal = P.balance(db, u["id"])
    ledger = db.execute("SELECT * FROM points_ledger WHERE user_id=? ORDER BY id DESC", (u["id"],)).fetchall()
    lh = "".join(f'<tr><td class="muted">{fmt_date(l["created_at"])}</td><td>{e(l["reason"])}</td>'
                 f'<td class="{"ok" if l["delta"] > 0 else "bad"}" style="text-align:right">{l["delta"]:+d}</td></tr>'
                 for l in ledger)
    offers = db.execute("SELECT o.*, a.name AS assoc FROM offers o JOIN associations a ON a.id=o.association_id "
                        "WHERE active=1 ORDER BY a.name, points_cost").fetchall()
    oh = "".join(f'<tr><td><b>{e(o["conference"])}</b><br><span class="muted">{e(o["assoc"])} · {e(o["description"])}</span></td>'
                 f'<td>{o["discount_pct"]}% off</td><td>{o["points_cost"]} pts</td><td>'
                 f'<form method="post" action="/redeem/{o["id"]}"><button {"disabled" if bal < o["points_cost"] else ""}>'
                 f'Redeem</button></form></td></tr>' for o in offers)
    vouchers = db.execute("SELECT r.*, o.conference, o.discount_pct FROM redemptions r JOIN offers o ON o.id=r.offer_id "
                          "WHERE user_id=? ORDER BY r.id DESC", (u["id"],)).fetchall()
    vh = "".join(f'<tr><td><code>{e(v["voucher_code"])}</code></td><td>{v["discount_pct"]}% off {e(v["conference"])}</td>'
                 f'<td class="muted">{fmt_date(v["created_at"])}</td></tr>' for v in vouchers)
    board = db.execute("SELECT u.id, u.name, SUM(CASE WHEN delta>0 THEN delta ELSE 0 END) AS earned FROM points_ledger l "
                       "JOIN users u ON u.id=l.user_id GROUP BY u.id ORDER BY earned DESC LIMIT 5").fetchall()
    bh = "".join(f'<tr><td><a href="/user/{b["id"]}">{e(b["name"])}</a></td><td>{b["earned"]} pts earned</td></tr>' for b in board)
    return layout(req, "Science Points", f"""
      <div class="row"><div class="card"><h2>Your balance</h2><div class="points">{bal} pts</div></div>
      <div class="card"><h2>Top reviewers</h2><table>{bh}</table></div></div>
      <div class="card"><h2>Redeem with partner associations</h2><table>{oh}</table>
      <p class="muted">Associations check a voucher at <a href="/verify">/verify</a>.</p></div>
      <div class="card"><h2>My vouchers</h2><table>{vh or "<tr><td class=muted>None yet.</td></tr>"}</table></div>
      <div class="card"><h2>Ledger</h2><table>{lh or "<tr><td class=muted>No points yet. Review a paper to earn some.</td></tr>"}</table></div>""")


@route("POST", r"/redeem/(\d+)")
def redeem(req, oid):
    u = require_login(req)
    code = P.redeem(req.db, u["id"], int(oid))
    raise Redirect("/points", f"Redeemed! Your voucher code is {code}.")


@route("GET", "/verify")
def verify(req):
    code = req.query.get("code", "")
    res = ""
    if code:
        v = P.verify_voucher(req.db, code)
        res = (f'<p class="ok">✔ Valid: {v["discount_pct"]}% off {e(v["conference"])} ({e(v["assoc"])}), issued to '
               f'{e(v["holder"])} on {fmt_date(v["created_at"])}.</p>') if v else '<p class="bad">✘ Unknown voucher code.</p>'
    return layout(req, "Verify voucher", f"""<div class="card" style="max-width:560px;margin:auto"><h1>Verify a voucher</h1>
      <p class="muted">For partner associations checking a Science Points voucher at registration.</p>
      <form><input type="text" name="code" value="{e(code)}" placeholder="OSJ-XXXXXX-XXXXXX"><button>Check</button></form>{res}</div>""")


# --- admin -----------------------------------------------------------------------------------------------

def require_admin(req):
    u = require_login(req)
    if not u["is_admin"]:
        raise HttpError(403, "Admins only.")
    return u


@route("GET", "/admin")
def admin(req):
    require_admin(req)
    db = req.db
    counts = db.execute("SELECT status, COUNT(*) AS n FROM submissions GROUP BY status").fetchall()
    ch = "".join(f"<tr><td>{status_pill(c['status'])}</td><td>{c['n']}</td></tr>" for c in counts)
    subs = db.execute("SELECT * FROM submissions ORDER BY id DESC").fetchall()
    sh = "".join(f'<tr><td>{s["id"]}</td><td><a href="/submission/{s["id"]}">{e(s["title"])}</a></td>'
                 f'<td>{status_pill(s["status"])}</td><td>{user_link(db, s["editor_id"]) if s["editor_id"] else "—"}</td></tr>'
                 for s in subs)
    return layout(req, "Admin", f"""<h1>Admin</h1>
      <div class="row"><div class="card"><h2>Simulated clock</h2>
      <p>Server time: {e(now(db)[:16].replace("T", " "))} UTC (offset +{clock_offset_days(db)} days).
      Jump ahead to test deadlines, then run the scheduler.</p>
      <form method="post" action="/admin/advance" class="row"><input type="number" name="days" value="4" min="1">
      <div style="flex:0"><button>Advance days</button></div></form>
      <form method="post" action="/admin/scheduler"><button class="secondary">Run deadline scheduler now</button></form></div>
      <div class="card"><h2>Pipeline</h2><table>{ch}</table></div></div>
      <div class="card"><h2>All submissions</h2><table>{sh}</table></div>""")


@route("POST", "/admin/advance")
def admin_advance(req):
    require_admin(req)
    days = max(1, int(req.form.get("days", "1") or 1))
    advance_clock(req.db, days)
    n = P.run_scheduler(req.db)
    raise Redirect("/admin", f"Clock advanced {days} days. Scheduler expired {n} invitation(s).")


@route("POST", "/admin/scheduler")
def admin_scheduler(req):
    require_admin(req)
    n = P.run_scheduler(req.db)
    raise Redirect("/admin", f"Scheduler expired {n} invitation(s).")


# --- small JSON API ---------------------------------------------------------------------------------------

@route("GET", "/api/papers")
def api_papers(req):
    rows = req.db.execute("SELECT id, title, abstract, keywords, field, doi, published_at FROM submissions "
                          "WHERE status='published' ORDER BY published_at DESC").fetchall()
    return ("json", [dict(r) for r in rows])


@route("GET", "/api/version")
def api_version(req):
    from . import __version__
    return ("json", {"app": "OpenScience", "version": __version__})


@route("POST", "/api/shutdown")
def api_shutdown(req):
    # Lets a newly started run.py stop this one. Local requests with the token from data/.server_token only.
    if req.h.client_address[0] not in ("127.0.0.1", "::1"):
        raise HttpError(403, "Local only.")
    token = req.h.headers.get("X-Shutdown-Token", "")
    if not SHUTDOWN_TOKEN or not secrets.compare_digest(token, SHUTDOWN_TOKEN):
        raise HttpError(403, "Bad token.")
    threading.Thread(target=req.h.server.shutdown, daemon=True).start()
    return ("json", {"stopping": True})


@route("GET", "/api/me")
def api_me(req):
    u = require_login(req)
    return ("json", {"id": u["id"], "name": u["name"], "points": P.balance(req.db, u["id"])})


# ---------------------------------------------------------------------------------------------
# Request handling
# ---------------------------------------------------------------------------------------------

FLASHES = {}  # session token -> pending flash message


class Request:
    def __init__(self, handler, db):
        self.h, self.db = handler, db
        url = urlparse(handler.path)
        self.path = url.path
        self.query = {k: v[0] for k, v in parse_qs(url.query).items()}
        self.form, self.files = {}, {}
        self.cookies = SimpleCookie(handler.headers.get("Cookie", ""))
        self.token = self.cookies["sid"].value if "sid" in self.cookies else None
        self.user = None
        self.set_cookie = None
        if self.token:
            self.user = db.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE token=?",
                                   (self.token,)).fetchone()
        self.flash = FLASHES.pop(self.token, None) if self.token else None

    def parse_body(self):
        length = int(self.h.headers.get("Content-Length") or 0)
        if length > 5 * C.MAX_UPLOAD_MB * 1024 * 1024:
            raise HttpError(413, "Upload too large.")
        raw = self.h.rfile.read(length) if length else b""
        ctype = self.h.headers.get("Content-Type", "")
        if ctype.startswith("multipart/form-data"):
            msg = BytesParser(policy=email_policy).parsebytes(
                b"Content-Type: " + ctype.encode() + b"\r\nMIME-Version: 1.0\r\n\r\n" + raw)
            for part in msg.iter_parts():
                name = part.get_param("name", header="content-disposition")
                if not name:
                    continue
                data = part.get_payload(decode=True) or b""
                if part.get_filename() is not None:
                    self.files[name] = (part.get_filename(), data)
                else:
                    self.form[name] = data.decode("utf-8", "replace")
        else:
            self.form = {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True).items()}

    def start_session(self, user_id):
        self.token = secrets.token_urlsafe(24)
        self.db.execute("INSERT INTO sessions(token, user_id, created_at) VALUES(?,?,?)", (self.token, user_id, now(self.db)))
        self.db.commit()
        self.set_cookie = f"sid={self.token}; Path=/; HttpOnly; SameSite=Lax"

    def end_session(self):
        if self.token:
            self.db.execute("DELETE FROM sessions WHERE token=?", (self.token,))
            self.db.commit()
        self.set_cookie = "sid=; Path=/; Max-Age=0"
        self.token = None


def make_handler(db):
    class Handler(BaseHTTPRequestHandler):
        from . import __version__
        server_version = f"OpenScience/{__version__}"

        def log_message(self, fmt, *args):
            print("  %s %s" % (self.command, self.path))

        def do_GET(self):
            self.dispatch("GET")

        def do_POST(self):
            self.dispatch("POST")

        def dispatch(self, method):
            with DB_LOCK:
                req = Request(self, db)
                try:
                    if method == "POST":
                        req.parse_body()
                    for m, rx, fn in ROUTES:
                        match = rx.match(req.path)
                        if m == method and match:
                            result = fn(req, *match.groups())
                            break
                    else:
                        raise HttpError(404, "Page not found.")
                    if isinstance(result, tuple) and result[0] == "json":
                        self.send(200, json.dumps(result[1], indent=2).encode(), "application/json", req)
                    elif isinstance(result, tuple) and result[0] == "file":
                        fname = result[3] if len(result) > 3 else None
                        self.send(200, result[1], result[2], req, filename=fname)
                    else:
                        self.send(200, result.encode(), "text/html; charset=utf-8", req)
                except Redirect as r:
                    if r.flash and req.token:
                        FLASHES[req.token] = r.flash
                    self.send(303, b"", "text/plain", req, location=r.location)
                except P.PipelineError as err:
                    db.rollback()
                    back = self.headers.get("Referer") or "/"
                    if req.token:
                        FLASHES[req.token] = str(err)
                        self.send(303, b"", "text/plain", req, location=urlparse(back).path or "/")
                    else:
                        self.send(400, layout(req, "Error", f'<div class="card bad">{e(err)}</div>').encode(),
                                  "text/html; charset=utf-8", req)
                except HttpError as err:
                    self.send(err.code, layout(req, "Error", f'<div class="card"><h1>{err.code}</h1>{e(err.message)}</div>')
                              .encode(), "text/html; charset=utf-8", req)
                except Exception:
                    db.rollback()
                    traceback.print_exc()
                    self.send(500, b"Internal error, see the server console.", "text/plain", req)

        def send(self, code, body, ctype, req, location=None, filename=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            if filename:
                safe = re.sub(r'[^\w.\- ]', "_", filename)
                self.send_header("Content-Disposition", f'attachment; filename="{safe}"')
            self.send_header("Content-Length", str(len(body)))
            if location:
                self.send_header("Location", location)
            if req.set_cookie:
                self.send_header("Set-Cookie", req.set_cookie)
            self.end_headers()
            self.wfile.write(body)

    return Handler


def serve(db, host=C.HOST, port=C.PORT):
    httpd = ThreadingHTTPServer((host, port), make_handler(db))
    return httpd
