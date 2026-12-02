#!/usr/bin/env python3
"""Match receipt files to the charges on a PCard statement.

Usage: match_receipts.py "<statement.pdf>" <folder> [<folder> ...] [--days N] [--json out.json]

Scans each folder (not recursive) for PDFs and images. A file is a candidate for a charge when the
charge amount appears in the file name or in the PDF text; a vendor word in the name/text makes it a
strong match. Images have no text, so they only match by file name - look at unmatched images yourself.
--days N limits the scan to files modified in the last N days (use for ~/Downloads).
"""
import hashlib
import json
import os
import re
import sys
import time

import pymupdf

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_statement import parse  # noqa: E402

IMG = (".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".gif", ".webp")
SKIP_NAME = re.compile(r"statement|coversheet|cover sheet|pcard receipts|to-do", re.I)
STOP = {"SP", "MKTPL", "THE", "FOR", "INC", "LLC", "COM", "STORE", "AND"}


def is_pdf(path):
    try:
        with open(path, "rb") as f:
            return f.read(5) == b"%PDF-"
    except OSError:
        return False


def file_info(path):
    name = os.path.basename(path)
    text = ""
    kind = "image" if name.lower().endswith(IMG) else ("pdf" if is_pdf(path) else None)
    if kind is None:
        return None
    if kind == "pdf":
        try:
            doc = pymupdf.open(path, filetype="pdf")
            text = "\n".join(p.get_text() for p in doc)
        except Exception as e:  # unreadable / encrypted
            text = ""
            print(f"  (could not read {name}: {e})", file=sys.stderr)
    with open(path, "rb") as f:
        digest = hashlib.md5(f.read()).hexdigest()
    return {"path": path, "name": name, "kind": kind, "text": text, "md5": digest,
            "has_text": bool(text.strip())}


def amount_patterns(amount):
    a = abs(amount)
    plain = f"{a:.2f}"
    comma = f"{a:,.2f}"
    return {plain, comma}


def vendor_words(vendor):
    words = re.findall(r"[A-Z][A-Z&\-]{2,}", vendor.upper())
    return [w for w in words if w not in STOP]


def has_amount(hay, pats):
    # amount must not be glued to other digits (so 45.14 does not match 145.14 or 45.149)
    return any(re.search(r"(?<![\d.,])" + re.escape(p) + r"(?!\d)", hay) for p in pats)


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        sys.exit(__doc__)
    days = None
    out_json = None
    if "--days" in args:
        i = args.index("--days"); days = float(args[i + 1]); del args[i:i + 2]
    if "--json" in args:
        i = args.index("--json"); out_json = args[i + 1]; del args[i:i + 2]
    statement, folders = args[0], args[1:]
    st = parse(statement)

    files, seen = [], {}
    for folder in folders:
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if not os.path.isfile(path) or name.startswith((".", "~$")) or SKIP_NAME.search(name):
                continue
            if days is not None and time.time() - os.path.getmtime(path) > days * 86400:
                continue
            info = file_info(path)
            if not info:
                continue
            if info["md5"] in seen:
                seen[info["md5"]].setdefault("duplicates", []).append(path)
                continue
            seen[info["md5"]] = info
            files.append(info)

    used = set()
    results = []
    for c in st["charges"]:
        row = {**c, "strong": [], "weak": []}
        if c["kind"] == "fee":
            row["status"] = "no receipt needed (fee)"
            results.append(row)
            continue
        pats = amount_patterns(c["amount"])
        vw = vendor_words(c["vendor"])
        for f in files:
            hay_name = f["name"]
            amt_hit = has_amount(hay_name, pats) or has_amount(f["text"], pats)
            ven_hit = any(w.lower() in (hay_name + " " + f["text"]).lower() for w in vw)
            if amt_hit and ven_hit:
                row["strong"].append(f["path"])
            elif amt_hit:
                row["weak"].append(f["path"])
        row["status"] = "FOUND" if row["strong"] else ("CHECK (amount only)" if row["weak"] else "MISSING")
        used.update(row["strong"] + row["weak"])
        results.append(row)

    print(f"Statement {st['meta'].get('statement_date')}  total {st['meta'].get('printed_total')}  "
          f"(parse {'OK' if st['meta']['total_ok'] else 'MISMATCH'})\n")
    for r in results:
        print(f"#{r['n']:<2} {r['tran']} {r['vendor'][:28]:28} {r['amount']:>9.2f}  {r['status']}")
        for p in r["strong"]:
            print(f"      = {p}")
        for p in r["weak"]:
            print(f"      ? {p}")
    unmatched = [f for f in files if f["path"] not in used]
    if unmatched:
        print("\nFiles not matched to any charge (look at images and scans by eye):")
        for f in unmatched:
            tag = "image" if f["kind"] == "image" else ("scan, no text" if not f["has_text"] else "pdf")
            print(f"      - {f['path']}  [{tag}]")
    dups = [(f["path"], f["duplicates"]) for f in files if f.get("duplicates")]
    if dups:
        print("\nIdentical copies (same content):")
        for p, d in dups:
            print(f"      {p}  ==  {', '.join(d)}")
    if out_json:
        with open(out_json, "w") as fh:
            json.dump({"meta": st["meta"], "charges": results,
                       "unmatched": [f["path"] for f in unmatched]}, fh, indent=2)
        print("\nWrote", out_json)


if __name__ == "__main__":
    main()
