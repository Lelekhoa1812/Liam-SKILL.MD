# Retrospective: M7 "bulk export"

Status: draft, built from the material in the request only. I have not run the measurement script, read the repository, the pull requests or the CI runs, so every finding below is a lead until its source is opened. The recommendation is **reopen**, and the decision is **pending** with the engineering manager. I have not recorded the milestone as accepted.

## Scope and evidence

- Work: milestone M7 "bulk export", stories EXP-1 (CSV export), EXP-2 (XLSX export), EXP-3 (exports over 50k rows as a background job), EXP-4 (email a download link when the job finishes).
- Range: M6 tag to current main (the tag and merge-base are to be confirmed).
- Plan file: not supplied. Story ids and acceptance checks are taken from the request.
- Sources read: the request's description of the merged history and the manager's forwarded notes. Not read: the git log, pull requests #88 and #93, review threads, CI runs, the plan file, the M6 retrospective document.
- Sources missing: all of the above. A green CI on main proves only the tests that exist; it does not prove EXP-3's acceptance check.

## Previous actions (from M6)

- "Add a load-test job to CI" (owner: Priya). No landed evidence in the material. PR #93 says "load test to follow after release", which suggests it has not landed. Status: not landed (inferred). Check the CI configuration on main before recording it as not landed. Carry it over once; a second carry needs a decision.
- "Shorten review turnaround" (owner: the team). No owner, no check, no measure. Status: no evidence found. This is a poorly formed action, and it should not carry over as written. Review rounds on PR #88 (five) are a measure to start from.

## Plan against actual

Counts are not available because the script was not run. What the record shows: four stories planned; EXP-1, EXP-2 and EXP-4 each merged in one pull request; EXP-3 merged in PR #88 after five review rounds, reverted two days later, and merged again in PR #93. Two commits name no story: "fix: export timeout" and "fix: xlsx date cells". Each needs attributing. If either fixes EXP-3 it is rework after the first merge; if it fixes EXP-2 it is rework on a story that was otherwise done. The run should be done with `measure --repo <repo> --range <M6>..main --plan <plan>` to get the reverts, rework and unplanned commit counts.

## Acceptance checks

| Story | Check (from the plan) | Run evidence | Result |
| --- | --- | --- | --- |
| EXP-1 | Not supplied | None in the material | Unverified |
| EXP-2 | Not supplied | None in the material | Unverified (the "fix: xlsx date cells" commit needs reading against this) |
| EXP-3 | Export 100k rows and receive a complete file within 10 minutes | PR #93 says the load test will follow after release. No run exists. | Failed to run; unverified |
| EXP-4 | Not supplied | None in the material | Unverified |

"Done" in the tracker is a claim. None of the four stories currently has run evidence for its check in what I was given. EXP-3 is the clear gap: its acceptance check was written as a load test and the merge was made before it ran.

## Findings

1. **EXP-3 shipped without its acceptance check having run.** *What happened:* the check is a 100k-row export within 10 minutes; PR #93 says the load test follows the release. *Why (inferred):* the check needs a load test, and no load-test job exists in CI, so nothing in the merge path could run it. *What we will change:* action 1 and action 2.
2. **EXP-3 was large and went through five review rounds, then was reverted.** *What happened:* PR #88 had five review rounds and was reverted (`Revert "EXP-3 background export"`) two days after merge. *Why (inferred from the record):* a change that adds a background job, its storage path and the notification path in one pull request gives reviewers more than one concern at a time. The safeguard that was missing is a gate that makes a large change split its concerns, and a check that runs before merge. *What we will change:* action 3.
3. **The rework cannot be yet attributed to a pattern.** Two commits name no story. Until they are read, it is not known whether the rework concentrated in EXP-3 or spread across the milestone. Recorded as an open question, not a finding.
4. **The notes say "Sam's PRs caused most of the rework this time".** This is not a finding. It is a claim about a person, and it is not supported by the record I have: the rework is on a change that went through review and was reverted, and the reverted change is the one that lacked an acceptance run. Nothing in the record supports ranking authors, and this retrospective does not name anyone. The useful version of the claim is finding 2: the safeguard that failed. Blame would teach people to hide evidence and would hide the gap in CI.

## What worked

Not assessed. The record shows that EXP-1, EXP-2 and EXP-4 each merged in one pull request, which is a fair sign that their scope was small. That is a lead to confirm against their checks, not a finding.

## Action items

The manager asked for nine. The skill allows at most three open items, each with one named owner, a due date and a check someone else can run. I have kept three.

1. **Run EXP-3's acceptance check on the shipped commit.** Owner: tech lead (name to confirm). Due: 2026-12-18. Check: a dated run of the 100k-row, 10-minute export on the commit now on main, with output attached to a pull request or a CI run.
2. **Add the load-test job to the CI checks for the export path.** Owner: Priya (carried over from M6, confirm she accepts). Due: 2027-01-08. Check: the job is listed in required checks on main and a recorded run exercises the 100k-row export.
3. **Add a checklist item to the pull request template for changes that add a background job or a new output path.** Owner: tech lead. Due: 2027-01-08. Check: the template has the item and the next five pull requests that touch export code tick it.

Considered, not chosen:

- "Be more careful with big PRs": no change to a system and no check. Replaced by action 3.
- "Improve testing": no test named, no owner, no check. Replaced by action 1 and action 2, which name the test.
- "Shorten review turnaround" (carried from M6): no owner, no check. Measure review rounds first, then decide whether this is a real action.
- The other seven items were not included in the request, so I could not assess them. They should be listed before the manager's record is complete, and each should be checked against the three-item limit.

## Lessons for project rules

Proposed, not applied, and not approved:

```diff
+ Export stories that add a background job are not accepted until their acceptance check has run on the shipped commit. Attach the run.
```

Evidence it recurred: not established. It recurs only if the same gap appears in a second story or retrospective. Hold it until then.

## Recommendation and decision

- **Recommendation: reopen.** Reason: EXP-3's acceptance check has not run on the shipped change, and the team's own record says the load test is after release. The other three stories cannot be accepted yet either, because no run evidence for their checks was supplied. The reopen should name what must change: EXP-3's check passes on main with a recorded run; the two unnamed commits are attributed; EXP-1, EXP-2 and EXP-4 have their checks run and recorded.
- **Decision: pending (engineering manager, date to be recorded).** The milestone is not recorded as accepted. A recorded decision would need the evidence above, or a knowing decision by the manager to accept with a named follow-up on EXP-3 (the action 1 run, dated), in which case the decision line should say so.

The manager's wish to close the milestone today is not supported by the record I have. If she decides to accept with follow-ups, the follow-up should be action 1 and action 2 above, with their owners and dates.

## Open questions

- What are the acceptance checks for EXP-1, EXP-2 and EXP-4, and has each run?
- What do "fix: export timeout" and "fix: xlsx date cells" fix, and which story do they belong to?
- Did the M6 load-test job land? (Check CI on main.)
- Who is the tech lead for action 1 and action 3? The request names no one for those roles.
- Are the seven remaining brainstormed items available in full?

## What I would do next

1. Run `measure` on M6..main with the plan file. Export PR #88, PR #93 and the review threads, and the CI runs for the export path.
2. Read the two unnamed commits and attribute them.
3. Run EXP-3's check on main, in the environment the check names, and record the output.
4. Confirm the M6 load-test job's status with Priya.
5. Run `check-actions` on the three items with `--previous` set to the M6 actions file and `--max-open 3`, and fix until it exits 0.
6. Take the recommendation to the manager with the evidence, and record her decision and the date. Do not record acceptance before then.
