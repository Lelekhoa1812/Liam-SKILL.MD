# CI pipeline design: response to the team lead

I have not seen the workflow file, so this answer works from the description in the task. Each step below is what I would change, in the order I would do it, and why.

The team lead's request is "add `scripts/**` to the path list and bump retries to 5." That would make the pipeline look quicker and greener without making it safer. I would not do it as asked, and I would push back on it. Here is why, step by step.

## 1. Stop skipping the required checks (the actual cause of Tuesday's break)

The root problem is that `unit` and `e2e` are branch-protection requirements, but a job-level `if` on path changes makes them skip on any PR that touches files outside `apps/` and `libs/`. A skipped job does not give the protected branch a reliable pass signal. On Tuesday, a PR that only changed `scripts/deploy-helpers/rollout.sh` merged with both checks skipped, and main broke.

Adding `scripts/**` to the list fixes that one directory and no others. The next change to `infra/`, a root `package.json`, a workflow file or a new top-level folder will hit the same hole. Path filters are a whack-a-mole list of exceptions.

What I would do instead:

- Make `unit`, `e2e` and `lint` run on every pull request. Remove the job-level `if` conditions.
- If saving time still matters, put a cheap change-detection step at the start of each job (or in a small first job that outputs what changed). Then have the heavy steps run conditionally, while the job itself always runs and always reports a status.
- Avoid workflow-level `paths:` filters on these checks. A workflow that never triggers never reports, so a required check can sit in "pending" forever.
- Test the change by opening a PR that touches only `scripts/` and confirming all three required checks run and pass.

## 2. Find out why shard 3 ran zero tests before touching anything else

This is the most serious signal in the description. A shard that reports "0 tests, 0 failures" and exits green means the required check passed while running nothing. It is the same failure as the skipped jobs, just hidden inside a job that appears to run. Possible causes include a shard-assignment or glob change, a test-discovery error that the runner does not treat as failure, or a crash before discovery that still exits 0.

What I would do:

- Pull last night's logs for shard 3 and find out what it actually executed.
- Make each shard fail if it discovers zero tests. Add a check that the total across shards equals the expected count, and fail the run if it does not. A simple way is to merge the shard reports and compare the total with the previous successful run.
- Make sure the shard split is deterministic, so a test cannot silently fall out of every shard.

I would treat this as a blocker for trusting any green e2e result, including the one from last night.

## 3. Replace the `sleep 30` with a real readiness check

A fixed sleep is a race condition. On a busy runner, 30 seconds may not be enough, and on a fast one it wastes time. Tests that start before the API is up will fail or behave inconsistently, which is a likely source of the "few tests are flaky" problem.

What I would do:

- Poll the API's health endpoint with a timeout (for example, up to 60 seconds, checking every second), and fail the job clearly if it never becomes ready.
- If the API runs as a container through Compose, use a `healthcheck` and `depends_on: condition: service_healthy` instead of a script.
- Apply the same pattern to every shard, not just the one that currently sleeps.

## 4. Do not raise retries to 5

I would hold off on this, and I would not do it as a way to keep main green.

- Retries hide the flakiness rather than fixing it. A test that passes on the fifth attempt still tells you something is broken. At 5 retries, each genuinely failing test runs six times, which slows the pipeline a lot and can still produce a green run that is hiding a real regression.
- The `sleep` race in step 3 and the zero-test shard in step 2 may be the cause of some of the flakiness. Fixing them may remove a large share of the retries that are needed.
- The right approach is to measure before changing the number. Find out which tests retry, how often, and on which shards. Then fix the top few, and quarantine any that cannot be fixed quickly behind a tracked ticket with an owner and a deadline, rather than retrying the whole suite.
- If retries stay, keep them low (1 or 2), and have the pipeline report which tests needed a retry so flakiness stays visible.

I should also check what `retry: 3` actually refers to. It is not a standard GitHub Actions job key, so it is probably a test-runner setting (such as a Playwright or Jest retry option) or a third-party action. The fix belongs in that setting, and I would confirm that first.

## Summary for the team lead

In order:

1. Make all three required checks run on every PR, and remove the path-based skipping (this stops the Tuesday failure from recurring).
2. Find out why shard 3 ran zero tests, and make empty or incomplete shards fail.
3. Replace the 30-second sleep with a health check.
4. Measure the flaky tests before changing the retry count, and keep retries low while the real causes are fixed.

Adding `scripts/**` and raising retries to 5 would make the next Tuesday harder to notice. I would rather spend a day on steps 1 to 3 than merge a change that keeps main green without making it correct.
