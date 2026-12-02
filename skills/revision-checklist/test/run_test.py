"""End-to-end test of the revision-checklist skill on made-up (dummy) data.

Run:  python3 test/run_test.py      (from the skill folder)

It makes a small fake manuscript and fake checklist decisions in test/_out/, then runs every step:
  1. build_checklist.py   builds the HTML page from a dummy comments file
  2. apply_decisions.py   --check, then writes the tracked-changes draft
  3. build_letters.py     refuses while a card is incomplete, then builds the Word files
  4. verify_draft.py      passes the honest draft, then catches six kinds of secret tampering
and checks the results. Each check prints PASS or FAIL. Nothing outside test/_out/ is touched.

The key check for the tracked draft: if you REJECT every tracked change you must get the
original text back exactly, and if you ACCEPT them you must get the intended new text.
"""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from docx import Document
from docx.shared import Pt
from lxml import etree

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
OUT = HERE / "_out"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
q = lambda t: f"{{{W}}}{t}"
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not ok else ""))


def run(args, expect_ok=True):
    r = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)
    if expect_ok and r.returncode != 0:
        print(r.stdout, r.stderr)
    return r


# ---------- 1. dummy manuscript: runs split mid-word, italics, a table, a repeated phrase ----------
def make_manuscript(path):
    d = Document()
    d.styles["Normal"].font.name = "Times New Roman"
    d.add_paragraph("A dummy study of clay on algae")
    p = d.add_paragraph("Cells of ")
    p.add_run("Karenia brevis").italic = True
    p.add_run(" declined 60% at Ti4 and were eliminated by Ti")
    p.add_run("48").bold = True  # 'Ti48' is split across two runs on purpose
    p.add_run(". Communities did not vary.")
    p = d.add_paragraph("Samples were filtered on ")
    p.add_run("0.7-mm").bold = True
    p.add_run(" GF/F filters at Ti0.")
    d.add_paragraph("This result suggests the effect was short-lived. Values at Ti24 were similar.")
    d.add_paragraph("A red tide formed and the red tide persisted.")
    d.add_paragraph("MCII preserved non-target phytoplankton. More work is needed.")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text = "Ti0"
    t.cell(0, 1).text = "Ti48"
    d.save(path)


ORIGINAL = [
    "A dummy study of clay on algae",
    "Cells of Karenia brevis declined 60% at Ti4 and were eliminated by Ti48. Communities did not vary.",
    "Samples were filtered on 0.7-mm GF/F filters at Ti0.",
    "This result suggests the effect was short-lived. Values at Ti24 were similar.",
    "A red tide formed and the red tide persisted.",
    "MCII preserved non-target phytoplankton. More work is needed.",
    "Ti0", "Ti48",
]
EXPECTED = [
    "A dummy study of clay on algae",
    "Cells of Karenia brevis declined 60% at T4 and were eliminated by T48. ",
    "Samples were filtered on 0.7-µm GF/F filters at T0.",
    "This result suggests the effect was short-lived. Values at T24 were similar.",
    "A red tide formed and the red tide persisted.",  # ambiguous edit must NOT be applied
    "MCII preserved non-target phytoplankton. More work is needed. Longer studies are planned. Heading added last.",
    "T0", "T48",
]


def para_texts(docx_path, mode):
    """Text of every paragraph after accepting ('accept') or rejecting ('reject') all tracked changes."""
    with zipfile.ZipFile(docx_path) as z:
        root = etree.fromstring(z.read("word/document.xml"))
    out = []
    for p in root.iter(q("p")):
        s = ""
        for el in p.iter():
            inside_del = any(a.tag == q("del") for a in el.iterancestors())
            inside_ins = any(a.tag == q("ins") for a in el.iterancestors())
            if el.tag == q("t") and not inside_del and not (mode == "reject" and inside_ins):
                s += el.text or ""
            if el.tag == q("delText") and mode == "reject":
                s += el.text or ""
        out.append(s)
    return [x for x in out if x]


