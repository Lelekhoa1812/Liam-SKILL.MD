---
name: scope-signoff
description: Builds and revises a client scope and sign-off pack for a multi-project programme - a short executive document (status table, steps with a done-when line, confirm tables, asks, timeline, not-included, sign-off), an optional online doc copy, a wave deck in a house style, and a cover email - by grilling the person running it in rounds of structured questions until every decision is locked. Covers a new pack, a refresh after the person edited the deck, a restyle from a reference deck, a v2 after the client returned it, and small follow-up changes. Use when asked for a scope document, definition of done, sign-off pack, wave or status deck, to confirm scope with a client, trim it for executives, fold in client feedback, or prepare it for a reviewer. Not for a technical spec or PRD (use project-planner).
---

# Scope sign-off pack

A client signs off scope only when they can read it in ten minutes and answer each line. The failure this skill prevents is a pack that is too technical, too long, or inconsistent across its document, doc copy and deck, so the client cannot tell what they are approving. The second failure is a pack built on guesses: the person running it (the conductor) knows the reader, the release gate and what must never show, but has not said so. Pull it out with questions before drafting, and lock every decision before building.

## Pick the mode first

| Mode | Trigger | Steps |
| --- | --- | --- |
| New pack | No scope document yet | 1, 3, 4, 5, 6, 7, 8, 9, 10, 11 |
| Refresh | The person edited the deck or document by hand | 1 to 11 |
| Restyle | A new deck, or the document on a client template, in the style of a reference file, content unchanged | 1 to 6 (step 2 compares the old file with the signed text), 8 for a deck, 7 for a document (template as style source, signed text as content source), 9 to 11 |
| Returned | The client sent the pack back with ticks, Nos or comments, in the file or by email or call (a rejected project is a Returned change), or the person relays a scope change after the client signed (the signed version is never edited in place unless the person asks after being told what the client signed, and the answer is recorded; a typo-only fix is a follow-up with a corrected file; a typo found in a round that also changes scope is fixed in v2 and listed in the hand-over) | 1 to 11, with [references/revisions.md](references/revisions.md) |
| Follow-up | A short change to a built pack, delivered or not ("make 2C red"): a typo-only fix to a signed pack is a follow-up, a scope change after signature is Returned | [references/revisions.md](references/revisions.md) section 3, then 6 (lock rules in decision-interview.md section 5), 7 or 8 for each file that changes, 10 and 11 |

If two modes apply (a restyle that also refreshes the second deck), run every step either needs. A new pack that borrows a liked deck's look is New pack, not Restyle; the style questions still apply whenever a reference file is used. Say the mode in one line before the first question. In a deck-only or document-only mode, brief fields that cannot affect the output are marked `[na]` with the reason, so the gate does not demand them.

## Gotchas

