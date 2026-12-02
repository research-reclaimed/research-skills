"""Independent check that a tracked-changes draft changed ONLY what the author asked for.

Usage:
    python3 verify_draft.py BASE.docx DECISIONS.json DRAFT.docx --author "Name" [--report audit.html]

Why this exists: people are right to be wary of software editing their manuscript. This program
is a second, separate set of eyes. It does not use AI and does not share code with the program
that made the edits (apply_decisions.py). Given the same files it always gives the same answer.

What it checks (each one PASS or FAIL, explained in plain language in the report):
  1. The original manuscript was not modified (its digital fingerprint matches the one recorded
     when the draft was made).
  2. Nothing outside the manuscript text changed: images, styles, footnotes, comments, headers,
     reference-manager fields, etc. are byte-for-byte identical. The only allowed settings change
     is switching Track Changes on.
  3. If you reject every tracked change, you get the original manuscript back exactly: every
     character, tab and line break, in the same paragraphs, in the same order.
  4. Every character keeps its original formatting (font, bold, italic, size...). The only allowed
     difference is yellow highlighting on sentences the author ticked.
  5. Paragraph settings (styles, spacing, alignment) and section layout are unchanged.
  6. Every tracked change is one the author asked for: its deleted and inserted text match an
     edit in the decisions file, and it carries the author's name. Nothing unexplained.
  7. Every edit the author asked for that could be applied was applied (anything that could not
     be applied is listed, never silently dropped).

Exit code 0 = all checks passed; 1 = at least one failed. The HTML report lists every change.
"""
import argparse
import hashlib
import html
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
q = lambda t: f"{{{W}}}{t}"
TOKENS = {q("tab"): "\t", q("br"): "\n", q("cr"): "\n", q("noBreakHyphen"): "‑", q("softHyphen"): "­"}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(docx):
    with zipfile.ZipFile(docx) as z:
        return {n: z.read(n) for n in z.namelist()}


def in_tag(el, tag):
    return any(a.tag == q(tag) for a in el.iterancestors())


def run_of(el):
    for a in el.iterancestors():
        if a.tag == q("r"):
            return a
    return None


def canon_rpr(run, drop_yellow=False):
    """Formatting of a run as a comparable string."""
    rpr = run.find(q("rPr")) if run is not None else None
    if rpr is None or (len(rpr) == 0 and not rpr.attrib):
        return "", False
    rpr = etree.fromstring(etree.tostring(rpr))
    had_yellow = False
    for h in rpr.findall(q("highlight")):
        if h.get(q("val")) == "yellow" and drop_yellow:
            rpr.remove(h)
            had_yellow = True
    if len(rpr) == 0 and not rpr.attrib:
        return "", had_yellow  # an empty formatting block is the same as none
    return etree.tostring(rpr, method="c14n").decode(), had_yellow


def original_view(p, drop_yellow):
    """Characters of a paragraph as they read with every tracked change REJECTED, each with its
    formatting: text not inside an insertion, plus deleted text."""
    out = []
    for el in p.iter():
        if el.tag == q("t") and not in_tag(el, "ins"):
            chars = el.text or ""
        elif el.tag == q("delText"):
            chars = el.text or ""
        elif el.tag in TOKENS and not in_tag(el, "ins"):
            chars = TOKENS[el.tag]
        else:
            continue
        fmt, yellow = canon_rpr(run_of(el), drop_yellow)
        out.extend((c, fmt, yellow) for c in chars)
    return out


def accepted_text(p):
    s = ""
    for el in p.iter():
        if el.tag == q("t") and not in_tag(el, "del"):
            s += el.text or ""
    return s


def paragraphs(xml_bytes):
    root = etree.fromstring(xml_bytes)
    body = root.find(q("body"))
    return root, body, list(body.iter(q("p")))


