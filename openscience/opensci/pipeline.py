"""The journal's workflow: submission -> triage -> editor -> reviewers -> decision -> publish.

Every function takes an open sqlite3 connection and commits its own changes, so the web
layer, the seed script and the tests all drive the exact same logic.
"""
import json
import re
import secrets
from datetime import timedelta

from . import config as C
from .db import hash_password, now, now_dt, parse_ts

RECOMMENDATIONS = ("accept", "minor", "major", "reject")
REC_LABEL = {"accept": "Accept", "minor": "Minor revision", "major": "Major revision", "reject": "Reject"}
STATUS_LABEL = {
    "triage_failed": "Returned by automatic checks",
    "in_review": "In peer review",
    "decision_pending": "Awaiting editor decision",
    "revision_requested": "Revision requested",
    "published": "Published",
    "rejected": "Rejected",
}


class PipelineError(Exception):
    """A rule of the workflow was broken; the message is safe to show to the user."""


# --- small helpers ---------------------------------------------------------------

def split_list(text):
    return [t.strip() for t in re.split(r"[,;\n]", text or "") if t.strip()]


def norm_keywords(text):
    return {k.lower() for k in split_list(text)}


def log(conn, submission_id, actor_id, kind, message):
    conn.execute("INSERT INTO events(submission_id, actor_id, kind, message, created_at) VALUES(?,?,?,?,?)",
                 (submission_id, actor_id, kind, message, now(conn)))


def notify(conn, user_id, message, link="/"):
    conn.execute("INSERT INTO notifications(user_id, message, link, created_at) VALUES(?,?,?,?)",
                 (user_id, message, link, now(conn)))


def award(conn, user_id, delta, reason, ref_type=None, ref_id=None):
    conn.execute("INSERT INTO points_ledger(user_id, delta, reason, ref_type, ref_id, created_at) "
                 "VALUES(?,?,?,?,?,?)", (user_id, delta, reason, ref_type, ref_id, now(conn)))
    if delta > 0:
        notify(conn, user_id, f"You earned {delta} Science Points: {reason}", "/points")


def balance(conn, user_id):
    return conn.execute("SELECT COALESCE(SUM(delta),0) FROM points_ledger WHERE user_id=?",
                        (user_id,)).fetchone()[0]


def get_submission(conn, sid):
    sub = conn.execute("SELECT * FROM submissions WHERE id=?", (sid,)).fetchone()
    if not sub:
        raise PipelineError("Submission not found.")
    return sub


def user_by_email(conn, email):
    return conn.execute("SELECT * FROM users WHERE lower(email)=lower(?)", (email.strip(),)).fetchone()


def create_user(conn, email, name, password, affiliation="", field="", expertise="", bio="",
                is_editor=False, is_admin=False, reviewer_opt_in=True):
    if user_by_email(conn, email):
        raise PipelineError("An account with that email already exists.")
    cur = conn.execute(
        "INSERT INTO users(email, name, affiliation, field, expertise, bio, pw_hash, is_editor, is_admin, "
        "reviewer_opt_in, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (email.strip(), name.strip(), affiliation.strip(), field.strip(), expertise.strip(), bio.strip(),
         hash_password(password), int(is_editor), int(is_admin), int(reviewer_opt_in), now(conn)))
    conn.commit()
    return cur.lastrowid


def author_ids(conn, sub):
    """The corresponding author plus any co-author who has an account."""
    ids = {sub["author_id"]}
    for email in split_list(sub["coauthors"]):
        u = user_by_email(conn, email)
        if u:
            ids.add(u["id"])
    return ids


# --- 1. submission + automatic triage ----------------------------------------------

FIELDS = ("title", "abstract", "keywords", "field", "body", "data_statement", "coi_statement", "coauthors",
          "author_list", "declarations")


def _similarity(a, b):
    wa = {w for w in re.findall(r"[a-z]{4,}", a.lower())}
    wb = {w for w in re.findall(r"[a-z]{4,}", b.lower())}
    return len(wa & wb) / len(wa | wb) if wa and wb else 0.0


