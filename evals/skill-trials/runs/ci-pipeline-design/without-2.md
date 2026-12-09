# CI pipeline: response to the team lead's request

I would not do the quick version. Adding `scripts/**` to a path list and raising retries to 5 would hide the problems rather than fix them, and two of the three issues could let a broken main look healthy. Here is what I would change, in order of priority.

## 1. Remove the path conditions from the required checks

The Tuesday incident is the most serious problem. `unit` and `e2e` are required checks, but their job-level conditions skip them whenever a PR does not touch `apps/` or `libs/`. A PR that changed only `scripts/deploy-helpers/rollout.sh` therefore merged without any tests running against it, and main broke. Adding `scripts/**` fixes that one path but leaves the same gap for the next directory someone forgets, such as `Dockerfile`, `package.json`, `.github/`, or a root config file. Path lists will always be incomplete.

I would remove the `if` conditions so that `unit`, `e2e` and `lint` run on every pull request and on every push to main. This is a small YAML change and it is the only change that makes the required checks mean what they say. If the cost of running everything is a real concern, the safer pattern is a change-detection job that writes outputs, followed by a single aggregate job that is the one required check. That aggregate job should run with `if: always()`, fail if any upstream job failed or was cancelled, and pass only when every job that should have run did run and pass. I would not use a workflow-level `paths:` filter on a required workflow, because the check never reports on those PRs and they sit pending or get bypassed.

## 2. Treat "0 tests, 0 failures" on shard 3 as a failure

A shard that discovers zero tests and exits green is a silent failure, and it is the most worrying sign in the whole pipeline. Possible causes include a shard-splitting function that assigns no files to shard 3, a glob or test-directory mismatch, or a runner that is pointed at the wrong config. The `sleep 30` on that same job may also be involved if discovery depends on the API being up.

I would first find out why shard 3 ran zero tests. Then I would make the job fail whenever a shard runs fewer than an expected minimum, and have a final step confirm that the counts across all four shards add up to the full suite size. Without that assertion, a shard can disappear and the run still shows green.

## 3. Replace `sleep 30` with a readiness check

A fixed sleep is a race. It is too short under load and too long everywhere else, and it does not tell anyone whether the API is actually ready. I would replace it with a poll against the API's health endpoint, with an explicit timeout that fails the job if the API never becomes ready. Where the container is started with Docker Compose, `--wait` or a health-check condition does the same job. All four shards should use the same readiness step, so one shard cannot behave differently from the others.

## 4. Do not raise retries to 5

Raising `retry` from 3 to 5 would make main look green while the flakiness gets worse. A green main that depends on retries says nothing reliable about the code. It also adds runtime to every run, and a retry that passes on the second or third attempt hides the test that is flaking.

I would keep retries at 3 for now, but make them visible. The report should list every test that needed a retry, and a flaky test should get its own ticket, or be quarantined with an owner and a deadline if it is blocking. Retries should apply per test rather than per job where the runner supports it. If the team lead still wants more headroom, I would agree to it only as a time-boxed change with the retry list reviewed, and with the root causes tracked against it.

## 5. Verify the changes before declaring done

Once the changes are in, I would check them against the original failure. Open a test PR that touches only `scripts/deploy-helpers/rollout.sh` and confirm that `unit`, `e2e` and `lint` all run and report. Confirm that the four shards together run the full expected test count, and that a deliberately empty shard fails the job. Confirm that the API readiness step times out and fails when the API is not started. Finally, confirm that a retried test appears in the retry report.

## Summary for the team lead

The path-list change is quick, but it fixes one directory and leaves the required checks able to skip. Removing the conditions is also quick, and it closes the gap properly. The retry bump is the one change I would push back on, because it would make main look healthy without making it healthy. The shard that runs zero tests and the `sleep 30` are both quick to fix and should be done this week, since together they let a broken run pass silently.
