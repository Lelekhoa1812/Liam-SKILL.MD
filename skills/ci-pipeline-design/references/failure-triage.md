# Triage a wide failure

Read this when a run has many failing jobs or retries.

## 1. Build the inventory first

Before reading any log, write down:

- **The expected matrix:** every job and every matrix combination that should exist for this revision (from the workflow file and the lane choice), not just the ones that appear in the run view. A combination that never started is a finding.
- **Every attempt of every job:** attempt number, revision, start time, result, and whether a report was uploaded.

A short table is enough:

| Job | Matrix | Attempt | Revision | Result | Report |
| --- | --- | --- | --- | --- | --- |
| unit | linux, 3.12 | 1 | abc123 | failure | yes |
| unit | linux, 3.12 | 2 | abc123 | success | yes |
| e2e | shard 3 | 1 | abc123 | cancelled | no |

Do not cut the list to the first page of failures or the "top" errors; the long tail is where the infrastructure problems hide.

## 2. Judge the newest attempt

Each job's status is its newest attempt, even if that attempt is invalid: cancelled, missing its report, run on a different revision, or timed out before tests started. An older green attempt does not stand in for it, because the newest attempt is the one the merge decision is based on and because the older one may have run different code.

A job whose attempts went fail then pass is flaky; record both and handle it as in [tests-shards-flakes.md](tests-shards-flakes.md#retries-and-flaky-tests).

## 3. Group by first error

For each failing job, take the first error in the log (not the last, which is usually a consequence). Group jobs by that first error. Common groups:

- **Infrastructure:** runner lost, disk full, out of memory, registry or network timeouts, rate limits, expired credentials. Same error across unrelated jobs at the same time points here.
- **Environment drift:** a new runner image, a tool version change, a cache restored from a different lockfile.
- **Code:** the same test or build step failing on every attempt and platform.

Treat each group as a hypothesis until one job in it is reproduced or explained.

## 4. Act per group

- Infrastructure: fix or report it, then re-run once to confirm, noting that the re-run tests the infrastructure fix, not the code.
- Drift: pin the version, or update the code and the pin together.
- Code: hand each confirmed cause to systematic-debugging with the failing command, the revision and the log excerpt.

## 5. Report

List: the expected matrix size, how many jobs passed, failed, were cancelled or never started on their newest attempt, the groups with their evidence, what was re-run and why, and what is still unexplained. "Mostly green" is not a status.