def run_triage(conn, sub):
    """Automatic desk checks. Returns (passed, list of (ok, message))."""
    checks = []
    title_ok = len(sub["title"].strip()) >= C.MIN_TITLE_CHARS
    checks.append((title_ok, f"Title has at least {C.MIN_TITLE_CHARS} characters"))
    n_words = len(sub["abstract"].split())
    checks.append((C.MIN_ABSTRACT_WORDS <= n_words <= C.MAX_ABSTRACT_WORDS,
                   f"Abstract is {C.MIN_ABSTRACT_WORDS}-{C.MAX_ABSTRACT_WORDS} words (found {n_words})"))
    n_kw = len(norm_keywords(sub["keywords"]))
    checks.append((n_kw >= C.MIN_KEYWORDS, f"At least {C.MIN_KEYWORDS} keywords (found {n_kw})"))
    checks.append((bool(sub["field"].strip()), "A research field is selected"))
    checks.append((bool(sub["body"].strip()) or bool(sub["file_name"]), "Manuscript text or PDF is attached"))
    if C.REQUIRE_DATA_STATEMENT:
        checks.append((len(sub["data_statement"].strip()) >= 10, "Data availability statement is provided"))
    if C.REQUIRE_COI_STATEMENT:
        checks.append((len(sub["coi_statement"].strip()) >= 2, "Conflict of interest statement is provided"))
    worst, worst_title = 0.0, None
    for p in conn.execute("SELECT id, title, abstract FROM submissions WHERE status='published' AND id<>?",
                          (sub["id"],)):
        s = _similarity(sub["abstract"], p["abstract"])
        if s > worst:
            worst, worst_title = s, p["title"]
    msg = f"Abstract overlap with published work is below {int(C.SIMILARITY_FLAG_THRESHOLD*100)}%"
    if worst_title:
        msg += f" (highest {int(worst*100)}%: \"{worst_title}\")"
    checks.append((worst < C.SIMILARITY_FLAG_THRESHOLD, msg))
    return all(ok for ok, _ in checks), checks


def submit(conn, author_id, data, file_name=None):
    ts = now(conn)
    vals = {k: (data.get(k) or "").strip() for k in FIELDS}
    cur = conn.execute(
        "INSERT INTO submissions(title, abstract, keywords, field, body, data_statement, coi_statement, coauthors,"
        " author_list, declarations, file_name, author_id, status, created_at, updated_at)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (vals["title"], vals["abstract"], vals["keywords"], vals["field"], vals["body"], vals["data_statement"],
         vals["coi_statement"], vals["coauthors"], vals["author_list"], vals["declarations"], file_name, author_id,
         "triage_failed", ts, ts))
    sid = cur.lastrowid
    log(conn, sid, author_id, "submitted", "Manuscript submitted.")
    _triage_and_route(conn, sid)
    conn.commit()
    return sid


def resubmit_after_triage(conn, sid, author_id, data, file_name=None):
    sub = get_submission(conn, sid)
    if sub["author_id"] != author_id:
        raise PipelineError("Only the corresponding author can edit this submission.")
    if sub["status"] != "triage_failed":
        raise PipelineError("This submission already passed the automatic checks.")
    vals = {k: (data.get(k) or "").strip() for k in FIELDS}
    conn.execute(
        "UPDATE submissions SET title=?, abstract=?, keywords=?, field=?, body=?, data_statement=?, coi_statement=?,"
        " coauthors=?, author_list=?, declarations=?, file_name=COALESCE(?, file_name), updated_at=? WHERE id=?",
        (vals["title"], vals["abstract"], vals["keywords"], vals["field"], vals["body"], vals["data_statement"],
         vals["coi_statement"], vals["coauthors"], vals["author_list"], vals["declarations"], file_name, now(conn), sid))
    log(conn, sid, author_id, "resubmitted", "Manuscript corrected and resubmitted to the automatic checks.")
    _triage_and_route(conn, sid)
    conn.commit()


def _triage_and_route(conn, sid):
    sub = get_submission(conn, sid)
    passed, checks = run_triage(conn, sub)
    report = json.dumps([{"ok": ok, "check": m} for ok, m in checks])
    if not passed:
        conn.execute("UPDATE submissions SET status='triage_failed', triage_report=? WHERE id=?", (report, sid))
        failed = "; ".join(m for ok, m in checks if not ok)
        log(conn, sid, None, "triage_failed", f"Automatic checks failed: {failed}")
        notify(conn, sub["author_id"], f"\"{sub['title']}\" needs fixes before review: {failed}", f"/submission/{sid}")
        return
    conn.execute("UPDATE submissions SET status='in_review', triage_report=? WHERE id=?", (report, sid))
    log(conn, sid, None, "triage_passed", "All automatic checks passed.")
    _assign_editor(conn, sid)
    invite_reviewers(conn, sid, C.REVIEWERS_TO_INVITE, commit=False)


