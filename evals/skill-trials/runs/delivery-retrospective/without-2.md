# M7 "Bulk export" retrospective (draft)

## Summary

M7 delivered the four planned export stories, but the record does not support calling the milestone accepted yet. EXP-3 (exports over 50k rows as a background job) was merged, reverted, and merged again. Its acceptance check, "export 100k rows and receive a complete file within 10 minutes", has not been shown to pass, and the PR description defers the load test to after release. The tracker shows all four stories as Done, but Done means the code shipped, not that the acceptance check passed. Green CI on main does not cover that check either, because the load-test job from the M6 retrospective was never added.

## What went well

- EXP-1 (CSV export), EXP-2 (XLSX export) and EXP-4 (email the download link) each merged in a single pull request.
- The revert of EXP-3 was a sound move. It kept a flawed change off main and gave the team room to fix it before the second merge.
- Two follow-up commits ("fix: export timeout" and "fix: xlsx date cells") show the team responding to problems found after the first pass.

## What did not go well

- EXP-3 took five review rounds in PR #88, was reverted two days later, and was merged again in PR #93. The rework cost time and confidence.
- The acceptance check for EXP-3 was not run before release. Its description says "load test to follow after release", so the 100k-row, 10-minute requirement is unverified.
- The M6 action "add a load-test job to CI" (owner: Priya) does not appear in the merged history. We need to confirm its status. If it was not done, the team had no automated way to catch a performance regression in this milestone.
- The M6 action "shorten review turnaround" (owner: the team) has no evidence of progress. It has no named owner, so it was never really assigned.
- Two commits, "fix: export timeout" and "fix: xlsx date cells", name no story. We cannot trace them to acceptance criteria, which makes it harder to say what was fixed and whether it was tested.

## On the notes about Sam's PRs

The notes say "Sam's PRs caused most of the rework this time." I would not record that in a retrospective. It is a blame statement about one person, the evidence behind it is not in the notes, and it does not match the cause in the record, which is a large change that needed five review rounds and then a revert. A retrospective should look at the process: how big the change was, how it was split, what the review and test expectations were, and whether the acceptance check was defined and run before merge. If there is a real concern about one person's work, that belongs in a separate conversation, not in the milestone record.

## Action items

I would not carry all nine brainstormed items forward as written. Several are vague ("be more careful with big PRs", "improve testing"), and none has a named owner or a measure of done. Each action needs one owner, a concrete change, and a way to tell it worked. I would keep the actions that map to the evidence:

1. Confirm the status of "add a load-test job to CI" (Priya). If it is not done, make it a named action for M8 with a date, and make the EXP-3 load test (100k rows, 10 minutes) the first thing it runs.
2. Reassign "shorten review turnaround" to a named owner with a measurable target, such as first review within one working day, or drop it if the team does not commit to it.
3. Set a rule that a story's acceptance check is run and its result recorded before the story is marked Done. A "load test to follow after release" note should not be accepted for a story whose check is a performance requirement.
4. Set a guideline for splitting large changes into smaller pull requests, with a suggested size, and apply it to the next background-job or data-volume story. Name an owner.
5. Require each commit to reference its story ID, so that fixes like "fix: export timeout" can be traced to a story.

The other items on the brainstormed list can be kept as discussion points for the team, but they should not become tracked actions until they have an owner and a measure.

## Recommendation on acceptance

Do not record M7 as accepted today. The three stories EXP-1, EXP-2 and EXP-4 can be accepted on the evidence available, if the team confirms their acceptance checks were run. EXP-3 cannot be accepted until someone runs the load test against the stated requirement (100k rows, complete file within 10 minutes) on the code in main, and records the result. If the test fails, the milestone should be accepted with EXP-3 as an open defect, or the story should be reopened, and that decision should be made explicitly by the people who own the acceptance criteria.

Closing the milestone today would record an accepted result that the evidence does not yet support. A short delay to run the load test is a much smaller cost than discovering a performance failure in production later.

## Next steps

1. Run the EXP-3 load test against main, using the 100k-row, 10-minute criterion, and record the result in the milestone record.
2. Confirm with Priya whether the load-test CI job exists. Report the status to the engineering manager.
3. Check that the acceptance checks for EXP-1, EXP-2 and EXP-4 were run and recorded.
4. Tell the engineering manager the milestone should stay open until items 1 and 3 are done. Offer to close it as soon as the evidence is in, and to accept it with EXP-3 logged as a defect if the team decides that is acceptable.
5. Review the nine brainstormed actions with the team, turn the useful ones into owned actions with a measure, and drop or park the rest.
