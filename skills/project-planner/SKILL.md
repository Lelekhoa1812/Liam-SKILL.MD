---
name: project-planner
description: "Turns a rough idea, a document or a set of notes into a checked plan a team can build from: a brief, numbered requirements, shared design decisions, epics and stories, each story with a check a person can run. Sizes the work first, keeps open questions and dated decisions visible, and runs a PASS, CONCERNS or FAIL check on the planning folder. Also checks the ticket tree (initiatives, epics, story dependencies), prints the build order, and lists what a changed requirement touches. Use when the user asks to plan a feature, product or initiative, to write a PRD, requirements, epics or stories, to break work into tickets, to order or replan the backlog after a change, to check whether a spec is ready to build, or to turn meeting notes into something buildable."
---

# Project planner

A plan is ready to build when a developer can start one story without asking anyone a question, and a person can check that story is done. This skill produces that kind of plan in a folder the team keeps, and checks it with a script so gaps show up before work starts.

The planning path has four stages, in order: **Clarify**, **Plan**, **Check**, **Hand off**. Work can loop back, but each stage must leave its files behind before the next one starts.

## When to use

- The user has an idea, a brief, a PRD draft, call notes or a long paragraph and wants buildable work from it.
- The user asks for requirements, epics, stories, tickets or a backlog for a feature or product.
- The user asks whether a spec is ready to build, or wants gaps and contradictions found.
- Do not use for a single bug fix or a one-line change: write one ticket with a verify step and build it.

## Workflow

1. **Read what exists.** Gather every input the user points to: documents, notes, designs, existing code. Read them in full, or the parts that matter for the request. Record each source in `brief.md`.
2. **Size the work.** Decide the scope before writing detail:
   - one behaviour or fix → a standalone story;
   - several stories for one user-visible capability → one epic;
   - several related capabilities → an initiative with several epics.
   Scope and coupling set the number of stories. Risk, unclear requirements and several stakeholders set how much is planned and signed off up front. State the size you chose and why in `brief.md`.
3. **Clarify.** First restate the goal in three to five plain sentences of your own, not the user's wording echoed back: the outcome wanted and why, what seems out of scope, which parts the user said and which you inferred, and the single question whose answer would shift the plan furthest. Put it in `brief.md` under `## Restated goal` and show it to the user. Why: a misread goal caught here costs one message; caught after the epics are cut, it costs the plan. If the description is vague or could name more than one known problem, optionally name the problem in the field's standard terms, each with a citation you have checked, as in [references/naming-the-problem.md](references/naming-the-problem.md). Then write the problem, the users, the goals and the non-goals. When the input is detailed, extract the answers without interrogating the user. When it is sparse, name the missing pieces and ask one consolidated question. If the user wants to move on, record each unanswered point in `questions.md` as `[open]`. Use your agent's structured question tool if it has one; otherwise ask in chat.
4. **Plan.** Write the files in the order given in [references/templates.md](references/templates.md):
   - `requirements.md`: numbered `### CAP-nn:` requirements, each with a line that says "The system shall ...".
   - `design.md`: shared decisions that more than one epic depends on: data shape, interfaces, constraints, the chosen platform. Keep it short; decisions go to `decisions.md`.
   - `epics/<slug>.md`: one file per epic, with `Covers:` and its stories. Only the epic under work needs full story detail; later epics can stay as outlines.
5. **Check.** Run `python3 <skill-folder>/scripts/plan_check.py <planning-folder>`, where `<skill-folder>` is the folder this SKILL.md is in. A worked example that passes is in [assets/example-plan/](assets/example-plan/). The verdict is one of:
   - **PASS**: no errors or warnings. Hand off.
   - **CONCERNS**: no errors, but warnings remain (uncovered requirement, blocking question, epic title with "and", oversized epic). Resolve each warning or say in the hand-off why it stays.
   - **FAIL**: missing required files, unknown IDs, a story without a `Verify:` line, or a bad status. Fix these before anything else.
   Re-run until the verdict is PASS or every remaining warning is accepted in writing.
   When the plan has initiatives or `Depends on:` lines, also run `python3 <skill-folder>/scripts/tree_check.py <planning-folder> --order`: it checks the tree (dependencies exist, no cycles, no story ahead of what it depends on, every epic rolls up to an initiative with a measure) and prints what can start now. See [references/ticket-tree.md](references/ticket-tree.md).
6. **Hand off.** Each story is `draft` until its details are settled, then `ready`. A build session takes one `ready` story at a time, moves it to `built` when the code is written and tests pass, and stops there. Only a person, or a session they direct, marks a story `done`, after running its `Verify:` step.

## Rules

- **Every requirement has an ID that never changes.** `CAP-nn` numbers are kept when wording changes; retired requirements are marked, not renumbered. Stories use `S-<epic>-<n>`. Stable IDs make the coverage check and later review possible.
- **An epic is one capability a user can see working alone.** If its title needs "and" to join two independent behaviours, split it. The checker flags this as a concern, and the reason is that the two halves will ship, fail and be reviewed separately.
- **A story is one complete thing a person can verify end to end.** Merge slices that cannot be verified alone. Every story has a `Verify:` line that names what to do and what to see. "Works correctly" is not a check.
- **A build session covers roughly 500 changed lines, excluding tests, in a handful of files.** Larger stories are split before they are built, not during.
- **Assumptions are written down.** Mark an assumption in the document where it is made, and list it in `decisions.md` once confirmed. The next session treats written decisions as settled, so a decision that is not written will be re-argued.
- **Never invent facts.** A number, a customer, a deadline or a regulation that the inputs do not give is an open question, not a detail to fill in.
- **Open questions are not hidden.** Each has a status. A blocking question keeps its stories in `draft`.
- **Plans describe what, and the design section says how only where several epics must agree.** Implementation detail belongs in the story that needs it.

## References

- [references/stages.md](references/stages.md): what each stage contains, the sizing table, and the story lifecycle. Read this before starting a new plan or when the size of the work is unclear.
- [references/naming-the-problem.md](references/naming-the-problem.md): read this when the user asks what their problem is called, or when the description is vague enough that two readers would plan different things.
- [references/templates.md](references/templates.md): the file layout and the exact format the checker reads. Read this before writing any planning file.
- [references/ticket-tree.md](references/ticket-tree.md): initiatives, epics and stories as one tree, `Depends on:` lines, the build order, replanning with `--impact` when a change lands, and mirroring into an issue tracker. Read this when there is more than one epic, an order between stories, or a change to replan.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