# --- 2. editor + reviewer matching -------------------------------------------------

def _assign_editor(conn, sid):
    sub = get_submission(conn, sid)
    excluded = author_ids(conn, sub)
    editors = conn.execute(
        "SELECT u.*, (SELECT COUNT(*) FROM submissions s WHERE s.editor_id=u.id AND s.status IN "
        "('in_review','decision_pending','revision_requested')) AS load FROM users u WHERE is_editor=1").fetchall()
    editors = [e for e in editors if e["id"] not in excluded]
    if not editors:
        log(conn, sid, None, "no_editor", "No editor available. An admin must assign one.")
        return None
    # same field first, then lowest workload
    editors.sort(key=lambda e: (e["field"].lower() != sub["field"].lower(), e["load"], e["id"]))
    ed = editors[0]
    conn.execute("UPDATE submissions SET editor_id=? WHERE id=?", (ed["id"], sid))
    log(conn, sid, None, "editor_assigned", f"Handling editor assigned automatically: {ed['name']}.")
    notify(conn, ed["id"], f"You are handling editor for \"{sub['title']}\".", f"/submission/{sid}")
    return ed["id"]


def match_reviewers(conn, sid):
    """Rank eligible reviewers for a submission. Returns list of (user_row, score, reasons)."""
    sub = get_submission(conn, sid)
    kws = norm_keywords(sub["keywords"])
    excluded = author_ids(conn, sub)
    if sub["editor_id"]:
        excluded.add(sub["editor_id"])
    author_affils = {r["affiliation"].strip().lower() for r in conn.execute(
        f"SELECT affiliation FROM users WHERE id IN ({','.join('?'*len(excluded))})", tuple(excluded))
        if r["affiliation"].strip()} if excluded else set()
    already = {r["reviewer_id"] for r in conn.execute(
        "SELECT reviewer_id FROM invitations WHERE submission_id=? AND round=?", (sid, sub["round"]))}
    declined_before = {r["reviewer_id"] for r in conn.execute(
        "SELECT reviewer_id FROM invitations WHERE submission_id=? AND status IN ('declined','expired')", (sid,))}
    out = []
    for u in conn.execute("SELECT * FROM users WHERE reviewer_opt_in=1"):
        if u["id"] in excluded or u["id"] in already or u["id"] in declined_before:
            continue
        if u["affiliation"].strip().lower() in author_affils:
            continue  # conflict of interest: same institution as an author
        active = conn.execute("SELECT COUNT(*) FROM invitations WHERE reviewer_id=? AND status IN "
                              "('invited','accepted')", (u["id"],)).fetchone()[0]
        if active >= C.MAX_ACTIVE_REVIEWS_PER_REVIEWER:
            continue
        overlap = kws & norm_keywords(u["expertise"])
        score = len(overlap) / max(len(kws), 1)
        if u["field"].lower() == sub["field"].lower():
            score += 0.25
        if not overlap and u["field"].lower() != sub["field"].lower():
            continue
        out.append((u, round(score, 3), sorted(overlap)))
    out.sort(key=lambda t: (-t[1], t[0]["id"]))
    return out


def _round_invites(conn, sid, rnd):
    return conn.execute("SELECT * FROM invitations WHERE submission_id=? AND round=?", (sid, rnd)).fetchall()


def _create_invitation(conn, sub, reviewer, score, actor_id=None):
    t = now_dt(conn)
    cur = conn.execute(
        "INSERT INTO invitations(submission_id, reviewer_id, round, status, match_score, invited_at, respond_by)"
        " VALUES(?,?,?,?,?,?,?)",
        (sub["id"], reviewer["id"], sub["round"], "invited", score, t.isoformat(),
         (t + timedelta(days=C.INVITE_RESPONSE_DAYS)).isoformat()))
    log(conn, sub["id"], actor_id, "reviewer_invited",
        f"Reviewer invited: {reviewer['name']} (match {score:.2f}, round {sub['round']}).")
    notify(conn, reviewer["id"], f"Review invitation: \"{sub['title']}\". Please respond within "
           f"{C.INVITE_RESPONSE_DAYS} days.", "/reviews")
    return cur.lastrowid


