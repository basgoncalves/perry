"""Submission documents: Word (.docx) templates, and automatic checks of the files authors upload.

Standard library only: a .docx is a zip of XML, so we build templates with zipfile and read uploads
by walking word/document.xml. Each template is a list of headings; the checker finds those headings in
the uploaded file and validates the text under each one, so authors get a note per section.
"""
import io
import json
import os
import re
import secrets
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

from . import config as C

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
ORCID_RX = re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b")


def words(text):
    return len(text.split())


# ---------------------------------------------------------------------------------------------
# What each document must contain. A rule returns None when fine, or a note for the author.
# ---------------------------------------------------------------------------------------------

def _min_words(n):
    return lambda t, ctx: None if words(t) >= n else f"needs at least {n} words (found {words(t)})"


def _title(t, ctx):
    t = " ".join(t.split())
    return None if len(t) >= C.MIN_TITLE_CHARS else f"title must be at least {C.MIN_TITLE_CHARS} characters"


def _field(t, ctx):
    names = [x[0] for x in C.TOPICS]
    v = t.strip().rstrip(".")
    match = next((n for n in names if n.lower() == v.lower()), None)
    return None if match else "must be one of: " + ", ".join(names)


def _keywords(t, ctx):
    kws = [k for k in re.split(r"[,;\n]", t) if k.strip()]
    return None if len(kws) >= C.MIN_KEYWORDS else f"needs at least {C.MIN_KEYWORDS} keywords separated by commas (found {len(kws)})"


def _authors(t, ctx):
    lines = [l for l in t.split("\n") if l.strip()]
    if not lines:
        return "list at least one author"
    bad = [i + 1 for i, l in enumerate(lines) if not EMAIL_RX.search(l) or len(re.split(r"[;|]", l)) < 3]
    if bad:
        return (f"line {', '.join(map(str, bad))} must read: Name; Affiliation; email; ORCID (optional)")
    me = (ctx or {}).get("user_email")
    if me and me.lower() not in t.lower():
        return f"you ({me}) must be listed as an author"
    return None


def _has_email(t, ctx):
    return None if EMAIL_RX.search(t) else "must include an email address"


def _abstract(t, ctx):
    n = words(t)
    if n < C.MIN_ABSTRACT_WORDS or n > C.MAX_ABSTRACT_WORDS:
        return f"must be {C.MIN_ABSTRACT_WORDS}-{C.MAX_ABSTRACT_WORDS} words (found {n})"
    return None


def _references(t, ctx):
    n = len([l for l in t.split("\n") if l.strip()])
    return None if n >= 1 else "list at least one reference"


def _nonempty(t, ctx):
    return None if len(t.strip()) >= 2 else "is empty (write \"Not applicable\" if it does not apply)"


def _data_statement(t, ctx):
    return None if len(t.strip()) >= 10 else "say where the data and code can be found, or why they cannot be shared"


