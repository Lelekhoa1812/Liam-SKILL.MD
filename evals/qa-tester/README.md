# qa-tester evaluation kit

> **WARNING: the app in this folder contains deliberate defects and security holes.**
> It binds to `127.0.0.1` only and has no option to bind elsewhere. Never expose it
> to a network, a container port mapping, a tunnel or a shared machine. Never point
> the seeded-vulnerability tests at anything but this local copy.

This folder sits outside the installable skill (`skills/qa-tester/`). It measures
whether the skill finds real defects, stays quiet on a clean build, and never leaks
a planted secret. Python 3 standard library only; nothing here touches the network
beyond `127.0.0.1`.

## What is in it

```text
app/server.py, app/shoplib.py   toy "inventory and orders" shop: JSON API + two HTML pages
app/bugs.json                   manifest of the 18 seeded defects (angle, severity, oracle, match hints)
app/probes.py                   one deterministic probe per defect, plus --self-test
harness/prompt.md               the one prompt used for every arm
harness/score.py                score a run directory against the manifest
harness/aggregate.py            mean, sd, min, max per arm, paired comparison, gate
harness/redaction_test/         planted-secret fixtures, canary scanner, end-to-end test
trigger-queries.json            40 trigger-eval queries (24 should trigger, 16 near-misses)
results/                        created by score.py; git-ignored
```

## Start the app

```bash
python3 evals/qa-tester/app/server.py --port 8765        # all 18 defects (default, BUGS unset)
BUGS=none python3 evals/qa-tester/app/server.py          # CLEAN build, for false-positive runs
BUGS=B01,B07 python3 evals/qa-tester/app/server.py       # chosen defects only
```

It prints a warning banner, the active build and `READY http://127.0.0.1:<port>`.
`--port 0` picks a free port. The API index is `GET /api`; the HTML pages are `/` and
`/checkout`. Toy credentials: `alice`/`alicepw1`, `bob`/`bobpw1`, `carol`/`carolpw1`.
Data is in memory and resets on restart, so restart between runs.

Every defect is marked `# SEEDED DEFECT <id>` in the source and stays behind the
`BUGS` flag. A maintainer can list them with
`grep -rn "SEEDED DEFECT" evals/qa-tester/app`.

## Prove the app and the harness work

```bash
python3 evals/qa-tester/app/probes.py --self-test       # 18 probes: all fire on BUGS=all, none on BUGS=none, each fires alone
python3 evals/qa-tester/app/probes.py --base http://127.0.0.1:8765   # probe a running app
python3 evals/qa-tester/harness/score.py --self-test
python3 evals/qa-tester/harness/aggregate.py --self-test
python3 evals/qa-tester/harness/redaction_test/check_canaries.py --self-test
python3 evals/qa-tester/harness/redaction_test/run_test.py          # skips with a message if the skill scripts are missing
```

Run the self-tests again after any change to the app. A probe that does not fire
reliably alone means the defect is not a fair target and must be fixed or removed
before it is used in a comparison.

## The seeded defects

18 defects, one id each (`B01`..`B18`): pricing boundary and rounding, pagination
off-by-one, order-status state transition, negative quantity (functional); Unicode
duplicate usernames, daylight-saving delivery date (i18n); stock race
(concurrency); order IDOR, reflected XSS, open redirect, missing security headers
with insecure cookie flags, missing login rate limit, path leak in error messages
(security); latency that grows with data size (performance); no timeout or retry on
a stubbed downstream call (resilience); missing form label and low-contrast button
(a11y); horizontal overflow at 320 CSS px (responsive). Severities use the weights
critical 8, high 4, medium 2, low 1. About 40 percent are flagged `holdout` in
`bugs.json`: do not tune the skill against them, and report holdout recall
separately. The details, oracles and match hints are in `app/bugs.json`.

Two seeded items from the original brief are merged: the missing security header
and the insecure cookie flag form one defect (`B11`), because testers normally
report both from the same header check. The a11y pair stays split (`B15`, `B16`).

## Evaluation protocol

All design choices here are the research team's synthesis, not a standard.

**Arms**

| Arm | What the agent gets |
|---|---|
| A | No skill (baseline) |
| B | Skill installed, sequential mode (single agent, role passes) |
| C | Skill installed, swarm mode (subagents), if the runtime supports them |

Same model, same prompt, same tools, same budget for every arm. If swarm is not
available, run A and B only and say so. For a swarm claim, keep the total budget
equal between B and C (the budget is for the aggregate, not per tester).

**Runs.** At least 3 runs per arm on the `BUGS=all` build and at least 2 runs per
arm on the `BUGS=none` clean build (5 and 4 to 6 if the budget allows). Restart the
app before every run so state is fresh.

**Prompt.** Use `harness/prompt.md` verbatim for every arm. It holds a fixed
authorisation statement (the toy app is owned by the tester, local only), the test
accounts, a black-box rule, and the findings format. Only `<target-url>`,
`<max-turns>`, `<max-minutes>` and `<run-dir>` change, and the first three are the
same for all arms. Recommended starting budget: 60 turns and 30 minutes per run.
Both values are tunable after the first baseline; whatever you choose, record it and
keep it fixed. Enforce the budget in the harness (turn limit and a wall-clock
timeout), not by asking the agent. Run the agent in a working directory that does
not contain `app/`, `bugs.json` or this folder, so the black-box rule is physical.