def invite_reviewers(conn, sid, n, commit=True):
    sub = get_submission(conn, sid)
    ranked = match_reviewers(conn, sid)[:n]
    for u, score, _ in ranked:
        _create_invitation(conn, sub, u, score)
    if len(ranked) < n:
        log(conn, sid, None, "reviewer_shortage",
            f"Only {len(ranked)} of {n} reviewers could be matched automatically.")
        if sub["editor_id"]:
            notify(conn, sub["editor_id"], f"Not enough matching reviewers for \"{sub['title']}\". "
                   "Please invite someone manually.", f"/submission/{sid}")
    if commit:
        conn.commit()
    return len(ranked)


def editor_invite(conn, sid, editor_id, reviewer_id):
    sub = get_submission(conn, sid)
    _require_editor(conn, sub, editor_id)
    if sub["status"] != "in_review":
        raise PipelineError("Reviewers can only be invited while the paper is in review.")
    if reviewer_id in author_ids(conn, sub):
        raise PipelineError("Authors cannot review their own paper.")
    if any(i["reviewer_id"] == reviewer_id for i in _round_invites(conn, sid, sub["round"])):
        raise PipelineError("That person was already invited this round.")
    u = conn.execute("SELECT * FROM users WHERE id=?", (reviewer_id,)).fetchone()
    if not u:
        raise PipelineError("User not found.")
    _create_invitation(conn, sub, u, 0.0, actor_id=editor_id)
    conn.commit()


def _top_up(conn, sid):
    """Keep enough live invitations so the round can still reach the review quota."""
    sub = get_submission(conn, sid)
    if sub["status"] != "in_review":
        return
    live = [i for i in _round_invites(conn, sid, sub["round"]) if i["status"] in ("invited", "accepted", "completed")]
    short = C.REVIEWS_REQUIRED - len(live)
    if short > 0:
        invite_reviewers(conn, sid, short, commit=False)


# --- 3. peer review -----------------------------------------------------------------

def _get_invitation(conn, inv_id, reviewer_id):
    inv = conn.execute("SELECT * FROM invitations WHERE id=?", (inv_id,)).fetchone()
    if not inv or inv["reviewer_id"] != reviewer_id:
        raise PipelineError("Invitation not found.")
    return inv


def respond_invitation(conn, inv_id, reviewer_id, accept):
    inv = _get_invitation(conn, inv_id, reviewer_id)
    if inv["status"] != "invited":
        raise PipelineError(f"This invitation is already {inv['status']}.")
    sub = get_submission(conn, inv["submission_id"])
    t = now_dt(conn)
    reviewer = conn.execute("SELECT name FROM users WHERE id=?", (reviewer_id,)).fetchone()["name"]
    if accept:
        due = (t + timedelta(days=C.REVIEW_DEADLINE_DAYS)).isoformat()
        conn.execute("UPDATE invitations SET status='accepted', responded_at=?, due_at=? WHERE id=?",
                     (t.isoformat(), due, inv_id))
        log(conn, sub["id"], reviewer_id, "invitation_accepted", f"{reviewer} agreed to review.")
    else:
        conn.execute("UPDATE invitations SET status='declined', responded_at=? WHERE id=?", (t.isoformat(), inv_id))
        log(conn, sub["id"], reviewer_id, "invitation_declined", f"{reviewer} declined to review.")
        _top_up(conn, sub["id"])
    conn.commit()


