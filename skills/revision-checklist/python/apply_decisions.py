"""Apply the author's checklist decisions to a Word manuscript as tracked changes.

Usage:
    python3 apply_decisions.py BASE.docx DECISIONS.json OUT.docx --author "Name" [--check]

What it does, step by step:
  1. Reads the decisions file exported from the checklist page ("Export my decisions").
  2. For every edit the author entered, finds the exact "text to change" in the manuscript.
     - A normal edit must match exactly once; if it matches zero or several times it is
       skipped and reported, so nothing lands in the wrong place.
     - An edit marked "change every occurrence" is applied everywhere it matches.
     - An edit with no "text to change" is an insertion after the sentence given in
       "insert after".
  3. Writes each change as a Word tracked change (a deletion plus an insertion) under the
     author's name, so the author and co-authors can accept or reject it in Word.
  4. Highlights (yellow) any sentences the author ticked on "highlight" cards.
  5. Applies cards marked as deferred ("do last") after everything else.
  6. Saves a NEW file. The base file is never changed.

--check only reports what would happen; it writes nothing.

Matching is exact and whole-word ('Ti4' does not match inside 'Ti48').\nLimits (reported, never silently skipped): a match must sit inside one paragraph; text inside
existing tracked changes, hyperlinks or fields is not searched.
"""
import argparse
import copy
import datetime as dt
import json
import shutil
import sys
import zipfile
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
q = lambda tag: f"{{{W}}}{tag}"
BREAK = "\u0000"  # stands in for anything we must not match across (existing changes, links)


def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


# ---------- reading the text of a paragraph ----------
def run_text(r):
    return "".join(t.text or "" for t in r.findall(q("t")))


def segments(p):
    """List of (run, start, end) for plain runs directly in the paragraph, plus the paragraph's
    searchable text. Existing tracked changes, hyperlinks and fields become a BREAK character."""
    segs, text = [], ""
    for child in p:
        if child.tag == q("r"):
            s = run_text(child)
            segs.append((child, len(text), len(text) + len(s)))
            text += s
        elif child.tag in (q("ins"), q("del"), q("hyperlink"), q("fldSimple"), q("smartTag"), q("sdt")):
            text += BREAK
    return segs, text


def segments_accepted(p):
    """Like segments(), but as the paragraph reads with all tracked changes accepted: runs inside
    insertions count, deletions do not. Returns (run, start, end, ins_element_or_None)."""
    segs, text = [], ""
    for child in p:
        if child.tag == q("r"):
            s = run_text(child)
            segs.append((child, len(text), len(text) + len(s), None))
            text += s
        elif child.tag == q("ins"):
            for r in child.findall(q("r")):
                s = run_text(r)
                segs.append((r, len(text), len(text) + len(s), child))
                text += s
        elif child.tag in (q("hyperlink"), q("fldSimple"), q("smartTag"), q("sdt")):
            text += BREAK
    return segs, text


def split_run(r, offset):
    """Split run r into two runs at text position offset; returns the second run.
    Keeps every child (text, tabs, breaks) in its original order: items before the split point
    stay in the first run, items after it go to the second, and the text element that straddles
    the point is cut in two."""
    content = [c for c in r if c.tag != q("rPr")]
    r2 = copy.deepcopy(r)
    for el in (r, r2):
        for c in [c for c in el if c.tag != q("rPr")]:
            el.remove(c)
    pos = 0
    for c in content:
        if c.tag == q("t"):
            txt = c.text or ""
            if pos + len(txt) <= offset:
                r.append(c)
            elif pos >= offset:
                r2.append(c)
            else:
                cut = offset - pos
                a, b = copy.deepcopy(c), copy.deepcopy(c)
                a.text, b.text = txt[:cut], txt[cut:]
                for t in (a, b):
                    t.set(XML_SPACE, "preserve")
                r.append(a)
                r2.append(b)
            pos += len(txt)
        else:
            (r if pos < offset else r2).append(c)
    r.addnext(r2)
    return r2


def isolate(p, start, end):
    """Make run boundaries fall exactly at start and end; return the runs covering [start, end)."""
    for pos in (start, end):
        for r, a, b in segments(p)[0]:
            if a < pos < b:
                split_run(r, pos - a)
                break
    return [r for r, a, b in segments(p)[0] if a >= start and b <= end and b > a]


