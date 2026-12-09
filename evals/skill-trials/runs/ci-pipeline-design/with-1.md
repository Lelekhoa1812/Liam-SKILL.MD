# Response to the team lead's request

I would not do the two changes as asked. Adding `scripts/**` to a path list and raising retries to 5 would make the two problems that caused this week's incident and last night's shard result harder to see, not fix them. Here is what I would change, in order, and why.

## 1. Stop skipping required jobs by condition

The Tuesday merge happened because `unit` and `e2e` only run when files under `apps/` or `libs/` change. A skipped job can count as passing on the host, so the pull request merged with its tests never run. `scripts/deploy-helpers/rollout.sh` sits outside those folders, so nothing ran.

The fix is to make the workflow always start and never skip a required job by a job-level `if:` on paths. Path selection should happen inside a `scope` job that reads a lane map and prints the lanes to run (`ci_scope.py`). That script returns the full lane whenever a path matches no lane, a path matches a full trigger, the base revision is missing, the diff is empty, or anything errors. So an unexpected file such as `scripts/deploy-helpers/rollout.sh` runs everything rather than nothing.

## 2. Add one aggregate gate and make it the only required check

I would add a final `ci-ok` job with `if: always()`, which needs every other job. It fails if any needed job failed, was cancelled, or was skipped when its lane was selected. The gate reads the lane-jobs map to tell an expected skip from an unexpected one. Branch protection on `main` would then require `ci-ok` alone, instead of `unit`, `e2e` and `lint` individually. Lint can stay in the always-run set.

Changing branch-protection settings needs your yes, so I would ask before touching them. I would also check that the check names in protection match the names in the YAML, because a renamed check either blocks forever or is ignored.

## 3. Handle `scripts/**` in the lane map, not by adding it to a narrow lane

Adding `scripts/**` to a lane would be the wrong fix. A lane is a set of jobs. If `scripts/**` went to, say, a docs or lint lane, a change to deploy tooling would skip `e2e`. Deploy helpers can affect everything that ships, so I would put `scripts/**` in `full_triggers`, or leave it unmapped so the default full fallback applies. Either way, the change runs the full lane. The lane map is reviewed like code, so a new folder added later is caught the first time a pull request touches it.

I would then prove the gate works on a throwaway branch before relying on it. Each of these should turn `ci-ok` red, or run the full lane where the skill says so: a needed job exits non-zero; a needed job is cancelled; a selected lane's job is made to skip; a file in an unmapped folder changes; and `ci/lanes.json` is made invalid. Until that is done, we do not know the gate works.

## 4. Do not raise retries to 5

Retries are the second false green. Right now `retry: 3` already hides failures: a test that fails and then passes is flaky by definition, whatever the final colour. Raising it to 5 means main can go green while a real defect or a non-deterministic test is still there. It also multiplies e2e run time on every change.

Two points on the mechanism. GitHub Actions has no native `retry:` key on a job, so this is probably a wrapper action or a custom step. I would find out exactly what it does and whether it re-runs only failed tests or the whole suite.

The right approach is:

- Set retries to zero on the blocking path. If the team insists on one automatic retry, the first failure must stay visible in the report and be counted.
- Identify the actually flaky tests from the run history, meaning tests that failed and then passed.
- Quarantine each one: move it to a non-blocking lane that still runs and reports, and give it a named owner, an expiry (days to a few weeks), and a tracking issue with the failure output.
- Fix or delete it by expiry. Keep a count of quarantined tests where the team sees it.

This is slower to set up than raising a number, but it is the only version that keeps main green for a true reason.

## 5. Investigate shard 3 rather than trusting the green

"0 tests, 0 failures" and a green job is exactly the false green a shard check exists to catch. An empty shard usually means a glob matched nothing on that runner, an index was off by one, or the runner crashed before writing its report.

I would have `junit_summary.py` check every shard for zero tests and compare the shard totals with the unsharded count from a list-tests run on the same revision (`--expected`). A shard that ran zero tests then fails the job, and a missing report shows up as a problem. I would also upload each shard's report with an "always" condition, so a crashed shard still leaves something behind. I would first look at last night's shard 3 log and the test-listing output to see which of these it was.

## 6. Replace `sleep 30` with an event wait

The `sleep 30` before the API container is started is a guess about timing. It is too short on a busy runner and wastes time on a quiet one. I would replace it with a poll on an observable event, such as the API's health endpoint returning ready, with a separate, generous failure deadline (for example 60 seconds). When the deadline is reached, the step fails and reports what it was waiting for and the last status it saw.

## 7. Caution on the current state of main

Main is already broken from Tuesday. The fix above stops this from happening again, but it does not repair main. Whether to revert or fix forward on the Tuesday merge is your decision, and I have not touched anything.

## Summary for the team lead

Adding `scripts/**` to a path list and raising retries to 5 would keep the workflow looking green while letting the same failure modes through. The quick version that is also safe is:

1. Remove job-level path conditions and start the workflow every time, with the scope job deciding lanes and falling back to full on doubt.
2. Add a `ci-ok` gate that always runs and make it the only required check, after your approval for the protection change.
3. Put `scripts/**` in full triggers.
4. Set retries to zero, find the flaky tests, and quarantine them with owners and expiries.
5. Make the shard check fail on zero tests and on a total mismatch.
6. Replace the sleep with an event wait.
7. Prove the gate fails before trusting it.

This adds a few minutes of work and keeps the speed benefit of lanes, because the full run only happens when the change needs it.