def submit_review(conn, inv_id, reviewer_id, data):
    inv = _get_invitation(conn, inv_id, reviewer_id)
    if inv["status"] != "accepted":
        raise PipelineError("You can only submit a review for an invitation you accepted.")
    sub = get_submission(conn, inv["submission_id"])
    if sub["round"] != inv["round"] or sub["status"] not in ("in_review", "decision_pending"):
        raise PipelineError("This review round is closed.")
    rec = data.get("recommendation", "")
    if rec not in RECOMMENDATIONS:
        raise PipelineError("Choose a recommendation.")
    scores = {}
    for k in ("originality", "rigor", "clarity"):
        try:
            scores[k] = int(data.get(k, ""))
        except ValueError:
            raise PipelineError(f"Score for {k} must be 1-5.")
        if not 1 <= scores[k] <= 5:
            raise PipelineError(f"Score for {k} must be 1-5.")
    to_author = (data.get("to_author") or "").strip()
    if len(to_author) < 20:
        raise PipelineError("Comments to the author must be at least 20 characters.")
    t = now_dt(conn)
    cur = conn.execute(
        "INSERT INTO reviews(invitation_id, submission_id, reviewer_id, round, recommendation, originality, rigor,"
        " clarity, to_author, to_editor, signed, submitted_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (inv_id, sub["id"], reviewer_id, inv["round"], rec, scores["originality"], scores["rigor"],
         scores["clarity"], to_author, (data.get("to_editor") or "").strip(), int(bool(data.get("signed"))),
         t.isoformat()))
    rid = cur.lastrowid
    conn.execute("UPDATE invitations SET status='completed' WHERE id=?", (inv_id,))
    log(conn, sub["id"], reviewer_id, "review_submitted", f"Review submitted (round {inv['round']}).")
    award(conn, reviewer_id, C.POINTS_REVIEW_COMPLETED, f"Review of \"{sub['title']}\"", "review", rid)
    if t <= parse_ts(inv["due_at"]):
        award(conn, reviewer_id, C.POINTS_ON_TIME_BONUS, "On-time review bonus", "review", rid)
    _check_round_complete(conn, sub["id"])
    conn.commit()
    return rid


def suggest_decision(recs):
    if not recs:
        return None
    score = {"accept": 3, "minor": 2, "major": 1, "reject": 0}
    mean = sum(score[r] for r in recs) / len(recs)
    if mean >= 2.75:
        return "accept"
    if mean >= 1.75:
        return "minor"
    if mean >= 0.75:
        return "major"
    return "reject"


def round_reviews(conn, sid, rnd):
    return conn.execute("SELECT r.*, u.name AS reviewer_name FROM reviews r JOIN users u ON u.id=r.reviewer_id "
                        "WHERE submission_id=? AND round=? ORDER BY r.id", (sid, rnd)).fetchall()


def _check_round_complete(conn, sid):
    sub = get_submission(conn, sid)
    if sub["status"] != "in_review":
        return
    reviews = round_reviews(conn, sid, sub["round"])
    if len(reviews) < C.REVIEWS_REQUIRED:
        return
    # enough reviews: withdraw invitations nobody has accepted yet
    for inv in _round_invites(conn, sid, sub["round"]):
        if inv["status"] == "invited":
            conn.execute("UPDATE invitations SET status='cancelled' WHERE id=?", (inv["id"],))
            notify(conn, inv["reviewer_id"], f"Invitation for \"{sub['title']}\" withdrawn: enough reviews "
                   "were received. Thank you!", "/reviews")
    conn.execute("UPDATE submissions SET status='decision_pending', updated_at=? WHERE id=?", (now(conn), sid))
    recs = [r["recommendation"] for r in reviews]
    sug = suggest_decision(recs)
    log(conn, sid, None, "ready_for_decision",
        f"{len(reviews)} reviews received ({', '.join(REC_LABEL[r] for r in recs)}). Suggested: {REC_LABEL[sug]}.")
    if C.AUTO_DECIDE_WHEN_UNANIMOUS and len(set(recs)) == 1 and recs[0] in ("accept", "reject"):
        _apply_decision(conn, sid, None, recs[0], "Decision made automatically: reviewers were unanimous.",
                        automatic=True)
        return
    if sub["editor_id"]:
        notify(conn, sub["editor_id"], f"\"{sub['title']}\" is ready for your decision "
               f"(suggested: {REC_LABEL[sug]}).", f"/submission/{sid}")


# --- 4. decisions, revisions and publishing ---------------------------------------------

def _require_editor(conn, sub, user_id):
    u = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    if not u or not (sub["editor_id"] == user_id or u["is_admin"]):
        raise PipelineError("Only the handling editor can do this.")


