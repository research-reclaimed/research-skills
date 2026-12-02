#!/usr/bin/env python3
"""Parse a URI PCard statement PDF (the one the department administrator sends) into a charge table.

Usage: parse_statement.py "<statement.pdf>" [--json out.json]

Prints one row per statement line and checks the rows sum to the printed total.
Each charge gets: n, post, tran, ref, vendor, city, state, amount, kind
kind = charge | fee (international transaction fee, no receipt needed) | credit (refund)
Fees carry parent = n of the charge with the same reference number.
"""
import json
import re
import sys

import pymupdf

# Columns are right-aligned; these are the right edges (x1) of each column.
COLS = [(95, "post"), (127, "tran"), (230, "ref"), (357, "vendor"), (459, "city"), (491, "state"), (9999, "amount")]
DATE = re.compile(r"^\d\d/\d\d$")


def col_for(x1):
    for edge, name in COLS:
        if x1 <= edge:
            return name


def parse(path):
    doc = pymupdf.open(path)
    rows, meta = [], {"file": path}
    for page in doc:
        text = page.get_text()
        m = re.search(r"Statement Date:\s*(\d{4}-\d\d-\d\d)", text)
        if m:
            meta["statement_date"] = m.group(1)
        m = re.search(r"Card Number:\s*\*+(\d{4})", text)
        if m:
            meta["card_last4"] = m.group(1)
        m = re.search(r"Transaction Totals:\s*(-?[\d,]+\.\d\d)", text)
        if m:
            meta["printed_total"] = float(m.group(1).replace(",", ""))

        # Group words into visual lines (the post date sits ~0.4pt lower than the rest of its row),
        # then read each line left to right.
        lines = []
        for w in sorted(page.get_text("words"), key=lambda w: w[1]):
            if lines and abs(w[1] - lines[-1][0][1]) < 3:
                lines[-1].append(w)
            else:
                lines.append([w])
        words = [w for line in lines for w in sorted(line, key=lambda w: w[0])]
        header_y = next((w[1] for w in words if w[4] == "Reference"), None)
        totals_y = next((w[1] for w in words if w[4] == "Totals:"), 1e9)
        if header_y is None:
            continue
        cur = None
        for x0, y0, x1, y1, w, *_ in words:
            if y0 <= header_y + 5 or y0 >= totals_y - 5:
                continue
            c = col_for(x1)
            if c == "post" and DATE.match(w):
                cur = {k: [] for _, k in COLS}
                rows.append(cur)
            if cur is None:
                continue
            cur[c].append(w)

    charges = []
    for i, r in enumerate(rows, 1):
        amt = float("".join(r["amount"]).replace(",", "") or 0)
        vendor = " ".join(r["vendor"])
        city = " ".join(r["city"])
        is_fee = "INTERNATIONAL" in vendor and "FEE" in (vendor + " " + city)
        charges.append({
            "n": i,
            "post": " ".join(r["post"]),
            "tran": " ".join(r["tran"]),
            "ref": "".join(r["ref"]),
            "vendor": "INTERNATIONAL TRANSACTION FEE" if is_fee else vendor,
            "city": "" if is_fee else city,
            "state": " ".join(r["state"]),
            "amount": amt,
            "kind": "fee" if is_fee else ("credit" if amt < 0 else "charge"),
        })
    for c in charges:
        if c["kind"] == "fee":
            parent = next((p for p in charges if p["ref"] == c["ref"] and p["kind"] != "fee"), None)
            c["parent"] = parent["n"] if parent else None
    meta["row_sum"] = round(sum(c["amount"] for c in charges), 2)
    meta["total_ok"] = abs(meta["row_sum"] - meta.get("printed_total", float("nan"))) < 0.005
    return {"meta": meta, "charges": charges}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    out = parse(sys.argv[1])
    m = out["meta"]
    print(f"Statement date {m.get('statement_date')}  card ...{m.get('card_last4')}")
    print(f"{'#':>2}  {'Post':5} {'Tran':5} {'Vendor':30} {'City':16} {'Amount':>9}  Kind")
    for c in out["charges"]:
        note = c["kind"] + (f" (goes with #{c['parent']})" if c.get("parent") else "")
        print(f"{c['n']:>2}  {c['post']:5} {c['tran']:5} {c['vendor'][:30]:30} {c['city'][:16]:16} {c['amount']:>9.2f}  {note}")
    print(f"Rows sum to {m['row_sum']:.2f}; statement prints {m.get('printed_total')}  ->  {'OK' if m['total_ok'] else 'MISMATCH - check the parse'}")
    if "--json" in sys.argv:
        path = sys.argv[sys.argv.index("--json") + 1]
        with open(path, "w") as f:
            json.dump(out, f, indent=2)
        print("Wrote", path)
    sys.exit(0 if m["total_ok"] else 1)


if __name__ == "__main__":
    main()
