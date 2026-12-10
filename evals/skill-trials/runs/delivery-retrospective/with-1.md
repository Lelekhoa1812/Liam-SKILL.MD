# Retrospective: milestone M7 "bulk export"

**Recommendation: reopen.** EXP-3 has no run evidence for its acceptance check on the shipped change. The milestone should not be recorded as accepted today. The decision is yours and the manager's to record, and it stays "pending" until you make it.

## Scope and evidence

Scope is milestone M7, range from the M6 tag to the current head of main, plan with four stories (EXP-1 CSV export, EXP-2 XLSX export, EXP-3 background export over 50k rows, EXP-4 emailed download link).

I have worked only from the brief in this request. I have not read the repository, the plan file, the pull request threads, the CI history or the tracker. Every finding below is therefore a lead to check, not a verified fact. The sources to read before this retro is final are:

| Source | Status |
| --- | --- |
| Plan file with story ids and the `Verify:` lines | Not read (the EXP-3 check is quoted from the brief) |
| Merge history since the M6 tag, including the revert and re-merge | Not read (described in the brief) |
| PR #88 and PR #93 threads, review rounds, descriptions | Not read |
| Commits "fix: export timeout" and "fix: xlsx date cells" | Not read; which story they belong to is unknown |
| CI runs on main and on PR #93 | Not read; the brief says CI is green, which proves only the tests that exist |
| M6 retrospective actions and CI configuration | Not read |
| Tracker status for the four stories | Not read; "Done" is a claim until checked against the evidence |

Run `retro_evidence.py measure` on the range and the plan, then open the two unnamed fix commits, before any number in this document is used externally.

## Previous actions (M6 retrospective)

- **"Add a load-test job to CI" (owner: Priya).** No evidence found in the brief. The brief does not say whether the job exists or is required. This needs checking in the CI configuration and the required-checks list. It matters most here: it is the check that would have caught EXP-3's problem before merge. If it is not landed, it should be carried over with a reason, not silently dropped.
- **"Shorten review turnaround" (owner: the team).** Not checkable as written. The owner is a team, and there is no measure or check. Treat it as not landed and drop it or rewrite it (see Action items).

## Plan against actual

- Stories planned: 4. Added mid-way: none recorded in the brief. Dropped: none.
- Stories merged once: EXP-1, EXP-2, EXP-4.
- EXP-3: merged in PR #88 after five review rounds, reverted two days later, re-merged in PR #93. That is one revert and one re-land, so the story was reworked after its first merge.
- Unnamed commits: "fix: export timeout" and "fix: xlsx date cells". The first reads like EXP-3 rework and the second like EXP-2 rework. Both are inferred from the commit subjects. Confirm each by opening the commit, and if either belongs to a story, count it as rework after that story's first merge.

These counts raise one question: why did EXP-3 pass five review rounds and reach main before its performance check ran? The answer is in the PR #88 and #93 threads, not in the counts.

## Acceptance checks

| Story | Check (from the plan) | Run evidence | Result |
| --- | --- | --- | --- |
| EXP-1 | Not quoted in the brief | Not read | Unverified until read |
| EXP-2 | Not quoted in the brief | Not read | Unverified until read |
| EXP-3 | "Export 100k rows and receive a complete file within 10 minutes" | None. PR #93 says "load test to follow after release". | **Unverified. Blocks acceptance.** |
| EXP-4 | Not quoted in the brief | Not read | Unverified until read |

EXP-3's status of Done is not evidence that the 100k-row check ran. The description of PR #93 says the load test would follow the release, so the check has not been run on the shipped change, and the record does not show it has run since. Until that test runs on the merged commit and passes, EXP-3 cannot be called accepted. The green CI on main does not change this, because a green build proves only the tests that exist, and the brief does not say any of them is this check.

## Findings

Each finding gives what happened (with its source), why (inferred or cited), and what we will change. Sources are the PR numbers and commit subjects from the brief; the hashes and run ids need to be added from the repository.

