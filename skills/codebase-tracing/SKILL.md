---
name: codebase-tracing
description: "Traces how unfamiliar code behaves before you change or explain it. Starts from an entry point, follows one request, job or event end to end across routing, dependency injection, generated code, feature flags, config, queues and background jobs, and writes notes where every claim cites path:line and is marked read, run or inferred. Names where dynamic dispatch, reflection or config breaks static reading, reproduces a defect before explaining it, estimates a change's impact (callers, data written, contracts), maps an undocumented repo, and stops when the question is answered. Ships an anchor checker and an entry-point finder. Use when the user asks how something works, where a request goes, what calls this, what a change would break or whether code is safe to delete, or wants to onboard onto or document a repo. For a failure's root cause use systematic-debugging instead; to judge a design against quality attributes use architecture-audit; to recover or record why a decision was made use decision-records."
---

# Codebase tracing

Reading an unfamiliar codebase file by file produces a tour, not an answer. Tracing follows one real request, command or event from where it enters to where its effect lands, and writes down each step with the lines that show it. Two things make the result trustworthy: every claim cites `path:line`, so anyone can check it in seconds, and every claim says how you know it (read, run or inferred), so nobody mistakes a guess for a fact. `scripts/anchor_check.py` checks both, and finds anchors that have gone stale.

## When to use

- The user asks how a feature, endpoint, job or command works in code you did not write, or where a request goes.
- Before changing an unfamiliar subsystem: find where the change belongs and what else it touches.
- The user asks what a change would break, who calls something, or whether it is safe to rename or delete.
- A bug report on unfamiliar code, where you need the path before anyone can debug it.
- The user asks for a short map or docs of an undocumented codebase, or wants existing notes checked against the code.

## When not to use

- The failure is reproduced (or flaky, CI-only, environment-specific) and the job is finding its cause: use [systematic-debugging](../systematic-debugging/SKILL.md). Tracing hands it the path; it finds the cause.
- The question is whether the design is good: scalable, resilient, well layered. Use [architecture-audit](../architecture-audit/SKILL.md).
- The question is why it was built this way, or the user wants a decision written down: use [decision-records](../decision-records/SKILL.md). Code shows what happens, rarely why.
- A small edit in a file you already understand. Make it; a trace would cost more than the change.

## Authority

Reading code, running the entry-point finder, running existing tests and starting the code locally or in a disposable copy need no extra permission. Running anything against shared or production systems, reading production data, changing a flag in a shared environment, or shipping a probe (a log line or counter) to find out whether code is used needs the user's yes each time. Ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat and wait. Reason: a trace is research, and research must not change what others depend on.

## Workflow

1. **Pin the question and the revision.** Write the question in one sentence and record `git rev-parse --short HEAD`. An open-ended "how does it work" never finishes, and anchors without a revision cannot be checked once the code moves.
2. **Start from an entry point, not a file listing.** Pick the observable start: a route, a CLI command, a UI handler, a job, a message topic, a failing test. `scripts/entry_points.py <repo>` lists candidates by category. Then confirm the candidate is really wired up (where the router is mounted, which command the container runs). A function with the right name may be dead, shadowed or one of several.
3. **Follow one path end to end.** At each hop note what comes in, what is checked (validation, permission), what decides the outcome, what is written (database, files, cache, events, external calls) and what is returned or handed on. Read the types and the config each hop uses, not only the function body. Then follow one failure path beside the normal one: the error path is where most surprises are.
4. **Mark and anchor every claim** as you go, in the notes format below. Writing it afterwards from memory is how wrong line numbers and confident guesses get in.
5. **Stop at each edge you cannot read through** (injection, string dispatch, flags, generated code, queues) and either resolve it or record it as open. Never fill the gap with the most plausible function name. See [references/dynamic-edges.md](references/dynamic-edges.md).
6. **Confirm the decisive steps by running them** when it is cheap and safe: an existing test with logging, a breakpoint, one local request. That turns `[read]` into `[run]`.
7. **Check the notes**: `python3 <skill-folder>/scripts/anchor_check.py <notes.md> --root <repo>` until it exits 0. `<skill-folder>` is the folder this SKILL.md is in.
8. **Answer and stop.** Lead with the mechanism in two to four sentences, then the anchored path, then the open questions with the check that would settle each. Stop once the question has an answer and whoever decides next has what they need; give side branches a fixed budget and record them as open instead of chasing them.

