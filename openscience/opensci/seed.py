"""Demo data: users in every role, associations with conference offers, and two papers
(one already published through the full pipeline, one waiting for reviewers)."""
from . import config as C
from . import pipeline as P

FIELDS = [t[0] for t in C.TOPICS]

USERS = [
    # email, name, affiliation, field, expertise, editor, admin
    ("admin@opensci.local", "Ada Admin", "OpenScience", "Engineering", "open science, publishing", 0, 1),
    ("editor.bio@opensci.local", "Elena Editor", "University of Lisbon", "Engineering",
     "biomechanics, gait, musculoskeletal modelling", 1, 0),
    ("editor.neuro@opensci.local", "Noah Editor", "Karolinska Institute", "Biology",
     "neuroscience, motor control, emg", 1, 0),
    ("rita@opensci.local", "Rita Reviewer", "ETH Zurich", "Engineering",
     "gait, musculoskeletal modelling, opensim, muscle forces", 0, 0),
    ("sam@opensci.local", "Sam Reviewer", "University of Queensland", "Engineering",
     "gait, running, injury, ground reaction forces", 0, 0),
    ("tara@opensci.local", "Tara Reviewer", "Stanford University", "Engineering",
     "musculoskeletal modelling, optimal control, muscle forces, opensim", 0, 0),
    ("uma@opensci.local", "Uma Reviewer", "University of Lisbon", "Biology",
     "emg, motor control, reflexes", 0, 0),
    ("victor@opensci.local", "Victor Reviewer", "KU Leuven", "Biology",
     "motor control, emg, spinal cord, reflexes", 0, 0),
    ("wen@opensci.local", "Wen Reviewer", "University of Toronto", "Biology",
     "ecology, biodiversity, remote sensing", 0, 0),
    ("xia@opensci.local", "Xia Reviewer", "University of Melbourne", "Biology",
     "emg, fatigue, motor units, motor control", 0, 0),
    ("yusuf@opensci.local", "Yusuf Reviewer", "McGill University", "Biology",
     "reflexes, spinal cord, motor control", 0, 0),
    ("zoe@opensci.local", "Zoe Reviewer", "University of Melbourne", "Engineering",
     "gait, knee, osteoarthritis, opensim", 0, 0),
    ("alice@opensci.local", "Alice Author", "Griffith University", "Engineering",
     "gait, knee, osteoarthritis", 0, 0),
    ("bob@opensci.local", "Bob Author", "University of Lisbon", "Biology",
     "emg, fatigue", 0, 0),
]

ASSOCIATIONS = [
    ("Society for Open Movement Science", "Fictional demo association for biomechanics meetings.", [
        ("Open Movement Congress 2027", "Annual congress, early-bird registration", 20, 50),
        ("Open Movement Congress 2027", "Full registration waiver", 100, 250),
    ]),
    ("Open Neuro Association", "Fictional demo association for neuroscience meetings.", [
        ("NeuroOpen Summit 2027", "Registration discount", 30, 80),
        ("Motor Control Workshop", "Workshop seat", 50, 120),
    ]),
    ("Global Ecology Network", "Fictional demo association for ecology meetings.", [
        ("EcoData Days 2027", "Registration discount", 25, 60),
    ]),
]

ABSTRACT_PUBLISHED = (
    "Knee osteoarthritis is a leading cause of disability, yet how individual muscles load the knee during "
    "walking remains unclear. We combined motion capture, ground reaction forces and electromyography from "
    "forty adults with musculoskeletal modelling in OpenSim to estimate muscle forces and tibiofemoral contact "
    "loads during gait. Quadriceps and gastrocnemius contributions dominated the second peak of medial contact "
    "force, and participants with radiographic osteoarthritis showed higher co-contraction. All data and "
    "models are shared openly to support reproducible gait research."
)
ABSTRACT_IN_REVIEW = (
    "Running injuries are frequent among recreational athletes, and ground reaction force patterns are often "
    "proposed as risk markers. We followed two hundred runners for one season, recording instrumented treadmill "
    "gait at baseline and logging injuries weekly. Vertical loading rate was not associated with injury once "
    "training volume was considered, while abrupt increases in weekly distance were. These findings question "
    "the use of single biomechanical markers for injury screening and argue for load management approaches."
)


