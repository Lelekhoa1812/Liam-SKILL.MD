# Tested pipelines

Each pipeline names only skills in this library. Every stage lists its gate, the condition that must hold before the next stage starts, and the hand-off, what the stage leaves for the next. Adapt the order to the request, drop stages that do not apply, and run `find_skill.py --pipeline` on the final list.

## 1. Fix a reported bug and open a pull request

`bugfix-with-failing-test` → `comment-insight` → `git-commit-hygiene` → `pr-review-and-description`

| Stage | Gate | Hand-off |
| --- | --- | --- |
| bugfix-with-failing-test | The new test fails for the reported reason, and the full suite passes after the fix. | The fix, the test and the commands with their results. |
| comment-insight | The bug-fix comment names the root cause and the mechanical fix. | The commented change. |
| git-commit-hygiene | Only the named files are staged, and the message has no trailer. | A commit on the working branch. |
| pr-review-and-description | The description states what was not tested, and the risk and rollback. | The pull request text, posted only when the user asks. |

## 2. Review a pull request and land the fixes

`pr-review-and-description` → `code-review-fix-discipline` → `git-commit-hygiene`

| Stage | Gate | Hand-off |
| --- | --- | --- |
| pr-review-and-description | Every comment is labelled blocking, question, suggestion or nit, and one review is posted. | The review, with the blocking items named. |
| code-review-fix-discipline | At most three review-fix rounds, and later rounds review only new changes and open findings. | Fixes grouped by root cause. |
| git-commit-hygiene | The fix commit contains only the files the fixes touched. | A commit the reviewer can read. |

## 3. Ship a release

`dependency-upgrade-safety` (only if a dependency changed) → `qa-tester` (only if the scope spans three or more areas) → `release-and-changelog` → `git-commit-hygiene`

| Stage | Gate | Hand-off |
| --- | --- | --- |
| dependency-upgrade-safety | One package or one major at a time, with the checks run before and after. | A lockfile change the release notes can name. |
| qa-tester | Only verified findings block the release, and what was not tested is listed. | A release recommendation with its limits. |
| release-and-changelog | The tree is clean, validation passes, and Unreleased is moved to the new version. | The version and changelog entry. |
| git-commit-hygiene | The tag and commit come from the repository's own identity, with no trailer. | A tagged release. Pushing it needs the user's yes. |

## 4. Hand work to a fresh session, with decisions made first

`auto-learning` → `ask-before-deciding` → `handoff`

| Stage | Gate | Hand-off |
| --- | --- | --- |
| auto-learning | A rule the user states is confirmed before it is written anywhere. | Confirmed rules, or none. |
| ask-before-deciding | Every choice that belongs to the user goes through the structured question tool. | Recorded answers. |
| handoff | Every cited path exists, and secrets are named by location only. | `handoff.md` in the project root. |

## 5. Build or redesign a page that includes a chart

`frontend-skill` → `dataviz` → `qa-tester` (web and UX angles only) → `git-commit-hygiene`

| Stage | Gate | Hand-off |
| --- | --- | --- |
| frontend-skill | The design follows the project's PRODUCT.md and DESIGN.md, and the page is checked at phone and desktop widths. | The page and its tokens. |
| dataviz | Every chart has a label, a readable palette and an accessible alternative. | The chart components. |
| qa-tester | Accessibility, responsive and cross-browser angles run, with verified findings only. | A verified defect list. |
| git-commit-hygiene | Only the page and chart files are staged. | A commit. |

## 6. Cut database egress cost

`db-egress` → `lean-engineering` → `qa-tester` (performance angle only) → `git-commit-hygiene`

| Stage | Gate | Hand-off |
| --- | --- | --- |
| db-egress | The bytes the server sends per request are measured before and after. | The query or poll change. |
| lean-engineering | The change is the smallest that keeps behaviour. | The minimal diff. |
| qa-tester | A load check confirms the change does not raise latency or errors. | The performance result. |
| git-commit-hygiene | The commit names the query it changed. | A commit. |

## 7. Recover a deployment after a rate limit

`redeploy-after-rate-limit` → `keepalive-ping` (only if a free-tier dependency pauses)

| Stage | Gate | Hand-off |
| --- | --- | --- |
| redeploy-after-rate-limit | The limit has reset, and the latest main commit is confirmed as the one deployed. | A live deployment. |
| keepalive-ping | Exactly one read-only request is sent to the public readiness endpoint. | The dependency stays awake. |

## 8. Work next to another agent on a shared, dirty branch

`concurrent-agent-safety` → `git-commit-hygiene` → `handoff`

| Stage | Gate | Hand-off |
| --- | --- | --- |
| concurrent-agent-safety | Changes you did not make are left alone; checkout, reset, clean and stash are not run on them. | A list of the other changes, untouched. |
| git-commit-hygiene | Only your own files are staged. | Your commit. |
| handoff | The other agent's uncommitted work is listed as uncommitted. | A handoff that names what is not yours. |
