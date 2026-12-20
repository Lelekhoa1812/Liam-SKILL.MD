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
2. **How to read**: one short quoted paragraph. Say what the tables are for and that bold italic marks a decision or an input needed.
3. **Purpose and summary**: two sentences on what becomes agreed scope on sign-off, then a four-column table: Code, Project, What it delivers, Status.
4. **Part 1: how a person runs it.** Only if projects share one engine or workflow. Steps as run-in paragraphs (**Step 1. Name.** text), then a two-column table `Step | Done when`.
5. **One part per project.** Lead paragraph with status and source of truth, then one run-in paragraph per step (**1A.1 Title.** two or three sentences), then a confirm table.
6. **Project still gathering context.** Understanding in one paragraph (clearly "not yet scope"), three workshop questions, one date question, and a promise of when the proposed scope arrives.
7. **What we need from <client>**: table with # (A1, A2), item, which project, answer.
8. **Not included**: five bullets at most, plus one sentence that they can be scoped separately.
9. **Timeline**: When and Milestone. Tie delivery to the condition that starts the clock, such as approval and access in place.
10. **Assumptions and sign-off**: two assumptions, "How to respond", then one signature table per sign-off (Name, Role, Signature, Date for each party).

## 2. Confirm tables

One table per part: `# | Done when | Yes / No | Comments, or how it should work`. The Done when text is a check the client can run, not a description. Yes / No uses non-breaking spaces so it never wraps. Rows must not split across pages. Do not repeat a done-when list under each step; the table is the only one.

## 3. Questions, asks, timeline, sign-off

- A question to the client has an ID (`1B.7`), reads as a question, and has an Answer column.
- Asks (`A1`) are things only the client can supply: credentials, access, test data. Say how access is shared and never by email.
- Sign-off wording names exactly which IDs are the full agreed scope.

## 4. Trim rules

Cut in this order until the length target holds: numeric cut-offs and caps, field and column lists, vendor lookup mechanics, persona or template inventories, per-step comment lines, repeated done-when lists. Keep: the outcome, the status, the done-when line, what the client supplies. Ask the person which cuts to make; never cut a rule they set.

## 5. Building it

Write one script that builds the whole document from a template file's styles. Helpers: heading, run-in paragraph, bullets, table with fixed widths and a shaded header row, confirm table, signature table. Regenerate on every change. Render to PDF and then images to check pages, wrapping and split rows.

## 6. Doc copy

If the pack has an online doc copy, rebuild it from the same content: checklists (`- [ ] **1A.1** ...`) in place of Yes / No tables, one "Your comments:" line per part, question and ask tables kept. Read the doc's revision before writing and write with that revision, so a concurrent edit fails loudly.
