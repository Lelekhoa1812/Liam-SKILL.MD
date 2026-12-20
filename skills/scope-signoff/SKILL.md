---
name: scope-signoff
description: Builds a client scope and sign-off pack for a multi-project programme. It has a short executive document (status table, per-part steps with a done-when line, confirm tables, asks, timeline, not-included, sign-off), a five-slide wave deck in a house style (overview, dated wave timeline, one slide per project), and a question-driven brief and interview that pull out what the person running it actually wants before anything is drafted. Use when asked for a scope document, definition of done, sign-off pack, wave or status deck, to confirm scope with a client, to trim it for executives, or to refresh a pack after the deck was edited. Not for a technical spec or PRD (use project-planner).
---

# Scope sign-off pack

A client signs off scope only when they can read it in ten minutes and answer each line Yes or No. The failure this skill prevents is a pack that is too technical, too long, and inconsistent across its document, doc copy and deck, so the client cannot tell what they are approving.

## Gotchas

- **The deck is the source the person edits last.** They tweak it by hand between rounds. Read the saved deck before touching the document, and list every difference as a decision. Never silently overwrite their edit, and never silently keep a contradiction.
- **Counts drift.** "Three steps to finish" survives in four places after the real number becomes two. Search every file for each number and each step ID after any change.
- **Executives do not want mechanics.** Cut cut-offs, caps, field lists, retry rules and vendor mechanics. Keep what the client gets, what is done when, and what the client must supply.
- **A subjective prompt is not a spec.** "Make it professional and short" hides the reader, the decision and the length. Probe for them with evidence-based questions before drafting; do not guess and hope.
- **Never send, share or publish for the person.** The pack goes to a reviewer first. Return the email as a copyable block and let the person attach files and share access. You cannot change a doc's sharing.
- **House words are rules.** If the organisation has a local style file (see Local overlay), its banned and required words beat your defaults. Run the banned-word search before you hand anything back.

## Workflow

1. **Collect the sources.** Find the saved deck, the document, any doc copy, call notes, the client thread and the previous version of the pack. Ask where each lives only if you cannot find it. Why: the pack is several views of one scope, and an unread view is where contradictions hide.
2. **Draft the brief from evidence.** Copy [assets/brief-template.md](assets/brief-template.md), fill each field from the sources and mark it known, inferred or unknown. Why: the person's prompt is subjective ("professional", "not too long"); the brief makes the reader, decision, length and tests explicit.
3. **Probe until the gate passes.** Follow [references/brief-probe.md](references/brief-probe.md). Run `python3 scripts/brief_check.py <brief>`, ask the blocking fields in batched, contextual questions, record each answer, and repeat until it prints READY. Do not draft before then. Why: a missing reader or release gate costs a full rewrite after the client has seen the pack.
4. **Diff the decks against the documents.** Extract slide text and document text, then list status changes, dropped or renamed questions, changed asks, changed counts and wording that breaks the house words. This list is the first interview round.
5. **Run the interview.** Follow [references/decision-interview.md](references/decision-interview.md): reconcile, trim, delivery. Batch decisions into the question tool, recommended option first, and stop for the answer.
6. **Write the document.** Follow [references/document-pattern.md](references/document-pattern.md): one build script, one source of truth, regenerate rather than patch. If a doc copy exists, rewrite it to match.
7. **Build or refresh the deck.** Follow [references/deck-pattern.md](references/deck-pattern.md). Reuse the person's own file as the template so theme, fonts, icons and footer carry over. Edit text runs in place so styling survives.
8. **Run the reader test.** Write the five questions the client's executive would ask and check the pack answers each. Put gaps to the person as a question.
9. **Run the consistency pass.** Search all outputs for every step ID, every count word, every date and every banned word. Render the document and deck to images and look at them. Why: layout faults and stale counts do not show in text extraction.
10. **Hand over.** Report what changed in each file and what you could not verify. Give the cover email as one copyable block when asked. Name the manual steps: attach the deck, share the doc, send.

## Local overlay

If `local/` exists inside this skill folder, read every file in it before step 2. It holds one organisation's names, house colours, banned words and a worked example, and it is kept out of version control. Where it conflicts with a default here, it wins. If `local/` is absent, use placeholders such as `<client>`, `<engine>` and `<provider>`.

## Defaults that matter

- **Status vocabulary.** Use one set everywhere: Works today, Finishing, Gathering context, For sign-off. Why: three words for the same state make the client ask what changed.
- **IDs.** Project code plus step number (`1A.3`). Questions and asks get their own sequence. Why: a client can answer by ID in an email.
- **Length.** About five pages for the document. A step is two or three plain sentences.
- **Audience voice.** Plain English, no internal names, no technical nouns the client did not use first.

## Worked example

Before: "2.3 Skip known: reads the CRM contacts, LinkedIn connections and do-not-contact list, deduplicates on normalised email, caps at 200 per run."
After: "2.3 Skip people you already know. People already in your CRM, connected on LinkedIn or marked do-not-contact are removed. Done when none of your test list appears in the output."

## Scripts

- `scripts/brief_check.py <brief>`: gates the brief. Exit 0 ready, 1 blockers, 2 error. Run it after every answer in step 3.
- `scripts/test_brief_check.py`: tests for the gate. Run when changing the checker.

## When not to use

A technical spec, an API contract, a PRD for engineers, or a one-line status update. Use `project-planner` for planning and `plain-technical-writing` for prose.

## References

- [references/document-pattern.md](references/document-pattern.md): read this when writing or trimming the scope document or its doc copy.
- [references/deck-pattern.md](references/deck-pattern.md): read this when building, restyling or refreshing the wave deck.
- [references/brief-probe.md](references/brief-probe.md): read this before generating anything, and whenever the request is vague or full of judgement words.
- [references/decision-interview.md](references/decision-interview.md): read this before asking the person anything, and when the question rounds need templates.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
