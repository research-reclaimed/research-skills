---
name: revision-checklist
description: Turn a journal's revise-and-resubmit decision into a local, step-by-step HTML checklist - one card per reviewer comment with the reviewer's exact words, the current manuscript text, what the data show, and suggestions as jumping-off points (never replacement text) - where the author makes every decision and writes every change. Then builds a tracked-changes draft from the author's own edits, and only after every card is complete, a Word change log (response to reviewers) and cover letter. Use when the user mentions a revise-and-resubmit, major or minor revision, reviewer comments, a decision letter, a response to reviewers, a rebuttal letter, or runs /revision-checklist.
---

# Revision checklist

A revise-and-resubmit letter can hold fifty separate requests. This skill lays them out as one
page the author can work through in sittings. **The author writes every word that goes into the
manuscript and the response letter.** Claude organizes, finds the relevant text, checks the
data, finds candidate sources, and offers ideas. It never drafts replacement text.

Explain each step in plain language. The user is a researcher, not a programmer.

## What it needs
- The decision letter. Either the **Gmail connector** (to find it) or the user pastes it in.
- The manuscript version the reviewers read, as a .docx.
- Optional: the project's raw data, for checking reviewer questions about numbers.
- Optional: a scholarly literature connector (OpenAlex-based, Web of Science, Scopus) for candidate references.
- `template.html` and `python/build_checklist.py` in this skill's folder. Python 3. The checklist needs only the standard library; Step 7 needs `python-docx` and `lxml` (`pip install python-docx`).

## Ground rules
0. **Prove it changed only what the author asked.** Every draft goes out with the independent
   audit report from Step 7.3. A draft that fails any check is never handed over.
1. **Author-only text.** Suggestions say *what* to address and *why*. They never include a sentence
   the author could paste into the manuscript or the response letter. This rule covers typos too:
   say "the reviewer is right, GF/F filters are 0.7 µm", not the corrected sentence. The
   reviewer's own proposed wording may be quoted, because it is theirs.
2. **Exceptions only by the author's choice.** If the author has already decided a mechanical change
   (for example, renaming a label everywhere), it may be pre-filled as a find-and-replace, and the
   card says when and how they decided it.
3. **Facts are labeled.** Every finding says where it came from (a file, a sheet, a calculation) and
   how confident you are. Separate data, literature, and your own arithmetic or assumptions.
4. **No made-up explanations.** If the data show a pattern but not its cause, say "we don't know"
   and label any possibilities as untested.
5. **References are leads, not additions.** Candidate references come from a scholarly database,
   with the DOI and a direct quote from the abstract that supports the point. Never add, drop or
   swap a reference in the manuscript; the author does that in their reference manager.
6. **Raw data are read-only.** Read them, never edit them. Anything you download (for example
   public tide or weather data) goes in a new `data_raw/<source>/` folder with a README recording
   the source URL, date, station or dataset IDs, units and caveats, and the files set read-only.
7. **No AI record in the manuscript.** Tracked changes carry the author's name. No AI wording in
   the manuscript, change log, cover letter, or commit messages.
8. **Nothing is sent.** Emails to co-authors are saved as drafts for the author to send.

## Step 1. Find the decision
Search Gmail for the journal's decision email (for example, the manuscript number, the journal
name, or "decision on submission"). Show the author the subject, date and due date, and confirm
it is the right one. If the reviews are only in the submission system, ask the author to paste them.

## Step 2. Find the manuscript the reviewers read
Look for the most recent submitted version (the files uploaded for this round). Before reading
any Word file, check for a `~$` lock file (it means the file is open). Extract the text with a
read-only method (for example `textutil -convert txt -stdout` on macOS). Confirm the file with the
author. Note whether it already contains tracked changes.

## Step 3. Interview the author
Ask, in one round, only what changes the output:
- Data or analysis requests: should you check the project's data folder, flag items for
  co-authors, or both?
- Restructuring requests (moving sections, new subsections, shortening): how should they show
  in tracked changes, and should any wait until the end?
- Global changes (renaming labels, terminology): already decided, or decide on the cards?
- Anything sensitive about co-authors or the reviewers to keep off the page.

## Step 4. Write the comments file
Make a working folder next to the manuscript (for example `<Journal>-REVISION_<MonYYYY>/_work/`)
and write `comments.json`. Its structure:

```
meta: title, manuscript_id, journal, decision, decision_date, due_date (YYYY-MM-DD),
      base_file, storage_key (unique, e.g. "revchk_<manuscript_id>"), reviewers [...], notes [...],
      id_legend [[code, meaning], ...]  # shown at the top of the page; explain every id pattern used
sections: [{id, title, intro}]   # group by manuscript part or theme, not by reviewer
items: one per separate comment:
  id            e.g. "R2-5" (reviewer 2, comment 5); "AC-1" for author checks
  section       a section id
  reviewer      "Associate Editor", "Reviewer 1", ... or "Author check"
  title         short plain description of the request
  quote         the reviewer's exact words
  location      where in the manuscript
  current       the exact current manuscript text it refers to ("" if none)
  findings      [what the data or files show, with source and confidence]
  needs         what is missing and who likely has it
  suggestions   [ideas only, never replacement text]
  confidence    how sure you are, and why
  refs          [{cite, doi, quote}] candidate references with an abstract quote
  tags          e.g. Text, Data needed, Figure, Reference, Global, Do last
  kind          optional: "highlight" (author ticks sentences to highlight) or "deferred"
  candidates    for kind "highlight": [{where, text, why}]
  prefill_edits only for changes the author already decided: [{find, replace, global}]
  letter_order  position of the comment in the decision letter (orders the change log)
```

