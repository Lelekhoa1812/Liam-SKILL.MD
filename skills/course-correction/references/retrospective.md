# Retrospective record

Read this at the end of every change proposal, and whenever the user asks for a retro or asks whether to keep going. It holds the record template, the evidence rule for each finding, and the rules for the keep going, replan and stop verdicts.

## Contents

- [Purpose](#purpose)
- [Evidence rule](#evidence-rule)
- [The record template](#the-record-template)
- [Verdicts](#verdicts)
- [Unmet checks](#unmet-checks)
- [Common mistakes](#common-mistakes)

## Purpose

A retrospective records what the build taught the team, so the next session does not repeat the mistake and does not act on a memory that is wrong. It is short. Its findings are the only part a later reader can trust, so each one must be checkable.

## Evidence rule

Every finding cites its evidence: a file and line, a command and its output, a commit hash, or a dated message from a named source. A finding without evidence is dropped. Do not keep it as a vague worry.

Why: a retrospective written from recollection carries the same errors as the memory it came from. Evidence lets the next reader check the claim in a minute. A dropped finding costs little, because if it matters, someone will find the evidence and raise it again.

Keep a count of dropped findings in the record so the reader knows some were removed and why.

## The record template

Save as `changes/RT-<yyyy-mm-dd>-<n>-<short-slug>.md`, or as a section in the change record it closes.

```markdown
# Retrospective RT-2026-12-10-1: Scope register build

Scope reviewed: stories S-scope-1 to S-scope-3; commits abc1234..def5678
Verdict: replan
Dropped findings (no evidence): 1

## What was learned

- CAP-02 ordering was not agreed with the project lead before the build started.
  Evidence: `decisions.md` has no ordering line; message of 2026-12-10 asks for newest first.
- The Verify line for S-scope-3 cannot show ordering with one change; it needs two.
  Evidence: S-scope-3 Verify reads "change an item twice"; the test added in commit def5678 passes with one change.

## Plan health

- Requirements still valid: CAP-01. Changed: CAP-02 (see CR-2026-12-10-1).
- Verify lines that proved checkable: S-scope-1, S-scope-2.
- Assumptions confirmed or falsified: "approver is a user ID" (decisions.md, 2026-01-12) held in the build.

## Verdict reasons

Replan: CAP-02 no longer matches what the project lead wants. The goal stands; the requirement and one Verify line change.

## Open items

- Decision on the ordering, pending: see question "Which ordering is the default?" in questions.md.
- Checker concern accepted: CAP-02 uncovered while retired (reason recorded in CR-2026-12-10-1).
```

## Verdicts

Give exactly one verdict. Each has a test. A verdict is a recommendation to the user; the user decides.

| Verdict | Use it when | Next step |
| --- | --- | --- |
| Keep going | No change is waiting for approval, the checker is PASS or its CONCERNS are accepted with reasons, and at least one story is `ready` with no open blocking question | Resume the next `ready` story |
| Replan | The goal still stands, but a requirement, a decision or a `Verify:` line no longer matches what is wanted or what can be built | Return the affected epics to project-planner's Plan stage, after the user approves |
| Stop | The goal no longer holds, or a blocker that no one on the team can remove is still open, or the same story has been through five change records | Leave the repository in a described state and report to the user |

Why three verdicts: "keep going" with an unapproved change is the most common way a plan drifts. "Replan" keeps the goal and changes the path. "Stop" is the only choice that admits the goal has failed, and it is the one most often skipped.

When two verdicts seem to fit, choose the more cautious one and say why. Escalate to the user instead of picking the more optimistic verdict.

## Unmet checks

A `Verify:` step that fails, or cannot be run, is recorded as **not accepted** in the retrospective until the user decides. Do not record it as passed, and do not record it as a known issue that is fine. The user accepts or rejects it, and that decision is written down with its date.

Why: a check that fails silently and is later assumed to pass is how unverified work reaches the next stage.

## Common mistakes

- **Writing findings from memory.** Every finding needs a file, a command output, a commit or a dated message. If you cannot cite one, drop it and count it.
- **Marking the build as a success because the code compiles.** Compiling is not the Verify step. Check the story's own line.
- **Choosing keep going to avoid a second approval.** A change waiting for approval blocks keep going, whatever it costs in time.
- **Treating stop as a failure to hide.** Name the reason plainly. A stop with evidence is more useful than a replan that avoids the question.
