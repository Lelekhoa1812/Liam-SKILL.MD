# The retrospective document

Read this when starting the retrospective document. Create it as a skeleton once the scope is fixed and fill each section as you finish the step, so a run that stops halfway can resume from the file. Name it after the work, for example `retro-<epic-or-sprint>.md` beside the plan, unless the project keeps retrospectives somewhere else.

## Contents

- [Outline](#outline)
- [Worked example](#worked-example)
- [Re-running after fixes](#re-running-after-fixes)

## Outline

```markdown
---
work: <epic, milestone or sprint>
range: <base>..<head>
date: <YYYY-MM-DD>
recommendation: accept | accept with follow-ups | reopen
decision: <accepted | accepted with follow-ups | reopened | pending> (<who>, <date>)
---

# Retrospective: <work>

## Scope and evidence
What was reviewed, the range, the plan file, and a table of each evidence source: read, partly read, or missing.

## Previous actions
One line per item from the last retrospective: landed, not landed, no evidence found, or dropped, each with its source.

## Plan against actual
The counts from the script, then one or two sentences on what they raise.

## Acceptance checks
One row per finished story: the check, the evidence it ran on the shipped change, and the result.

## Findings
Each finding: what happened (cited), why (cited, or marked inferred), what we will change.

## What worked
Practices the evidence shows helped, cited the same way, so they are kept on purpose.

## Action items
At most three open, each with owner, due date and check. Then "considered, not chosen" with a reason each.

## Lessons for project rules
Proposed changes to the instruction file or a skill, as diffs, and whether the user approved them.

## Recommendation and decision
The recommendation, its evidence, and the user's decision with the date.

## Open questions
What a human answer would change.
```

Keep `recommendation` and `decision` apart. The first is yours; the second is the user's. When the user has not decided, write `pending`, never `accepted`.

## Worked example

A sprint of three planned stories on a room-booking app. The script reported:

```text
planned 3, added 1, ids in commits but not in plan 1, split 0, dropped 0
done 3, built not done 1, open 0
unplanned commits 4 (22% of non-merge commits)
reverts 1, rework after merge 3, possible follow-ups 1
```

The retrospective turned that into:

- **Previous actions.** A1 "add a migration-number check to CI" landed: commit `7c1e0a2` adds the job, and run 4790 shows it failing a branch with a duplicate number. A2 "write the on-call guide" has no evidence found: no file under `docs/` and no link in the tracker. It is carried over once.
- **Acceptance checks.** `S-checkin-1` ran its check in CI run 4812. `S-checkin-2` is marked done, but its check ("wait 10 minutes and see the booking released") appears in no test and no pull request comment. Unverified.
- **Finding 1.** *What happened:* `S-checkin-2` merged in pull request #34 after four review rounds, was reverted in `9f3d1b7` two days later, and re-landed in `b20c4e8`. *Why (inferred from the review thread):* the release timer and the booking state changed in one large pull request, and the reviewers' questions were about the timer. *What we will change:* action A3 below.
- **Finding 2.** *What happened:* `api/bookings.py` was changed by all four stories, and stories 1 and 3 each added their own state-transition helper (`a41d9e0`, `c77b210`). *Why:* each story was built in its own session, and the plan did not name the shared booking state. *What we will change:* nothing this sprint; recorded as a lesson for project rules.
- **Action items.** A2 carried over (owner: support lead, due 2027-01-08, check: `docs/on-call.md` exists and is linked from the README). A3: split timer changes from state changes in the pull request template's checklist (owner: tech lead, due 2027-01-15, check: the template has the item and the next five pull requests tick it). The "add more tests" suggestion is under "considered, not chosen": it names no test and no owner.
- **Lesson for project rules.** Proposed line for `AGENTS.md`: "Booking state changes go through `BookingState.transition`; do not add another helper. Two stories duplicated it in the check-in sprint." Awaiting the user's yes.
- **Recommendation.** Reopen `S-checkin-2` until its acceptance check runs on the shipped commit; the other stories are ready to accept. Decision: pending.

Notice what is missing: no names, no per-person counts, and no finding without a hash, a pull request or a run id.

## Re-running after fixes

When the user fixes what blocked acceptance and asks again, reopen the same document. Re-run the script on the extended range, update each section from the new evidence (new evidence wins over what the document said), and record the new recommendation and decision with the new date. Keep the earlier decision line, struck through or marked superseded, so the history stays readable.
