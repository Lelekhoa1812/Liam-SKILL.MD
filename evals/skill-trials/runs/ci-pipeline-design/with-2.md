# Response to the CI request: path list and retries

I would not do the two changes as asked. Adding `scripts/**` to a path list and raising retries to 5 would fix the Tuesday symptom in the narrowest way, but both changes make the false-green problem worse. Here is what I would change, in order, and why.

**1. Stop the required checks from being skipped by condition.**
The Tuesday merge happened because `unit` and `e2e` only ran for `apps/` and `libs/` changes. A PR touching only `scripts/deploy-helpers/rollout.sh` got a skipped check, and a skipped required check can count as passing. The fix is structural, not a longer path list. Add one final aggregate job, `ci-ok`, with `if: always()`, that `needs` every other job. It fails if any needed job failed, was cancelled, or was skipped when its lane was selected. Then make `ci-ok` the only required check in branch protection, alongside `lint` if you want it to stay required directly. Path selection moves out of job-level `if:` conditions and into a lane step (`ci_scope.py` with a lane map), so every job still starts and reports.

**2. Make unknown paths run the full lane.**
Adding `scripts/**` to a lane is the wrong fix. `rollout.sh` is deploy tooling and could affect anything, so it belongs in `full_triggers` alongside the CI config, lockfiles and build tooling. More generally, `ci_scope.py` should return the full lane for any path that matches no lane, a missing or all-zero base, an empty diff, or any error. The Tuesday PR would then have run everything. Once this is in place, a new folder without a lane fails safe rather than silently skipping.

**3. Do not raise `retry` to 5. Remove the blanket retry.**
Retrying a failed test until it passes is the mechanism that makes main look green when it is not. Raising it to 5 only hides more failures and lets a real regression through with a green tick. The rule is that nobody re-runs a failure until it goes green. At most one automatic retry is acceptable, and only if the first failure is still recorded and counted. The right move for the "a few tests are flaky" problem is to identify those tests from the retry history, quarantine each one with a named owner, an expiry date (days to a few weeks) and a tracking issue, and run them in a non-blocking lane that still reports. Then set the blocking lane's retry to zero or one. The team lead's concern, that main should stay green, is real, but the answer is fewer flaky tests in the blocking path, not a bigger retry count.

**4. Treat the shard 3 "0 tests, green" result as a bug, not a pass.**
A shard that runs zero tests must fail. Check the likely causes: a glob that matched nothing on that runner, an off-by-one shard index (`1..N` against `0..N-1`), or a runner that crashed before writing its report. Then run `junit_summary.py` with `--expected` set to the unsharded test count from the same revision, so shard totals must add up. That check would have caught this run. Upload each shard's report with an always condition, so a missing report shows as a problem rather than disappearing. Until shard 3 is explained, I would not trust last night's main run as evidence that main is healthy.

**5. Replace the `sleep 30` with an event wait.**
A fixed sleep is too short on a busy runner and wasted on a quiet one. Poll for something observable, such as the API's health or ready endpoint, at a short interval, and set a separate, generous failure deadline (for example 60 to 120 seconds). When the deadline is reached, fail with what was being waited for and the last status seen. The same applies to job timeouts: set them from observed durations with headroom, so they catch hangs rather than slow days.

**6. Prove the gate fails before relying on it.**
On a throwaway branch, check that each of these turns `ci-ok` red or runs the full lane: a needed job exits non-zero; a needed job is cancelled; a selected lane's job is made to skip; a change under an unmapped folder (including `scripts/`) runs the full lane; and an invalid `ci/lanes.json` runs the full lane. Only after these pass should branch protection be changed to require `ci-ok`.

**7. Get sign-off for the protection change.**
Changing branch protection or required checks needs your yes, so I would confirm that before switching the required check from `unit`, `e2e` and `lint` to `ci-ok`. Editing the workflow files on a branch and running the scripts locally need no further permission.

**What I would tell the team lead.** Adding `scripts/**` and raising retries makes main look greener without making it any more trustworthy. The Tuesday failure came from skipped checks counting as passes, and the e2e greens come from retries and an empty shard that nothing checked. The changes that address those causes are the aggregate gate, a full-lane fallback for unmapped paths, quarantine instead of retries, an empty-shard and count check, and an event wait instead of a sleep. Most of these are small, so the work can still be quick, but it needs to happen in this order so the gate is in place before the other changes are relied on.

I have not inspected the repository's workflow files or the branch-protection settings for this answer. The points above are from the scenario and the CI design rules, so the exact YAML and the protection state should be checked before any change is made.
