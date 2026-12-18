# OpenScience: local journal prototype

A free, open access journal that works like a social platform for researchers. This prototype runs the whole
pipeline on your computer: submission, automatic editorial checks, automatic editor and reviewer assignment,
peer review, editor decisions, revisions, publishing to a public feed, and reviewer compensation in
**Science Points** that can be redeemed for conference discounts with partner associations.

It uses only the Python standard library (no `pip install` needed) and a single SQLite file.

## Run it

Needs Python 3.9 or newer. On Windows, open a terminal in this folder (`C:\Users\Basilio\Desktop\perry\openscience`) and run:

```
python run.py
```

or just double-click `start.bat`. Your browser opens at <http://127.0.0.1:8000>.

| Command | What it does |
|---|---|
| `python run.py` | Start the server, create and seed `data/opensci.db` on first run |
| `python run.py` again | Stops the server already running (if any) and starts the new code; the version is printed and shown when you hover the logo |
| `python run.py --reset` | Delete the database and uploads, then reseed the demo data |
| `python run.py --port 9000` | Use another port |
| `python -m unittest discover -s tests -v` | Run the end-to-end tests |

## Demo accounts

Every account's password is `demo`. You can also jump between accounts with the **Demo: switch user** menu in the top bar.

| Account | Role |
|---|---|
| admin@opensci.local | Admin (simulated clock, scheduler, all submissions) |
| editor.bio@opensci.local | Editor, Engineering |
| editor.neuro@opensci.local | Editor, Biology |
| rita, sam, tara, zoe @opensci.local | Engineering reviewers |
| uma, victor, xia, yusuf @opensci.local | Biology reviewers |
| wen@opensci.local | Biology reviewer |
| alice@opensci.local, bob@opensci.local | Authors |

The seed data contains one paper that already went through the full pipeline (published, with open reviews,
a like and a comment) and one paper by Alice that is waiting for three invited reviewers.

## Try the pipeline in 5 minutes

1. **Review:** switch to a reviewer with an invitation (open *Reviews*; Sam, Rita and Zoe are invited to Alice's
   running paper). Accept, write the review, submit. Check *Science Points* to see the points land.
2. **Second review:** do the same as another invited reviewer. With 2 reviews the paper moves to
   *Awaiting editor decision*.
3. **Decide:** switch to Elena Editor, open the paper from the dashboard. You see the reviews, a suggested
   decision, and a button to rate each review (rating gives the reviewer extra points). Choose *Minor revision*.
4. **Revise:** switch to Alice, open the paper, upload the revised version with a response to reviewers.
   The same reviewers are invited again automatically (round 2).
5. **Accept:** after the round 2 reviews, Elena accepts. The paper is published instantly on the feed with a DOI
   and its open peer reviews.
6. **Socialise:** like, comment, follow the author.
7. **Redeem:** as a reviewer with enough points, redeem a conference discount and get a voucher code. Check it
   at `/verify` the way an association would.
8. **Deadlines:** as admin, advance the simulated clock by 4 days. Unanswered invitations expire and new
   reviewers are invited automatically.
9. **Submit with documents:** as Bob, open *Submit*, click **Download Latest Templates**, fill the Word files
   and drop each into its box. Every file is checked the moment you choose it, with a note for each section that
   is wrong; the submit button stays locked until every required document passes. Try uploading a blank template
   to see the notes.

## Submission documents

Authors download one zip (`/templates/latest.zip`) with Word templates and author guidelines, fill them in, and
upload them into labelled boxes. Nothing is typed into the page.

| Box | Required | Sections the page checks |
|---|---|---|
| Title page (.docx) | yes | Title, Field (one of the topics), Keywords (3+), Authors (`Name; Affiliation; email; ORCID`, you must be listed), Corresponding author (email) |
| Manuscript (.docx) | yes | Abstract (50-400 words), Introduction, Methods, Results, Discussion (20+ words each), References |
| Declarations (.docx) | yes | Data availability, Competing interests, Funding, Author contributions, Ethics |
| Cover letter (.docx/.pdf) | no | only the editor sees it |
| Figures and supplementary (.pdf/.zip/.docx/.xlsx/.csv) | no | file type |