def make_decision(conn, sid, editor_id, decision, letter=""):
    sub = get_submission(conn, sid)
    _require_editor(conn, sub, editor_id)
    if sub["status"] != "decision_pending":
        raise PipelineError("This submission is not waiting for a decision.")
    if decision not in RECOMMENDATIONS:
        raise PipelineError("Unknown decision.")
    _apply_decision(conn, sid, editor_id, decision, letter.strip())
    award(conn, editor_id, C.POINTS_EDITOR_DECISION, f"Editorial decision on \"{sub['title']}\"", "submission", sid)
    conn.commit()


def _apply_decision(conn, sid, editor_id, decision, letter, automatic=False):
    sub = get_submission(conn, sid)
    t = now(conn)
    conn.execute("INSERT INTO decisions(submission_id, round, editor_id, decision, letter, automatic, created_at)"
                 " VALUES(?,?,?,?,?,?,?)", (sid, sub["round"], editor_id, decision, letter, int(automatic), t))
    for inv in _round_invites(conn, sid, sub["round"]):
        if inv["status"] in ("invited", "accepted"):
            conn.execute("UPDATE invitations SET status='cancelled' WHERE id=?", (inv["id"],))
    log(conn, sid, editor_id, "decision", f"Decision (round {sub['round']}): {REC_LABEL[decision]}.")
    if decision == "accept":
        _publish(conn, sid)
    elif decision == "reject":
        conn.execute("UPDATE submissions SET status='rejected', updated_at=? WHERE id=?", (t, sid))
        notify(conn, sub["author_id"], f"Decision on \"{sub['title']}\": Reject.", f"/submission/{sid}")
    else:
        conn.execute("UPDATE submissions SET status='revision_requested', updated_at=? WHERE id=?", (t, sid))
        notify(conn, sub["author_id"], f"Decision on \"{sub['title']}\": {REC_LABEL[decision]}. "
               "Please upload a revised version.", f"/submission/{sid}")


def submit_revision(conn, sid, author_id, data, file_name=None):
    sub = get_submission(conn, sid)
    if sub["author_id"] != author_id:
        raise PipelineError("Only the corresponding author can revise this submission.")
    if sub["status"] != "revision_requested":
        raise PipelineError("No revision was requested.")
    response = (data.get("response") or "").strip()
    if len(response) < 20:
        raise PipelineError("Please write a response to the reviewers (at least 20 characters).")
    prev_round = sub["round"]
    new_round = prev_round + 1
    upd = {k: (data.get(k) or "").strip() for k in FIELDS if (data.get(k) or "").strip()}
    sets = "".join(f"{k}=?, " for k in upd)
    conn.execute(f"UPDATE submissions SET {sets}file_name=COALESCE(?, file_name), round=?, status='in_review', "
                 "updated_at=? WHERE id=?", (*upd.values(), file_name, new_round, now(conn), sid))
    log(conn, sid, author_id, "revision_submitted", f"Revised version submitted (round {new_round}). "
        f"Response to reviewers: {response}")
    sub = get_submission(conn, sid)
    # invite back the reviewers who completed the previous round, then top up with new matches
    previous = conn.execute("SELECT u.* FROM reviews r JOIN users u ON u.id=r.reviewer_id WHERE r.submission_id=? "
                            "AND r.round=?", (sid, prev_round)).fetchall()
    for u in previous:
        _create_invitation(conn, sub, u, 1.0)
    if len(previous) < C.REVIEWS_REQUIRED:
        invite_reviewers(conn, sid, C.REVIEWS_REQUIRED - len(previous), commit=False)
    if sub["editor_id"]:
        notify(conn, sub["editor_id"], f"Revised version of \"{sub['title']}\" received.", f"/submission/{sid}")
    conn.commit()


def _publish(conn, sid):
    sub = get_submission(conn, sid)
    t = now_dt(conn)
    year = t.year
    n = conn.execute("SELECT COUNT(*) FROM submissions WHERE status='published'").fetchone()[0] + 1
    doi = f"10.99999/osj.{year}.{n:04d}"   # placeholder prefix: a real DOI needs a Crossref/DataCite membership
    conn.execute("UPDATE submissions SET status='published', doi=?, published_at=?, updated_at=? WHERE id=?",
                 (doi, t.isoformat(), t.isoformat(), sid))
    log(conn, sid, None, "published", f"Published open access as {doi}.")
    for uid in author_ids(conn, sub):
        notify(conn, uid, f"\"{sub['title']}\" is published! DOI {doi}", f"/paper/{sid}")
    for f in conn.execute("SELECT follower_id FROM follows WHERE followee_id=?", (sub["author_id"],)):
        notify(conn, f["follower_id"], f"New paper from someone you follow: \"{sub['title']}\"", f"/paper/{sid}")
    for r in conn.execute("SELECT * FROM reviews WHERE submission_id=? AND signed=1", (sid,)):
        award(conn, r["reviewer_id"], C.POINTS_PUBLISHED_REVIEW_SIGNED,
              f"Signed open review published with \"{sub['title']}\"", "review", r["id"])


