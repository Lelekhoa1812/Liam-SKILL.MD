---
name: ci-pipeline-design
description: "Designs, speeds up and repairs CI pipelines without false greens: one required aggregate job that always runs and fails on failed, cancelled or unexpectedly skipped jobs; path-based fast lanes that fall back to full on unknown paths, a missing base or a classifier error; test shards that fail on zero tests and add up to the unsharded count; flaky tests quarantined with owner and expiry, never re-run until green; bulk-failure triage over the full matrix, judged on the newest attempt; event waits instead of fixed sleeps; parallel runs when swapping a linter or scanner; lockfile-keyed caches; artifact readiness apart from deployed health. Includes lane, gate and shard scripts. Use when asked to design or restructure CI, speed it up, add path filters or sharding, fix flaky tests or a wall of red jobs, or asks why a PR merged with a check skipped. Not for pipeline security (cicd-supply-chain-audit), versions and release notes (release-and-changelog), or one failing test's root cause (systematic-debugging)."
---

# CI pipeline design

A pipeline exists to say, quickly and truthfully, whether this exact revision is fit to merge or promote. Most of the damage CI does comes from false greens: a required job that was skipped and counted as passing, a shard that ran nothing, a flaky test re-run until it passed. Speed work is worth doing only when it cannot produce one of those. The scripts in `scripts/` make the risky decisions mechanical and testable.

## When to use

- Designing a pipeline, or restructuring jobs, lanes, required checks or the matrix.
- Making CI faster: path-based lanes, sharding, caching, parallel jobs.
- A pull request merged although a required check never really ran.
- Flaky tests, timeouts, or a run with dozens of red jobs to triage.
- Replacing a linter, scanner, formatter or test runner.

## When not to use

- Token permissions, secrets, action pinning, untrusted pull-request code, artifact signing: use [cicd-supply-chain-audit](../cicd-supply-chain-audit/SKILL.md). Near miss: "our CI is slow and also uses `pull_request_target`" needs both; do the security part there.
- Version numbers, tags, changelogs and release notes: use [release-and-changelog](../release-and-changelog/SKILL.md).
- One failing test with a real bug behind it: use [systematic-debugging](../systematic-debugging/SKILL.md). This skill triages a wide failure and hands each confirmed cause over.

## Authority

Editing workflow files on a branch and running the scripts locally need no extra permission. Changing branch protection or required-check settings, re-running jobs on shared runners at scale, or anything that deploys needs the user's yes; ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor), or in chat if there is none. A green pipeline is evidence that an artifact is ready, not permission to deploy or merge it.

## Workflow

1. **Read what is really required.** The workflow files and the host's branch-protection settings for the default branch. A check named in protection but renamed in YAML never reports and either blocks forever or, on some hosts, is ignored.
2. **Add the aggregate gate** and make it the only required check (next section).
3. **Map lanes** with a lane map and `ci_scope.py`; unknown means full.
4. **Shard and summarise** with `junit_summary.py`; zero tests in a shard fails it.
5. **Fix flakiness at its cause**: waits on events, quarantine with owner and expiry.
6. **Cache on lockfiles** and build each artifact once.
7. **Prove the gate fails**: on a throwaway branch, make a needed job fail, cancel one, skip one that the lanes say should run, and touch an unmapped path. Each must turn the gate red or run the full lane. A gate never seen failing is not known to work.

## The required aggregate gate

Make one final job the single required check. It needs every other job, runs even when they fail (`if: always()` in GitHub Actions; `when: always` on a final-stage job in GitLab CI; the equivalent "run regardless of upstream" setting elsewhere), and fails when any needed job failed, was cancelled, or was skipped although its lane was selected. The reason: on many hosts a skipped required job reports as passing, and a gate without `always()` is itself skipped when something upstream fails.