def seed(conn, upload_dir=None):
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
        return False
    ids = {}
    for email, name, aff, field, exp, ed, adm in USERS:
        ids[email.split("@")[0]] = P.create_user(conn, email, name, C.DEMO_PASSWORD, aff, field, exp,
                                                 bio=f"{name} works on {exp}.", is_editor=ed, is_admin=adm,
                                                 reviewer_opt_in=not adm)
    for name, desc, offers in ASSOCIATIONS:
        aid = conn.execute("INSERT INTO associations(name, description) VALUES(?,?)", (name, desc)).lastrowid
        for conf, odesc, pct, cost in offers:
            conn.execute("INSERT INTO offers(association_id, conference, description, discount_pct, points_cost)"
                         " VALUES(?,?,?,?,?)", (aid, conf, odesc, pct, cost))
    conn.commit()

    # Paper 1: run it through the whole pipeline so the public feed is not empty.
    sid = P.submit(conn, ids["alice"], {
        "title": "Muscle contributions to knee contact forces in osteoarthritis gait",
        "abstract": ABSTRACT_PUBLISHED,
        "keywords": "gait, musculoskeletal modelling, muscle forces, knee, opensim",
        "field": "Engineering",
        "body": "Introduction\n\nMethods\n\nResults\n\nDiscussion\n\n(Demo manuscript text.)",
        "data_statement": "All data and OpenSim models are available on Zenodo (demo link).",
        "coi_statement": "None declared.",
    })
    for inv in conn.execute("SELECT * FROM invitations WHERE submission_id=? AND status='invited'", (sid,)).fetchall():
        if P.get_submission(conn, sid)["status"] != "in_review":
            break
        P.respond_invitation(conn, inv["id"], inv["reviewer_id"], True)
        P.submit_review(conn, inv["id"], inv["reviewer_id"], {
            "recommendation": "accept", "originality": "4", "rigor": "5", "clarity": "4",
            "to_author": "A careful study with openly shared models. I only suggest clarifying the EMG normalisation.",
            "signed": "1"})
    sub = P.get_submission(conn, sid)
    P.make_decision(conn, sid, sub["editor_id"], "accept", "Congratulations, your paper is accepted.")
    for r in conn.execute("SELECT id FROM reviews WHERE submission_id=?", (sid,)).fetchall():
        P.rate_review(conn, r["id"], sub["editor_id"], 5)
    P.toggle_like(conn, ids["bob"], sid)
    P.add_comment(conn, ids["bob"], sid, "Great to see the models shared. Did you try static optimisation too?")
    P.toggle_follow(conn, ids["bob"], ids["alice"])

    # Paper 2: submitted as real documents, reviewers invited and waiting. Log in as a reviewer to continue it.
    from . import documents as D
    files = D.filled_package("Training load, not loading rate, predicts running injury", "Engineering",
                             "running, injury, gait, ground reaction forces",
                             [("Alice Author", "Griffith University", "alice@opensci.local")], ABSTRACT_IN_REVIEW)
    ok, _, data = D.check_package(files, {"user_email": "alice@opensci.local"})
    assert ok, "demo documents should pass the checks"
    sid2 = P.submit(conn, ids["alice"], data)
    if upload_dir:
        D.store_files(conn, upload_dir, sid2, 1, files, P.now(conn))
    seed_showcase(conn)
    seed_social(conn)
    return True


# --- Showcase papers so every topic on the home page has content ------------------------------
# Added on every start if missing (matched by title), so existing databases get them too.

SHOWCASE_USERS = [
    ("lena@opensci.local", "Lena Fischer", "University of Vienna", "Health Sciences",
     "training load, sprint, performance, exercise physiology"),
    ("omar@opensci.local", "Omar Haddad", "University of Cape Town", "Medicine",
     "rehabilitation, stroke, clinical trials, public health"),
    ("ines@opensci.local", "Ines Moreau", "Sorbonne University", "Geology",
     "climate models, heatwaves, adaptation, remote sensing"),
    ("kenji@opensci.local", "Kenji Sato", "University of Tokyo", "Engineering",
     "machine learning, pose estimation, open software, data science"),
    ("priya@opensci.local", "Priya Nair", "IISc Bangalore", "Physics",
     "soft matter, granular materials, simulation"),
    ("marco@opensci.local", "Marco Rossi", "University of Bologna", "Chemistry",
     "catalysis, green chemistry, materials"),
    ("hana@opensci.local", "Hana Novak", "Charles University", "Psychology",
     "cognition, attention, mental health, open science"),
    ("diego@opensci.local", "Diego Alvarez", "University of Buenos Aires", "Sociology",
     "inequality, migration, social networks, surveys"),
    ("freya@opensci.local", "Freya Lindqvist", "Uppsala University", "Geology",
     "volcanology, seismology, natural hazards, geochemistry"),
]

