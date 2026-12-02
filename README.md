# Research skills for Claude Code

Small, practical add-ons ("skills") for [Claude Code](https://claude.com/claude-code) that take
recurring, fiddly parts of academic work off your plate: setting up a project, checking citations,
working through a revise-and-resubmit, planning a talk. They are written for faculty, postdocs and graduate students. **You do not need
to know how to code to use them.**

Made by Kris Lewis, PhD (marine ecosystem modeler and faculty member) as part of
**Research, Reclaimed**. Free to use under the MIT license.

---

## What is a skill?

A skill is a folder holding a plain-text instruction file (`SKILL.md`), and sometimes a small script.
Once a skill is installed, Claude Code follows its steps whenever you ask for that task, or when you type
its name with a slash (for example `/citation-check`). Think of it as a written lab protocol that
Claude follows the same way every time, instead of improvising.

You can open any `SKILL.md` in a text editor and read exactly what it will do. Nothing is hidden.

---

## The skills

| Skill | In one line |
|---|---|
| [`new-project`](#new-project) | Set up every new paper, analysis or course the same way, with a notebook README and private GitHub backup |
| [`citation-check`](#citation-check) | Confirm every reference in a document is real and correctly described, and line up each claim with what the paper says |
| [`revision-checklist`](#revision-checklist) | Turn a long revise-and-resubmit letter into a step-by-step checklist where **you** write every change, then get a tracked-changes draft and an independent audit confirming that only your requested edits were made |
| [`talk-story-planner`](#talk-story-planner) | Find the story for a seminar or job talk before you make a single slide |
| [`inquiry-triage`](#inquiry-triage) | Turn a pile of "can I join your lab?" emails into one page with summaries, fit notes and draft replies |
| [`pcard`](#pcard-purchase-card-reconciliation) | Build the monthly purchase-card receipt packet your department administrator asks for |
| [`templates/CLAUDE.md`](#claudemd-template) | A starter set of standing rules for researchers (never invent citations, raw data is read-only, ...) |

---

### new-project

**Who it's for:** anyone who starts more than one project a year and has ever opened an old folder
and thought "where was I?"

**When you'd use it:** You've just agreed to write a paper with a collaborator, or a student is
starting a thesis chapter. You type `/new-project` and answer four questions (what kind of project,
its name, new or existing folder, anything sensitive in it).

**What it does:**
- Makes the same folder layout every time: raw data kept apart from derived data, one script per step.
- Writes a **README that works as the project notebook**, with a "Pick up here" section at the top.
  Each session ends by noting what was done and what's next, so you, a student or Claude can pick
  the project up months later in seconds.
- Writes a `.gitignore`: a list of files git must never save, such as data, passwords, PDFs and
  confidential files.
- Makes a first save point in git and a **private** backup on GitHub.

**What you still do:** answer the questions, check the list of files before the first save, and
sign in to GitHub once.

**What you need:** Claude Code, git, and a free GitHub account with the
[GitHub command-line tool](https://cli.github.com) (the skill walks you through it).

**Limits:** it never makes a repository public, and it won't move or delete anything in an existing folder.

---

### citation-check

**Who it's for:** anyone who cites papers: lecture outlines, slide decks, thesis chapters,
manuscripts, grant proposals. It's especially useful when AI tools helped with the reading or
drafting, because AI tools sometimes produce references that look real but aren't.

**When you'd use it:** It's the night before a lecture and your outline has 14 citations, some
copied from old slides. Or a student hands you a chapter and you want to know whether the
references hold up before you read it closely. You type `/citation-check` and give it the file.

**What it does:**
1. Looks up every DOI in the reference list on Crossref (the official DOI registry). It checks the
   authors, year, title, journal, volume and pages against the publisher's record, field by field.
2. Finds every in-text citation, such as "(Koch 2001)" or "Nixon et al. (2009)", and matches it to
   the reference list. It flags citations with no reference and references never cited.
3. Builds an Excel sheet with one row per cited claim. Each row holds your sentence, the paper's
   abstract, and (if you give it a folder of the PDFs) the three passages in the paper that best
   match, with page numbers. You record Y / N / Partly for "does the paper actually say this?".

**What you still do:** judge each claim. The tool lines up the evidence; whether a sentence is a
fair reading of the paper is your call. References without a DOI (reports, some books) are left
for you to check by hand.

**What you need:** Claude Code, and either **R** or **Python** (both versions are included; use
whichever you know). Internet access for the lookups. Your document must be Word, PowerPoint,
Markdown or plain text.

**Limits:** it reads author-year citations, not numbered ones like [1]. Abstracts often leave out the exact
number you cite, so then you read the paper. Scanned PDFs need OCR (text recognition) first. It never edits your document.

**Try it:** `skills/citation-check/example/sample_lecture_notes.md` has two planted mistakes. The
check finds both in about a minute.

---

### revision-checklist

**Who it's for:** anyone facing a revise-and-resubmit with a long list of reviewer comments.

**Why it exists:** reviewer reports are changing. Surveys and large studies show that many
reviewers now use AI tools to help write their reports, often against journal policy, and
AI-written reviews tend to be long and detailed (see [the evidence](#why-revisions-are-getting-heavier)).
An author can end up with 50 or more separate requests, each needing its own change and its own
reply. That is a lot of careful, tedious bookkeeping. This skill handles the bookkeeping so your
time goes into the science and the writing.

**It is designed to be above board.** It does not use AI to write your paper or your replies.

- **You write every word.** The skill never drafts replacement sentences for the manuscript or the
  response letter, not even for a typo. Its suggestions say *what* a comment is asking for and
  *why*, as a starting point for your own thinking.
- **You make every decision.** Each comment gets a card. You choose accept, accept in part or
  decline, type your own edit and your own reply, and mark it complete. Nothing moves forward
  until every card is done.
- **Every change is visible.** Your edits go into a copy of the manuscript as ordinary Word
  tracked changes under your name, so you and your co-authors can accept or reject each one.
  The original file is never modified.
- **A separate check proves nothing else changed.** After the draft is built, an independent
  program (no AI, and no code shared with the program that made the edits) compares it with
  your original. It confirms that:
  - rejecting every tracked change gives back your original text exactly, character for character;
  - formatting, layout, figures, footnotes, comments and citation fields are untouched;
  - every tracked change matches an edit you typed, and nothing else was added;
  - every edit you asked for is either in the draft or listed for you to fix.

  It writes a plain-language audit report that lists every change next to the comment it answers.
  If any check fails, the draft is not handed over. The same files always give the same result,
  so anyone can rerun the check.
- **Facts are labeled.** When the skill checks your data or finds candidate references, it says
  where each fact came from and how sure it is. References are offered as leads to read, never
  added to your manuscript for you.
- **Nothing is sent.** Emails to co-authors (for example, asking for code or data) are saved as
  drafts for you to edit and send.

**When you'd use it:** the decision letter has arrived, the deadline is six weeks away, and three
reviewers have sent 49 comments between them. You type `/revision-checklist`.

**What it does:**
1. Finds the decision letter (in Gmail, or you paste it in) and the manuscript version the
   reviewers read.
2. Asks you a few questions, for example how you want large restructuring shown.
3. Builds one page on your computer with a card for each comment: the reviewer's exact words,
   the current text it refers to, what your data show (if you share the data folder), and
   points to consider. A legend explains the card codes (R2-5 = Reviewer 2, comment 5).
4. You work through the cards in as many sittings as you like. Your work saves in the browser,
   and **Export my decisions** saves a backup file.
5. When every card is complete, it builds the tracked-changes draft, runs the independent check,
   and makes two Word files: the response to reviewers (each comment with your reply, copied
   word for word) and a cover letter **outline** with prompts for you to write.

**What you still do:** read every comment, decide, write every edit and every reply, write the
cover letter, and look over the tracked draft in Word before sending it to co-authors.

**What you need:** Claude Code, Python 3 with `python-docx` (`pip install python-docx`), and the
manuscript as a Word file. The Gmail connector is optional.

**Limits:** an edit must sit within one paragraph (split longer ones). Text that is already inside
a tracked change or a hyperlink is not searched; anything skipped is listed, never silently
dropped. Figures and reference-manager libraries are yours to update.

**Try it:** `python3 skills/revision-checklist/test/run_test.py` builds a made-up manuscript and
runs every step, including six deliberate tampering attempts that the check must catch.

#### Why revisions are getting heavier

These are the sources behind the "Why it exists" paragraph. Most studies so far come from
computer-science conferences, where reviews are public; evidence from journals in other fields is
mostly from surveys.

- **Reviewers are using AI, often against policy.** In a 2025 IOP Publishing survey of reviewers,
  "More than one-third of respondents admitted to already using generative AI to write or augment
  peer review reports, even though this is against the policies of a lot of publishers." The
  report concludes that "current policies are not preventing widespread use."
  [IOP Publishing, *AI and Peer Review 2025*](https://ioppublishing.org/ai-and-peer-review-2025-conclusion/)
- **About half of reviewers say they use AI.** A Frontiers survey of 1,645 researchers (May–June
  2025) reports "53% of reviewers now using AI tools," with many relying on AI "for drafting
  reports or summarizing findings." [Frontiers, 15 Dec 2025](https://www.frontiersin.org/news/2025/12/15/most-peer-reviewers-now-use-ai-and-publishing-policy-must-keep-pace)
- **Measured in real reviews.** At four AI conferences in 2023–24, an estimated "between 6.5% and
  16.9% of text submitted as peer reviews ... could have been substantially modified by LLMs."
  Liang et al. 2024, ICML. https://doi.org/10.48550/arxiv.2403.07183 . At ICLR 2024, "at least
  15.8% of reviews were written with AI assistance." Russo et al. 2025, *Proc. ACM Hum.-Comput.
  Interact.* https://doi.org/10.1145/3757667
- **AI-written reviews are longer and more detailed.** Comparing 11,000 model-generated reviews
  with human reviews of the same papers, "LLMs tend to generate longer, more complex reviews, yet
  frequently overlook the atomic weaknesses noted by human reviewers." Żurawicki et al. 2026,
  preprint. https://doi.org/10.48550/arxiv.2605.29815 . A second study found that "current LLMs
  can generate detailed and fluent reviews but exhibit systematic weaknesses, such as overly
  positive recommendations, generic criticism." Fichtl et al. 2026, preprint.
  https://doi.org/10.48550/arxiv.2608.03581
- **A caution on the numbers.** AI detectors can mistake a human review that was only polished by
  AI for a fully AI-written one, so detector-based estimates "should be interpreted with caution."
  Saha et al. 2026, ICML. https://doi.org/10.48550/arxiv.2603.20450

---

### talk-story-planner

**Who it's for:** anyone giving a seminar, job talk, conference talk or guest lecture who has
plenty of material but no clear story yet.

**When you'd use it:** You've been invited to give a departmental seminar in three weeks. You have
papers, figures and an old slide deck, but the old structure feels dated. You type
`/talk-story-planner`.

**What it does:**
1. Interviews you **one question at a time**: who's in the room, the one idea they should remember
   a week later, what you want to happen after the talk, and which results are finished and which
   are in progress.
2. Proposes **2-3 genuinely different story options** (different opening, different main message),
   says what each would cost you in new figures or analysis, and recommends one.
3. Waits for you to choose, then writes a lean, timed outline. Each part is tied to a specific
   paper or figure in your folder, and gaps are marked `[TODO]`.

**What you still do:** choose the story and make the slides. The skill deliberately stops before slides.

**Rules it follows:** it cites only papers you've put in the talk's `papers/` folder, marks
anything else `[VERIFY]`, and never invents numbers. If you start going in circles, it narrows the
choices instead of adding more.

**What you need:** Claude Code and a folder with your papers (PDFs).

---

### inquiry-triage

**Who it's for:** faculty who get emails from prospective PhD and master's students, postdocs,
research assistants or undergraduate interns, especially during recruiting season.

**When you'd use it:** It's November and 25 people have written asking about joining your lab.
Some you answered, some booked a call, some you meant to answer three weeks ago. You type
`/inquiry-triage`.

**What it does:**
1. Searches your Gmail for inquiries since the last run and checks your Sent mail, drafts and
   calendar, so it knows who you've already answered and who booked a call.
2. Builds one page on your computer with a card for each person:
   - their name, the role they asked about, and a 2-3 sentence summary of what they wrote;
   - a fit rating with the reason (a suggestion based only on their email);
   - attachment names and anything you need to decide (for example, "asked about guaranteed funding");
   - a draft reply in your voice with your booking link.
3. Sorts people into lists: *To reply*, *Call booked*, *Waiting on them*, *Polite no* and *Done*.
   You move people between lists and edit replies on the page. **Open in Gmail** starts a
   filled-in email in your own Gmail.
4. Next time, it updates the same page, adds new people, and keeps your edits.

**What you still do:** read, decide, edit, and press Send. It never sends email, and it doesn't
open CVs or transcripts unless you ask.

**What you need:** Claude Code with the Gmail connector turned on. The Google Calendar connector
is optional; it's used to spot booked calls. You also need a booking link (Google Calendar
appointment page, Calendly or similar).

**Privacy:** the page stays on your computer. The skill never records nationality, ethnicity,
age, gender or similar details. Location is recorded only as "U.S.", "Outside U.S." or "not
stated", for visa timelines. Check your institution's rules before using AI tools with applicant
email.

**Try it:** double-click `skills/inquiry-triage/template.html` to see the page with three invented people.

---

### pcard (purchase-card reconciliation)

**Who it's for:** faculty and lab managers who hold a university purchasing card and must send
their department a monthly packet of receipts.

**When you'd use it:** Your administrator emails the monthly statement and a coversheet, due in
four days. Six charges, receipts scattered across Downloads, Gmail and a student's order
confirmation. You type `/pcard`.

**What it does:**
1. Finds the statement email and reads the statement into a list of charges.
2. Hunts for a receipt for every charge in your P-Card folder, your Downloads folder and Gmail,
   including receipts from lab members who used the card. It lists what's missing and where to look.
3. Files the receipts in a folder for that month, renamed by date, vendor and amount, and combines
   them into the single PDF your administrator wants.
4. Drafts a one-line comment for each charge (what it was, what it's for, which fund), for you to
   confirm.
5. Writes a step-by-step to-do (a Word document) and drafts the reply to your administrator in Gmail.

**What you still do:** download a few email attachments it can't fetch, confirm which fund each
charge goes on, paste the comments into your finance system, sign the coversheet, attach two
files, and press Send.

**What you need:** Claude Code with the Gmail connector, and Python or R (both versions are
included). On first run it asks for your details (card last 4 digits, administrator, usual funds)
and saves them in `settings.md`, which stays on your computer.

**Limits:** it was built for the University of Rhode Island process and statement layout
(JPMorgan statements). Other universities' statements and steps will need changes. Describe
yours to Claude, or paste in your administrator's instructions email, and ask it to adapt the
skill. It never sends email, signs anything or alters a receipt.

---

### CLAUDE.md template

**Who it's for:** anyone setting up Claude Code for research for the first time.

**What it is:** Claude Code reads a file called `CLAUDE.md` at the start of every session. It holds
your standing instructions, like a lab's rules posted by the door. This template is a starting
point with rules researchers usually want:
- Never invent citations, DOIs or data. Mark unknowns as `TODO`.
- Keep values from data, from literature and from assumptions labeled separately.
- Raw data is read-only.
- Ask before deleting or overwriting anything.
- Say how confident you are, and report errors instead of working around them quietly.

It also has blanks for your field, coding language and writing style.

**How to use it:** copy `templates/CLAUDE.md` to `~/.claude/CLAUDE.md` (Mac) or
`%USERPROFILE%\.claude\CLAUDE.md` (Windows), then fill in the parts in `<angle brackets>` and delete
anything you disagree with.

---

## Install

### Mac
1. Download this repository: green **Code** button, then **Download ZIP**. Unzip it.
2. In Finder, choose **Go > Go to Folder...**, type `~/.claude/skills` and press Return. If there is
   no `skills` folder, open `~/.claude` and create one.
3. Copy the skill folders you want from the download's `skills/` folder into it. You should end up
   with, for example, `~/.claude/skills/citation-check/SKILL.md`.
4. Start Claude Code and type `/` followed by the skill's name.

### Windows
1. Download this repository: green **Code** button, then **Download ZIP**. Right-click the ZIP and
   choose **Extract All**.
2. In File Explorer, click the address bar, type `%USERPROFILE%\.claude` and press Enter. Open the
   `skills` folder (create it if it isn't there).
3. Copy the skill folders you want into it, so you have, for example, `.claude\skills\citation-check\SKILL.md`.
4. Start Claude Code and type `/` followed by the skill's name.

The skills were built and tested on a Mac. If a step fails on Windows, paste the error into Claude
and ask it to fix the skill for your computer.

### Or let Claude install it
Unzip the download, start Claude Code, and say: *"Install the citation-check skill from the folder I
just unzipped in Downloads. Show me each step before you do it."*

---

## Changing a skill to fit how you work

Nothing in a skill is locked. To change one, describe the change to Claude in plain words, for example:

- "Edit my new-project skill so manuscripts also get a `data-availability/` folder."
- "Edit my talk-story-planner skill: my talks are always 15 minutes, so skip the length question."

Good habits:
1. Ask Claude to **show you the edit before making it**.
2. Ask it to **keep a copy of the old version** first (`SKILL-backup.md`).
3. Start a new Claude session afterwards so it picks up the change.

---

## Privacy

- The skills run on your own computer. Nothing is sent to the author.
- `citation-check` sends only DOIs to public scholarly databases (Crossref, OpenAlex, Semantic
  Scholar). It does not send your document. It adds a contact email only if you set one yourself.
- `pcard` and `inquiry-triage` read your email through Claude's Gmail connector, so the text of
  those emails is processed by Anthropic's AI service, as with anything else you show Claude.
  Neither skill sends email. Your personal details live in a `settings.md` file on your computer,
  which is excluded from git.
- `revision-checklist` keeps your manuscript, decision letter and checklist on your computer.
  Claude reads them to build the checklist, as with anything else you show Claude. It sends only
  search terms to scholarly databases when looking for candidate references.
- If your work involves student records, human-subject data or unpublished collaborator data,
  check your institution's rules on AI tools before using any AI assistant with it.

## License

MIT: use, change and share freely, including commercially, as long as you keep the copyright
notice. See [LICENSE](LICENSE).

Questions or improvements: open an issue on this repository.