# kind -> spec. sections: (canonical name, aliases, rule, template placeholder)
DOCS = {
    "title_page": {
        "label": "Title page", "required": True, "file": "1_Title_Page.docx",
        "help": "Title, research field, keywords, all authors with affiliations, and the corresponding author.",
        "sections": [
            ("Title", [], _title, "[Full title of the paper]"),
            ("Field", ["research field", "topic"], _field,
             "[One of: " + ", ".join(t[0] for t in C.TOPICS) + "]"),
            ("Keywords", ["key words"], _keywords, "[keyword one, keyword two, keyword three]"),
            ("Authors", ["author list"], _authors,
             "[Jane Doe; University of Somewhere; jane.doe@uni.edu; 0000-0000-0000-0000]\n"
             "[One author per line, in authorship order]"),
            ("Corresponding author", [], _has_email, "[Name and email of the corresponding author]"),
        ],
    },
    "manuscript": {
        "label": "Manuscript", "required": True, "file": "2_Manuscript.docx",
        "help": "Abstract and main text with the standard sections and references. Figures can go in the text "
                "or in the supplementary file.",
        "sections": [
            ("Abstract", ["summary"], _abstract,
             f"[{C.MIN_ABSTRACT_WORDS}-{C.MAX_ABSTRACT_WORDS} words: background, methods, results, conclusion]"),
            ("Introduction", ["background"], _min_words(C.MIN_SECTION_WORDS), "[Why this study matters and what it asks]"),
            ("Methods", ["materials and methods", "method", "methodology"], _min_words(C.MIN_SECTION_WORDS),
             "[Enough detail for someone else to repeat the study]"),
            ("Results", ["findings"], _min_words(C.MIN_SECTION_WORDS), "[What you found]"),
            ("Discussion", ["discussion and conclusions", "discussion and conclusion"], _min_words(C.MIN_SECTION_WORDS),
             "[What the results mean, limitations, conclusion]"),
            ("References", ["bibliography", "literature cited"], _references, "[One reference per line]"),
        ],
    },
    "declarations": {
        "label": "Declarations", "required": True, "file": "3_Declarations.docx",
        "help": "Open science statements: data availability, competing interests, funding, author contributions, ethics.",
        "sections": [
            ("Data availability", ["data availability statement", "data and code availability"], _data_statement,
             "[Repository and DOI/link for data and code, e.g. Zenodo, OSF, GitHub]"),
            ("Competing interests", ["conflict of interest", "conflicts of interest", "declaration of competing interest"],
             _nonempty, "[Declare any competing interests, or write: None declared.]"),
            ("Funding", ["funding statement"], _nonempty, "[Funders and grant numbers, or: None.]"),
            ("Author contributions", ["credit authorship contribution statement", "contributions"], _nonempty,
             "[Who did what, e.g. using the CRediT roles]"),
            ("Ethics", ["ethics statement", "ethical approval"], _nonempty,
             "[Approval body and number, or: Not applicable.]"),
        ],
    },
    "cover_letter": {
        "label": "Cover letter", "required": False, "file": "4_Cover_Letter.docx",
        "help": "Optional note to the editor. Only the editor sees it.",
        "sections": [], "any_type": (".docx", ".pdf"),
    },
    "supplementary": {
        "label": "Figures and supplementary material", "required": False, "file": None,
        "help": "Optional: high-resolution figures, extra tables or data, as one PDF, ZIP, DOCX, XLSX or CSV file.",
        "sections": [], "any_type": (".pdf", ".zip", ".docx", ".xlsx", ".csv"),
    },
}
ORDER = ["title_page", "manuscript", "declarations", "cover_letter", "supplementary"]
REVISION_KINDS = ["manuscript", "title_page", "declarations", "supplementary"]


# ---------------------------------------------------------------------------------------------
# Building .docx files
# ---------------------------------------------------------------------------------------------

_CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
       '<Default Extension="xml" ContentType="application/xml"/>'
       '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.'
       'wordprocessingml.document.main+xml"/>'
       '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
       'wordprocessingml.styles+xml"/></Types>')
_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
         '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
         'officeDocument" Target="word/document.xml"/></Relationships>')
_DOC_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
             'styles" Target="styles.xml"/></Relationships>')
_STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
           '<w:sz w:val="22"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="300" '
           'w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
           '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
           '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>'
           '<w:rPr><w:b/><w:color w:val="14213D"/><w:sz w:val="36"/></w:rPr></w:style>'
           '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>'
           '<w:next w:val="Normal"/><w:pPr><w:keepNext/><w:spacing w:before="280" w:after="80"/><w:outlineLvl w:val="0"/>'
           '</w:pPr><w:rPr><w:b/><w:color w:val="1F5FBF"/><w:sz w:val="28"/></w:rPr></w:style>'
           '<w:style w:type="paragraph" w:styleId="Note"><w:name w:val="Note"/><w:basedOn w:val="Normal"/>'
           '<w:rPr><w:i/><w:color w:val="667085"/><w:sz w:val="18"/></w:rPr></w:style></w:styles>')


def _p(text, style=None):
    ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return f'<w:p>{ppr}<w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


