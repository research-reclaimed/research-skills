---
name: inquiry-triage
description: Sort emails from prospective graduate students, postdocs, research assistants and interns into one local triage page - who wrote, what they asked about, a short summary, a fit rating with the reason, whether you have already replied or they booked a call, and a draft reply with your booking link that opens in your own Gmail. Updates the same page on later runs without losing your edits. Use when the user mentions prospective-student emails, recruiting inquiries, "people asking to join my lab", catching up on student inquiry emails, or runs /inquiry-triage.
---

# Inquiry triage

Faculty get a steady stream of emails from people asking to join their group. This skill turns
them into one page the user can work through in a sitting. **It never sends email.** The user
sends every reply themselves.

Explain each step in plain language. The user is a researcher, not a programmer.

## What it needs
- The **Gmail connector** turned on in Claude (to search mail and, only if asked, save drafts).
- Optionally the **Google Calendar connector**, to see who booked a call. Without it, look for
  booking-confirmation emails instead.
- `template.html` in this skill's folder (the page), and `settings.md` (see Step 0).

## Ground rules (privacy)
- These emails contain personal information about people who are not yet students. Keep the
  page on the user's computer. **Do not publish it, upload it, or paste it into another service.**
- Summaries come from the email text only. **Do not open attachments** (CVs, transcripts) unless
  the user asks for a specific one; list the file names.
- Never infer or record nationality, ethnicity, age, gender, disability or religion. Location is
  recorded only as "U.S.", "Outside U.S." or "not stated", and only when the person says it, because
  it can affect visa timelines the user needs to know about.
- The fit rating is a suggestion about research overlap, based only on what the person wrote. Say
  so. The user decides.
- Never promise funding, admission or a position in a draft. Flag those questions for the user.

## Step 0. Settings (first run only)
Read `settings.md` in this skill's folder. If it doesn't exist, copy `settings.example.md` to
`settings.md`, ask the user for each value in one short round of questions, and fill it in.

## Step 1. Find the inquiries
Search Gmail with the query in `settings.md`, from the "last checked" date (first run: the last 60
days). Show the user how many threads matched and the first few subjects, and ask whether the
search is catching the right emails before going further. Drop newsletters, mass mailings that
aren't inquiries, and anything from colleagues.

## Step 2. Check what has already happened
For each person, check (and say what you checked):
- **Sent mail and drafts:** has the user already replied or started a draft?
- **Bookings:** a calendar event with them, or a booking-confirmation email naming them.
- **Their replies:** did they write back after the user's reply?
Write one plain line in `status`, e.g. "You replied 3 Nov; no answer yet."

## Step 3. Build the records
One record per person, in the `INQUIRIES` list inside the page (the comment block in
`template.html` lists every field). For each:
- `id`: make it once from their email address (e.g. `alex-rivera-example-edu`). **Never change an
  id on later runs**: the page saves the user's edits under it.
- `bucket`: your starting suggestion. *To reply* if nobody has answered; *Call booked*;
  *Waiting on them* if the user replied last; *Polite no* for clear mismatches or mass emails;
  *Done* when the conversation has ended.
- `summary` (2-3 sentences), `fit` (strong / possible / unlikely) with `fit_reason` (one line, tied
  to what they wrote and the "strong fit" phrases in settings), `attachments` (names only),
  `flag` (anything the user must decide: funding questions, deadlines, a request for a reference).
- `subject` and `reply`: a short draft in the user's voice using their recruiting paragraph and
  `{booking_link}` (the page fills in the link). For *Polite no*, a brief, kind decline. Leave
  `reply` empty for *Call booked* and *Done*.

## Step 4. Write the page
- First run: copy `template.html` to the folder in settings, named
  `inquiry-triage.html`. Replace the text between `/*SETTINGS_START*/` and `/*SETTINGS_END*/`
  with the settings (set `"demo": false` and today's `last_checked`), and the text between
  `/*INQUIRIES_START*/` and `/*INQUIRIES_END*/` with the records, as valid JSON.
- Later runs: **save the current page to `previous-versions/inquiry-triage-<date>.html` first**,
  then update records in place (same ids), add new people, and update `last_checked` in the page
  and in `settings.md`.
- Open the page for the user (`open` on Mac, `start ""` on Windows).

## Step 5. Report back
In this order: how many new people, how many still need a reply, anything flagged, and anyone
who booked a call. Then remind the user how the page works: move people between lists, edit a
reply, and "Open in Gmail" starts a filled-in email in their own Gmail.

**Saving Gmail drafts** (only if the user asks): create one draft per person with the Gmail
connector, as a reply in their thread, using the text from the page. Never send. Tell the user
the drafts are in Gmail > Drafts.

## Limits
- The Gmail search will miss some inquiries and catch some non-inquiries. Tune the query in
  `settings.md` after the first run.
- Page edits are saved in one browser on one computer. Opening the page in a different browser
  starts with Claude's suggestions again.