The checker finds each template heading in the uploaded file (common alternatives such as "Materials and Methods"
are accepted), flags sections that are missing, empty or still hold `[bracketed]` template text, and extracts the
title, authors, abstract and statements for the editor, reviewers and the published page. Revisions and fixes use the
same boxes. Templates and rules live in `opensci/documents.py`; bump `TEMPLATE_VERSION` in `config.py` when they change.

## How the automation works

| Step | Rule (all in `opensci/config.py`) |
|---|---|
| Automatic checks | Title length, abstract 50-400 words, 3+ keywords, field, manuscript text or PDF, data availability statement, competing interests statement, abstract overlap with published papers below 60% |
| Editor assignment | Editor in the same field with the fewest open papers; never an author |
| Reviewer matching | Keyword overlap between paper keywords and reviewer expertise, plus a bonus for the same field. Excludes authors, co-authors, the editor, anyone at an author's institution, people who declined, and reviewers with 3 open reviews |
| Invitations | 3 invited, 2 reviews needed. Unanswered invitations expire after 3 days, accepted reviews after deadline + 7 days; replacements are invited automatically. Editors can invite manually from a ranked list |
| Decision | Suggested from the review recommendations; the editor confirms. Set `AUTO_DECIDE_WHEN_UNANIMOUS = True` to let unanimous accept/reject go through without the editor |
| Publishing | Accept publishes at once, CC BY 4.0, with a placeholder DOI `10.99999/osj.YEAR.NNNN`, open reviews shown (named only if the reviewer signed) |

### Science Points

| Event | Points |
|---|---|
| Review submitted | 20 |
| Submitted before the deadline | +10 |
| Editor's quality rating | +3 per star (1-5) |
| Signed review published with the paper | +5 |
| Editorial decision (editors) | 5 |

Every change is a row in the `points_ledger` table, so a balance is always the sum of the ledger and every
redemption is traceable. Partner associations and their offers live in the `associations` and `offers` tables.

## Guesses to confirm

These are first-draft choices; each is one line in `opensci/config.py` or `opensci/seed.py`.

- Point values and the review quota (3 invited, 2 needed, 14-day deadline).
- Open peer review: reviews are published with the paper, anonymous unless signed.
- Data availability statement is mandatory.
- Editors also earn a few points per decision.
- Fields: Physics, Biology, Engineering, Chemistry, Medicine, Psychology, Sociology, Geology, Health Sciences. The three associations are made up for the demo.
- The DOI prefix `10.99999` is a placeholder. Real DOIs need a Crossref or DataCite membership.

## Not production ready

The *switch user* menu logs in without a password, there is no CSRF protection, no email sending
(notifications are in-app only), and the similarity check is a simple word-overlap stand-in for a real
plagiarism service. All fine for local testing, all to fix before anything goes online.

## Feed, search and navigation

The home page is a social feed: researchers post updates (with #tags), share published papers, like and comment,
and follow each other (*For you* shows everything, *Following* only people you follow). New papers appear in the
feed automatically. The previous home page (topic tiles, search, latest papers) is now the 🔍 **Search & explore**
tab. The top menu is icons only; hover an icon to see its name.

## Topics and editorial board

The topic tiles on the Search & explore page come from `TOPICS` in `opensci/config.py` (name, icon, colour, description), and
the same list feeds the field menus. The **Editorial Board** tab reads `EDITORIAL_BOARD` in the same file; add
members there. Showcase papers for each topic are added on start if missing (`opensci/seed.py`).

## Files

```
run.py                 start the server
start.bat              double-click launcher for Windows
opensci/config.py      every rule and point value
opensci/documents.py   Word templates and the per-section document checks
opensci/pipeline.py    the workflow logic (used by the web pages, the seed and the tests)
opensci/web.py         HTTP server and HTML pages
opensci/db.py          SQLite schema and simulated clock
opensci/seed.py        demo users, associations and papers
tests/test_pipeline.py end-to-end tests
data/                  created at first run: opensci.db and uploaded PDFs
```