def build_docx(title, sections, note=None):
    """sections: list of (heading, text). Text lines become separate paragraphs."""
    body = _p(title, "Title")
    if note:
        body += _p(note, "Note")
    for heading, text in sections:
        body += _p(heading, "Heading1")
        for line in (text or "").split("\n"):
            body += _p(line)
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
           f'<w:body>{body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" '
           'w:bottom="1440" w:left="1440" w:header="708" w:footer="708" w:gutter="0"/></w:sectPr></w:body></w:document>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CT)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("word/_rels/document.xml.rels", _DOC_RELS)
        z.writestr("word/document.xml", doc)
        z.writestr("word/styles.xml", _STYLES)
    return buf.getvalue()


def template_docx(kind):
    spec = DOCS[kind]
    note = (f"OpenScience template v{C.TEMPLATE_VERSION}. Keep every heading exactly as it is and replace the text in "
            "[square brackets]. The submission page checks each section automatically.")
    if kind == "cover_letter":
        return build_docx("Cover letter", [("Letter to the editor",
                          "[Dear Editor, briefly explain what the paper shows and why it fits OpenScience.]")], note)
    return build_docx(spec["label"], [(name, ph) for name, _, _, ph in spec["sections"]], note)


GUIDELINES = """OpenScience submission templates v{v}
=====================================

Fill in these files and upload each one into its box on the Submit page:

  1_Title_Page.docx     required  title, field, keywords, authors, corresponding author
  2_Manuscript.docx     required  abstract, introduction, methods, results, discussion, references
  3_Declarations.docx   required  data availability, competing interests, funding, contributions, ethics
  4_Cover_Letter.docx   optional  note to the editor (only the editor sees it)
  Supplementary file    optional  figures, tables or data as one PDF, ZIP, DOCX, XLSX or CSV

Rules the page checks automatically
  - Keep each heading as it is (you may add text, sub-headings, tables and figures under it).
  - Replace every [bracketed] placeholder.
  - Abstract: {amin}-{amax} words. At least {kw} keywords. Each main section: at least {sec} words.
  - Field: one of {fields}.
  - Authors: one per line as  Name; Affiliation; email; ORCID (optional). You must be on the list.
  - Data availability is mandatory: OpenScience is an open science journal.

Everything published is open access under CC BY 4.0 together with its peer reviews.
"""


def templates_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for kind in ORDER:
            if DOCS[kind]["file"]:
                z.writestr(DOCS[kind]["file"], template_docx(kind))
        z.writestr("README_Author_Guidelines.txt", GUIDELINES.format(
            v=C.TEMPLATE_VERSION, amin=C.MIN_ABSTRACT_WORDS, amax=C.MAX_ABSTRACT_WORDS, kw=C.MIN_KEYWORDS,
            sec=C.MIN_SECTION_WORDS, fields=", ".join(t[0] for t in C.TOPICS)))
    return buf.getvalue()


# ---------------------------------------------------------------------------------------------
# Reading and checking uploads
# ---------------------------------------------------------------------------------------------

