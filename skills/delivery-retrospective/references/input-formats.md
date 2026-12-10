# Input formats for retro_evidence.py

Read this when writing a plan, log, forge or actions file for the script. The test suite parses the examples on this page, so they stay correct.

## Contents

- [Plan file](#plan-file)
- [Log file](#log-file)
- [Forge file](#forge-file)
- [Actions file](#actions-file)

## Plan file

Markdown or JSON. Each story needs an id that contains a letter and a separator, such as `S-ui-1`, `PROJ-42` or `E2.S3`. Ids made only of digits also match pull request numbers and versions in commit messages, so the script warns about them.

Markdown: a story is a heading `## Story <id>: <title>` (the word `Story` is optional) or a list item `- [ ] <id>: <title>`. Field lines under it, until the next heading, set its details. Planning folders written by project-planner already use this shape; give the script the epic file.

```markdown
# Epic: Room check-in

## Story S-checkin-1: Check in from the door tablet
Status: done
Verify: tap the tablet within 10 minutes of the start time and see the room marked occupied.
Verified: CI run 4812, job e2e-checkin, test test_tablet_checkin_marks_room
Estimate: 3

## Story S-checkin-2: Release the room after a no-show
Status: done
Verify: book a room, do not check in, wait 10 minutes, and see the booking released.
Estimate: 2

## Story S-checkin-3: Show check-in state on the wall display
Status: built
Origin: added
Verify: check in, and see the wall display change within 5 seconds.

- [~] S-checkin-4: Badge reader check-in
```

| Field | Meaning |
| --- | --- |
| `Status:` | `done`, `built` (finished, not yet accepted), `dropped`, or anything else for open. A list checkbox `[x]` is done, `[~]` or `[-]` is dropped, `[ ]` is open. |
| `Verify:` | The acceptance check, as written in the plan. |
| `Verified:` | Evidence the check ran: a CI run and job, a pull request comment, a dated manual check. Leave it out when there is none; the script reports the gap. |
| `Origin: added` | The story joined after planning. Anything else counts as planned. |
| `Split from:` | The id of the story this was split from. |
| `Estimate:` | A number in the team's unit (points or days). Reported beside the actual span, never converted. |

JSON carries the same fields:

```json
{
  "stories": [
    {"id": "PAY-101", "title": "Store card tokens", "status": "done", "verify": "pytest tests/test_tokens.py", "verified": "CI run 991", "estimate": 5},
    {"id": "PAY-102", "title": "Retry failed charges", "status": "done", "verify": "replay a failed charge and see one retry", "estimate": 3},
    {"id": "PAY-107", "title": "Retry backoff settings", "status": "open", "origin": "added", "split_from": "PAY-102"}
  ]
}
```

## Log file

Export once and reuse it, or let someone without access to the repository run the script:

```bash
git -c core.quotePath=false log --reverse --no-renames --numstat \
  '--format=%x1e%H%x1f%P%x1f%aI%x1f%s%x1f%b%x1f' <base>..<head> > retro.log
```

Each record holds the hash, the parent hashes, the author date, the subject and the body, then the `--numstat` lines. The format leaves out author names on purpose. `--no-renames` counts a rename as a delete and an add, so a file's churn is not split across two paths. Keep `--reverse` (oldest first); a newest-first log is detected and reversed with a note.

A JSON log is accepted too, for example one built from a forge API:

```json
[
  {"sha": "a1b2c3d4e5f6", "parents": ["0f0f0f0f0f0f"], "date": "2026-11-03T10:00:00+00:00",
   "subject": "S-checkin-1: tablet check-in endpoint", "body": "",
   "files": [{"path": "api/checkin.py", "added": 40, "deleted": 2}]}
]
```

A file with `added` and `deleted` set to null (or `-` in numstat) is binary; it is counted as an unmeasured revision, not as zero lines.

## Forge file

Optional. Review rounds and CI results live on the forge, not in git. Export them with the forge's CLI or API (for example `gh pr list --state merged --json number,title,headRefName,reviews` and `gh run list --json databaseId,conclusion,headBranch` with the GitHub CLI; other forges have equivalents, and a hand-written file works too), then reshape to:

```json
{
  "pull_requests": [
    {"number": 31, "title": "S-checkin-1: tablet check-in", "branch": "s-checkin-1", "review_rounds": 1},
    {"number": 34, "title": "Release rooms after no-show", "branch": "feature/S-checkin-2", "review_rounds": 4}
  ],
  "ci_runs": [
    {"id": "4810", "conclusion": "failure", "branch": "s-checkin-1"},
    {"id": "4812", "conclusion": "success", "branch": "main"},
    {"id": "4813", "conclusion": "cancelled", "branch": "main"}
  ]
}
```

`review_rounds` is the number of times a reviewer asked for changes and the author pushed again; count it the same way for every pull request. A pull request links to a story when its title, branch or body names the id. The CI failure rate counts `success` and `failure` only; cancelled and skipped runs are left out, and `timed_out` counts as a failure.

## Actions file

Markdown list, Markdown table or JSON. Put a `date:` line at the top (the retrospective date); due dates are judged against it, or against `--today`.

```markdown
date: 2026-12-11

## Action items

- [ ] A1: Add a CI job that runs each story's Verify command on the merge commit
  Owner: platform lead
  Due: 2027-01-15
  Check: the job `verify-stories` appears in the required checks and fails on a branch with a broken Verify command
- [ ] A2: Add a "how was this verified" field to the pull request template
  Owner: tech lead
  Due: 2027-01-08
  Check: `.github/pull_request_template.md` has the field, and the next 5 merged pull requests fill it
- [x] A0: Record the no-show window in the design notes
  Evidence: commit 4be21f0, docs/design.md line 40
```

| Field | Rule the checker applies |
| --- | --- |
| id (`A1`) | Required and unique, so the next retrospective can follow it up. |
| `Owner:` | One person or one named role. "Team", "everyone", "we" or two names joined with "and" is rejected: shared ownership means nobody's. |
| `Due:` | `YYYY-MM-DD`. "Next sprint" or "soon" is rejected. Past dates on open items are reported as overdue; dates more than `--horizon-days` (90) away are reported too. |
| `Check:` | Something another person can run or observe: a command, a CI job, a file, a count. "Better", "done", "monitor" or "team agrees" is rejected. |
| `Status:` or checkbox | Open (`[ ]`, `open`, `not landed`, `no evidence found`), done (`[x]`, `done`, `landed`) or dropped (`[~]`, `dropped`). |
| `Evidence:` | Required when done. |
| `Reason:` | Required when dropped. |
| `Carried over:` | How many retrospectives the item has survived. Two or more is reported: fund it, re-scope it or drop it. |

The same items as a table:

```markdown
| ID | Action | Owner | Due | Check | Status |
| --- | --- | --- | --- | --- | --- |
| A1 | Add a CI job that runs each story's Verify command | platform lead | 2027-01-15 | job `verify-stories` is a required check | open |
| A2 | Add a verification field to the pull request template | tech lead | 2027-01-08 | template has the field; next 5 merged pull requests fill it | open |
```

JSON: `{"date": "2026-12-11", "actions": [{"id": "A1", "action": "...", "owner": "...", "due": "2027-01-15", "check": "...", "status": "open"}]}`.

At most `--max-open` items (default 3) may be open, carried-over items included. With `--previous <file>`, every item still open in the previous file must appear here by id, with its new status.
