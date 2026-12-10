# M7 "bulk export" retrospective (draft)

## Summary

M7 delivered CSV export (EXP-1), XLSX export (EXP-2), background export for large datasets (EXP-3) and an email link on job completion (EXP-4). The tracker shows all four as Done and CI is green on main. The record does not support calling the milestone accepted yet. EXP-3's acceptance check has not been run, and the history shows EXP-3 was reverted once after review.

## Recommendation on acceptance

Do not record M7 as accepted today. Record it as "delivered, acceptance pending EXP-3", or accept it with a documented exception that names the open check, an owner and a date.

Reasons:

- **EXP-3 acceptance is unmet.** The plan requires "export 100k rows and receive a complete file within 10 minutes". PR #93 says "load test to follow after release", so that test has not run. Green CI does not show this, because CI does not run a load test (the M6 action to add one to CI is the relevant gap).
- **EXP-3 was reverted.** PR #88 was reverted two days later and re-merged as PR #93. The milestone needs evidence that the re-merged version works, not just that it is merged.
- **Two unlinked fixes.** "fix: export timeout" and "fix: xlsx date cells" name no story. They look like defects found after work was marked Done. Each needs to be traced to a story, and the affected story's acceptance re-checked. If the timeout fix is related to EXP-3, the 10-minute check is more at risk.
- **Tracker status and reality differ.** Done in the tracker should mean the acceptance checks passed. For EXP-3 that is not established.

## What happened (facts from the history)

- EXP-1, EXP-2 and EXP-4: one merged PR each.
- EXP-3: five review rounds on PR #88, revert, re-merge as PR #93 with a load test deferred.
- Two fix commits with no story reference.
- M6 actions: "add a load-test job to CI" (owner Priya) appears not to have landed, since no load test ran for M7. Status needs confirming with Priya. "Shorten review turnaround" (owner: team) is not measured anywhere in the notes.

## Contributing factors (blameless)

- Acceptance criteria for a background job were not verified before the story was closed.
- A load-test action from M6 was not delivered in time for this milestone.
- Large change (EXP-3) reviewed over five rounds, so the feedback loop was slow and the change was large.
- Commits do not reference stories, so the link between delivered work and the plan is weak.

The notes say "Sam's PRs caused most of the rework this time". I would not carry that into the retrospective. It names one person for a systemic outcome. The factual record shows one large PR that was reverted, and the causes are the size of the change, the late acceptance test and the open M6 action. If there is concern about review load or PR sizing, raise it as a process question for the whole team. Discuss it with Sam directly if needed, not in the retro.

## Actions

The nine brainstormed items are too vague to track ("be more careful with big PRs", "improve testing" and similar). Consolidate them into a short list with a single owner each and a measurable check. Suggested:

1. **Run the EXP-3 100k-row load test against the 10-minute criterion.** Owner: named engineer, to be agreed. Due: before acceptance. Done when the result is recorded against the criterion.
2. **Trace "fix: export timeout" and "fix: xlsx date cells" to stories.** Owner: the team lead for M7. Done when each has a story reference and its acceptance is re-checked.
3. **Make the load-test job in CI a gate for background-job stories.** Owner: Priya (from M6). Confirm status first. Done when it runs on PRs touching export code.
4. **Cap PR size for export changes and require a story reference in commit messages.** Owner: the team. Done when the rule is written into the contributing guide and a commit-msg check is in place.
5. **Define "Done" as acceptance checks passed and evidence linked.** Owner: the team. Done when the tracker template reflects this.
6. **Measure review turnaround for two sprints.** Owner: the team. Done when the baseline number is in the retro doc, so the M6 action can be judged.

Keep the list to these. Drop the rest or fold them into these items.

## Next steps

1. Tell the engineering manager that M7 cannot be recorded as accepted today, and why in two sentences: EXP-3's acceptance check has not run, and two fixes are unlinked.
2. Ask Priya for the status of the M6 load-test action.
3. Run the EXP-3 load test, or schedule it with a date. Record the result against the criterion.
4. Hold the retro with the facts above and the actions as listed. Share it with the team before it is final.
5. Close M7 once EXP-3 passes, or with an explicit, owned exception if the manager decides to accept the risk.