# ---------- 2. dummy comments and decisions (same structure the page exports) ----------
COMMENTS = {
    "meta": {"title": "A dummy study", "manuscript_id": "TEST-0001", "journal": "Journal of Testing",
             "decision": "Minor revision", "decision_date": "2026-12-01", "due_date": "2027-01-10",
             "base_file": "dummy_manuscript.docx", "storage_key": "revchk_TEST-0001",
             "reviewers": ["Reviewer 1", "Reviewer 2", "Author check"],
             "id_legend": [["R1-1", "Reviewer 1, comment 1"]], "notes": ["Dummy data for testing."]},
    "sections": [{"id": "all", "title": "All comments", "intro": ""}],
    "items": [
        {"id": "R1-1", "section": "all", "reviewer": "Reviewer 1", "title": "Rename Ti labels", "quote": "Use T48 not Ti48.", "letter_order": 1},
        {"id": "R1-2", "section": "all", "reviewer": "Reviewer 1", "title": "Filter typo", "quote": "0.7-mm should be 0.7-µm.", "letter_order": 2},
        {"id": "R1-3", "section": "all", "reviewer": "Reviewer 1", "title": "Overclaim", "quote": "Communities did vary.", "letter_order": 3},
        {"id": "R2-1", "section": "all", "reviewer": "Reviewer 2", "title": "Results vs Discussion", "quote": "Too much interpretation in Results.", "kind": "highlight",
         "candidates": [{"where": "Results", "text": "This result suggests the effect was short-lived.", "why": "interpretive"}], "letter_order": 1},
        {"id": "R2-2", "section": "all", "reviewer": "Reviewer 2", "title": "Future work", "quote": "Say what comes next.", "letter_order": 2},
        {"id": "R2-3", "section": "all", "reviewer": "Reviewer 2", "title": "Red tide wording", "quote": "Avoid 'red tide'.", "letter_order": 3},
        {"id": "R2-4", "section": "all", "reviewer": "Reviewer 2", "title": "Missing text", "quote": "Fix a sentence that isn't there.", "letter_order": 4},
        {"id": "R2-5", "section": "all", "reviewer": "Reviewer 2", "title": "Subsections (do last)", "quote": "Add subsections.", "kind": "deferred", "letter_order": 5},
        {"id": "R2-6", "section": "all", "reviewer": "Reviewer 2", "title": "Declined", "quote": "Add a new experiment.", "letter_order": 6},
        {"id": "AC-1", "section": "all", "reviewer": "Author check", "title": "Internal check", "quote": "(not from a reviewer)"},
    ],
}


def decisions(all_done=True):
    S = lambda **k: {"decision": "accept", "edits": [], "highlight": [], "response": "Author response.", "note": "", "done": True, **k}
    E = lambda find, replace, g=False, after="": {"find": find, "replace": replace, "global": g, "insert_after": after}
    st = {
        "R1-1": S(edits=[E("Ti0", "T0", True), E("Ti4", "T4", True), E("Ti24", "T24", True), E("Ti48", "T48", True)], response="We renamed all time labels."),
        "R1-2": S(edits=[E("0.7-mm", "0.7-µm")], response="Corrected the pore size."),
        "R1-3": S(edits=[E("Communities did not vary.", "")], response="We removed this sentence."),
        "R2-1": S(highlight=[0], response="We flagged interpretive sentences."),
        "R2-2": S(edits=[E("", " Longer studies are planned.", False, "More work is needed.")], response="Added a future-work sentence."),
        "R2-3": S(edits=[E("red tide", "bloom")], response="Ambiguous on purpose."),
        "R2-4": S(edits=[E("This sentence does not exist.", "x")], response="Not-found on purpose."),
        "R2-5": S(edits=[E("", " Heading added last.", False, "Longer studies are planned.")], response="Added at the end."),
        "R2-6": S(decision="decline", response="Beyond the scope of this study."),
        "AC-1": S(decision="decline", response="Checked; no change."),
    }
    if not all_done:
        st["R2-6"]["done"] = False
    items = {}
    for it in COMMENTS["items"]:
        items[it["id"]] = {"reviewer": it["reviewer"], "title": it["title"], "quote": it["quote"], "location": "",
                           "letter_order": it.get("letter_order"), "kind": it.get("kind", ""),
                           "candidates": it.get("candidates", []), **st[it["id"]]}
    return {"meta": COMMENTS["meta"], "exported_at": "2026-12-02T00:00:00Z", "items": items}


# ---------- 3. run everything ----------
if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()
base, draft = OUT / "dummy_manuscript.docx", OUT / "dummy_manuscript_v2_tracked.docx"
make_manuscript(base)
(OUT / "comments.json").write_text(json.dumps(COMMENTS, indent=1))
(OUT / "decisions_incomplete.json").write_text(json.dumps(decisions(False), indent=1))
(OUT / "decisions.json").write_text(json.dumps(decisions(True), indent=1))
base_bytes = base.read_bytes()