def read_paragraphs(data):
    """Return [(style, text)] for every paragraph of a .docx, in order."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    out = []
    for p in root.iter(W + "p"):
        style_el = p.find(f"{W}pPr/{W}pStyle")
        style = style_el.get(W + "val", "") if style_el is not None else ""
        parts = []
        for el in p.iter():
            if el.tag == W + "t" and el.text:
                parts.append(el.text)
            elif el.tag == W + "tab":
                parts.append(" ")
            elif el.tag in (W + "br", W + "cr"):
                parts.append("\n")
        for line in "".join(parts).split("\n"):   # a soft line break counts as a new line
            out.append((style, line.strip()))
    return out


def _norm(text):
    t = re.sub(r"^\s*(\d+(\.\d+)*\.?|[ivx]+\.)\s+", "", text.strip().lower())
    return re.sub(r"[\s:]+$", "", t)


def _is_placeholder(text):
    t = text.strip()
    return t.startswith("[") and t.endswith("]")


def split_sections(paragraphs, spec_sections):
    """Map canonical section name -> text, using the template headings (and common aliases)."""
    lookup = {}
    for name, aliases, _, _ in spec_sections:
        for a in [name] + aliases:
            lookup[a.lower()] = name
    found, current, placeholders = {}, None, set()
    for style, text in paragraphs:
        key = _norm(text)
        is_heading_style = "heading" in style.lower() or style.lower().startswith("heading")
        if key in lookup and (is_heading_style or len(text) <= 60) and lookup[key] not in found:
            current = lookup[key]
            found[current] = []
            continue
        if current is None or not text:
            continue
        if _is_placeholder(text):
            placeholders.add(current)
            continue
        found[current].append(text)
    return {k: "\n".join(v).strip() for k, v in found.items()}, placeholders


def check_document(kind, filename, data, ctx=None):
    """Check one uploaded file. Returns {ok, checks: [{ok, section, msg}], values: {...}}."""
    spec = DOCS[kind]
    checks = []
    ext = os.path.splitext(filename or "")[1].lower()
    max_mb = C.MAX_UPLOAD_MB
    if not data:
        return {"ok": not spec["required"], "checks": [], "values": {}, "empty": True}
    if len(data) > max_mb * 1024 * 1024:
        return {"ok": False, "checks": [{"ok": False, "section": "File", "msg": f"larger than {max_mb} MB"}], "values": {}}
    if not spec["sections"]:
        allowed = spec.get("any_type", ())
        ok = ext in allowed
        if ok and ext == ".pdf" and not data.startswith(b"%PDF"):
            ok = False
        if ok and ext in (".zip", ".docx", ".xlsx") and not zipfile.is_zipfile(io.BytesIO(data)):
            ok = False
        checks.append({"ok": ok, "section": "File", "msg": f"{filename} accepted" if ok else
                       f"must be a valid {' / '.join(allowed)} file"})
        return {"ok": ok, "checks": checks, "values": {}}
    try:
        if ext != ".docx":
            raise ValueError
        paragraphs = read_paragraphs(data)
    except (ValueError, KeyError, zipfile.BadZipFile, ET.ParseError):
        return {"ok": False, "values": {}, "checks": [{"ok": False, "section": "File", "msg":
                f"must be a Word .docx made from the {spec['label']} template (PDF and .doc cannot be checked)"}]}
    sections, placeholders = split_sections(paragraphs, spec["sections"])
    for name, _, rule, _ in spec["sections"]:
        if name not in sections:
            checks.append({"ok": False, "section": name, "msg": f"heading \"{name}\" not found"})
            continue
        text = sections[name]
        if not text:
            msg = "still has the template text" if name in placeholders else "is empty"
            checks.append({"ok": False, "section": name, "msg": msg})
            continue
        problem = rule(text, ctx)
        if problem:
            checks.append({"ok": False, "section": name, "msg": problem})
        else:
            note = "ok"
            if name == "Abstract":
                note = f"ok ({words(text)} words)"
            if name in placeholders:
                note += ", but a [bracketed] placeholder was left; delete it"
            checks.append({"ok": "placeholder" not in note, "section": name, "msg": note})
    ok = all(c["ok"] for c in checks)
    return {"ok": ok, "checks": checks, "values": _values(kind, sections)}


def _values(kind, s):
    if kind == "title_page":
        authors = []
        for line in (s.get("Authors") or "").split("\n"):
            parts = [p.strip() for p in re.split(r"[;|]", line) if p.strip()]
            if not parts:
                continue
            email = next((m.group(0) for m in [EMAIL_RX.search(line)] if m), "")
            orcid = next((m.group(0) for m in [ORCID_RX.search(line)] if m), "")
            authors.append({"name": parts[0], "affiliation": parts[1] if len(parts) > 1 else "", "email": email,
                            "orcid": orcid})
        field = (s.get("Field") or "").strip().rstrip(".")
        field = next((t[0] for t in C.TOPICS if t[0].lower() == field.lower()), field)
        return {"title": " ".join((s.get("Title") or "").split()), "field": field,
                "keywords": ", ".join(k.strip() for k in re.split(r"[,;\n]", s.get("Keywords") or "") if k.strip()),
                "authors": authors}
    if kind == "manuscript":
        body = "\n\n".join(f"{n}\n{s[n]}" for n in ("Introduction", "Methods", "Results", "Discussion", "References")
                           if s.get(n))
        return {"abstract": " ".join((s.get("Abstract") or "").split()), "body": body}
    if kind == "declarations":
        return {"data_statement": s.get("Data availability", ""), "coi_statement": s.get("Competing interests", ""),
                "declarations": {k: s.get(k, "") for k in ("Funding", "Author contributions", "Ethics")}}
    return {}


def check_package(files, ctx=None, kinds=None, require=None):
    """files: kind -> (filename, bytes). Returns (ok, results per kind, merged submission data)."""
    kinds = kinds or ORDER
    results, data = {}, {}
    for kind in kinds:
        fname, blob = files.get(kind, (None, b""))
        res = check_document(kind, fname, blob, ctx)
        required = DOCS[kind]["required"] if require is None else kind in require
        if res.get("empty"):
            res = {"ok": not required, "checks": [{"ok": False, "section": "File", "msg": "required document missing"}]
                   if required else [], "values": {}, "empty": True}
        results[kind] = res
        data.update(res.get("values", {}))
    if "authors" in data:
        me = (ctx or {}).get("user_email", "").lower()
        data["coauthors"] = ", ".join(a["email"] for a in data["authors"] if a["email"] and a["email"].lower() != me)
        data["author_list"] = json.dumps(data.pop("authors"))
    if isinstance(data.get("declarations"), dict):
        data["declarations"] = json.dumps(data["declarations"])
    ok = all(r["ok"] for r in results.values())
    return ok, results, data


# ---------------------------------------------------------------------------------------------
# Storing files
# ---------------------------------------------------------------------------------------------

def store_files(conn, upload_dir, sid, rnd, files, when):
    os.makedirs(upload_dir, exist_ok=True)
    for kind, (fname, blob) in files.items():
        if not blob:
            continue
        ext = os.path.splitext(fname)[1].lower()
        stored = secrets.token_hex(10) + ext
        with open(os.path.join(upload_dir, stored), "wb") as fh:
            fh.write(blob)
        safe_name = re.sub(r"[^\w.\- ]", "_", os.path.basename(fname))[:120] or ("file" + ext)
        conn.execute("INSERT INTO submission_files(submission_id, kind, round, file_name, stored_name, size, uploaded_at)"
                     " VALUES(?,?,?,?,?,?,?)", (sid, kind, rnd, safe_name, stored, len(blob), when))
    conn.commit()


def latest_files(conn, sid):
    """Newest file of each kind."""
    rows = conn.execute("SELECT * FROM submission_files WHERE submission_id=? ORDER BY id", (sid,)).fetchall()
    latest = {}
    for r in rows:
        latest[r["kind"]] = r
    return [latest[k] for k in ORDER if k in latest]


def filled_package(title, field, keywords, authors, abstract, body_words=None, declarations=None):
    """Build a complete, valid set of documents (used by the demo seed and the tests).
    authors: list of (name, affiliation, email)."""
    filler = body_words or ("This section describes the study in enough detail for the automatic checks, "
                            "which ask for at least twenty words in each main section of the manuscript.")
    decl = declarations or {}
    return {
        "title_page": ("Title_Page.docx", build_docx("Title page", [
            ("Title", title), ("Field", field), ("Keywords", keywords),
            ("Authors", "\n".join(f"{n}; {a}; {m}" for n, a, m in authors)),
            ("Corresponding author", f"{authors[0][0]}, {authors[0][2]}")])),
        "manuscript": ("Manuscript.docx", build_docx("Manuscript", [
            ("Abstract", abstract), ("Introduction", filler), ("Methods", filler), ("Results", filler),
            ("Discussion", filler), ("References", "Doe J (2024) An example reference. J Open Sci 1:1.")])),
        "declarations": ("Declarations.docx", build_docx("Declarations", [
            ("Data availability", decl.get("data", "All data and code are on Zenodo (demo link).")),
            ("Competing interests", "None declared."), ("Funding", "None."),
            ("Author contributions", "All authors designed the study and wrote the paper."),
            ("Ethics", "Not applicable.")])),
    }
