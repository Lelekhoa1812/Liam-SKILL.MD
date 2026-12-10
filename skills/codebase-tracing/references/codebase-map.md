# Bootstrapping a codebase map

Read this when the user asks for durable notes or docs for a codebase that has little or stale documentation, or when existing notes need a refresh. Do not write a map unprompted: an answer to the question asked is usually worth more than a document nobody requested.

## Contents of a map

Keep it to one page that a new engineer or agent reads before their first change. Prose that repeats what the code says goes stale; pointers to the code do not.

| Section | Holds |
| --- | --- |
| Run it | The commands to install, test and start it locally, each marked `[run]` if you ran it or `[read]` if taken from a script or README |
| Entry points | Each process the repository builds and what starts it (`scripts/entry_points.py` gives candidates; confirm each) |
| Parts | Each top-level module or service, the data and decisions it is responsible for, where it is entered, and which other parts it is allowed to call |
| Key flows | The handful of paths (usually three to five) that matter most, traced entry to effect in the notes format, each with one way it fails |
| Dynamic edges | Where static reading breaks in this codebase: injection, registries, generated code, flags |
| Open questions | What the code cannot tell you: intent, deployment, owners. Ask the user; record why-questions for [decision-records](../../decision-records/SKILL.md) |

Every claim carries a mark and an anchor, exactly as in [notes-format.md](notes-format.md), and the map names its revision.

## How to build it

1. **Ask where it should live** if the project has no docs folder or agent-instructions file. Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat. Extend existing docs instead of writing a second copy.
2. **Trace before writing.** Run the entry-point finder, trace the key flows, then write.
3. **Write one section at a time** and show it to the user before the next; they know intent and history that the code does not show.
4. **Leave out** per-file descriptions, pasted code, and any statement of intent the code does not support.

## Keep it current or delete it

A stale map is worse than none, because readers trust it. Choose one when you write it:

- **Keep it current.** Put `scripts/anchor_check.py` in the project's checks, or run it when the code under a flow changes. `stale-symbol` and `out-of-range` findings show which claims moved. Re-trace those claims, update the anchors and the revision, and delete claims that no longer hold.
- **Make it disposable.** Keep the notes in the pull request or issue that needed them, dated by revision, and let them go stale there, where nobody mistakes them for current docs.

When you find docs that contradict the code, say so with the anchor that shows the contradiction, and fix or flag them; do not quietly write around them.
