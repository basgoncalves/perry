"""All tunable rules of the journal live here.

Values marked GUESS are first-draft choices for the prototype. Change them freely.
"""

# --- Editorial triage (automatic desk checks) ---------------------------------
MIN_TITLE_CHARS = 10
MIN_ABSTRACT_WORDS = 50          # GUESS
MAX_ABSTRACT_WORDS = 400         # GUESS
MIN_KEYWORDS = 3
MIN_SECTION_WORDS = 20           # introduction, methods, results, discussion each (GUESS)
MAX_UPLOAD_MB = 25
TEMPLATE_VERSION = "1.0"         # bump when the templates change; shown on the download button
REQUIRE_DATA_STATEMENT = True    # open science: data availability is mandatory (GUESS)
REQUIRE_COI_STATEMENT = True
SIMILARITY_FLAG_THRESHOLD = 0.6  # abstract overlap with published work that blocks triage (GUESS)

# --- Peer review ---------------------------------------------------------------
REVIEWERS_TO_INVITE = 3          # invited at once per round (GUESS)
REVIEWS_REQUIRED = 2             # completed reviews needed before a decision (GUESS)
REVIEW_DEADLINE_DAYS = 14        # GUESS
INVITE_RESPONSE_DAYS = 3         # unanswered invitations expire and the next match is invited (GUESS)
MAX_ACTIVE_REVIEWS_PER_REVIEWER = 3
OPEN_PEER_REVIEW = True          # reviews are published next to accepted papers (GUESS)
AUTO_DECIDE_WHEN_UNANIMOUS = False  # if True, unanimous accept/reject is applied without the editor

# --- Science Points (reviewer compensation) ------------------------------------
POINTS_REVIEW_COMPLETED = 20     # GUESS
POINTS_ON_TIME_BONUS = 10        # submitted before the deadline (GUESS)
POINTS_PER_QUALITY_STAR = 3      # editor rates each review 1-5 stars (GUESS)
POINTS_EDITOR_DECISION = 5       # editors also earn a little per decision (GUESS)
POINTS_PUBLISHED_REVIEW_SIGNED = 5  # reviewer chose to sign their published review (GUESS)

# --- Server ---------------------------------------------------------------------
HOST = "127.0.0.1"
PORT = 8000
DEMO_PASSWORD = "demo"

# --- Topics shown on the home page (name, icon, accent colour, one-line description) -------
TOPICS = [
    ("Physics", "⚛️", "#0f766e", "Matter, energy, materials, particles and the universe"),
    ("Biology", "🧬", "#16a34a", "Life from molecules and cells to organisms and ecosystems"),
    ("Engineering", "⚙️", "#2563eb", "Design, biomechanics, computing, robotics and technology"),
    ("Chemistry", "🧪", "#be185d", "Molecules, reactions, synthesis and materials"),
    ("Medicine", "🩺", "#dc2626", "Clinical research, diagnosis, treatment and trials"),
    ("Psychology", "🧠", "#7c3aed", "Mind, behaviour, cognition and mental health"),
    ("Sociology", "👥", "#ca8a04", "Societies, institutions, inequality and human interaction"),
    ("Geology", "🌍", "#92400e", "The Earth: rocks, climate history, oceans and natural hazards"),
    ("Health Sciences", "🏃", "#ea580c", "Public health, rehabilitation, exercise and nursing"),
]

# Old field names from earlier versions, renamed automatically in existing databases.
LEGACY_FIELDS = {"Biomechanics": "Engineering", "Neuroscience": "Biology", "Sport Science": "Health Sciences",
                 "Ecology": "Biology", "Climate Science": "Geology", "Computer Science": "Engineering"}

# --- Editorial board (shown on the Editorial Board tab) ---------------------------------
# GUESS: title, field and affiliation are placeholders. Edit freely and add members here.
EDITORIAL_BOARD = [
    {"name": "Basilio Goncalves", "role": "Founding Editor-in-Chief", "field": "Engineering",
     "affiliation": "", "bio": "Founder of OpenScience.", "links": []},
]