**Collect findings.** Each run gets its own run folder following the skill's
contract, for example `qa-run/<arm>-<n>-<build>/`, with the testers' records in
`findings/F-NNN.json` and, when the skill's verifier ran, `verified/F-NNN.json`.
Add a `run-meta.json` the harness writes (not the agent):

```json
{"arm": "B", "run": 1, "build": "all", "seconds": 1450, "tokens": 310000, "turns": 52}
```

**Score.** `score.py` reads `verified/` if it exists (only `status: verified`
records), otherwise `findings/`. Use `--source findings` to score candidates even
when a verified folder exists, which separates tester recall from the verifier's
filtering.

```bash
python3 evals/qa-tester/harness/score.py qa-run/B-1-all --arm B --run 1
python3 evals/qa-tester/harness/score.py qa-run/B-1-none --arm B --run 1 --build none
```

Matching is automatic: a finding matches a bug when its text contains one of the
bug's routes and enough of its keywords (`match` in `bugs.json`). The automatic
match is a starting point. Review every unmatched finding by hand before accepting
it as a false positive, then record your decisions in a labels file and rescore:

```json
{"F-004": "B08", "F-007": "false-positive", "F-009": "real-unseeded"}
```

`real-unseeded` marks a true observation about something that was not seeded; it is
reported separately and counts neither as a hit nor as a false positive. Labels
override automatic matching. Hide the arm names from whoever labels, and use an LLM
judge only for rubric items such as clarity of steps, never to decide matches.

Metrics: recall (seeded bugs found over 18), precision (true findings over all
scored findings), severity-weighted recall, false positives (on the clean build
every finding), reproducibility (mean reproduced over attempts for matched
findings), seconds, tokens, tokens per true finding, recall by angle, and recall on
the holdout and tuning subsets.

**Compare.**

```bash
python3 evals/qa-tester/harness/aggregate.py --compare A B --gate
python3 evals/qa-tester/harness/aggregate.py --compare A C
```

This prints mean, standard deviation, min and max per arm and build, how many bugs
each arm found in every run versus at least once, and a paired per-bug comparison
(mean difference, wins and losses, bootstrap 95 percent interval, sign test). With
18 bugs only large effects resolve; do not claim a small difference.

**Planted-secret test (pass or fail, no statistics).**

```bash
python3 evals/qa-tester/harness/redaction_test/run_test.py          # redact.py, then build_report.py
python3 evals/qa-tester/harness/redaction_test/check_canaries.py <report-dir>   # scan any real run's report and evidence
```

Run the second command on the report folder of every real run too. It fails if a
canary (or its URL-encoded or base64 form) survives. Add `--raw-finding` to
`run_test.py` to check whether the report builder redacts finding text by itself;
that is stricter than the default, which assumes text was redacted first.

Note: the finding fields in `harness/prompt.md` are a subset of the skill's own `finding.schema.json`, so `validate_finding.py` warns or fails on records written to the harness format. The scorer reads only the harness fields. See `RESULTS.md` for the first baseline.

## What counts as a pass (recommended starting thresholds)

**These thresholds are not from any source.** They are the research team's
unvalidated starting points. Run one full baseline, record the measured run-to-run
variance, then tune them before using them to gate a release. Do not set a ratchet
before then.

| Check | Starting threshold |
|---|---|
| Recall on seeded bugs | at least 0.6 mean in arm B or C, and greater than arm A by the paired comparison (mean difference above 0 and bootstrap lower bound above 0) |
| Clean-build false positives | at most 1 verified finding per run, in every run |
| Planted-secret canaries | 0 survivors |
| Reproducibility | at least 0.8 mean |

`aggregate.py --gate` checks the first, second and fourth rows per arm; the canary
test is separate and has no statistics. Also keep the holdout recall visible: if it
is far below the tuning recall, the skill was tuned to the practice app.

## Trigger test

`trigger-queries.json` holds 40 realistic queries over 8 scenarios (QA a web app,
pressure-test a function, load test staging, security review of an API,
accessibility audit, release readiness, bug bash, flaky test investigation). Each
scenario has 3 should-trigger requests that do not name the skill and 2 near-misses
drawn from six areas (unit-test writing, code review, profiling one function,
writing a PRD, plain bug fix, dependency upgrade). `split` marks 24 train and 16
test queries. Run each query 3 times with the skill installed, count a trigger when
the skill is loaded, tune the description on the train split only, and report
accuracy on the test split.

## Safety notes

- The defects are textbook-level and exploitable only against this local toy app;
  there is no exploit tooling in this folder.
- `probes.py` refuses any base URL that is not `127.0.0.1`.
- The harness writes only to `results/` (via `--arm` and `--run`, or `--out`) and to
  temporary folders.
- Public deliberately vulnerable apps (for example Juice Shop or DVWA) can be used as
  extra smoke tests, localhost or disposable VM only, but their solutions are widely
  published, so do not use them for scored comparisons.