# ---------- writing tracked changes ----------
class Tracker:
    def __init__(self, author, start_id):
        self.author, self.next_id = author, start_id
        self.date = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    def wrapper(self, tag):
        el = etree.Element(q(tag))
        el.set(q("id"), str(self.next_id))
        el.set(q("author"), self.author)
        el.set(q("date"), self.date)
        self.next_id += 1
        return el

    def new_run(self, model_run, text):
        r = etree.Element(q("r"))
        rpr = model_run.find(q("rPr")) if model_run is not None else None
        if rpr is not None:
            r.append(copy.deepcopy(rpr))
        t = etree.SubElement(r, q("t"))
        t.text = text
        t.set(XML_SPACE, "preserve")
        return r

    def replace(self, runs, new_text):
        """Wrap runs in a tracked deletion and add a tracked insertion after it."""
        d = self.wrapper("del")
        runs[0].addprevious(d)
        for r in runs:
            for t in r.findall(q("t")):
                t.tag = q("delText")
            d.append(r)
        if new_text:
            ins = self.wrapper("ins")
            ins.append(self.new_run(runs[0], new_text))
            d.addnext(ins)

    def insert_after(self, run, new_text):
        ins = self.wrapper("ins")
        ins.append(self.new_run(run, new_text))
        run.addnext(ins)


def highlight(runs):
    for r in runs:
        rpr = r.find(q("rPr"))
        if rpr is None:
            rpr = etree.Element(q("rPr"))
            r.insert(0, rpr)
        for old in rpr.findall(q("highlight")):
            rpr.remove(old)
        h = etree.SubElement(rpr, q("highlight"))
        h.set(q("val"), "yellow")


# ---------- the main job ----------
def find_in(text, needle, start=0):
    """Find needle as a whole word: if it starts or ends with a letter or digit, the character
    just outside it must not be one (so 'Ti4' does not match inside 'Ti48')."""
    i = text.find(needle, start)
    while i != -1:
        before = text[i - 1] if i > 0 else " "
        after = text[i + len(needle)] if i + len(needle) < len(text) else " "
        ok_left = not (needle[0].isalnum() and before.isalnum())
        ok_right = not (needle[-1].isalnum() and after.isalnum())
        if ok_left and ok_right:
            return i
        i = text.find(needle, i + 1)
    return -1


def find_all(paras, needle):
    hits = []
    for p in paras:
        _, text = segments(p)
        i = find_in(text, needle)
        while i != -1:
            hits.append((p, i))
            i = find_in(text, needle, i + len(needle))
    return hits


def find_anchor(paras, anchor):
    hits = []
    for p in paras:
        _, text = segments_accepted(p)
        i = find_in(text, anchor)
        while i != -1:
            hits.append((p, i + len(anchor)))
            i = find_in(text, anchor, i + len(anchor))
    return hits