def ppr(p):
    x = p.find(q("pPr"))
    return etree.tostring(x, method="c14n").decode() if x is not None else ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("decisions")
    ap.add_argument("draft")
    ap.add_argument("--author", required=True)
    ap.add_argument("--report", help="Where to write the HTML audit report (default: next to the draft)")
    a = ap.parse_args()
    base, draft = Path(a.base), Path(a.draft)
    report = Path(a.report) if a.report else draft.with_name(draft.stem + "_AUDIT.html")
    dec = json.loads(Path(a.decisions).read_text(encoding="utf-8"))
    checks = []  # (name, passed, plain explanation, details)

    def check(name, ok, why, details=None):
        checks.append((name, ok, why, details or []))

    # 1. Original untouched
    man_path = Path(str(draft) + ".manifest.json")
    if man_path.exists():
        man = json.loads(man_path.read_text())
        ok = man.get("base_sha256") == sha256(base)
        check("Original manuscript not modified", ok,
              "The original file's fingerprint (SHA-256) matches the one recorded when the draft was made." if ok
              else "The original file's fingerprint differs from the one recorded when the draft was made. Something changed it.")
        ok = man.get("decisions_sha256") == sha256(a.decisions)
        check("Decisions file is the one used", ok,
              "The decisions file is the same one the draft was built from." if ok
              else "The decisions file differs from the one the draft was built from, so this check may not match the draft.")
    else:
        check("Original manuscript not modified", False, "No fingerprint record (.manifest.json) was found next to the draft, so this cannot be confirmed.")

    B, D = load(base), load(draft)

    # 2. Every other part of the file identical
    diffs = []
    if set(B) != set(D):
        diffs.append(f"Parts added: {sorted(set(D) - set(B))}; parts removed: {sorted(set(B) - set(D))}")
    for name in sorted(set(B) & set(D)):
        if name in ("word/document.xml",):
            continue
        if name == "word/settings.xml":
            s = etree.fromstring(D[name])
            for el in s.findall(q("trackRevisions")):
                s.remove(el)
            sb = etree.fromstring(B[name])
            for el in sb.findall(q("trackRevisions")):
                sb.remove(el)
            if etree.tostring(s, method="c14n") != etree.tostring(sb, method="c14n"):
                diffs.append("word/settings.xml changed beyond switching Track Changes on")
        elif B[name] != D[name]:
            diffs.append(name)
    check("Nothing else in the file changed", not diffs,
          "Images, styles, footnotes, comments, headers, citation fields and all other parts are byte-for-byte identical; the only settings change is Track Changes switched on."
          if not diffs else "These parts of the file differ from the original:", diffs)

    _, bbody, bps = paragraphs(B["word/document.xml"])
    _, dbody, dps = paragraphs(D["word/document.xml"])

    # 3-5. Paragraph-by-paragraph comparison
    allowed_hl = {dec["items"][k]["candidates"][i]["text"] for k, it in dec["items"].items()
                  if it.get("decision") in ("accept", "partly") for i in (it.get("highlight") or [])}
    text_diffs, fmt_diffs, ppr_diffs, bad_hl, hl_found = [], [], [], [], []
    if len(bps) != len(dps):
        text_diffs.append(f"Paragraph count changed: {len(bps)} in the original, {len(dps)} in the draft.")
    for n, (bp, dp) in enumerate(zip(bps, dps), 1):
        bv, dv = original_view(bp, False), original_view(dp, True)
        bt, dt_ = "".join(c for c, _, _ in bv), "".join(c for c, _, _ in dv)
        if bt != dt_:
            text_diffs.append(f"Paragraph {n}: original '{bt[:80]}' vs draft-with-changes-rejected '{dt_[:80]}'")
            continue
        span = ""
        for (c, bf, _), (_, df, yellow) in zip(bv, dv):
            if bf != df:
                fmt_diffs.append(f"Paragraph {n}, character '{c}': formatting differs")
                break
            if yellow and "highlight" not in bf:
                span += c
            elif span:
                (hl_found if span in allowed_hl else bad_hl).append(span)
                span = ""
        if span:
            (hl_found if span in allowed_hl else bad_hl).append(span)
        if ppr(bp) != ppr(dp):
            ppr_diffs.append(f"Paragraph {n}: paragraph settings differ")
    bs, ds = bbody.find(q("sectPr")), dbody.find(q("sectPr"))
    if (etree.tostring(bs, method="c14n") if bs is not None else b"") != (etree.tostring(ds, method="c14n") if ds is not None else b""):
        ppr_diffs.append("Page/section layout differs")
    check("Reject all changes = original text", not text_diffs,
          "With every tracked change rejected, the draft reads exactly like the original: every character, tab and line break, in the same paragraphs." if not text_diffs
          else "With every tracked change rejected, the draft does NOT match the original. Text was changed without being tracked:", text_diffs[:20])
    check("Formatting unchanged", not fmt_diffs,
          "Every character keeps its original font, size, bold, italic, superscript and other formatting." if not fmt_diffs
          else "Formatting changed in these places:", fmt_diffs[:20])
    check("Paragraph and page layout unchanged", not ppr_diffs,
          "Paragraph styles, spacing, alignment and page layout are identical." if not ppr_diffs else "Layout changed:", ppr_diffs[:20])
    check("Only ticked sentences highlighted", not bad_hl and Counter(hl_found) == Counter(allowed_hl & set(hl_found)) and set(hl_found) == allowed_hl,
          f"Yellow highlighting appears only on the {len(allowed_hl)} sentence(s) the author ticked." if not bad_hl and set(hl_found) == allowed_hl
          else "Highlighting does not match the ticked sentences.",
          [f"Unexpected: '{x[:80]}'" for x in bad_hl] + [f"Ticked but not highlighted: '{x[:80]}'" for x in allowed_hl - set(hl_found)])

    # 6. Every tracked change is authorized
    base_ids = {e.get(q("id")) for e in etree.fromstring(B["word/document.xml"]).iter(q("ins"), q("del"))}
    edits = []
    for k, it in dec["items"].items():
        if it.get("decision") in ("accept", "partly"):
            for e in it.get("edits") or []:
                if e.get("find") or e.get("replace"):
                    edits.append((k, e.get("find", ""), e.get("replace", ""), e.get("insert_after", "")))
    found, unexplained, wrong_author = [], [], []
    for p_no, dp in enumerate(dps, 1):
        kids = list(dp)
        i = 0
        while i < len(kids):
            el = kids[i]
            if el.tag in (q("del"), q("ins")) and el.get(q("id")) not in base_ids:
                deleted = inserted = ""
                group = []
                if el.tag == q("del"):
                    deleted = "".join(t.text or "" for t in el.iter(q("delText")))
                    group.append(el)
                    if i + 1 < len(kids) and kids[i + 1].tag == q("ins") and kids[i + 1].get(q("id")) not in base_ids:
                        i += 1
                        inserted = "".join(t.text or "" for t in kids[i].iter(q("t")))
                        group.append(kids[i])
                else:
                    inserted = "".join(t.text or "" for t in el.iter(q("t")))
                    group.append(el)
                for g in group:
                    if g.get(q("author")) != a.author:
                        wrong_author.append(f"Paragraph {p_no}: change by '{g.get(q('author'))}'")
                match = [k for k, f, r, anc in edits if f == deleted and r == inserted and (f or anc)]
                ctx = accepted_text(dp)
                (found if match else unexplained).append((p_no, deleted, inserted, match[0] if match else "", ctx))
            i += 1
    check("Every tracked change was requested by the author", not unexplained and not wrong_author,
          f"All {len(found)} tracked changes match an edit the author typed in the checklist, and all carry the name '{a.author}'."
          if not unexplained and not wrong_author else "Some tracked changes do not match any edit the author asked for:",
          [f"Paragraph {p}: deleted '{d[:60]}' / inserted '{s[:60]}'" for p, d, s, _, _ in unexplained] + wrong_author)

    # 7. Every requested edit that could be applied was applied
    used = Counter(k for *_, k, _ in found)
    not_applied = [f"{k}: '{(f or anc)[:60]}'" for k, f, r, anc in edits if not any(m == k and fd == f and ins == r for _, fd, ins, m, _ in found)]
    reported = man.get("problems", []) if man_path.exists() else []
    check("Every requested edit is accounted for", len(not_applied) == len(reported),
          "Every edit the author asked for is either in the draft or listed as a problem that needs the author's attention."
          if len(not_applied) == len(reported) else "Some requested edits are missing from the draft and were not reported:",
          [f"Not in the draft: {x}" for x in not_applied])

    # ---------- report ----------
    passed = all(ok for _, ok, _, _ in checks)
    rows = "".join(
        f"<tr class='{'ok' if ok else 'bad'}'><td>{'PASS' if ok else 'FAIL'}</td><td><b>{html.escape(n)}</b><br>{html.escape(why)}"
        + (f"<ul>{''.join(f'<li>{html.escape(d)}</li>' for d in det)}</ul>" if det else "") + "</td></tr>"
        for n, ok, why, det in checks)
    changes = "".join(
        f"<tr><td>{html.escape(k)}</td><td>{p}</td><td class='del'>{html.escape(d) or '&mdash;'}</td><td class='ins'>{html.escape(s) or '&mdash;'}</td>"
        f"<td class='ctx'>{html.escape(c[:160])}{'&hellip;' if len(c) > 160 else ''}</td></tr>"
        for p, d, s, k, c in found)
    hls = "".join(f"<li>{html.escape(x)}</li>" for x in hl_found)
    probs = "".join(f"<li>{html.escape(x)}</li>" for x in reported)
    report.write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Change audit: {html.escape(draft.name)}</title>