SHOWCASE_PAPERS = [
    ("Remote work widened the commuting gap between high- and low-income neighbourhoods",
     "diego@opensci.local", "Sociology", "inequality, mobility, remote work, surveys", 3,
     "Using mobility traces and household surveys from twelve Latin American cities, we show that remote work "
     "cut commuting mostly in wealthy neighbourhoods, widening time inequality between income groups."),
    ("Seismic swarms precede flank eruptions by weeks at basaltic volcanoes",
     "freya@opensci.local", "Geology", "volcanology, seismology, natural hazards", 7,
     "A catalogue of 41 flank eruptions shows that migrating seismic swarms appear two to six weeks before "
     "eruption, offering a practical window for hazard warnings."),
    # title, author email, field, keywords, days ago, abstract
    ("Markerless pose estimation matches marker-based gait kinematics in clinical walking",
     "kenji@opensci.local", "Engineering", "pose estimation, machine learning, gait, open software", 1,
     "We compared an open source markerless pose estimation pipeline with marker-based motion capture in 60 "
     "patients walking at self-selected speed. Joint angle errors were below five degrees at the hip and knee."),
    ("Acute:chronic workload ratios fail to predict hamstring injury in elite sprinters",
     "lena@opensci.local", "Health Sciences", "training load, sprint, injury, performance", 2,
     "Across three seasons of daily load monitoring in 84 sprinters, workload ratios showed no predictive value "
     "for hamstring strain once sprint exposure was modelled directly."),
    ("Robot-assisted gait training after stroke: a pragmatic randomised trial",
     "omar@opensci.local", "Medicine", "rehabilitation, stroke, clinical trials, gait", 3,
     "In 212 patients across six hospitals, robot-assisted training added to usual care improved walking "
     "independence at six months, with the largest benefit in the most impaired group."),
    ("Urban heat islands double heatwave exposure for outdoor workers in African cities",
     "ines@opensci.local", "Geology", "heatwaves, remote sensing, adaptation, public health", 4,
     "Combining satellite land surface temperature with labour survey data for 18 cities, we estimate that "
     "urban heat islands double the number of dangerous heat days experienced by outdoor workers."),
    ("Spinal reflex gain adapts within minutes to unexpected surface perturbations",
     "victor@opensci.local", "Biology", "reflexes, spinal cord, motor control, emg", 5,
     "Soleus H-reflex gain fell by a third within five minutes of walking on an unpredictable surface and "
     "recovered after a return to level ground, pointing to rapid spinal adaptation."),
    ("Jamming transitions in wet granular piles explained by capillary bridge networks",
     "priya@opensci.local", "Physics", "granular materials, soft matter, simulation", 6,
     "Discrete element simulations with explicit capillary bridges reproduce the jamming threshold of wet "
     "granular piles and show it is set by bridge network connectivity, not mean liquid content."),
    ("Iron catalysts replace palladium in room-temperature cross-coupling",
     "marco@opensci.local", "Chemistry", "catalysis, green chemistry", 8,
     "A bench-stable iron complex catalyses aryl cross-coupling at room temperature with yields comparable to "
     "palladium systems across 40 substrates, at a fraction of the cost and toxicity."),
    ("Preregistered replication of attentional blink modulation by emotional words",
     "hana@opensci.local", "Psychology", "attention, cognition, open science, replication", 10,
     "In a preregistered replication with 1,200 participants we found an emotional modulation of the "
     "attentional blink about half the size originally reported, supporting a smaller but real effect."),
    ("Pollinator decline tracks hedgerow loss across fifty years of farmland surveys",
     "wen@opensci.local", "Biology", "biodiversity, ecology, remote sensing, conservation", 12,
     "Linking historical aerial imagery to fifty years of pollinator surveys, we show that hedgerow loss "
     "explains most of the regional decline in wild bee richness."),
]


def seed_showcase(conn):
    from datetime import timedelta
    from .db import now_dt
    added = 0
    for email, name, aff, field, exp in SHOWCASE_USERS:
        if not P.user_by_email(conn, email):
            P.create_user(conn, email, name, C.DEMO_PASSWORD, aff, field, exp, bio=f"{name} works on {exp}.")
    reviewers = [r["id"] for r in conn.execute("SELECT id FROM users WHERE is_editor=0 AND is_admin=0")]
    editor = conn.execute("SELECT id FROM users WHERE is_editor=1 ORDER BY id").fetchone()
    for title, email, field, kws, days, abstract in SHOWCASE_PAPERS:
        if conn.execute("SELECT 1 FROM submissions WHERE title=?", (title,)).fetchone():
            continue
        author = P.user_by_email(conn, email)["id"]
        ts = (now_dt(conn) - timedelta(days=days)).isoformat()
        n = conn.execute("SELECT COUNT(*) FROM submissions WHERE status='published'").fetchone()[0] + 1
        sid = conn.execute(
            "INSERT INTO submissions(title, abstract, keywords, field, body, data_statement, coi_statement, author_id,"
            " editor_id, status, triage_report, doi, created_at, updated_at, published_at)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (title, abstract, kws, field, "(Demo paper: full text not included.)",
             "Data and code openly available (demo link).", "None declared.", author,
             editor["id"] if editor else None, "published", "", f"10.99999/osj.{ts[:4]}.{n:04d}", ts, ts, ts)).lastrowid
        # one signed open review so the paper page shows how open peer review looks
        rid = next((r for r in reviewers if r != author), None)
        if rid:
            inv = conn.execute("INSERT INTO invitations(submission_id, reviewer_id, round, status, match_score, "
                               "invited_at, respond_by, responded_at, due_at) VALUES(?,?,?,?,?,?,?,?,?)",
                               (sid, rid, 1, "completed", 1.0, ts, ts, ts, ts)).lastrowid
            conn.execute("INSERT INTO reviews(invitation_id, submission_id, reviewer_id, round, recommendation, "
                         "originality, rigor, clarity, to_author, signed, editor_rating, submitted_at) "
                         "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                         (inv, sid, rid, 1, "accept", 4, 4, 5, "Clear question, open data and a well justified "
                          "analysis. Minor wording suggestions were addressed.", 1, 5, ts))
        reviewers = reviewers[1:] + reviewers[:1]
        added += 1
    conn.commit()
    return added


