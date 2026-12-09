# The aggregate gate and fast lanes

Read this when writing the aggregate job, the lane map or the lane-jobs map, or adapting them to a host other than GitHub Actions.

## Contents

- [Why one aggregate gate](#why-one-aggregate-gate)
- [A complete GitHub Actions example](#a-complete-github-actions-example)
- [Other hosts](#other-hosts)
- [The lane map](#the-lane-map)
- [The lane-jobs map](#the-lane-jobs-map)
- [Prove the gate fails](#prove-the-gate-fails)

## Why one aggregate gate

Listing every job as a required check in branch protection breaks in three ways:

1. A job skipped by an `if:` condition reports success on several hosts, so it satisfies the requirement without running.
2. A job that never starts (its workflow filtered out by path, or renamed) leaves a required check that is either pending forever or, if someone loosens protection to unblock it, not checked at all.
3. Every new job has to be added to protection by hand; people forget.

One gate that always runs and judges every other job fixes all three. Branch protection then names only the gate, and the gate's own logic is in version control and reviewed with the jobs it covers.

The gate must not be skipped itself. A job that `needs` a failed job is skipped by default; `if: always()` (or the host's equivalent) makes it run anyway. Do not leave the gate on the default `if: success()`: it is then skipped whenever something upstream fails, and a skipped required check can count as passing. `if: !cancelled()` closes most of that gap but still skips the gate when the whole run is cancelled; `always()` has no such gap, and the script decides the outcome.

## A complete GitHub Actions example

```yaml
on:
  pull_request:          # no paths: filter here; the workflow always starts
  push:
    branches: [main]

jobs:
  scope:
    runs-on: ubuntu-latest
    outputs:
      lanes: ${{ steps.pick.outputs.lanes }}
    steps:
      - uses: actions/checkout@<pinned-sha>
        with:
          fetch-depth: 0
      - id: pick
        env:
          BASE: ${{ github.event.pull_request.base.sha || github.event.before }}
        run: |
          if git cat-file -e "$BASE^{commit}" 2>/dev/null; then
            git diff --name-only "$BASE...HEAD" > changed.txt || : > changed.txt
            lanes=$(python3 ci/ci_scope.py --map ci/lanes.json --changed changed.txt --base "$BASE" --json)
          else
            lanes=$(python3 ci/ci_scope.py --map ci/lanes.json --base-missing --json)
          fi
          echo "lanes=$lanes" >> "$GITHUB_OUTPUT"

  api-tests:
    needs: scope
    if: contains(fromJSON(needs.scope.outputs.lanes).lanes, 'api') || fromJSON(needs.scope.outputs.lanes).full
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<pinned-sha>
      - run: make test-api

  ci-ok:
    if: always()
    needs: [scope, api-tests]
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<pinned-sha>
      - env:
          NEEDS: ${{ toJSON(needs) }}
          LANES: ${{ needs.scope.outputs.lanes }}
        run: python3 ci/ci_gate.py --needs "$NEEDS" --expect scope --lanes "$LANES" --lane-jobs ci/lane-jobs.json
```

Points that matter:

- Inputs reach the shell through `env:`, not by pasting `${{ }}` into the script, so a value can never become shell code.
- `fetch-depth: 0` (or enough history) is needed for the three-dot diff; a shallow clone gives an empty or failing diff, which `ci_scope.py` treats as "run everything".
- On a new branch's first push the "before" revision is all zeros; `ci_scope.py` treats that as a missing base.
- If `scope` itself fails, the lane jobs are skipped; the gate still runs, sees `scope` failed, and fails.

## Other hosts

The rule is the same everywhere: a final job that runs regardless of upstream results, reads them, and fails unless every expected job succeeded.

- **GitLab CI:** a job in the last stage with `when: always`. It cannot read other jobs' results from a context object; query the pipeline's jobs through the host's API with the job token, or have each job write a small result file as an artifact (`when: always` on the artifact too) and let the gate read them. Treat a missing result file as a failure.
- **Hosts with a "required" flag on pipelines rather than jobs:** confirm how skipped and manual jobs affect the pipeline status before relying on it.
- **No way for a job to see others' results:** require every job directly, never skip a required job by condition, and do path selection inside the job (the job runs, decides there is nothing to do, and says so in its log).

## The lane map

```json
{
  "full_lane": "full",
  "always": ["lint"],
  "full_triggers": [".github/**", "ci/**", "**/package-lock.json", "**/poetry.lock", "Makefile"],
  "lanes": {
    "docs": ["docs/**", "**/*.md"],
    "web": ["apps/web/**"],
    "api": ["services/api/**", "libs/shared/**"]
  }
}
```

- `full_triggers` are paths whose change can affect any lane: CI configuration, the scripts that decide lanes, lockfiles, shared build tooling. They always force the full lane.
- A shared library belongs to every lane that depends on it. If you are not sure who depends on it, make it a full trigger.
- Patterns match the whole path. `*.md` matches only top-level files; use `**/*.md` for any depth.
- Review the lane map like code. A change that adds a folder without adding it to a lane is caught at once, because the first pull request touching it runs the full lane and the author notices the time.

## The lane-jobs map

`ci_gate.py` needs to know which jobs belong to which lane, so it can tell an expected skip (lane not selected) from an unexpected one (lane selected, job skipped anyway).

```json
{
  "docs": ["docs-build"],
  "web": ["web-unit", "web-e2e"],
  "api": ["api-tests"]
}
```

When the selected lanes include the full lane, are unreadable, or name a lane missing from this map, the gate expects every job in it. Jobs listed in `--expect` must succeed on every run.

## Prove the gate fails

On a throwaway branch, check each of these turns `ci-ok` red, and note the run links in the pull request:

1. A needed job exits non-zero.
2. A needed job is cancelled.
3. A lane is selected but its job's condition is broken so it skips.
4. A file in an unmapped folder changes: `scope` prints the full lane and every job runs.
5. `ci/lanes.json` is made invalid: `scope` prints the full lane.

Then confirm branch protection names `ci-ok` and nothing that can be skipped.
