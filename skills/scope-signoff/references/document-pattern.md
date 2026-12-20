# Document pattern

Read this when writing or trimming the scope document or its doc copy.

## Contents

1. Section order
2. Confirm tables
3. Questions, asks, timeline, sign-off
4. Trim rules
5. Building it
6. Doc copy

## 1. Section order

1. Title and a one-line "prepared by <supplier> for <client>".
1a. **Front summary** (only if the brief asks for one): one page at most, before How to read, one sentence per status word used, in the Purpose table's words, and it must match the Purpose and summary table; draft it from the signed text, show it in full for confirmation, and count it toward the length only if the brief's length field says so. In a restyle it and the "v1 restyled <date>" line are the only added text.
2. **How to read**: one short quoted paragraph. Say what the tables are for, what each status word means (one short sentence each, from status-and-symbols.md) and that bold italic marks a decision or an input needed. A v2 adds "What changed" right after it (see revisions.md).
3. **Purpose and summary**: two sentences on what becomes agreed scope on sign-off, then a four-column table: Code, Project, What it delivers, Status.
4. **Part 1: how a person runs it.** Only if two or more projects run the same steps in the same tool or workflow. Steps as run-in paragraphs (**Step 1. Name.** text). If the workflow has components (modules, nodes, stages), one two-column table `Component | Done when`; the steps' own done-when lines go in Part 1's confirm table.
5. **One part per project.** Lead paragraph with status and source of truth, then one run-in paragraph per step (**1A.1 Title.** two or three sentences), then a confirm table.
6. **Project still gathering context.** Status Gathering context; it stays in the pack but outside the sign-off IDs, and the sign-off wording says so. Understanding in one paragraph (clearly "Our understanding, not scope"), three workshop questions, one question on when the workshop can happen (a date, or "which week suits you" when the pack has no calendar dates), and a promise of when the proposed scope arrives as a rule whose length the supplier has agreed ("within 3 working days of the workshop").
7. **What we need from <client>**: table with # (A1, A2), item, which project, answer.
8. **Not included**: five bullets at most (group related items if there are more), plus one sentence that they can be scoped separately. Client requests outside the agreed projects land here in their own words.
9. **Timeline**: When and Milestone. Tie delivery to the condition that starts the clock, such as approval and access in place.
10. **Assumptions and sign-off**: two assumptions, "How to respond", then one signature table per sign-off (Name, Role, Signature, Date for each party).

## 2. Confirm tables

One table per part: `# | Done when | Yes / No | Comments, or how it should work` (a part may keep its own answer-column name, such as Sign-off, when the client already uses it). The Done when text is a check the client can run, not a description. Yes / No uses non-breaking spaces so it never wraps. Rows must not split across pages. Each item's done-when appears exactly once: steps in the confirm table, components in the component table, never the same item in both and never again under the step paragraph. If the house rules name the answer column differently (for example "Sign-off"), use their word in the column header and the sign-off text; in a restyle of a signed pack a house word changes signed text only by the person's decision, asked as a question and listed as a difference.

## 3. Questions, asks, timeline, sign-off

- A question to the client has an ID (`1B.7`), reads as a question, and has an Answer column.
- Asks (`A1`) are things only the client can supply: credentials, access, test data. Say how access is shared and never by email.
- Sign-off wording names exactly which IDs are the full agreed scope.

## 4. Trim rules

Cut in this order until the length target holds: numeric cut-offs and caps (not a number that is the done-when measure), field and column lists, vendor lookup mechanics, persona or template inventories, per-step comment lines, repeated done-when lists. Keep: the outcome, the status, the done-when line, what the client supplies. Ask the person which cuts to make; never cut a rule they set.

## 5. Building it

Write one script that builds the whole document from a template file's styles. Helpers: heading, run-in paragraph, bullets, table with fixed widths and a shaded header row, confirm table, signature table. Regenerate on every change. Render to PDF and then images to check pages, wrapping and split rows.

Restyle of a signed document: extract the signed text (body, tables, headers, footers) into the build script, generate from the client's template saved as DOCX (the signed file stays the record; copy the signature table as signed, names and dates included; apply bold-italic markers and status colours in the build script), then run the text compare in consistency-pass.md section 5. Before regenerating, compare the current file's text with the last one you generated (in a restyle, with the signed file). Any difference is a hand edit: list it as a ledger line, do not overwrite it silently. Keep the previous file as a dated copy.

Length check: report the word count and the rendered page count. About 300 to 400 words a page with tables; if the brief says five pages and the render is seven, say so and offer the next cuts from section 4. In a restyle, report the page count and offer no cuts: the length target applies only to new content.

Clear document properties (author, last modified by, company, comments) that name internal people, and check the file name follows SKILL.md; `pack_check.py --never` reports both, then fix them by hand and re-run it.

## 6. Doc copy

Make a doc copy only when the brief's `outputs` field says there is one (the client answers in it, or it is a review copy). Do not rebuild a doc copy that already exists with comments or suggestions: update it in place only while it is a draft; a copy the client has seen or signed gets a new copy with its own link (revisions.md section 1). Only a new doc copy is built from the document's content: checklists (`- [ ] **1A.1** ...`) in place of Yes / No tables, one plain "Your comments:" line per part (no tick box in front of it), question and ask tables kept. Before writing, read its open comments and its current revision, as in revisions.md section 6: open comments become ledger lines and survive the rebuild, and you write with the revision you read so a concurrent edit fails loudly.