Rules for the items:
- **One card per separate request**, so the change log maps one-to-one. When two reviewers ask the
  same thing, keep both cards and cross-reference them.
- Copy `current` text exactly from the manuscript, so it can be matched when edits are applied.
- Read the whole manuscript before writing suggestions. Look for places where the Abstract,
  Results and Discussion disagree, especially on statements the reviewers questioned. Add
  these as "Author check" cards, clearly labeled as not from the reviewers.
- If a reviewer quotes text that isn't in the author's file, say so on the card.

## Step 5. Build and test the page
```
python3 <skill>/python/build_checklist.py comments.json Revision_Checklist_<id>.html
```
The script refuses to build if an id repeats, a field is missing, or an item carries replacement
text. Check that the printed card counts per reviewer match the decision letter. Open the page
and test one card: a decision, an edit, a response, then Mark complete. Tell the author the full
path of the page.

How the page works (tell the author):
- Decisions save automatically in that browser. **Export my decisions** downloads a .json file,
  which is both the backup and what Step 7 reads. Import restores it on another computer.
- A card can be marked complete only when it has a decision and a response to the reviewer.
- "Add an edit starting from the current text" copies the current passage into the left box only.
  The author's side always starts empty.

## Step 6. Data and co-author requests
- For items only co-authors can answer, offer a **draft** email (never sent) that forwards the
  decision letter and lists exactly what is needed. Keep it short and specific.
- For public data a reviewer asks about (tides, weather, river discharge), offer to fetch it. Save
  it with provenance as in ground rule 6, summarize it on the card, and remove that item from any
  co-author request.

## Step 7. After the author exports (not before)
When the author says the checklist is done and gives you the exported .json:
1. **Check it first** (writes nothing):
   `python3 <skill>/python/apply_decisions.py BASE.docx decisions.json NEW.docx --author "Author Name" --check`
   It lists every edit it can apply and every problem: text not found, text found more than once
   without "change every occurrence", a passage spanning two paragraphs, or an insertion anchor
   that isn't unique. Bring each problem back to the author. Don't guess a fix.
2. **Tracked-changes draft:** run the same command without `--check`. It writes a NEW file
   (it refuses to overwrite the base). Every edit is a Word tracked change under the author's
   name. Matching is exact and whole-word, so 'Ti4' never hits 'Ti48'. Ticked "highlight"
   sentences turn yellow. Deferred ("do last") cards are applied last, and their insertion
   anchors can be sentences added earlier in the same run. Track Changes is switched on in
   the new file so co-authors' edits are tracked too.
3. **Independent check (always run; never skip, never hand over a draft that fails):**
   `python3 <skill>/python/verify_draft.py BASE.docx decisions.json NEW.docx --author "Author Name"`
   This is a separate program that does not use AI and shares no code with the editing step.
   It proves the draft changed only what the author asked for:
   - the original file was not modified (fingerprint match);
   - every other part of the file (images, styles, footnotes, comments, citation fields) is
     byte-for-byte identical;
   - rejecting every tracked change gives back the original text exactly;
   - formatting and layout are unchanged, except yellow on the sentences the author ticked;
   - every tracked change matches an edit the author typed, under the author's name;
   - every requested edit is either in the draft or listed as a problem.
   It writes `<draft>_AUDIT.html`, a plain-language report listing every tracked change next to
   the card it came from. Give the author the report with the draft. If any check fails, stop,
   show the failure, and don't hand over the draft. Then ask the author to open the draft in
   Word and look. Never script Word itself.
4. **Change log and cover letter:**
   `python3 <skill>/python/build_letters.py decisions.json OUTFOLDER --corresponding "Name" --editor "Name" --font Arial`
   It refuses to run until every card is complete. The change log lists each reviewer comment
   with the author's response copied exactly. Author-check cards are left out. Order follows
   each card's `letter_order` if set (set it in Step 4 to match the decision letter).
   The cover letter is an outline: bracketed prompts plus the author's own responses for
   reference. It contains no prose written by Claude. Neither file is ever overwritten.
   If the project has an earlier response letter, compare formats and offer to match it.

To test the whole pipeline on made-up data: `python3 <skill>/test/run_test.py` (34 checks, including six deliberate tampering cases the checker must catch; output
goes to `test/_out/`, which git ignores).

## Step 8. Wrap up
Write or update the working folder's README "Pick up here" section: where the checklist is, what
is waiting on whom, and the due date.