def insertion_point(p, end):
    """Element after which new text goes so it follows the anchor. None if the anchor ends in
    the middle of text that was itself inserted earlier."""
    for r, a, b, ins in segments_accepted(p)[0]:
        if a < end <= b:
            if ins is not None:
                last = ins.findall(q("r"))[-1]
                return ins if (end == b and r is last) else None
            if end < b:
                split_run(r, end - a)
            return r
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("decisions")
    ap.add_argument("out")
    ap.add_argument("--author", required=True, help="Name shown on the tracked changes")
    ap.add_argument("--check", action="store_true", help="Report only; write nothing")
    a = ap.parse_args()

    base, out = Path(a.base), Path(a.out)
    if base.resolve() == out.resolve():
        sys.exit("The output must be a new file; the base manuscript is never overwritten.")
    lock = base.with_name("~$" + base.name[2:])
    if lock.exists():
        print(f"WARNING: {lock.name} exists, so the base file may be open in Word. Reading it anyway; it is not changed.")

    dec = json.loads(Path(a.decisions).read_text(encoding="utf-8"))
    with zipfile.ZipFile(base) as z:
        doc = etree.fromstring(z.read("word/document.xml"))
    body = doc.find(q("body"))
    paras = list(body.iter(q("p")))
    used_ids = [int(x) for x in doc.xpath("//w:ins/@w:id | //w:del/@w:id", namespaces={"w": W}) if str(x).isdigit()]
    tr = Tracker(a.author, max(used_ids + [0]) + 1000)

    items = list(dec["items"].items())
    items.sort(key=lambda kv: kv[1].get("kind") == "deferred")  # deferred cards last

    applied, problems, highlighted = [], [], []
    for item_id, it in items:
        if it.get("decision") not in ("accept", "partly"):
            continue
        for n, e in enumerate(it.get("edits") or [], 1):
            find, new, glob, anchor = e.get("find", ""), e.get("replace", ""), e.get("global"), e.get("insert_after", "")
            label = f"{item_id} edit {n}"
            if not find.strip() and not new.strip():
                continue
            if "\n" in find:
                problems.append(f"{label}: the text to change spans more than one paragraph. Split it into one edit per paragraph.")
                continue
            if not find:  # insertion
                hits = find_anchor(paras, anchor) if anchor else []
                if len(hits) != 1:
                    problems.append(f"{label}: insertion needs an 'insert after' sentence that appears exactly once (found {len(hits)}).")
                    continue
                p, end = hits[0]
                if not a.check:
                    spot = insertion_point(p, end)
                    if spot is None:
                        problems.append(f"{label}: the 'insert after' sentence ends inside text added earlier; use a sentence that ends at the end of that addition.")
                        continue
                    tr.insert_after(spot, new)
                applied.append(f"{label}: inserted after '{anchor[:50]}'")
                continue
            hits = find_all(paras, find)
            if not hits:
                problems.append(f"{label}: text not found: '{find[:70]}'")
                continue
            if len(hits) > 1 and not glob:
                problems.append(f"{label}: text appears {len(hits)} times; tick 'change every occurrence' or use a longer passage: '{find[:60]}'")
                continue
            if not a.check:
                for p, _ in hits:  # re-search each paragraph after every change, because offsets move
                    while True:
                        _, text = segments(p)
                        i = find_in(text, find)
                        if i == -1:
                            break
                        tr.replace(isolate(p, i, i + len(find)), new)
            applied.append(f"{label}: {'deleted' if not new else 'replaced'} {len(hits)}x '{find[:50]}'")
        for idx in it.get("highlight") or []:
            text = it["candidates"][idx]["text"]
            hits = find_all(paras, text)
            if len(hits) != 1:
                problems.append(f"{item_id} highlight {idx + 1}: found {len(hits)} times, not highlighted: '{text[:60]}'")
                continue
            if not a.check:
                p, i = hits[0]
                highlight(isolate(p, i, i + len(text)))
            highlighted.append(f"{item_id}: '{text[:60]}'")

    print(f"Edits {'that would be ' if a.check else ''}applied: {len(applied)}")
    for x in applied:
        print("  ", x)
    print(f"Highlighted: {len(highlighted)}")
    for x in highlighted:
        print("  ", x)
    print(f"Problems (not applied): {len(problems)}")
    for x in problems:
        print("  ", x)
    if a.check:
        return

    # Write the new file: copy everything, replace document.xml, and switch on Track Changes
    # so co-authors' later edits are tracked too.
    shutil.copyfile(base, out)
    with zipfile.ZipFile(base) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "word/document.xml":
                data = etree.tostring(doc, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif info.filename == "word/settings.xml":
                s = etree.fromstring(data)
                if s.find(q("trackRevisions")) is None:
                    s.insert(0, etree.Element(q("trackRevisions")))
                data = etree.tostring(s, xml_declaration=True, encoding="UTF-8", standalone=True)
            zout.writestr(info, data)
    manifest = {
        "base_file": str(base), "base_sha256": sha256(base), "decisions_file": str(a.decisions),
        "decisions_sha256": sha256(Path(a.decisions)), "output_file": str(out), "author": a.author,
        "applied": applied, "highlighted": highlighted, "problems": problems,
    }
    Path(str(out) + ".manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print(f"Wrote {out}")
    print(f"Wrote {out}.manifest.json (fingerprints for verify_draft.py)")


if __name__ == "__main__":
    main()
