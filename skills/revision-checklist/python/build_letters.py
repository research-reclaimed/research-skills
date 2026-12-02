"""Build the change log (response to reviewers) and a cover letter outline as Word files.

Usage:
    python3 build_letters.py DECISIONS.json OUTFOLDER [--corresponding "Name"] [--editor "Name"]
                             [--font Arial] [--allow-incomplete]

Rules this script enforces:
  * It refuses to run until every card in the checklist is marked complete. (--allow-incomplete
    exists only for testing; the files it makes are stamped DRAFT - INCOMPLETE.)
  * The author's responses are copied exactly as written. The script adds no wording of its own
    to the responses.
  * The cover letter is an OUTLINE: bracketed prompts for the author to write, with the author's
    own responses listed underneath for reference. It writes no letter prose.
  * "Author check" cards are not reviewer comments, so they are left out of the change log.

Output (new files, never overwriting): Response_to_Reviewers_<id>_<date>.docx and
Cover_Letter_OUTLINE_<id>_<date>.docx in OUTFOLDER.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

DECISION_WORDS = {"accept": "Accepted", "partly": "Accepted in part", "decline": "Not changed (see response)", "waiting": "Pending"}


def set_font(doc, font, size=11):
    for style_name in ("Normal", "Heading 1", "Heading 2", "Heading 3", "Title"):
        st = doc.styles[style_name]
        st.font.name = font
        if st.element.rPr is not None and st.element.rPr.rFonts is not None:
            st.element.rPr.rFonts.set(qn("w:eastAsia"), font)
        if style_name == "Normal":
            st.font.size = Pt(size)
        st.font.color.rgb = RGBColor(0, 0, 0)


def keep_together(par):
    """Keep this paragraph on the same page as the next one (stops a comment splitting from its response)."""
    par.paragraph_format.keep_with_next = True
    par.paragraph_format.keep_together = True


def order_key(meta_reviewers, item_id, it, position):
    rev = it.get("reviewer", "")
    r = meta_reviewers.index(rev) if rev in meta_reviewers else 99
    lo = it.get("letter_order")
    if lo is None:
        lo = position  # fall back to the order on the page
    return (r, lo, item_id)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decisions")
    ap.add_argument("outfolder")
    ap.add_argument("--corresponding", default="", help="Corresponding author's name, for the cover letter sign-off")
    ap.add_argument("--editor", default="", help="Editor's name, for the salutation")
    ap.add_argument("--font", default="Arial")
    ap.add_argument("--allow-incomplete", action="store_true", help="Testing only")
    a = ap.parse_args()

    dec = json.loads(Path(a.decisions).read_text(encoding="utf-8"))
    meta, items = dec["meta"], dec["items"]

    # Gate: every card complete.
    not_done = [k for k, v in items.items() if not v.get("done")]
    if not_done and not a.allow_incomplete:
        sys.exit(f"Not built: {len(not_done)} card(s) are not marked complete: {', '.join(not_done)}")
    missing_resp = [k for k, v in items.items() if v.get("done") and not (v.get("response") or "").strip()]
    if missing_resp:
        sys.exit(f"Not built: complete cards with no response: {', '.join(missing_resp)}")

    out = Path(a.outfolder)
    out.mkdir(parents=True, exist_ok=True)
    stamp = dt.date.today().isoformat()
    mid = re.sub(r"[^A-Za-z0-9_-]", "_", meta.get("manuscript_id", "manuscript"))
    draft_note = "DRAFT - INCOMPLETE: not every card was complete when this was built." if not_done else ""

    reviewers = [r for r in meta.get("reviewers", []) if r != "Author check"]
    ordered = sorted(
        [(k, v) for k, v in items.items() if v.get("reviewer") != "Author check"],
        key=lambda kv: order_key(meta.get("reviewers", []), kv[0], kv[1], list(items).index(kv[0])),
    )

    # ---------- change log ----------
    doc = Document()
    set_font(doc, a.font)
    if draft_note:
        p = doc.add_paragraph(draft_note)
        p.runs[0].font.highlight_color = WD_COLOR_INDEX.YELLOW
    doc.add_heading("Response to Reviewers", level=1)
    doc.add_paragraph(f"Manuscript {meta.get('manuscript_id', '')}: {meta.get('title', '')}")
    doc.add_paragraph(stamp)
    p = doc.add_paragraph("[Your opening paragraph to the editor and reviewers.]")
    p.runs[0].italic = True
    p.runs[0].font.color.rgb = RGBColor(0x80, 0x80, 0x80)

    for rev in reviewers:
        group = [(k, v) for k, v in ordered if v.get("reviewer") == rev]
        if not group:
            continue
        doc.add_heading(rev, level=2)
        for k, v in group:
            h = doc.add_paragraph()
            h.add_run(f"Comment {k}").bold = True
            keep_together(h)
            c = doc.add_paragraph(v.get("quote", ""))
            c.runs[0].italic = True
            keep_together(c)
            r = doc.add_paragraph()
            r.add_run("Response: ").bold = True
            r.add_run(v.get("response", ""))  # the author's words, unchanged
            keep_together(r)
            edits = [e for e in (v.get("edits") or []) if (e.get("find") or e.get("replace"))]
            hl = v.get("highlight") or []
            status = DECISION_WORDS.get(v.get("decision", ""), "")
            where = v.get("location", "")
            line = f"{status}." if status else ""
            if edits or hl:
                line += f" Changed in: {where}." if where else " Changed in the manuscript (tracked)."
            m = doc.add_paragraph(line.strip())
            if m.runs:
                m.runs[0].font.size = Pt(9)
            m.paragraph_format.space_after = Pt(12)
    cl_path = out / f"Response_to_Reviewers_{mid}_{stamp}.docx"
    if cl_path.exists():
        sys.exit(f"{cl_path.name} already exists; not overwriting. Move or rename it first.")
    doc.save(cl_path)

    # ---------- cover letter outline ----------
    doc = Document()
    set_font(doc, a.font)
    if draft_note:
        p = doc.add_paragraph(draft_note)
        p.runs[0].font.highlight_color = WD_COLOR_INDEX.YELLOW
    note = doc.add_paragraph("OUTLINE. Write each bracketed part in your own words, then delete this line and the reference list at the end.")
    note.runs[0].bold = True
    doc.add_paragraph(stamp)
    doc.add_paragraph(f"Dear {a.editor or '[Editor name]'},")
    prompts = [
        f"[Opening: you are submitting the revised manuscript {meta.get('manuscript_id', '')}, \"{meta.get('title', '')}\", for consideration in {meta.get('journal', '')}.]",
        "[Thank the editor and reviewers.]",
        "[Summarize the main changes in two to four sentences. Your responses below are there to draw from.]",
        "[Say where the detailed responses are (the Response to Reviewers file) and that changes are tracked.]",
        "[Any required statements: originality, author agreement, data availability, competing interests.]",
    ]
    for t in prompts:
        p = doc.add_paragraph(t)
        p.runs[0].italic = True
        p.runs[0].font.color.rgb = RGBColor(0x80, 0x80, 0x80)
    doc.add_paragraph("Sincerely,")
    doc.add_paragraph(a.corresponding or "[Your name]")
    doc.add_heading("For reference (delete before sending): your responses to changes you made", level=3)
    for k, v in ordered:
        if v.get("decision") in ("accept", "partly"):
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"{k} ({v.get('title', '')}): ").bold = True
            p.add_run(v.get("response", ""))
    cv_path = out / f"Cover_Letter_OUTLINE_{mid}_{stamp}.docx"
    if cv_path.exists():
        sys.exit(f"{cv_path.name} already exists; not overwriting. Move or rename it first.")
    doc.save(cv_path)

    print(f"Wrote {cl_path}")
    print(f"Wrote {cv_path}")
    print(f"Change log entries: {len(ordered)} (Author check cards left out: {len(items) - len(ordered)})")


if __name__ == "__main__":
    main()
