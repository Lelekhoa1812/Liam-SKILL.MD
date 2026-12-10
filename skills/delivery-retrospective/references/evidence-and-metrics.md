# Evidence and metrics

Read this when collecting evidence, choosing the revision range, or deciding what a number can and cannot show.

## Contents

- [Where each kind of evidence lives](#where-each-kind-of-evidence-lives)
- [Choosing the range](#choosing-the-range)
- [The metrics and how each misleads](#the-metrics-and-how-each-misleads)
- [Was the acceptance check run](#was-the-acceptance-check-run)
- [Looking across stories](#looking-across-stories)
- [Recording gaps](#recording-gaps)

## Where each kind of evidence lives

| Evidence | Source | How to read it |
| --- | --- | --- |
| What was promised | The plan, epic or ticket files; the milestone description | Read in full. Note each story's id, status, acceptance check and estimate, and the work's overall done criteria. |
| What changed | Commits and diffs in the range | `retro_evidence.py measure`; then `git show <sha>` for anything you cite. |
| How changes were reviewed | Pull requests, review comments, requested changes | The forge's CLI or API, exported to the forge file. |
| Whether it was tested | CI runs and their jobs; test reports | The forge's run list; the job log for any run you cite. |
| What broke afterwards | Reverts, fix commits, bug tickets opened against the work, incidents | The script's rework list; the tracker filtered by date and label. |
| Why a turn was taken | Decision records, pull request descriptions, session notes | Read only for the findings that need a why. These are the sources most likely to expire, so note their references early. |
| What was agreed last time | The previous retrospective's action items | Its actions section, followed up first. |

Cite each piece of evidence so a reader can open it: a short commit hash, a pull request number, a ticket id, a CI run id, or a file and line.

## Choosing the range

- Tags or release branches: `<previous-tag>..<this-tag>`.
- A milestone or sprint with dates: `--since` and `--until` on the mainline. A date window filters by commit date, so a branch merged in the window can carry older commits; prefer a range between two mainline commits when you can find them.
- A long-lived epic branch: `$(git merge-base main <epic-branch>)..<epic-branch>`, or the merge commit's parents if it has already merged.
- Squash-merged work: the squash commits are the record; branch commits are gone. Find each story's commit by its id in the subject, or through its pull request.

Write the range in the document. Two people running the same retrospective on different ranges will disagree about every number.

## The metrics and how each misleads

| Metric | What it suggests | How it misleads |
| --- | --- | --- |
| Stories planned, added, dropped, split | How stable the scope was | Splitting a story is often good practice; a high count is a question about sizing, not a failure. |
| Ids in commits that the plan never listed | Work added without updating the plan | Typos in ids show up here too; open the commit. |
| Commits naming no story | Unplanned work: chores, fixes, upgrades | Teams that never put ids in messages make everything look unplanned. Check a sample before reporting a share. |
| Estimate against actual span | Where estimates were off | Span is calendar days between first and last commit, not effort. Waiting for review inflates it. Never compare it across people. |
| Reverts and fix commits after first merge | Work that was not finished when it merged | A fix that names no story is listed as a possible follow-up only; confirm it by reading the diff. A fix before the merge is normal review work. |
| Review rounds | Where reviews found real problems, or where the change was too big to review | Many rounds on a large change can be a sizing lesson, not a review problem. |
| CI failure rate | How often the pipeline blocked work | Retries hide failures; flaky tests inflate them. Separate the mainline rate from branch runs. |
| Most-changed files | Hotspots and shared seams | Lock files, changelogs and generated files rank high and mean little. A high rank is a reason to open the file, not a finding. |

Never put per-person numbers in the document. The script does not read author names, and you should not add them back from the forge. Per-person counts measure who took the hard tickets, and they turn a retrospective into a performance review.

## Was the acceptance check run

For each finished story, answer three questions and record the source:

1. **What is the check?** The `Verify:` line, the acceptance criteria or the definition of done. If there is none, that is the finding.
2. **Did it run on the change that shipped?** Acceptable evidence: a CI job whose log shows the named test running on the merged commit; command output in the pull request; a dated manual check with what was observed. Not acceptable: "CI is green" when no test covers the check, a check run on an earlier commit before later changes, or a status change in the tracker.
3. **Did it pass?** A skipped or quarantined test did not pass.

When the check is local, read-only and quick, run it now and paste the output into the document. When it needs a shared or production environment, do not run it; record it as unverified and make running it an action item or a reopen reason.

## Looking across stories

Each story was reviewed alone. Problems that only appear in the whole change need a look across the range:

- A file or module touched by three or more stories: open its current size and shape.
- The same problem solved twice: two helpers, two error-handling styles, two config readers.
- A seam: story A changed a contract and story B used the old one, and no single review saw both.
- Behaviour drift: the shipped flow no longer matches the epic's stated goal, though each story matches its own text.
- A story the goal depends on that was dropped or split without the goal being changed.

Exercise the changed user flow end to end where it is safe to do so. Passing unit tests do not show that the stories work together.

## Recording gaps

Make a short table in the document: each source, whether it was read, and what was not checked because it was missing. Examples: "pull requests: exported, 14 of 14"; "CI runs: older than 30 days expired, 9 of 22 stories have no run evidence"; "session notes: none kept; the why of two findings is inferred". A reader must be able to tell a clean result from a check that never happened.