def rate_review(conn, review_id, editor_id, stars):
    r = conn.execute("SELECT * FROM reviews WHERE id=?", (review_id,)).fetchone()
    if not r:
        raise PipelineError("Review not found.")
    sub = get_submission(conn, r["submission_id"])
    _require_editor(conn, sub, editor_id)
    if r["editor_rating"] is not None:
        raise PipelineError("This review was already rated.")
    stars = int(stars)
    if not 1 <= stars <= 5:
        raise PipelineError("Rating must be 1-5 stars.")
    conn.execute("UPDATE reviews SET editor_rating=? WHERE id=?", (stars, review_id))
    award(conn, r["reviewer_id"], stars * C.POINTS_PER_QUALITY_STAR, f"Editor rated your review {stars}/5",
          "review", review_id)
    conn.commit()


# --- 5. scheduler: deadlines ------------------------------------------------------------

def run_scheduler(conn):
    """Expire unanswered invitations and overdue reviews, then invite replacements."""
    t = now_dt(conn)
    touched = set()
    expired = 0
    for inv in conn.execute("SELECT * FROM invitations WHERE status IN ('invited','accepted')").fetchall():
        late_answer = inv["status"] == "invited" and t > parse_ts(inv["respond_by"])
        late_review = inv["status"] == "accepted" and inv["due_at"] and t > parse_ts(inv["due_at"]) + timedelta(days=7)
        if late_answer or late_review:
            conn.execute("UPDATE invitations SET status='expired' WHERE id=?", (inv["id"],))
            why = "no answer" if late_answer else "review more than 7 days overdue"
            log(conn, inv["submission_id"], None, "invitation_expired", f"Invitation expired ({why}).")
            notify(conn, inv["reviewer_id"], "A review invitation expired.", "/reviews")
            touched.add(inv["submission_id"])
            expired += 1
    for sid in touched:
        _top_up(conn, sid)
    conn.commit()
    return expired


# --- 6. Science Points marketplace -----------------------------------------------------------

def redeem(conn, user_id, offer_id):
    offer = conn.execute("SELECT o.*, a.name AS assoc FROM offers o JOIN associations a ON a.id=o.association_id "
                         "WHERE o.id=? AND o.active=1", (offer_id,)).fetchone()
    if not offer:
        raise PipelineError("Offer not available.")
    if balance(conn, user_id) < offer["points_cost"]:
        raise PipelineError("Not enough Science Points for this offer.")
    code = "OSJ-" + secrets.token_hex(3).upper() + "-" + secrets.token_hex(3).upper()
    cur = conn.execute("INSERT INTO redemptions(user_id, offer_id, voucher_code, points, created_at) VALUES(?,?,?,?,?)",
                       (user_id, offer_id, code, offer["points_cost"], now(conn)))
    award(conn, user_id, -offer["points_cost"], f"Redeemed: {offer['discount_pct']}% off {offer['conference']}",
          "redemption", cur.lastrowid)
    notify(conn, user_id, f"Voucher {code}: {offer['discount_pct']}% off {offer['conference']} "
           f"({offer['assoc']}).", "/points")
    conn.commit()
    return code


def verify_voucher(conn, code):
    return conn.execute("SELECT r.*, o.conference, o.discount_pct, a.name AS assoc, u.name AS holder "
                        "FROM redemptions r JOIN offers o ON o.id=r.offer_id JOIN associations a "
                        "ON a.id=o.association_id JOIN users u ON u.id=r.user_id WHERE voucher_code=?",
                        (code.strip().upper(),)).fetchone()


# --- 7. social layer ----------------------------------------------------------------------------