# --- Demo posts for the social feed (added once if there are no posts yet) -------------------------

SOCIAL_POSTS = [
    # author email, hours ago, text, shared paper title (or None)
    ("kenji@opensci.local", 2, "Our markerless pipeline is now open source. Would love feedback from gait labs "
     "willing to test it on clinical data. #openSoftware #gait", None),
    ("hana@opensci.local", 5, "Reminder that a smaller effect is still a real effect. Preregistration made this "
     "replication possible. #openScience #replication", "Preregistered replication of attentional blink modulation by emotional words"),
    ("freya@opensci.local", 9, "Field season planning for next year: looking for collaborators with portable "
     "seismometers in the Canary Islands. #volcanology", None),
    ("bob@opensci.local", 20, "Great read, and the models are shared. This is how methods papers should be done.",
     "Muscle contributions to knee contact forces in osteoarthritis gait"),
    ("diego@opensci.local", 30, "Does anyone have experience linking mobility traces with census microdata while "
     "keeping it privacy-safe? Tips welcome. #methods #privacy", None),
    ("rita@opensci.local", 44, "Just finished my third review this month and redeemed my Science Points for the "
     "Open Movement Congress. Reviewing finally pays off. #peerReview", None),
]
SOCIAL_COMMENTS = [
    (0, "lena@opensci.local", "We can test it on sprint data next month!"),
    (0, "alice@opensci.local", "Does it handle walking aids?"),
    (2, "wen@opensci.local", "We have two units free in spring, will message you."),
    (5, "sam@opensci.local", "Same here, the points made it worth it."),
]


def seed_social(conn):
    from datetime import timedelta
    from .db import now_dt
    if conn.execute("SELECT COUNT(*) FROM posts").fetchone()[0]:
        return 0
    t = now_dt(conn)
    ids = []
    for email, hours, body, paper in SOCIAL_POSTS:
        u = P.user_by_email(conn, email)
        sub = conn.execute("SELECT id FROM submissions WHERE title=? AND status='published'", (paper,)).fetchone() if paper else None
        if not u or (paper and not sub):
            ids.append(None)
            continue
        ts = (t - timedelta(hours=hours)).isoformat()
        ids.append(conn.execute("INSERT INTO posts(user_id, body, submission_id, created_at) VALUES(?,?,?,?)",
                                (u["id"], body, sub["id"] if sub else None, ts)).lastrowid)
    for idx, email, body in SOCIAL_COMMENTS:
        u = P.user_by_email(conn, email)
        if u and ids[idx]:
            conn.execute("INSERT INTO post_comments(post_id, user_id, body, created_at) VALUES(?,?,?,?)",
                         (ids[idx], u["id"], body, t.isoformat()))
    likers = [r["id"] for r in conn.execute("SELECT id FROM users ORDER BY id")]
    for i, pid in enumerate(ids):
        for uid in likers[i: i + 3 + i % 4]:
            if pid:
                conn.execute("INSERT OR IGNORE INTO post_likes(user_id, post_id) VALUES(?,?)", (uid, pid))
    # a few follows so the Following tab has content
    alice = P.user_by_email(conn, "alice@opensci.local")
    for email in ("kenji@opensci.local", "rita@opensci.local", "hana@opensci.local"):
        x = P.user_by_email(conn, email)
        if alice and x:
            conn.execute("INSERT OR IGNORE INTO follows(follower_id, followee_id) VALUES(?,?)", (alice["id"], x["id"]))
    conn.commit()
    return len([i for i in ids if i])