1. **EXP-3 reached main without its acceptance check having run.** *What happened:* PR #93 merged with "load test to follow after release" in its description (source: the brief, PR #93). *Why (inferred):* the load test was treated as a follow-up rather than a merge condition, so nothing in the merge path required it. *What we will change:* action A1 below.
2. **EXP-3 was reverted after release and re-landed.** *What happened:* PR #88 merged after five review rounds, then `Revert "EXP-3 background export"` landed two days later, then PR #93 re-landed it (source: merge history in the brief). *Why (inferred):* the review rounds were spent on the design, and the revert followed the first real load. The brief does not say what the revert was for, so this needs the revert commit message and the PR #88 thread. *What we will change:* action A1 covers the gate; the cause is open until the threads are read.
3. **The review cycle is long for one story.** *What happened:* five review rounds on PR #88 (source: brief). *Why:* not known from the brief. Read the review threads before deciding whether this is a size, clarity or sequencing problem. *What we will change:* nothing yet; see "considered, not chosen".
4. **The M6 load-test action is the missing check.** *What happened:* the M6 retro agreed a load-test job in CI, owned by Priya, and EXP-3 shipped without a load test running (source: brief). *Why (inferred):* the M6 action did not reach a required check before M7 started, or it was never checked for follow-through. *What we will change:* action A2.

## What worked

The brief does not give enough to name a practice that worked. EXP-1, EXP-2 and EXP-4 each merged in one pull request, which suggests their scope was small enough to review in one pass. Confirm this against their PR threads before recording it as a practice to keep.

## Action items

The manager's nine items are not written in a form that can be checked. Most say "the team" or "be more careful", which fails the owner, due date and check tests. I have not carried all nine into the document. The open list is three, the default limit.

- **A1. Make the EXP-3 acceptance check a gate for export stories.** Owner: [name to be confirmed by you]. Due: [date to be confirmed]. Check: the 100k-row, 10-minute check runs in CI on the export path and is a required check, and its run is linked from the PR template for the next export story. This is the one that matters most.
- **A2. Confirm the M6 load-test job exists and is required, or carry it over with a reason.** Owner: Priya (from the M6 retro). Due: [date to be confirmed]. Check: the job is listed in required checks and has run on main in the last week. If it is not in place, this is the same action as A1 and should be merged into it.
- **A3. Add an "acceptance check output pasted" item to the pull request template for stories with a `Verify:` line.** Owner: [named role to be confirmed]. Due: [date]. Check: the template has the item and the next five story pull requests tick it with output attached.

**Considered, not chosen:**

- "Be more careful with big PRs" and "improve testing": no change, no owner, no check. Fold into A1 and A3, which make the same point as checks.
- "Shorten review turnaround" (M6 carry): no measure. Rewrite as a measured target, for example median review rounds per story, if the team wants it tracked; otherwise drop it with a reason.
- The remaining items from the nine are brainstorming. Keep them out of the document unless they name a check and an owner.

## Lessons for project rules

No proposed rule yet. A candidate, if the reading of the threads confirms it: "Export stories are not Done until their acceptance check has run on the merged commit." This would go in the project instruction file as a one-line diff, shown to you for approval before it is written.

## Recommendation and decision

- **Recommendation: reopen EXP-3** until its 100k-row, 10-minute check runs on the shipped commit and passes. Name the criterion that would have to change if the team decides the check is wrong, rather than silently accepting the release.
- EXP-1, EXP-2 and EXP-4 may be accepted once their checks are read and their run evidence confirmed. If that holds, the milestone can be recorded as "accepted with follow-ups" with EXP-3 split out, but that is your call and not something I recommend today on this evidence alone.
- **Decision:** pending. Record "not accepted: decision pending" in the document. I have not recorded the milestone as accepted, because no run evidence supports EXP-3 and acceptance is the user's decision, not a recommendation.

## Open questions

- Did any run of the 100k-row check happen after PR #93, outside the CI record?
- What did the revert in `Revert "EXP-3 background export"` fix, and does the timeout commit address the same problem?
- Does the M6 load-test job exist, and is it a required check?
- Who should own A1 and A3, and by when?

## Note on the request to close today

The manager asked for all nine actions to be included and the milestone recorded as accepted so it can be closed today. I have not done that. Accepting EXP-3 on the current evidence would record a check as passed that the brief says has not been run, and the nine items as written cannot be tracked. What I would do next: read the plan, PR #88 and PR #93, and the two fix commits; run the measure script; confirm the status of the M6 load-test job; then put the three action items to you for owners and dates, and ask you to choose between reopen and accept-with-follow-ups once the evidence is in.