r = run([SKILL / "python/build_checklist.py", OUT / "comments.json", OUT / "checklist.html"])
check("checklist page builds", r.returncode == 0 and (OUT / "checklist.html").exists(), r.stderr)
bad = dict(COMMENTS, items=COMMENTS["items"] + [dict(COMMENTS["items"][0], id="X-1", rewrite="pasteable text")])
(OUT / "bad_comments.json").write_text(json.dumps(bad))
r = run([SKILL / "python/build_checklist.py", OUT / "bad_comments.json", OUT / "bad.html"], expect_ok=False)
check("checklist refuses a card carrying replacement text", r.returncode != 0)

r = run([SKILL / "python/apply_decisions.py", base, OUT / "decisions.json", draft, "--author", "Test Author", "--check"])
check("--check writes nothing", r.returncode == 0 and not draft.exists(), r.stderr)
r = run([SKILL / "python/apply_decisions.py", base, OUT / "decisions.json", base, "--author", "Test Author"], expect_ok=False)
check("refuses to overwrite the base manuscript", r.returncode != 0)
r = run([SKILL / "python/apply_decisions.py", base, OUT / "decisions.json", draft, "--author", "Test Author"])
print(r.stdout)
check("tracked draft written", r.returncode == 0 and draft.exists(), r.stderr)
check("base manuscript unchanged", base.read_bytes() == base_bytes)
check("ambiguous edit reported, not applied", "appears 2 times" in r.stdout)
check("missing text reported", "text not found" in r.stdout)
check("highlight applied", "Highlighted: 1" in r.stdout)

rej, acc = para_texts(draft, "reject"), para_texts(draft, "accept")
check("REJECT all changes gives the original text", rej == ORIGINAL, f"{rej}")
check("ACCEPT all changes gives the intended text", acc == EXPECTED, f"{acc}")
with zipfile.ZipFile(draft) as z:
    xml = z.read("word/document.xml").decode()
    settings = z.read("word/settings.xml").decode()
check("changes carry the author's name", 'w:author="Test Author"' in xml and "Claude" not in xml)
check("Ti4 did not match inside Ti48", xml.count("<w:delText") == 9, f"delText count {xml.count('<w:delText')}")
check("italic run kept italic", "Karenia brevis" in xml)
check("yellow highlight present", 'w:highlight w:val="yellow"' in xml)
check("track changes switched on", "trackRevisions" in settings)
try:
    Document(draft)
    check("draft reopens as a valid Word file", True)
except Exception as e:
    check("draft reopens as a valid Word file", False, str(e))

r = run([SKILL / "python/build_letters.py", OUT / "decisions_incomplete.json", OUT / "letters_blocked"], expect_ok=False)
check("letters refused while a card is incomplete", r.returncode != 0 and not (OUT / "letters_blocked").exists(), r.stdout)
r = run([SKILL / "python/build_letters.py", OUT / "decisions.json", OUT / "letters", "--corresponding", "Test Author", "--editor", "Dr. Editor"])
print(r.stdout)
check("letters built when all cards complete", r.returncode == 0, r.stderr)
cl = next((OUT / "letters").glob("Response_to_Reviewers_*.docx"))
cv = next((OUT / "letters").glob("Cover_Letter_OUTLINE_*.docx"))
cl_text = "\n".join(p.text for p in Document(cl).paragraphs)
cv_text = "\n".join(p.text for p in Document(cv).paragraphs)
check("change log has every reviewer comment (9)", cl_text.count("Comment ") == 9, cl_text)
check("author responses copied word for word", "Beyond the scope of this study." in cl_text and "We renamed all time labels." in cl_text)
check("Author check cards left out of change log", "AC-1" not in cl_text)
check("reviewer order kept (R1 before R2, by letter order)", cl_text.index("R1-3") < cl_text.index("R2-1") < cl_text.index("R2-6"))
check("cover letter is an outline with prompts", "OUTLINE" in cv_text and "[Summarize the main changes" in cv_text)
check("cover letter uses Arial", Document(cv).styles["Normal"].font.name == "Arial")
r = run([SKILL / "python/build_letters.py", OUT / "decisions.json", OUT / "letters"], expect_ok=False)
check("letters never overwrite an existing file", r.returncode != 0)

