"""End-to-end tests of the journal pipeline and the web server.

    python -m unittest discover -s tests -v
"""
import http.cookiejar
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from opensci import config as C  # noqa: E402
from opensci import documents as D  # noqa: E402
from opensci import pipeline as P  # noqa: E402
from opensci.db import advance_clock, connect  # noqa: E402
from opensci.seed import ABSTRACT_IN_REVIEW, SHOWCASE_PAPERS, seed  # noqa: E402

GOOD = {
    "title": "EMG fatigue markers in repeated reflex testing",
    "abstract": ("Muscle fatigue changes surface electromyography in ways that may confound reflex testing. " * 6).strip(),
    "keywords": "emg, reflexes, motor control, fatigue",
    "field": "Biology",
    "body": "Methods and results (test manuscript).",
    "data_statement": "Data on OSF (test link).",
    "coi_statement": "None.",
}
REVIEW = {"recommendation": "minor", "originality": "4", "rigor": "4", "clarity": "3",
          "to_author": "Solid work, please add an analysis of the fatigue time course."}


def uid(conn, prefix):
    return conn.execute("SELECT id FROM users WHERE email=?", (prefix + "@opensci.local",)).fetchone()["id"]


def invites(conn, sid, status=None):
    q = "SELECT * FROM invitations WHERE submission_id=?" + (" AND status=?" if status else "")
    return conn.execute(q, (sid, status) if status else (sid,)).fetchall()


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.assertTrue(seed(self.db))

    def test_seed_state(self):
        pub = self.db.execute("SELECT * FROM submissions WHERE status='published' ORDER BY id").fetchall()
        self.assertEqual(len(pub), 1 + len(SHOWCASE_PAPERS))   # the pipeline paper plus the showcase papers
        self.assertTrue(pub[0]["doi"].startswith("10.99999/osj."))
        waiting = self.db.execute("SELECT * FROM submissions WHERE status='in_review'").fetchone()
        self.assertEqual(len(invites(self.db, waiting["id"], "invited")), C.REVIEWERS_TO_INVITE)
        self.assertEqual(waiting["editor_id"], uid(self.db, "editor.bio"))
        # seeded reviewers earned points: 20 + 10 on time + 5 stars*3 + 5 signed
        self.assertEqual(P.balance(self.db, uid(self.db, "rita")), 20 + 10 + 15 + 5)

    def test_triage_fail_then_fix(self):
        bad = dict(GOOD, abstract="Too short.", keywords="emg", data_statement="")
        sid = P.submit(self.db, uid(self.db, "bob"), bad)
        sub = P.get_submission(self.db, sid)
        self.assertEqual(sub["status"], "triage_failed")
        self.assertIsNone(sub["editor_id"])
        self.assertEqual(invites(self.db, sid), [])
        P.resubmit_after_triage(self.db, sid, uid(self.db, "bob"), GOOD)
        self.assertEqual(P.get_submission(self.db, sid)["status"], "in_review")

    def test_similarity_check_blocks_duplicates(self):
        pub = self.db.execute("SELECT * FROM submissions WHERE status='published' ORDER BY id").fetchone()
        dup = dict(GOOD, abstract=pub["abstract"], field="Engineering", keywords="gait, knee, opensim")
        sid = P.submit(self.db, uid(self.db, "bob"), dup)
        self.assertEqual(P.get_submission(self.db, sid)["status"], "triage_failed")

    def test_conflict_of_interest_and_editor_choice(self):
        sid = P.submit(self.db, uid(self.db, "bob"), GOOD)   # Bob is at University of Lisbon
        sub = P.get_submission(self.db, sid)
        self.assertEqual(sub["editor_id"], uid(self.db, "editor.neuro"))
        invited = {i["reviewer_id"] for i in invites(self.db, sid)}
        self.assertNotIn(uid(self.db, "uma"), invited)       # same institution -> excluded
        self.assertNotIn(uid(self.db, "bob"), invited)
        self.assertIn(uid(self.db, "victor"), invited)

    def test_full_pipeline_with_revision(self):
        db = self.db
        bob = uid(db, "bob")
        sid = P.submit(db, bob, GOOD)
        ed = P.get_submission(db, sid)["editor_id"]
        first = invites(db, sid, "invited")
        # one reviewer declines -> automatic top-up keeps the round alive
        P.respond_invitation(db, first[0]["id"], first[0]["reviewer_id"], False)
        live = [i for i in invites(db, sid) if i["status"] in ("invited", "accepted")]
        self.assertGreaterEqual(len(live), C.REVIEWS_REQUIRED)
        # the rest accept and review
        done = 0
        for inv in invites(db, sid, "invited"):
            if P.get_submission(db, sid)["status"] != "in_review":
                break
            before = P.balance(db, inv["reviewer_id"])
            P.respond_invitation(db, inv["id"], inv["reviewer_id"], True)
            P.submit_review(db, inv["id"], inv["reviewer_id"], REVIEW)
            self.assertEqual(P.balance(db, inv["reviewer_id"]) - before,
                             C.POINTS_REVIEW_COMPLETED + C.POINTS_ON_TIME_BONUS)
            done += 1
        self.assertEqual(done, C.REVIEWS_REQUIRED)
        self.assertEqual(P.get_submission(db, sid)["status"], "decision_pending")
        with self.assertRaises(P.PipelineError):
            P.make_decision(db, sid, bob, "accept")           # authors cannot decide
        P.make_decision(db, sid, ed, "minor", "Please revise.")
        self.assertEqual(P.get_submission(db, sid)["status"], "revision_requested")
        # rate a review
        rid = db.execute("SELECT id, reviewer_id FROM reviews WHERE submission_id=?", (sid,)).fetchone()
        before = P.balance(db, rid["reviewer_id"])
        P.rate_review(db, rid["id"], ed, 4)
        self.assertEqual(P.balance(db, rid["reviewer_id"]) - before, 4 * C.POINTS_PER_QUALITY_STAR)
        # revision goes back to the same reviewers
        P.submit_revision(db, sid, bob, {"response": "We added the fatigue time-course analysis."})
        sub = P.get_submission(db, sid)
        self.assertEqual((sub["status"], sub["round"]), ("in_review", 2))
        r2 = invites(db, sid, "invited")
        r2 = [i for i in r2 if i["round"] == 2]
        self.assertEqual(len(r2), C.REVIEWS_REQUIRED)
        for inv in r2:
            P.respond_invitation(db, inv["id"], inv["reviewer_id"], True)
            P.submit_review(db, inv["id"], inv["reviewer_id"], dict(REVIEW, recommendation="accept", signed="1"))
        P.make_decision(db, sid, ed, "accept")
        sub = P.get_submission(db, sid)
        self.assertEqual(sub["status"], "published")
        self.assertTrue(sub["doi"])
        # social layer on the published paper
        P.toggle_like(db, uid(db, "alice"), sid)
        P.add_comment(db, uid(db, "alice"), sid, "Nice!")
        self.assertEqual(db.execute("SELECT COUNT(*) FROM likes WHERE submission_id=?", (sid,)).fetchone()[0], 1)

    def test_scheduler_expires_and_replaces(self):
        sid = P.submit(self.db, uid(self.db, "bob"), GOOD)
        n_before = len(invites(self.db, sid))
        advance_clock(self.db, C.INVITE_RESPONSE_DAYS + 1)
        expired = P.run_scheduler(self.db)
        self.assertGreaterEqual(expired, 1)
        self.assertTrue(all(i["status"] != "invited" or i["id"] > n_before for i in invites(self.db, sid)))

    def test_redeem_points(self):
        rita = uid(self.db, "rita")
        bal = P.balance(self.db, rita)
        offer = self.db.execute("SELECT * FROM offers WHERE points_cost<=? ORDER BY points_cost LIMIT 1", (bal,)).fetchone()
        code = P.redeem(self.db, rita, offer["id"])
        self.assertEqual(P.balance(self.db, rita), bal - offer["points_cost"])
        self.assertEqual(P.verify_voucher(self.db, code)["user_id"], rita)
        big = self.db.execute("SELECT * FROM offers ORDER BY points_cost DESC LIMIT 1").fetchone()
        with self.assertRaises(P.PipelineError):
            P.redeem(self.db, uid(self.db, "bob"), big["id"])


