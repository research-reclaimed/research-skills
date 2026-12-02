#!/usr/bin/env python3
"""Write the one-page Word to-do for a PCard month (Arial throughout, Arial 10 in the table).

Usage: make_todo.py <todo.json> "<out.docx>"

todo.json:
{
  "month": "September 2026", "due": "Tuesday, October 6, 2026 (4 pm)",
  "posted_from": "08/26/2026", "posted_to": "09/25/2026",
  "total": "1,234.56",
  "admin": "Pat",   (administrator's first name; optional)
  "packet": "Smith PCard Receipts Sept26.pdf",
  "coversheet": "Smith PCard Coversheet Sept26.pdf",
  "charges": [{"n": 1, "post": "09/02", "vendor": "AMAZON MKTPL", "amount": "45.14",
               "comment": "Toner for lab printer - Start-up", "note": ""}],
  "open_items": ["..."]
}
"""
import json
import os
import sys

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt


def set_font(run, size, bold=False):
    run.font.name = "Arial"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Arial")
    run.font.size = Pt(size)
    run.bold = bold


def para(doc, text, size=11, bold=False, style=None):
    p = doc.add_paragraph(style=style)
    set_font(p.add_run(text), size, bold)
    p.paragraph_format.space_after = Pt(4)
    return p


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    d = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    folder = os.path.dirname(os.path.abspath(out))
    if os.path.exists(os.path.join(folder, "~$" + os.path.basename(out)[2:])) or \
       os.path.exists(os.path.join(folder, "~$" + os.path.basename(out))):
        sys.exit(f"{out} is open in Word - close it first, or pass the changes on by hand instead.")

    admin = d.get("admin") or "your administrator"
    doc = Document()
    doc.styles["Normal"].font.name = "Arial"
    para(doc, f"PCard to-do: {d['month']}", 14, True)
    para(doc, f"Due to {admin}: {d['due']}     Statement total: ${d['total']}", 11, True)

    para(doc, "Part 1. Comments in eCampus Financials", 12, True)
    steps = [
        "Log in to eCampus Financials.",
        "Go to Main Menu > Purchasing > Procurement Cards > Reconcile > Reconcile PCard Statement.",
        "Delete the dates that are filled in under Transaction Date (leave both boxes empty).",
        f"Set Posted Date from {d['posted_from']} to {d['posted_to']} and click Search. "
        f"You should see {len(d['charges'])} lines, the same as the table below.",
        "For each line, click the speech bubble, paste the comment from the table, and click OK.",
        "Click Save at the bottom of the page. You are done when every speech bubble shows lines in it.",
    ]
    for s in steps:
        para(doc, s, 11, style="List Number")

    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for cell, h in zip(t.rows[0].cells, ["#", "Posted", "Vendor", "Amount", "Comment to paste"]):
        set_font(cell.paragraphs[0].add_run(h), 10, True)
    for c in d["charges"]:
        cells = t.add_row().cells
        comment = c.get("comment", "") + (f"\n({c['note']})" if c.get("note") else "")
        for cell, v in zip(cells, [c["n"], c["post"], c["vendor"], f"${c['amount']}", comment]):
            set_font(cell.paragraphs[0].add_run(str(v)), 10)
    for row in t.rows:
        for cell, w in zip(row.cells, [0.3, 0.6, 1.5, 0.8, 3.3]):
            cell.width = int(w * 914400)

    para(doc, "")
    para(doc, "Part 2. Sign the coversheet", 12, True)
    for s in [
        f"Open \"{d['coversheet']}\" in Adobe Acrobat (right-click the file > Open With > Adobe Acrobat).",
        f"Check that Total Charges per Statement reads ${d['total']}.",
        "Click the Cardholder Signature box, choose your digital ID, and click Sign.",
        "When Acrobat asks where to save, keep the same folder and add -SIGNED to the end of the name.",
    ]:
        para(doc, s, 11, style="List Number 2")

    para(doc, f"Part 3. Send to {admin}", 12, True)
    for s in [
        f"Open Gmail > Drafts and open the reply to the PCard email from {admin}.",
        f"Attach two files from this month's folder: \"{d['packet']}\" and the -SIGNED coversheet.",
        "Read the grant list in the draft, then press Send.",
    ]:
        para(doc, s, 11, style="List Number 3")

    if d.get("open_items"):
        para(doc, "Still open", 12, True)
        for s in d["open_items"]:
            para(doc, s, 11, style="List Bullet")

    doc.save(out)
    print("Wrote", out)


if __name__ == "__main__":
    main()