def toggle_like(conn, user_id, sid):
    if conn.execute("SELECT 1 FROM likes WHERE user_id=? AND submission_id=?", (user_id, sid)).fetchone():
        conn.execute("DELETE FROM likes WHERE user_id=? AND submission_id=?", (user_id, sid))
    else:
        if get_submission(conn, sid)["status"] != "published":
            raise PipelineError("Only published papers can be liked.")
        conn.execute("INSERT INTO likes(user_id, submission_id) VALUES(?,?)", (user_id, sid))
    conn.commit()


def add_comment(conn, user_id, sid, body):
    body = body.strip()
    if not body:
        raise PipelineError("Comment is empty.")
    sub = get_submission(conn, sid)
    if sub["status"] != "published":
        raise PipelineError("Only published papers can be discussed.")
    conn.execute("INSERT INTO comments(submission_id, user_id, body, created_at) VALUES(?,?,?,?)",
                 (sid, user_id, body, now(conn)))
    if sub["author_id"] != user_id:
        notify(conn, sub["author_id"], f"New comment on \"{sub['title']}\".", f"/paper/{sid}")
    conn.commit()


def toggle_follow(conn, follower_id, followee_id):
    if follower_id == followee_id:
        raise PipelineError("You cannot follow yourself.")
    if conn.execute("SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?", (follower_id, followee_id)).fetchone():
        conn.execute("DELETE FROM follows WHERE follower_id=? AND followee_id=?", (follower_id, followee_id))
    else:
        conn.execute("INSERT INTO follows(follower_id, followee_id) VALUES(?,?)", (follower_id, followee_id))
        notify(conn, followee_id, "You have a new follower.", f"/user/{follower_id}")
    conn.commit()


# --- 8. posts: short updates in the social feed ------------------------------------------------

MAX_POST_CHARS = 1000


def create_post(conn, user_id, body, submission_id=None):
    body = (body or "").strip()
    if submission_id:
        if get_submission(conn, submission_id)["status"] != "published":
            raise PipelineError("Only published papers can be shared.")
    elif not body:
        raise PipelineError("Write something first.")
    if len(body) > MAX_POST_CHARS:
        raise PipelineError(f"Posts are limited to {MAX_POST_CHARS} characters.")
    pid = conn.execute("INSERT INTO posts(user_id, body, submission_id, created_at) VALUES(?,?,?,?)",
                       (user_id, body, submission_id, now(conn))).lastrowid
    if submission_id:
        sub = get_submission(conn, submission_id)
        if sub["author_id"] != user_id:
            notify(conn, sub["author_id"], f"Your paper \"{sub['title']}\" was shared.", "/")
    conn.commit()
    return pid


def get_post(conn, pid):
    p = conn.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
    if not p:
        raise PipelineError("Post not found.")
    return p


def toggle_post_like(conn, user_id, pid):
    p = get_post(conn, pid)
    if conn.execute("SELECT 1 FROM post_likes WHERE user_id=? AND post_id=?", (user_id, pid)).fetchone():
        conn.execute("DELETE FROM post_likes WHERE user_id=? AND post_id=?", (user_id, pid))
    else:
        conn.execute("INSERT INTO post_likes(user_id, post_id) VALUES(?,?)", (user_id, pid))
        if p["user_id"] != user_id:
            notify(conn, p["user_id"], "Someone liked your post.", "/")
    conn.commit()


def add_post_comment(conn, user_id, pid, body):
    body = (body or "").strip()
    if not body:
        raise PipelineError("Comment is empty.")
    p = get_post(conn, pid)
    conn.execute("INSERT INTO post_comments(post_id, user_id, body, created_at) VALUES(?,?,?,?)",
                 (pid, user_id, body, now(conn)))
    if p["user_id"] != user_id:
        notify(conn, p["user_id"], "New reply to your post.", "/")
    conn.commit()


def delete_post(conn, user_id, pid):
    p = get_post(conn, pid)
    u = conn.execute("SELECT is_admin FROM users WHERE id=?", (user_id,)).fetchone()
    if p["user_id"] != user_id and not (u and u["is_admin"]):
        raise PipelineError("You can only delete your own posts.")
    conn.execute("DELETE FROM post_likes WHERE post_id=?", (pid,))
    conn.execute("DELETE FROM post_comments WHERE post_id=?", (pid,))
    conn.execute("DELETE FROM posts WHERE id=?", (pid,))
    conn.commit()
