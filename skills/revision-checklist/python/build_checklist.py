"""Build the revision checklist page from a comments file.

Usage:
    python3 build_checklist.py comments.json Revision_Checklist.html

What it does, step by step:
  1. Reads comments.json (the reviewer comments, one "item" per comment, written by Claude
     during the skill's Step 3).
  2. Checks every item has the fields the page needs, and that no item id is repeated.
  3. Puts the comments into template.html (which sits one folder up from this script).
  4. Writes one self-contained .html file you open in any browser. Nothing is uploaded.

What to check afterwards: the script prints how many cards it wrote, per reviewer.
That number should match the number of separate comments in the decision letter.
"""
import json
import sys
from collections import Counter
from pathlib import Path

REQUIRED = ["id", "section", "reviewer", "title", "quote"]


def main(comments_path: str, out_path: str) -> None:
    data = json.loads(Path(comments_path).read_text(encoding="utf-8"))

    # Step 2: basic checks, so a broken comments file fails loudly instead of making a broken page.
    ids = [it.get("id") for it in data["items"]]
    dupes = [i for i, n in Counter(ids).items() if n > 1]
    if dupes:
        sys.exit(f"Repeated item ids: {dupes}")
    section_ids = {s["id"] for s in data["sections"]}
    for it in data["items"]:
        missing = [f for f in REQUIRED if not it.get(f)]
        if missing:
            sys.exit(f"Item {it.get('id')} is missing {missing}")
        if it["section"] not in section_ids:
            sys.exit(f"Item {it['id']} points to unknown section {it['section']}")
        # Guard the author-only rule: suggestions must not carry ready-made replacement text.
        if "suggested_text" in it or "rewrite" in it:
            sys.exit(f"Item {it['id']} contains replacement text. Suggestions must be ideas only.")

    # Step 3: insert the data into the template.
    template = (Path(__file__).resolve().parent.parent / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")  # keep the HTML parser happy
    html = template.replace("/*__DATA__*/null", payload, 1)
    if html == template:
        sys.exit("Placeholder not found in template.html")

    # Step 4: write the page.
    Path(out_path).write_text(html, encoding="utf-8")
    per_rev = Counter(it["reviewer"] for it in data["items"])
    print(f"Wrote {out_path}: {len(data['items'])} cards")
    for rev, n in per_rev.items():
        print(f"  {rev}: {n}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