- **The deck is the source the person edits last.** Read the saved files before touching anything, and list every difference as a decision. Never silently overwrite their edit, and never silently keep a contradiction.
- **Save a copy before you edit a file the person touched.** Keep it beside your working files, named with the date. Why: in-place edits erase their version, and you will need it to diff the next round.
- **More than one deck is normal.** Ask which is the source, which are refreshed to match, and which are left alone. Ask the role of any earlier deck from the same client (baseline, second deck of this pack, or style reference) in step 1; the answer sets the mode. A deck from another client or project is a layout reference only: copy its look, never its text, names, logos, notes or footer.
- **A short request is often ambiguous.** "Make 2C red" can mean a bar, a pill or a whole slide. If a request fits two or more places, ask one question naming each place, or show what you will change before you change it.
- **Counts and IDs drift.** "Three steps to finish" survives in four places after the real number becomes two, and a dropped question ID lingers in a deck. Run `scripts/pack_check.py` after every change. It compares counts that say what is open ("to finish", "left") or whose project ("in 1A"); check any other count by hand.
- **Status claims need evidence.** "Works today" and "For sign-off" mean someone has seen it work: name who saw it (a demo, a confirmed run) and when. The checker only finds a keyword; the person confirms the claim in a question.
- **Executives do not want mechanics.** Keep what the client gets, what is done when, and what the client must supply; the cut order is in document-pattern.md.
- **Never draft commercial terms.** Costs, credits, prices and dates the supplier has not agreed are asked, never proposed from evidence. A rule-based date may be proposed only when the supplier has agreed its length ("1 week after approval"); a trigger the supplier does not control (a client meeting, a budget round) is asked. A length already in a saved pack file the person approved counts as agreed: cite it as (source: file).
- **Outward actions belong to the person.** Do not send, share, publish or create drafts unless they asked in their own words and a tool can do it; then confirm the recipient and the access level first. When no tool can (for example a doc's sharing setting), say so and give the steps.
- **Dates go stale.** A timeline whose last date has passed is history, not a plan. Ask whether to move it, label it as history, or switch to rules such as "one week after approval" (a length the supplier agrees).

## Workflow

1. **Collect the sources.** The saved deck or decks, the document, any doc copy and its open comments, call notes, the client thread, the previous version, a reference file for style, and the local overlay. Ask where each lives only if you cannot find it. Save copies of anything you will edit.
2. **Diff the files.** Before any question, extract the text of every deck and document (`python3 scripts/pack_check.py --dump <file>` prints it) and compare each edited file with its baseline: the copy saved at the last build, else the document (compare wording, counts and IDs only, never layout), else the other deck of the same pack. When a reviewer has left suggestions in the doc copy, use revisions.md "Reading tracked suggestions" instead. A reference file for style is never a baseline. If there is none, ask what changed. List status changes, dropped or renamed questions, changed asks, changed counts, deck-to-deck conflicts, house-word slips and past dates. Why: the person's latest edits change facts the brief would otherwise lock from older files. If the person points at a change ("I changed the second project") and the diff shows nothing there, say so and ask which slide or line they meant, listing the nearest differences you did find.
3. **Draft the brief from evidence.** Copy [assets/brief-template.md](assets/brief-template.md) into the working folder, fill each field from the sources and the diff, and mark it known (with its source), inferred or unknown.
4. **Grill until only the lock is left.** Follow [references/brief-probe.md](references/brief-probe.md): run `python3 scripts/brief_check.py <brief> --today <date>` (always pass `--today`; without it past dates pass), ask the blockers in batched rounds of at most four questions, propose drafts for content fields rather than asking open questions, and record every answer in the brief's decision ledger. Stop when the only blockers are ledger lines for the lock.
5. **Run the interview.** Follow [references/decision-interview.md](references/decision-interview.md): reconcile (the diff from step 2), trim (not in a restyle), delivery. Every answer becomes a ledger line.
6. **Lock.** One question call that settles everything still open: the ledger as a short list, one question per open or skipped item, and one "build with these" question (see decision-interview.md section 5). When more than three items need their own question, they go in a call before the lock question. Mark the lines locked, run `python3 scripts/brief_check.py <brief> --today <date>` again, and write no pack file (document, doc copy, deck, email) until it prints READY; the brief and saved copies are not pack files.
7. **Write the document.** Follow [references/document-pattern.md](references/document-pattern.md): one build script, one source of truth, regenerate rather than patch. Update the doc copy in place to match, keeping open comments and its link, unless the client has seen or signed it (then it is frozen: revisions.md section 2).
8. **Build or refresh the deck.** Follow [references/deck-pattern.md](references/deck-pattern.md). Status words, colours and symbols come from [references/status-and-symbols.md](references/status-and-symbols.md), the same table the document uses.
9. **Run the reader test.** Write the five questions the client's executive would ask and check the pack answers each. Put gaps to the person as a question. An answer that changes a file is a new ledger line: lock it, re-run the gate, then repeat steps 7 to 10 (at most twice; after that hand the rest over as open items).
10. **Run the consistency pass.** Save the cover email as a .txt file, then run `python3 scripts/pack_check.py <document> <doc copy> <decks> <email.txt> --banned <house words> --never <terms> [--no-em-dash]`. The never list is every literal term in the brief's never-send field (the overlay's flags only seed that field; the person extends it, for example with colleagues named in reviewer-only notes; the command uses the brief's list) (names, not categories) plus the names of any other client or project in a reference file; it applies to every client-facing file (document, doc copy, deck, a cover email to the client); a reviewer-facing email may name the sender and the reviewer, so run it with `--never` for the other names only (the sender's first name in the sign-off is allowed). It is searched in body text, speaker notes, headers, footers, footnotes, tracked deletions, slide masters and layouts, Word comments (PowerPoint comments are not read), document properties and file names. Banned words, placeholders and punctuation are checked in body text, headers, footers and masters. The script does not read PowerPoint comments or check status words: open each deck's comments and check them against the never list by hand, and search every file for the status words in status-and-symbols.md and for other trackers' words (done, in progress, blocked, complete). With no house word list, ask for one in the first grilling round (the gate does not pass without a `banned:` entry; `banned: none` is the person's answer). Always add `--no-rates` when the brief's never-send names hours or rates; other never-send categories (internal notes, margins) are checked by reading the render. In a restyle, compare the new file's text (body, tables, headers, footers, excluding a new summary) with the signed file, list every difference in the hand-over, and check in the render that bold-italic decision markers and status colours survived. Headers and footers are signed content, so the template's own footer is not applied unless the person approves it. When a version label changes, search every client-facing file for the old one; it may remain only in What changed or the signature history (the script does not check this). Render the document and deck to images (for example LibreOffice to PDF, then PDF to PNG) and look at every page. Report the page and word count against the brief's length; the render's page count governs and words are an estimate. A deck may show fewer IDs than the document, so a question ID dropped from a deck is found by diffing `--dump` output in step 2, not by the script. With no renderer, say which pages you could not check.
11. **Hand over.** Report what changed in each file, the status-word and tracker-word search and each deck's comments against the never list (each hit, or none), what you could not verify, and what the person must do (attach, share, send). Say "not searched" for any check you did not run. Save the locked brief as `brief-locked.md` and the cover email as `email.txt` in the pack folder. Give the cover email as one copyable block, or create a draft or send it only as decision-interview.md round 3 allows. Record the locked decisions where the project keeps them.

## Local overlay

If `local/` exists inside this skill folder, read every file in it before step 2. Each programme section names its client; use it only when the brief's client matches. It has two kinds of content. House rules (names, banned words, colours, fonts, reviewers) apply to every pack for that organisation and beat the defaults here. Programme facts (projects, past decisions, dates, a worked example) are dated context: use them to propose options and mark them `inferred (source: overlay)` until the person confirms them; the gate will not accept them as known. Never carry them into a different client's pack. Precedence, everywhere in this skill: a request the person makes in this conversation, then house rules, then the template or reference file's theme, then the defaults here. A restyle onto a named template is the person's request, so the template's fonts and colours win; house word and punctuation rules apply to new text only. In a restyle of a signed pack the signed text outranks everything for content; the template and house rules govern style only. A .dotx template is saved as .docx first. A conflict between any two is asked in the first grilling round (brief-probe.md section 3), not picked silently. If `local/` is absent, the skill's own examples use placeholders such as `<client>`; the brief and the pack always hold real values, found or asked.

## Defaults that matter

- **Status vocabulary.** Works today, For sign-off, Changes requested, Finishing, Gathering context. One meaning and one pill style each; wave bars on the timeline have their own legend. See [references/status-and-symbols.md](references/status-and-symbols.md).
- **IDs.** Project code plus step number (`1A.3`); asks `A1`, questions keep their step-style ID (`1B.7`). A dropped ID is never reused.
- **Length.** About five pages for the document: roughly 1,500 to 2,000 words with tables. A step is two or three plain sentences.
- **Audience voice.** Plain English, no internal names, hours or rates, no technical nouns the client did not use first.
- **File names.** No colon, slash, backslash, question mark, asterisk, angle bracket, bar, quote, hash or percent sign: they break Windows and shared drives. Ampersands and en dashes are fine. `pack_check.py` flags the bad ones.

## Worked example

Before: "2.3 Skip known: reads the CRM contacts, LinkedIn connections and do-not-contact list, deduplicates on normalised email, caps at 200 per run."
After: "2.3 Skip people you already know. People already in your CRM, connected on LinkedIn or marked do-not-contact are removed. Done when none of your test list appears in the output."

## Scripts

- `scripts/brief_check.py <brief> [--today YYYY-MM-DD]`: gates the brief and the decision ledger. Exit 0 ready, 1 blockers, 2 error.
- `scripts/pack_check.py <source> [files...]`: consistency pass across document, doc copy, decks and email. Standard library only.
- `scripts/test_brief_check.py`, `scripts/test_pack_check.py`: tests. Run when changing a checker.

## When not to use

A technical spec, an API contract, a PRD for engineers, or a one-line status update. Use `project-planner` for planning and `plain-technical-writing` for prose.

## References

- [references/brief-probe.md](references/brief-probe.md): read before generating anything, and whenever the request is vague or full of judgement words. Holds the grilling loop and answer handling.
- [references/decision-interview.md](references/decision-interview.md): read before asking the person anything after the brief. Holds the reconcile, trim and delivery rounds and the cover email.
- [references/status-and-symbols.md](references/status-and-symbols.md): read before writing any status, colour, legend or symbol in either output.
- [references/document-pattern.md](references/document-pattern.md): read when writing or trimming the document or its doc copy.
- [references/deck-pattern.md](references/deck-pattern.md): read when building, restyling or refreshing a deck.
- [references/revisions.md](references/revisions.md): read when the client returned the pack, for a v2, or for a short follow-up change.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