<style>body{{font-family:Arial,Helvetica,sans-serif;max-width:1100px;margin:24px auto;padding:0 20px;color:#1d2733;line-height:1.45}}
.banner{{padding:14px 18px;border-radius:8px;font-size:18px;font-weight:bold;color:#fff;background:{'#2f7d4a' if passed else '#b23b3b'}}}
table{{border-collapse:collapse;width:100%;margin:10px 0 24px;font-size:14px}}td,th{{border:1px solid #d9dee4;padding:6px 8px;vertical-align:top;text-align:left}}
tr.ok td:first-child{{color:#2f7d4a;font-weight:bold}}tr.bad td:first-child{{color:#b23b3b;font-weight:bold}}
.del{{color:#b23b3b;text-decoration:line-through}}.ins{{color:#1f5fa8;text-decoration:underline}}.ctx{{color:#5b6876;font-size:13px}}</style></head><body>
<div class="banner">{'PASSED: the draft changed only what the author asked for.' if passed else 'FAILED: the draft contains changes the author did not ask for. Do not use it.'}</div>
<p><b>Original:</b> {html.escape(base.name)}<br><b>Draft:</b> {html.escape(draft.name)}<br><b>Author's decisions:</b> {html.escape(Path(a.decisions).name)}<br>
<b>Tracked-change author:</b> {html.escape(a.author)}</p>
<p>This report was made by <code>verify_draft.py</code>, a separate program that does not use AI and does not share code with the program that made the edits.
Run it again on the same files and you will get the same result.</p>
<h2>Checks</h2><table>{rows}</table>
<h2>Every tracked change in the draft ({len(found) + len(unexplained)})</h2>
<table><tr><th>Card</th><th>Paragraph</th><th>Deleted</th><th>Inserted</th><th>Paragraph as it will read</th></tr>{changes}</table>
<h2>Sentences highlighted ({len(hl_found)})</h2><ul>{hls or '<li>None</li>'}</ul>
<h2>Edits that could not be applied ({len(reported)})</h2><ul>{probs or '<li>None</li>'}</ul>
</body></html>""", encoding="utf-8")

    for n, ok, why, det in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {n}")
        for d in det[:5]:
            print("        ", d)
    print(f"Report: {report}")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()
