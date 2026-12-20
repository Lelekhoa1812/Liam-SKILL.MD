---
name: scope-signoff
description: Builds and revises a client scope and sign-off pack for a multi-project programme - a short executive document (status table, steps with a done-when line, confirm tables, asks, timeline, not-included, sign-off), an optional online doc copy, a wave deck in a house style, and a cover email - by grilling the person running it in rounds of structured questions until every decision is locked. Covers a new pack, a refresh after the person edited the deck, a restyle from a reference deck, a v2 after the client returned it, and small follow-up changes. Use when asked for a scope document, definition of done, sign-off pack, wave or status deck, to confirm scope with a client, trim it for executives, fold in client feedback, or prepare it for a reviewer. Not for a technical spec or PRD (use project-planner).
---

# Scope sign-off pack

A client signs off scope only when they can read it in ten minutes and answer each line. This skill prevents two failures. The first is a pack that is too technical, too long, or inconsistent across its document, doc copy and deck, so the client cannot tell what they are approving. The second is a pack built on guesses: the person running it (the conductor) knows the reader, the release gate and what must never show, but has not said so. Pull it out with questions before drafting, and lock every decision before building.

## Pick the mode first

Say the mode in one line before the first question.

| Mode | Use it when | Steps |
| --- | --- | --- |
| New pack | There is no scope document yet (a document the overlay lists as an existing scope document counts as one). An earlier deck is a source (if the person has not edited it) or a style reference; it never makes this a Refresh unless the person edited it. | 1, 3 to 11 (step 2 still maps an earlier deck's statuses and counts) |
| Refresh | The person edited the deck or document by hand, or a v2 of a pack the client did not return starts with no locked brief, or a restyle of an unsigned file. |  1 to 11 |
| Restyle | An existing pack, or one file of it, is re-skinned onto a reference file or client template with the content unchanged. New content in a liked style is a New pack. | 1 to 6 (step 2 compares with the signed text), 7 or 8, 9 to 11 |
| Returned | The client sent the pack back (ticks, Nos, comments, by file, email or call), or the person relays a scope change after signature. | 1 to 11, with [references/revisions.md](references/revisions.md) |
| Follow-up | A short change to a built pack ("make 2C red", "shorter"). | [revisions.md](references/revisions.md) section 5 (it carries the locked brief forward), then 6, 7 or 8, 10, 11 |

- **Two modes apply:** run every step either needs and record the first that applies in this order in the `mode` field: Returned, Refresh, Restyle, Follow-up (New pack only when none of these applies). If the mode changes after questions started, re-run steps 1 and 2 and reopen the blockers it touches.
- **A file the client has seen or signed is not edited in place unless the person asks in their own words** (revisions.md section 1). Ask in step 1 whether the client has seen each file you will edit. [revisions.md](references/revisions.md) section 1 says what may change in each state.
- **A style reference never makes a New pack a Restyle,** and the style questions apply whenever a reference file is used.
- **A short change to a signed pack:** a typo-only fix is a Follow-up; a scope change is Returned.

## Terms

One meaning each, used everywhere in this skill.

- **Seen:** the client has seen a file (sent, or shown in a meeting). **Seen running:** someone watched a step run (a demo or a run log); only this supports a status.
- **Signed:** the file's signature table holds the named signer's name and a date.
- **Agreed by the supplier:** the person running the pack says so in this conversation or in a file they approved; record it as a ledger line with the source. Anything else is asked.
- **Commercial:** costs, credits, prices, hours, rates, and any date or length the supplier has not agreed.
- **The brief gate:** `scripts/brief_check.py`. **The release gate:** the brief's `release-gate` field, which says who reviews first and what the release waits on.
- **Today:** the build date you pass to `--today` and show on the pack. A date before it is past.
- **Cover email:** a reviewer email (to the person who checks the pack first) or a client email; the two have different parts and different never lists (decision-interview.md section 6, consistency-pass.md section 3).
- **Client-facing:** the document, doc copy, deck and any email addressed to the client.

## Gotchas

- **The deck is the source the person edits last.** Read the saved files before touching anything, and list every difference as a decision. Never silently overwrite their edit, and never silently keep a contradiction. Save a dated copy before you edit a file the person touched; you will need it to diff the next round.
- **More than one deck is normal.** Ask which is the source, which are refreshed to match, and which are left alone. Ask the role of any earlier deck from the same client (baseline, second deck of this pack, or style reference) in step 1, unless the person already said; the answer sets the mode. A deck from another client or project is a layout reference only: copy its look, never its text, names, logos, notes or footer.
- **A short request is often ambiguous.** "Make 2C red" can mean a bar, a pill or a whole slide. Ask one question naming each place, or show what you will change before you change it.
- **Counts and IDs drift.** "Three steps to finish" survives in four places after the real number becomes two. Run `scripts/pack_check.py` after every change.
- **Status claims need evidence.** "Works today" and "For sign-off" mean someone has seen it work: name who saw it (a demo, a confirmed run) and when. The checker only finds a keyword; the person confirms the claim in a question.
- **Executives do not want mechanics.** Keep what the client gets, what is done when, and what the client must supply. The cut order is in document-pattern.md.
- **A client's own question may get a holding reply.** If the pack cannot answer it yet (a cost question, for example), the cover email says "we will answer at the meeting", decided in the lock call.
- **Never draft commercial terms.** Commercial terms (see Terms) are asked, never proposed from evidence. A rule-based date may be proposed only when the supplier has agreed its length ("1 week after approval", or a length in a saved pack file the person approved: cite it as (source: file)). A trigger the supplier does not control (a client meeting, a budget round) is asked.
- **Dates go stale.** A timeline whose last date has passed is history, not a plan. In every mode except a follow-up, ask in round 1 (also in a new pack) whether to move it, label it as history, or switch to rules; a restyle of a signed file only labels it as history (an unsigned one is a Refresh). In a follow-up a past date in an untouched part is labelled "(history)" without asking.
- **Outward actions belong to the person.** Do not send, share, publish or create drafts unless they asked in their own words and a tool can do it. "Send it" with no recipient named is asked, and the reviewer-first gate still applies. Confirm the recipient and access level first. When no tool can (a doc's sharing setting), say so and give the steps.

## Workflow

1. **Collect the sources.** The saved deck or decks, the document, any doc copy and its open comments, call notes, the client thread, the previous version, a reference file for style, and the [local overlay](references/overlay-and-precedence.md). Ask where each lives only if you cannot find it. Ask whether the client has seen each file you will edit, and whether it is signed; record both in the brief's `seen` field.
2. **Diff the files.** Extract the text of every deck and document (`python3 scripts/pack_check.py --dump <file>`) and compare each edited file with its baseline: the copy the client received when you can get it (ask), else the copy saved at the last build (in a restyle, the signed text), else the document (wording, counts and IDs only), else the other deck of the same pack. For a reviewer's suggestions in the doc copy use revisions.md, "Reading tracked suggestions". A reference file for style is never a baseline. Map synonyms to the status and wave words ("mostly works today" is Finishing). List status changes, dropped or renamed questions, changed asks, changed counts, deck-to-deck conflicts, house-word slips and past dates. If the person points at a change the diff does not show, say so and ask which slide or line they meant.
3. **Draft the brief from evidence.** Copy [assets/brief-template.md](assets/brief-template.md) into the working folder, fill each field from the sources and the diff, and mark it known (with its source), inferred or unknown.
4. **Grill until only the lock is left.** Follow [references/brief-probe.md](references/brief-probe.md): run `python3 scripts/brief_check.py <brief> --today <date>`, ask the blockers in batched rounds of at most four questions, propose drafts for content fields, and record every answer in the brief's decision ledger. Stop when the only blockers are ledger lines for the lock.
5. **Run the interview.** Follow [references/decision-interview.md](references/decision-interview.md): reconcile, trim (not in a restyle) and delivery. Every answer becomes a ledger line.
6. **Lock.** One lock call settles everything still open; when more than three items need their own question they go in earlier calls and the lock question is the last ([decision-interview.md](references/decision-interview.md) section 5 holds the lock rules). Then run `brief_check.py` again and write no pack file (document, doc copy, deck, email) until it prints READY.
7. **Write the document.** Follow [references/document-pattern.md](references/document-pattern.md): one build script, one source of truth, regenerate rather than patch. Update the doc copy in place only while it is a draft (revisions.md section 1).
8. **Build or refresh the deck.** Follow [references/deck-pattern.md](references/deck-pattern.md). Status words, colours and symbols come from [references/status-and-symbols.md](references/status-and-symbols.md), the same table the document uses.
9. **Run the reader test.** Write the five questions the client's executive would ask and check the pack answers each. Put gaps to the person as a question. An answer that changes a file is a new ledger line: lock it, re-run the gate, then repeat steps 7 to 10 (at most twice; after that hand the rest over as open items, in the files already built: a file is still written only once the gate printed READY). In a restyle it only checks: a gap becomes a hand-over item unless the person decides.
10. **Run the consistency pass.** Follow [references/consistency-pass.md](references/consistency-pass.md). It has the command, the never list, what you search by hand, and the restyle checks.
11. **Hand over.** Report what changed in each file; quote each locked line's answer so the person can see what they clicked (the gate cannot check a click); the status-word and tracker-word search and each deck's comments against the never list (each hit, or none); what you could not verify; and what the person must do (attach, share, send). Say "not searched" for any check you did not run. Save the locked brief as `brief-locked.md`, the cover email as `email.txt` and an approved front summary as `summary.txt` in the pack folder. Give the cover email as one copyable block, or create a draft or send it only as decision-interview.md round 3 allows. Record the locked decisions where the project keeps them.

## Defaults that matter

- **Status vocabulary.** Works today, For sign-off, Changes requested, Finishing, Gathering context. One meaning and one pill style each; wave bars on the timeline have their own legend. See [references/status-and-symbols.md](references/status-and-symbols.md).
- **IDs.** Project code plus step number (`1A.3`); asks `A1`; questions keep their step-style ID (`1B.7`). A dropped ID is never reused.
- **Length.** About five pages for the document (about ten minutes' reading): roughly 1,500 to 2,000 words with tables. The render's page count governs. A step is two or three plain sentences.
- **Audience voice.** Plain English, no internal names (consistency-pass.md section 3 defines them), no hours or rates, no technical nouns the client did not use first. A dependency on an internal decision reads "we will confirm with you by <date>", never the person's name.
- **File names.** No colon, slash, backslash, question mark, asterisk, angle bracket, bar, quote, hash or percent sign: they break Windows and shared drives. Ampersands and en dashes are fine. `pack_check.py` flags the bad ones.
- **Precedence.** A request the person makes in this conversation (a template or reference file they name is a request for its style), then house rules, then the template or reference file's theme, then these defaults ([references/overlay-and-precedence.md](references/overlay-and-precedence.md)).

## Worked example

Before: "2.3 Skip known: reads the CRM contacts, LinkedIn connections and do-not-contact list, deduplicates on normalised email, caps at 200 per run."
After: "2.3 Skip people you already know. People already in your CRM, connected on LinkedIn or marked do-not-contact are removed." (The done-when line goes in the confirm table only: "none of your test list appears in the output".)

## Scripts

- `scripts/brief_check.py <brief> [--today YYYY-MM-DD]`: gates the brief and the decision ledger. Exit 0 ready, 1 blockers, 2 error. Pass `--today`; without it the script uses the machine's date and says so.
- `scripts/pack_check.py <source> [files...]`: consistency pass across document, doc copy, decks and email. Standard library only.
- `scripts/test_brief_check.py`, `scripts/test_pack_check.py`: tests. Run when changing a checker.

## When not to use

A technical spec, an API contract, a PRD for engineers, or a one-line status update. Use `project-planner` for planning and `plain-technical-writing` for prose.

## References

- [references/brief-probe.md](references/brief-probe.md): read before generating anything, and whenever the request is vague. The grilling loop and answer handling.
- [references/decision-interview.md](references/decision-interview.md): read before asking the person anything after the brief. The reconcile, trim and delivery rounds, the lock question and the cover email.
- [references/status-and-symbols.md](references/status-and-symbols.md): read before writing any status, colour, legend or symbol in either output.
- [references/document-pattern.md](references/document-pattern.md): read when writing or trimming the document or its doc copy.
- [references/deck-pattern.md](references/deck-pattern.md): read when building, restyling or refreshing a deck.
- [references/revisions.md](references/revisions.md): read when the client returned the pack, for a v2, or for a short follow-up change. Section 1 says when a file may be edited.
- [references/consistency-pass.md](references/consistency-pass.md): read for step 10.
- [references/overlay-and-precedence.md](references/overlay-and-precedence.md): read when `local/` exists or two sources of rules disagree.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
