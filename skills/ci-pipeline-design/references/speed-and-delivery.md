# Speed and delivery

Read this when tuning caches, reusing artifacts or writing a deploy step.

## Where the time goes

Measure before changing anything: take the last twenty runs on the main branch and list the critical path (the chain of jobs that determines total time) and, inside each job, setup, dependency install, build and test time. Shorten the critical path first; speeding up a job that runs in parallel with a slower one changes nothing.

Usual wins, roughly in order of payoff per effort:

1. Dependency caches keyed correctly (below).
2. Job-level fast lanes with a conservative fallback (see [gate-and-lanes.md](gate-and-lanes.md)).
3. Running independent jobs in parallel instead of in a chain.
4. Sharding the longest test job (see [tests-shards-flakes.md](tests-shards-flakes.md)).
5. Cancelling superseded runs on the same pull request branch (never on the main branch, where each run's result is a record).

## Cache keys

- Key on a hash of the lockfiles, plus the operating system, architecture and toolchain version: for example `deps-<os>-<arch>-<toolchain-version>-<hash of lockfiles>`.
- Hash the lockfile, not the manifest. The manifest allows ranges; the lockfile is what was installed.
- A fallback ("restore") key that matches older caches is acceptable only if the install step then runs and corrects the difference. Never skip the install because a partial key matched.
- Cache downloaded packages or the package manager's store rather than build outputs, unless the build tool itself verifies its cache by content.
- A cache is a speed-up, never an input to correctness: a run with an empty cache must produce the same result.

## Build once, promote the same bytes

Build each artifact (package, image, bundle) once per revision, record its digest, and pass that exact artifact to test, staging and production steps. Rebuilding for each environment means the thing tested is not the thing shipped.

## Artifact readiness is not deployed health

Keep three statements separate in pipeline output and in reports to the user:

| Statement | Evidence |
| --- | --- |
| The artifact is ready | Built from revision X, digest D, required checks passed for X. |
| It is deployed | Environment E runs digest D, from the deploy system's record. |
| It is healthy | Error rate, latency and key journeys on E are within limits for an agreed period after rollout. |

A green pipeline proves only the first. Do not write "deployed" or "working in production" from CI results.

## No implicit deployment authority

- A passing pipeline, a merged pull request or an approved review is not permission for an agent to deploy. Deploying needs the user's yes for that environment and revision, unless the team's documented process already makes the deploy automatic and the agent is only observing it.
- Deploy jobs that run automatically on merge should be visible as such in the workflow, guarded by the host's environment protection, and limited to the artifact built for that revision.
- Credentials and permissions for deploy jobs belong to the supply-chain review, not here.
