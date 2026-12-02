---
name: pcard
description: Build the monthly URI P-Card reconciliation packet for your department administrator - find the month's statement, track down every receipt (P-Card folder, Downloads, Gmail, lab members' emails), file them by month, combine them into the single receipts PDF, draft the eCampus comments with funds, and draft the reply. Use whenever the user mentions P-Card / PCard receipts, the monthly statement or coversheet, "process my pcard", or runs /pcard (optionally with a month, e.g. /pcard September).
---

# Monthly P-Card packet

The cardholder usually gets only a few days. The goal is that they only do the things a person must do:
download a few attachments, confirm funds, paste comments in eCampus, sign the coversheet, attach two
files, press Send.

## Mac or Windows
The workflow is the same on both; the commands below are written for a Mac. On **Windows**:
- Python is usually `python` or `py`, not `python3`. Use whichever runs.
- The skill folder is `%USERPROFILE%\.claude\skills\pcard\` and Downloads is `%USERPROFILE%\Downloads`.
- To open a web page or file for the user, use `start "" "<url or path>"` instead of `open "<url>"`
  (Linux: `xdg-open`).
- Say Ctrl+P where these notes say Cmd+P, and "send the photo to your computer" where they say AirDrop.
- Word lock files (`~$name.docx`) and Adobe Acrobat signing work the same way.
Windows use is untested as of October 2026: if a command fails, read the error, adapt it, and tell the user.

## Settings (read first)
Read `settings.md` in this skill's folder. It holds the cardholder's name, card last 4, the department
administrator's name and email, the P-Card folder, the usual funds/grants, and lab members who use the card.
**If `settings.md` does not exist, this is the first run:** copy `settings.example.md` to `settings.md`, ask
the user for each value (one short round of questions), fill it in, then continue. Everywhere below,
"the admin", "the cardholder", `<P-Card folder>`, `<LastName>` and the funds come from `settings.md`.

- Folder: `<P-Card folder>/P-Card-<year>/<YYYY-MM Mon>/`
  (e.g. `P-Card-2026/2026-09 Sep/`). Year and month are those of the **statement date**. Create as needed.
- Scripts: the same five scripts come in two versions, `python/` and `R/`, with the same arguments and
  output. Use the language in `settings.md` ("Scripts in: R or Python"); if it is blank, ask once and
  record the answer.
  - **Python:** `python3 ~/.claude/skills/pcard/python/<script>.py ...` Needs `pymupdf`, `pillow`,
    `python-docx` (if an import fails: `pip3 install pymupdf pillow python-docx`).
  - **R:** `Rscript ~/.claude/skills/pcard/R/<script>.R ...` Needs pdftools, qpdf, magick, officer,
    jsonlite, xml2, processx; each script stops with the one `install.packages()` line it needs.
  - The commands below are written in Python form. For R, swap `python3 .../python/<name>.py` for
    `Rscript .../R/<name>.R`; every argument stays the same.
  - Ask before installing anything. Paths assume the skill is installed at `~/.claude/skills/pcard/`;
    adjust if it lives elsewhere (e.g. inside a plugin).
- URI P-Card (JPMorgan). Cycle closes about the 25th; statements post about the 29th; due about 5
  business days later. The department administrator (approver) emails the statement and a prefilled
  coversheet.

## What the administrator needs (GSO process, spring 2026; edit if your department differs)
1. In eCampus Financials (Main Menu > Purchasing > Procurement Cards > Reconcile > Reconcile PCard
   Statement), search the cycle's Posted Date range and check every statement charge is there.
2. A speech-bubble comment on each charge: **what was bought + what it is for + which grant**.
   ("whiteboard supplies and binders for lab - Start-up", not "Amazon".)
3. Save.
4. Email the admin **one PDF with all receipts** and the **signed coversheet**.

## Rules learned the hard way
- **International transaction fee**: rides with its parent charge (same reference number). No receipt.
  Same grant as the parent. Say so in the reply so nobody chases it.
- **Refunds / credits** (negative lines): include evidence (refund email). Put it last in the packet.
  The statement may show the processor's name, not the product (CACTUS = Paperpal).
- **Acceptable receipt** (Controller): shows vendor name, itemized list with each price, total charged,
  and ship-to address. An order confirmation without prices is not enough.
- **Conference registration and anything travel-related** belongs on the TCard with a TA, not the PCard.
  If one shows up, flag it to the cardholder and mention it in the reply.
- **No receipt anywhere** -> Missing Receipt Form (ask the admin for the current form). Last resort.
- Two identical amounts on one statement (e.g. two Staples 69.66) need two different receipts.
- Usual funds/grants are listed in `settings.md`. Suggest, never decide: the cardholder confirms the fund
  for every charge.

## Standing rules
- Never send email. Drafts only.
- Never delete, overwrite or edit a receipt. Move and rename only; if a name is taken, add `-2`.
- Receipts must be original content. Never retype, summarize or "clean up" a receipt.
- Keep all working files in the month folder, never the scratchpad or /tmp.
- Don't rebuild the Word to-do if a `~$` lock file shows it is open; say what changed instead.
- Instructions for the cardholder are numbered, click-by-click, with what they will see.
- Do not run extra checks beyond this workflow without asking.

## Workflow

### 1. Find the cycle
Search Gmail: `from:<admin email> subject:PCard newer_than:40d` and
`from:<card program notice address> newer_than:40d` (if your card office sends a cycle notice, it gives
the cycle end and due date). Tell the user the month, the due date, and how many days are left.

**Early mode** - the admin hasn't sent the statement yet (e.g. the skill is run on the 1st or mid-month): say so,
then do step 3c for the dates since the last statement date and file what turns up into the coming month's
`receipts/` folder. Stop there; the rest waits for the statement.

### 2. Statement and coversheet
The Gmail connector cannot download attachments. If the two files are not already in the month folder or
`~/Downloads`, give the user the email's `viewUrl` and the two file names and ask them to download both. Then
move them from `~/Downloads` into the month folder (keep the admin's file names) and run:

    python3 ~/.claude/skills/pcard/python/parse_statement.py "<statement.pdf>"

It must end with `OK` (rows sum to the printed total). If not, read the PDF yourself and stop to sort it out.
Check the coversheet's prefilled "Total Charges per Statement" and "Statement End Date" against the
statement (read the form fields with pymupdf `page.widgets()`); say so in the reply if they differ.
Posted Date range for eCampus = day after the previous statement date through this statement date.

### 3. Hunt receipts for every charge
a. Folder and Downloads:

       python3 ~/.claude/skills/pcard/python/match_receipts.py "<statement.pdf>" "<month folder>" "<month folder>/receipts" "<P-Card-year folder>"
       python3 ~/.claude/skills/pcard/python/match_receipts.py "<statement.pdf>" ~/Downloads --days 45

   `=` vendor and amount both match; `?` amount only - open it and check. Images and scans have no text:
   look at unmatched ones with Read.
b. Receipts are sometimes saved without ".pdf" on the name; the script still reads them. Add `.pdf` when filing.
c. Gmail, for each charge still missing. Search a window from 5 days before the transaction date to the
   post date. Try, in turn: the vendor (`from:amazon "Ordered"`, `from:paperpile`, `receipt OR invoice
   OR order <vendor>`), the amount in quotes (`"45.14"`, and `"1,651.55"` with comma), and mail from lab
   members who use the card (`from:(<lab member emails from settings.md>) (receipt OR invoice OR order)`;
   ask who else bought things this cycle). Amazon charges are per shipment, so an order can split
   across lines; match on the shipment total in the "Final Details / Invoice" page, not the order email.
   Keep searches narrow (one vendor or one amount, `pageSize` 10). A generic "receipt OR invoice" search
   pulls in personal mail and hundreds of threads - don't run it.
   - Receipt is an **attachment** -> goes on the user's download list (step 4).
   - Receipt **is the email body** and it shows vendor, items, prices, total -> make the PDF:
     `get_thread` with `messageFormat: FULL_CONTENT`. If the result was saved to a file, run
     `email_to_pdf.py --json <that file> --message <id> --out "<month folder>/receipts/<name>.pdf"`.
     If it came back inline, Write the `htmlBody` **verbatim** to `<month folder>/receipts/_body.html`, run
     `email_to_pdf.py --html ... --from ... --to ... --date ... --subject ... --out ...`, then remove
     `_body.html`. If the HTML is too long to copy exactly, don't: put it on the download list as
     "open this email, press Cmd+P, Save as PDF". Open the result and check it shows the total.

### 4. Status table, then the download list
Show one table: #, date, vendor, amount, status (Found / Download needed / Missing / No receipt needed).
Then one numbered list of everything to download: sender, date, and the exact attachment name.
**Links:** markdown links are often not clickable in a terminal. Open each page for the user instead with
`open "<url>"` (one browser tab per item, in list order: Gmail `viewUrl`, or for Amazon
`https://www.amazon.com/your-orders/order-details?orderID=<order #>`), and say which tab is which.
If you must show a URL, put the bare URL on its own line (Cmd+double-click opens it in Terminal). For anything still **Missing**, suggest in this order:
1. A paper receipt (wallet, bag, desk, the student who made the purchase). Photograph it flat in good
   light and AirDrop or save the photo into the month folder.