class DocumentTests(unittest.TestCase):
    def test_template_roundtrip_and_rules(self):
        ok, results, _ = D.check_package({k: ("x.docx", D.template_docx(k)) for k in ("title_page", "manuscript", "declarations")})
        self.assertFalse(ok)
        files = D.filled_package("A sufficiently long title", "Physics", "a, b, c",
                                 [("Jo Doe", "Uni X", "jo@x.org")], " ".join(["word"] * 60))
        ok, results, data = D.check_package(files, {"user_email": "jo@x.org"})
        self.assertTrue(ok, results)
        self.assertEqual(data["field"], "Physics")
        self.assertEqual(len(data["abstract"].split()), 60)
        # wrong field, short abstract, not listed as author, pdf instead of docx
        bad = D.filled_package("A sufficiently long title", "Astrology", "a, b", [("Jo Doe", "Uni X", "jo@x.org")], "short")
        bad["declarations"] = ("d.pdf", b"%PDF-1.4")
        ok, results, _ = D.check_package(bad, {"user_email": "me@y.org"})
        self.assertFalse(ok)
        notes = {c["section"] for r in results.values() for c in r["checks"] if not c["ok"]}
        self.assertTrue({"Field", "Keywords", "Authors", "Abstract", "File"} <= notes, notes)


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import opensci.web as web
        from opensci.web import serve
        cls.tmp = tempfile.mkdtemp()
        web.UPLOAD_DIR = os.path.join(cls.tmp, "uploads")   # keep test PDFs out of the real data folder
        cls.db = connect(os.path.join(cls.tmp, "t.db"))
        seed(cls.db)
        cls.httpd = serve(cls.db, "127.0.0.1", 0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def client(self, email=None):
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        if email:
            self.post(op, "/login", {"email": email, "password": C.DEMO_PASSWORD})
        return op

    def get(self, op, path):
        return op.open(self.base + path).read().decode()

    def post(self, op, path, data):
        return op.open(self.base + path, urllib.parse.urlencode(data).encode()).read().decode()

    def test_public_pages(self):
        op = self.client()
        self.assertIn("Muscle contributions", self.get(op, "/"))
        pid = self.db.execute("SELECT id FROM submissions WHERE status='published'").fetchone()["id"]
        page = self.get(op, f"/paper/{pid}")
        self.assertIn("Open peer review", page)
        self.assertIn("osj", self.get(op, "/api/papers"))
        home = self.get(op, "/")
        self.assertIn('class="social"', home)
        self.assertNotIn('href="/submit"', home.split("</header>")[0])     # logged out: no Submit/Dashboard
        self.assertNotIn('href="/dashboard"', home.split("</header>")[0])
        self.assertIn("Explore by topic", self.get(op, "/explore"))
        self.assertIn("Physics", self.get(op, "/explore?field=Physics"))
        self.assertIn("Basilio Goncalves", self.get(op, "/board"))

    def multipart(self, op, path, files, fields=None):
        boundary = "----osj"
        body = b""
        for k, v in (fields or {}).items():
            body += f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        for k, (fname, blob) in files.items():
            body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{fname}"\r\n'
                     f'Content-Type: application/octet-stream\r\n\r\n').encode() + blob + b"\r\n"
        body += f"--{boundary}--\r\n".encode()
        req = urllib.request.Request(self.base + path, data=body,
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        return op.open(req).read().decode()

    def test_social_feed(self):
        bob = self.client("bob@opensci.local")
        page = self.post(bob, "/post", {"body": "Testing the feed with a #uniqueTag123"})
        self.assertIn("uniqueTag123", page)
        pid = self.db.execute("SELECT id FROM posts WHERE body LIKE '%uniqueTag123%'").fetchone()["id"]
        alice = self.client("alice@opensci.local")
        self.post(alice, f"/post/{pid}/like", {"next": "/"})
        self.post(alice, f"/post/{pid}/comment", {"body": "Nice post", "next": "/"})
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM post_likes WHERE post_id=?", (pid,)).fetchone()[0], 1)
        paper = self.db.execute("SELECT id FROM submissions WHERE status='published' ORDER BY id").fetchone()["id"]
        self.post(alice, "/post", {"submission_id": str(paper), "body": "Must read", "next": "/"})
        self.assertIn("shared a paper", self.get(alice, "/"))
        # Following tab: alice does not follow bob yet
        self.assertNotIn("uniqueTag123", self.get(alice, "/?tab=following"))
        self.post(alice, f"/user/{self.db.execute('SELECT id FROM users WHERE email=?', ('bob@opensci.local',)).fetchone()['id']}/follow", {"next": "/"})
        self.assertIn("uniqueTag123", self.get(alice, "/?tab=following"))
        self.post(bob, f"/post/{pid}/delete", {})
        self.assertIsNone(self.db.execute("SELECT 1 FROM posts WHERE id=?", (pid,)).fetchone())

    def test_templates_download(self):
        op = self.client()
        data = op.open(self.base + "/templates/latest.zip").read()
        import io, zipfile
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        self.assertIn("2_Manuscript.docx", names)
        self.assertIn("README_Author_Guidelines.txt", names)

    def test_multipart_submit_and_review_flow(self):
        alice = self.client("alice@opensci.local")
        self.assertIn("Hello, Alice", self.get(alice, "/dashboard"))
        self.assertIn('href="/submit"', self.get(alice, "/").split("</header>")[0])
        page = self.get(alice, "/submit")
        self.assertIn("Download Latest Templates", page)
        self.assertNotIn("Co-author emails", page)
        # a blank template is rejected, section by section
        blank = {"manuscript": ("m.docx", D.template_docx("manuscript"))}
        res = json.loads(self.multipart(alice, "/api/check/manuscript", {"file": blank["manuscript"]}))
        self.assertFalse(res["ok"])
        self.assertTrue(any(c["section"] == "Abstract" and "template text" in c["msg"] for c in res["checks"]))
        page = self.multipart(alice, "/submit", blank)
        self.assertIn("Not submitted", page)
        self.assertIn("required document missing", page)
        n_before = self.db.execute("SELECT COUNT(*) FROM submissions").fetchone()[0]
        # a complete, valid package goes through
        files = D.filled_package("Knee loading during stair descent in older adults", "Engineering",
                                 "gait, knee, muscle forces, opensim",
                                 [("Alice Author", "Griffith University", "alice@opensci.local"),
                                  ("Bob Author", "University of Lisbon", "bob@opensci.local")],
                                 ABSTRACT_IN_REVIEW.replace("Running", "Stair"))
        files["supplementary"] = ("figs.pdf", b"%PDF-1.4 test")
        res = json.loads(self.multipart(alice, "/api/check/title_page", {"file": files["title_page"]}))
        self.assertTrue(res["ok"], res)
        page = self.multipart(alice, "/submit", files)
        self.assertIn("In peer review", page)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM submissions").fetchone()[0], n_before + 1)
        sid = self.db.execute("SELECT * FROM submissions WHERE title LIKE 'Knee loading%'").fetchone()
        self.assertIn("bob@opensci.local", sid["coauthors"])
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM submission_files WHERE submission_id=?",
                                         (sid["id"],)).fetchone()[0], 4)
        # an invited reviewer accepts and reviews through the web
        inv = self.db.execute("SELECT i.*, u.email FROM invitations i JOIN users u ON u.id=i.reviewer_id "
                              "WHERE submission_id=? AND status='invited' ORDER BY match_score DESC", (sid["id"],)).fetchone()
        rev = self.client(inv["email"])
        self.assertIn("Your review", self.post(rev, f"/invitation/{inv['id']}/respond", {"accept": "1"}))
        page = self.post(rev, f"/invitation/{inv['id']}/review", REVIEW)
        self.assertIn("Review submitted", page)
        fid = self.db.execute("SELECT id FROM submission_files WHERE submission_id=? AND kind='manuscript'",
                              (sid["id"],)).fetchone()["id"]
        self.assertTrue(rev.open(f"{self.base}/files/{sid['id']}/{fid}").read().startswith(b"PK"))
        self.assertIn("pts", self.get(rev, "/points"))
        # authors and strangers are blocked from admin
        with self.assertRaises(urllib.error.HTTPError) as cm:
            self.get(alice, "/admin")
        self.assertEqual(cm.exception.code, 403)
        admin = self.client("admin@opensci.local")
        self.assertIn("Simulated clock", self.get(admin, "/admin"))


class RestartTests(unittest.TestCase):
    def test_another_app_on_a_port_is_not_mistaken_for_an_old_server(self):
        import run
        from unittest import mock
        reply = mock.MagicMock()
        reply.__enter__.return_value.headers = {"Server": "BaseHTTP/0.6 Python/3.11"}
        with mock.patch.object(run.urllib.request, "urlopen", return_value=reply):
            self.assertIsNone(run.running_opensci("127.0.0.1", 8765))

    def test_old_server_that_exits_before_replying_counts_as_stopped(self):
        import run
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            token = os.path.join(tmp, "token")
            with open(token, "w") as fh:
                fh.write("abc")
            with mock.patch.object(run, "TOKEN_FILE", token), mock.patch.object(run.time, "sleep"), \
                    mock.patch.object(run, "running_opensci", side_effect=["OpenScience/0.4.0", None]), \
                    mock.patch.object(run.urllib.request, "urlopen", side_effect=ConnectionResetError):
                self.assertEqual(run.stop_old_servers("127.0.0.1", [8000]), [])


if __name__ == "__main__":
    unittest.main()