```yaml
ci-ok:
  if: always()
  needs: [scope, lint, unit, e2e]
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@<pinned-sha>
    - env:
        NEEDS: ${{ toJSON(needs) }}
        LANES: ${{ needs.scope.outputs.lanes }}
      run: >
        python3 ci/ci_gate.py --needs "$NEEDS" --expect scope,lint
        --lanes "$LANES" --lane-jobs ci/lane-jobs.json
```

Copy the scripts into the repository (for example `ci/`) rather than pointing at the skill folder. Keep path filtering at the job level; a workflow that does not start at all leaves its required check pending or absent, depending on the host. Detail in [references/gate-and-lanes.md](references/gate-and-lanes.md).

## Fast lanes, conservatively

`ci_scope.py` reads a lane map and the changed files and prints the lanes to run. It prints the full lane when a path matches no lane, when a path matches a full trigger (CI config, lockfiles, build tooling), when the base revision is missing or all zeros, when the diff is empty, or on any error. A fast lane that guesses wrong merges an untested change; a full lane that runs needlessly only costs minutes.

```bash
git diff --name-only "$BASE...$HEAD" > changed.txt || : > changed.txt
python3 <skill-folder>/scripts/ci_scope.py --map ci/lanes.json --changed changed.txt --base "$BASE" --json
```

## Shards, flakes and waits

- **Shards:** fail any shard that ran zero tests, and check that the shard totals add up to the unsharded count: `junit_summary.py shard-1/ shard-2/ ... --expected <n>`. A wrong glob or a crashed runner otherwise looks green.
- **Never re-run a failure until it goes green.** One automatic retry may be allowed only if the first failure is still reported. A test that fails and then passes is flaky: quarantine it with a named owner, an expiry date and a tracking issue, keep running it in a non-blocking lane, and fix or delete it by the expiry.
- **No fixed sleeps.** Wait for an observable event (a port accepting, a log line, a row appearing, a request completing) and give the wait a separate, generous failure deadline. A sleep is either too short on a busy runner or wasted on a quiet one.
- **Swapping a scanner or linter:** run old and new side by side for an agreed period, compare findings, and count files the new tool could not parse. A tool that silently skips unparseable files reports fewer problems because it looks at less.

Detail in [references/tests-shards-flakes.md](references/tests-shards-flakes.md).

## Triage a wide failure

List the full expected job matrix and every attempt of every job before diagnosing. Judge each job by its newest attempt, even when that attempt is invalid (cancelled, no report, wrong revision); an older green attempt does not count. Group by first error, separate infrastructure from code, and hand each confirmed code cause to systematic-debugging. Method in [references/failure-triage.md](references/failure-triage.md).

## Caching and delivery

Key dependency caches on a hash of the lockfiles plus operating system and toolchain version, so a dependency change cannot reuse a stale cache. Build each artifact once and promote the same bytes. Report artifact readiness (built, tested, signed) separately from deployed health (running, serving, healthy after rollout); green CI proves only the first. Detail in [references/speed-and-delivery.md](references/speed-and-delivery.md).

## Scripts

All are standard-library Python with `--help`. `<skill-folder>` is the folder this SKILL.md is in.

- `scripts/ci_scope.py`: lanes for a change; exit 0 whenever it prints a choice, including the full-lane fallback.
- `scripts/ci_gate.py`: aggregate gate; exit 0 pass, 1 fail (also when results cannot be read).
- `scripts/junit_summary.py`: per-shard totals; exit 1 on failures, empty shards, unreadable reports, duplicates or a count mismatch.

## References

- [references/gate-and-lanes.md](references/gate-and-lanes.md): read when writing the aggregate job, the lane map or the lane-jobs map, or adapting them to a host other than GitHub Actions.
- [references/tests-shards-flakes.md](references/tests-shards-flakes.md): read when sharding, handling a flaky test, replacing sleeps, or swapping a tool.
- [references/failure-triage.md](references/failure-triage.md): read when a run has many failing jobs or retries.
- [references/speed-and-delivery.md](references/speed-and-delivery.md): read when tuning caches, reusing artifacts or writing a deploy step.
- [references/sources.md](references/sources.md): read to see which host documentation backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