2. The vendor account: order history > invoice > print to PDF (Amazon: Your Orders > View invoice).
3. Missing Receipt Form via the admin.
Wait for the user.

### 5. Sweep and file
Re-run the two match commands. Move each receipt into `<month folder>/receipts/` named
`MM-DD Vendor Amount.pdf` using the **transaction date** (e.g. `08-12 ArmorX 59.99.pdf`; second file for the
same charge gets ` b`). Leave files that belong to other months where they are.

### 6. Check each receipt against its charge
Read each one. Total equals the statement amount (or explain: split shipment, tax, currency); vendor
shown; itemized with prices; ship-to. Note what was bought - needed for the comment. Flag registrations
or travel, personal-looking items, and anything that does not match.

### 7. Build the single PDF

    python3 ~/.claude/skills/pcard/python/build_packet.py "<month folder>/<LastName> PCard Receipts <Mon><YY>.pdf" <receipts in statement order> <refund evidence last>

Name follows the statement's style (`<LastName> PCard Receipts Sept26.pdf`). Check the printed page map covers every
charge that needs a receipt, and open the PDF to make sure photos are upright and readable.
Rebuilding this one file is fine (it is a build product).

### 8. Comments and grants
For each charge write one short comment: items + intended use + suggested grant. Show them as a
table and ask the cardholder to confirm or change the funds (one question, all charges at once). Then write the
to-do: put a `todo.json` in the month folder (format in `make_todo.py`) and run

    python3 ~/.claude/skills/pcard/python/make_todo.py "<month folder>/todo.json" "<month folder>/PCard To-Do <Mon><YY>.docx"

and remove `todo.json`. The to-do has the eCampus click path, the paste-ready comments, the signing
steps, and the send steps.

### 9. Coversheet
The cardholder signs in Adobe Acrobat (digital signature) and saves as `<name>-SIGNED.pdf` in the month folder.
Confirm the signed file is there before saying the packet is ready.

### 10. Draft the reply
`create_draft` with `replyToMessageId` = the admin's message, `to` the admin. The cardholder's voice (see
sign-off in `settings.md`): short, friendly, plain. Greeting / what is attached / each charge on its own line with amount and grant / one line each for
fees, refunds, anything missing or odd / sign-off. Do not attach files through the connector; the
cardholder attaches the packet and the signed coversheet. Open the draft for them.

### 11. Close out
Tell the user, as a numbered list, what is left: paste comments and Save in eCampus; sign coversheet; open the
draft, attach the two files, Send. List any open items (missing receipts, questions for the admin) first. Record the month's status in
`<P-Card folder>/P-Card-<year>/README.md` so the next session can pick up.

## Back-filling or tidying
To move loose files into month folders, run `match_receipts.py` per statement, show the user the full move
list first, then move. Unmatched files go to `_unsorted/`. Count files before and after.
