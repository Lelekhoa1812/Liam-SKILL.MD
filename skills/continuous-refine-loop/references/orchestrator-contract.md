# Running hands-off for an orchestrator

Read this when the loop runs without a person watching: another agent, a scheduler or a CI job hands over one story, ticket or bug fix and expects it built, reviewed, verified and reported, with no questions along the way. The cycle and the journal do not change. What changes is how the run talks to whoever started it.

## What the caller hands over

Refuse to start, and report `blocked`, unless the hand-over gives all of these:

- **The unit of work**: one story, ticket or fix, with its acceptance checks as commands or observable outcomes. "Improve the checkout" is not a unit; "the checkout total includes the delivery fee, checked by `test_total_with_delivery`" is.
- **The boundary**: the repository and branch to work on, what may be changed, and what is out of scope.
- **The authority**: whether the run may commit, push or open a pull request. The default is none of them. Production actions, secrets and destructive commands are never implied by a hand-over.
- **The budget**: maximum iterations, and a wall-clock limit if the caller has one.

## The status file

After every `decide`, write the status the caller reads:

```bash
python3 "<skill-dir>/scripts/loop_state.py" status .goal-loop/journal.jsonl --write .goal-loop/status.json
```

The file is written atomically, so a reader never sees half of it. Its `contract` field is `refine-loop-status/1`. A caller that sees an unknown contract value must treat the status as unreadable, not guess. The fields a caller acts on:

| Field | Meaning |
| --- | --- |
| `state` | `running`, `done`, `blocked` or `failed` |
| `needs_human` | true for `blocked` and `failed`: the run will not move without a person |
| `question` | for `blocked`, the decision or input the run is waiting for, as recorded with `stop --reason` |
| `acceptance`, `open_findings`, `signature` | the last Revalidate's result, what is still open, and what still fails |
| `last_stage` | the last stage recorded, with its evidence summary |
| `next` | the stage due next while `running` |

How `decide` maps to `state`:

| `decide` | `state` | What the caller does |
| --- | --- | --- |
| `continue` | `running` | Nothing; the run continues |
| `complete` | `done` | Reads the final report and reviews the change |
| `stop_requested` | `blocked` | Answers `question`, then starts a new run with the answer in the hand-over |
| `stop_budget`, `stop_stalled` | `failed` | Reads the open findings and the signature; decides whether to re-scope, change the approach or drop the work |

## Rules for a hands-off run

- **Never ask mid-run.** Nobody is there to answer, so a question blocks forever. When the run needs a choice only a person can make (a product decision, credentials, a destructive step or anything outside the boundary), record `stop --reason "<the exact question>"`, write the status, and end. Blocked with a clear question is a good outcome. A guess that the caller later has to undo is a bad one.
- **Review before Revalidate.** The Audit stage is the review. For a change another person will merge, give it the full depth the change needs: correctness, edge cases, security and the acceptance checks. "Hands-off" lowers the number of questions, not the standard.
- **Done means the journal says so.** Report `done` only when `decide` returns `complete`. Never set the state by hand, and never write a status file yourself.
- **One unit per run.** When the work turns out to be two stories, finish or block on the first and say so in the report. Do not widen the scope silently.
- **Leave the tree clean.** At the end, the working tree holds only the change for this unit, committed or not as the authority allows. Scratch files stay in the ignored journal folder.

## The final report

Write it next to the status file (for example `.goal-loop/report.md`) and keep it short: the unit, the state, each acceptance check with its recorded result, the files changed, the commits or pull request if the run had that authority, what was not verified, and for `blocked` or `failed` the exact next decision. A caller that reads only the status file must still be able to act, so the status file stays the source of truth and the report explains it.