## Evidence marks

| Mark | Use it when | Also needs |
| --- | --- | --- |
| `[read]` | You saw it in the code or config at the pinned revision | The anchor to those lines |
| `[run]` | You watched it happen: a test, a request, a log, a breakpoint | What you ran or observed |
| `[inferred]` | You reasoned it from what you read | Hedged wording and the check that would confirm it |
| `[open]` | You could not establish it | Where the answer lives, if known |

```markdown
- [read] `cancel_order` calls `require_owner` before any write, app/orders/views.py:4-7.
- [run] `pytest tests/test_cancel.py -k refund` passed; the log showed one `refund.requested`, app/orders/service.py:7.
- [inferred] The worker probably consumes `refund.requested`, config/queues.yaml:2; confirm by running the worker locally.
- [open] Which worker version runs in production; deploy manifests are not in this repository.
```

Keep backticked symbols inside the cited lines, keep ranges short, and give absence claims ("no callers", "unused") the search that backs them. The full format, an example and every checker finding are in [references/notes-format.md](references/notes-format.md).

## Where static reading breaks

Name these out loud in the notes, because each one makes find-references and text search wrong:

- Routes, injection bindings, plugin registries and middleware connect code without a call you can search for.
- Reflection, string dispatch and dynamic imports pick the target from data, which may live in a config file or a database table you cannot see.
- Generated code is rebuilt from a schema or template; trace and change the source, not the output.
- Feature flags and environment config choose the branch per environment; the default in code may not be what production runs.
- Queues, events and scheduled jobs move work to another process, another time, and possibly another version of the code.

## Defects: reproduce before explaining

When the question is why something goes wrong, reproduce the symptom before offering an explanation, or label the explanation source-derived and name the observation that would confirm it. A path that could cause the symptom is not proof that it did. Trace back to the first place the bad value is produced, not where it is noticed. Steps in [references/reproduce-first.md](references/reproduce-first.md). Once reproduced, if the cause is still unclear, hand over to systematic-debugging.

## Impact of a change

List callers (static and dynamic), data the code writes and who reads it, contracts it is part of (API, event schema, CLI flag, config key, stored format) and deployed consumers at their versions. A search that finds no callers proves only that the search found nothing; check strings in every file type, registries and other repositories, and when data you cannot see decides it, observe before deleting. Table format and steps in [references/change-impact.md](references/change-impact.md).

## Notes that last

Write a map of a whole codebase only when asked; then keep it to one page of pointers, not prose that repeats the code. Decide when you write it whether it will be kept current (run the anchor checker when the code changes) or left in the pull request as a dated record. Stale notes are worse than none, because readers trust them. See [references/codebase-map.md](references/codebase-map.md).

## Rules

- Cite the revision with the anchors. Reason: line numbers are only meaningful at a commit.
- One fact per claim, one mark per fact. Reason: a claim that mixes a test result with a guess borrows the test's credibility for the guess.
- Do not upgrade a mark without new evidence. Reason: "it must be" is an inference, however obvious it feels.
- Report contradictions between docs, comments and code with the anchor that shows each, instead of picking one silently. Reason: the next reader will hit the same contradiction.
- Keep the notes in the project's existing place (pull request, issue, docs folder); do not start a second knowledge base. Reason: two copies drift apart.

## References

- [references/notes-format.md](references/notes-format.md): read when writing notes, or when the anchor checker reports a finding.
- [references/dynamic-edges.md](references/dynamic-edges.md): read when a trace hits injection, reflection, routing tables, generated code, flags, config, queues or jobs, and before claiming something has no callers.
- [references/change-impact.md](references/change-impact.md): read when asked what a change would break, or whether code is safe to rename or delete.
- [references/reproduce-first.md](references/reproduce-first.md): read when the question is why a defect happens.
- [references/codebase-map.md](references/codebase-map.md): read when asked for a map or docs of a codebase, or to refresh existing notes.
- [references/sources.md](references/sources.md): read to see which documentation backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
