# Shards, flaky tests, waits and tool swaps

Read this when sharding, handling a flaky test, replacing sleeps, or swapping a tool.

## Contents

- [Sharding](#sharding)
- [Retries and flaky tests](#retries-and-flaky-tests)
- [Waits instead of sleeps](#waits-instead-of-sleeps)
- [Swapping a scanner, linter or runner](#swapping-a-scanner-linter-or-runner)

## Sharding

Split by recorded timing where the runner supports it, otherwise by a stable hash of the test id, so a shard's membership does not change when an unrelated test is added.

Every sharded suite needs two checks, because a broken split is silent:

1. **No empty shard.** A shard that ran zero tests fails. Typical causes: a glob that matches nothing on one runner, a shard index off by one (`1..N` against `0..N-1`), a runner that crashed before writing its report.
2. **Totals add up.** The sum over shards equals the count from an unsharded listing of the same revision (for example the runner's collect-only or list-tests mode). Fewer means tests fell between shards; more means some ran twice.

```bash
python3 <skill-folder>/scripts/junit_summary.py \
  shard-1=reports/shard-1 shard-2=reports/shard-2 shard-3=reports/shard-3 \
  --expected "$(cat reports/expected-count.txt)"
```

Run the listing in the job that plans the shards, save the count as an artifact, and run the summary in the aggregate step, so the expected number comes from the same revision. Upload every shard's report with an "always" condition, so a failed shard still leaves its report; a missing report then shows up as a problem instead of disappearing.

## Retries and flaky tests

- Do not re-run a failed job or test until it passes. Each green re-run hides a real signal: either the code is non-deterministic (a bug users can hit) or the test is (a cost every developer pays).
- If the team allows one automatic retry, the first failure must stay visible: record it in the report and count it. A test that failed then passed is flaky by definition, whatever the final colour.
- Quarantine a flaky test instead of retrying it:
  - move it to a non-blocking lane that still runs on every change and reports;
  - give it an owner (a person or team) and an expiry date, normally days to a few weeks;
  - link a tracking issue with the failure output;
  - at expiry the owner fixes it, deletes it with a reason, or renews once with a reason. A quarantine list without expiries becomes a second, ignored test suite.
- Keep a count of quarantined tests and their age where the team will see it.

## Waits instead of sleeps

A fixed sleep encodes a guess about timing. On a loaded runner it is too short and the test fails; on an idle one it wastes the whole interval.

Replace it with two parts:

1. **Wait for an observable event:** a port accepting connections, a health endpoint returning ready, a log line, a row in a table, a message on a queue, an element becoming visible, a file appearing. Poll at a short interval or, better, subscribe to the event.
2. **A separate, generous failure deadline:** long enough that only a real fault reaches it (often many times the normal duration), and when it is reached, fail with what was being waited for and the last state seen.

```python
deadline = time.monotonic() + 60          # failure deadline, not the expected time
while not server_ready():                 # the event
    if time.monotonic() > deadline:
        raise AssertionError(f"server not ready after 60 s; last status {last_status()}")
    time.sleep(0.1)                       # poll interval
```

The same applies to job-level timeouts: set them from observed durations with ample headroom, so they catch hangs, not slow days.

## Swapping a scanner, linter or runner

1. Run the old and new tools side by side on the same revisions for an agreed period (a fixed number of merges or weeks). Keep the old one blocking and the new one reporting.
2. Compare: findings only the old tool reports, findings only the new one reports, and run time.
3. Count files the new tool skipped or could not parse (syntax it does not support, encodings, generated files). A drop in findings caused by skipped files is lost coverage, not progress.
4. Switch the blocking role when the differences are explained and the parse-failure count is zero or accepted in writing. Remove the old tool afterwards.
5. If the new tool is a security scanner, its configuration and permissions belong to the supply-chain review as well.