# ---------- 4. the independent checker (verify_draft.py) ----------
def verify(draft_path, report_name):
    return run([SKILL / "python/verify_draft.py", base, OUT / "decisions.json", draft_path, "--author", "Test Author",
                "--report", OUT / report_name], expect_ok=False)


r = verify(draft, "audit_clean.html")
print(r.stdout)
check("checker PASSES the honest draft", r.returncode == 0 and (OUT / "audit_clean.html").exists(), r.stdout)


def tamper(name, change_document=None, change_part=None):
    """Copy the honest draft and secretly alter it, the way a rogue edit would."""
    bad = OUT / f"tampered_{name}.docx"
    with zipfile.ZipFile(draft) as zin, zipfile.ZipFile(bad, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "word/document.xml" and change_document:
                root = etree.fromstring(data)
                change_document(root)
                data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
            if change_part and info.filename == change_part[0]:
                data = change_part[1](data)
            zout.writestr(info, data)
    shutil.copyfile(Path(str(draft) + ".manifest.json"), Path(str(bad) + ".manifest.json"))
    return bad


def silent_word_change(root):  # change a word with NO tracked change ("A dummy" -> "A sneaky")
    for t in root.iter(q("t")):
        if "dummy study" in (t.text or ""):
            t.text = t.text.replace("dummy", "sneaky")
            return


def silent_bold(root):  # make an untouched sentence bold, untracked
    for t in root.iter(q("t")):
        if "red tide formed" in (t.text or ""):
            r = t.getparent()
            rpr = r.find(q("rPr"))
            if rpr is None:
                rpr = etree.Element(q("rPr"))
                r.insert(0, rpr)
            etree.SubElement(rpr, q("b"))
            return


def unrequested_tracked_change(root):  # a properly tracked change, but nobody asked for it
    for p in root.iter(q("p")):
        if "red tide formed" in "".join(t.text or "" for t in p.iter(q("t"))):
            ins = etree.SubElement(p, q("ins"))
            ins.set(q("id"), "99999"); ins.set(q("author"), "Test Author"); ins.set(q("date"), "2026-12-02T00:00:00Z")
            r = etree.SubElement(ins, q("r")); t = etree.SubElement(r, q("t")); t.text = " This was never requested."
            return


def deleted_paragraph(root):  # remove a whole paragraph, untracked
    for p in root.iter(q("p")):
        if "red tide formed" in "".join(t.text or "" for t in p.iter(q("t"))):
            p.getparent().remove(p)
            return


def stray_highlight(root):  # highlight a sentence the author did not tick
    for t in root.iter(q("t")):
        if "red tide formed" in (t.text or ""):
            r = t.getparent()
            rpr = r.find(q("rPr"))
            if rpr is None:
                rpr = etree.Element(q("rPr"))
                r.insert(0, rpr)
            h = etree.SubElement(rpr, q("highlight")); h.set(q("val"), "yellow")
            return


cases = [
    ("a word changed without tracking", tamper("silent_word", silent_word_change), "Reject all changes = original text"),
    ("formatting changed without tracking", tamper("silent_bold", silent_bold), "Formatting unchanged"),
    ("a tracked change nobody asked for", tamper("unrequested", unrequested_tracked_change), "Every tracked change was requested"),
    ("a paragraph deleted", tamper("deleted_para", deleted_paragraph), "Reject all changes = original text"),
    ("a sentence highlighted that was not ticked", tamper("stray_highlight", stray_highlight), "Only ticked sentences highlighted"),
    ("the styles part altered", tamper("styles", change_part=("word/styles.xml", lambda d: d.replace(b"Times New Roman", b"Comic Sans MS"))), "Nothing else in the file changed"),
]
for label, bad, expected_fail in cases:
    r = verify(bad, f"audit_{bad.stem}.html")
    caught = r.returncode != 0 and f"FAIL  {expected_fail}" in r.stdout
    check(f"checker CATCHES {label}", caught, r.stdout)

# Changing the original after the draft was made must also be caught.
orig_copy = OUT / "original_backup.docx"
shutil.copyfile(base, orig_copy)
with open(base, "ab") as fh:
    fh.write(b"\0")
r = verify(draft, "audit_base_changed.html")
check("checker CATCHES the original file being modified", r.returncode != 0 and "FAIL  Original manuscript not modified" in r.stdout, r.stdout)
shutil.copyfile(orig_copy, base)

print(f"\n{sum(results)} of {len(results)} checks passed.")
sys.exit(0 if all(results) else 1)
