# Hypothesis ledger: format, commands and a worked session

Read this when you open the ledger, log an experiment, mark a hypothesis, or hit a refusal from scripts/ledger.py.

## Contents

1. What goes in each entry
2. Commands
3. Exit codes and refusals
4. Writing a good hypothesis
5. Worked session
6. Without Python

## 1. What goes in each entry

Each hypothesis is one suspected cause. Its fields:

| Field | Meaning | Rule |
|---|---|---|
| `id` | short name, such as `H1` | unique in the ledger |
| `claim` | the suspected cause in one sentence | say the mechanism, not the symptom |
| `prediction` | what you must observe if the claim is true | observable, so an experiment can show it |
| `falsifier` | an observation that would prove the claim wrong | required, so the hypothesis can lose |
| `experiment` | the cheapest check that tests the prediction | one variable changed |
| `test` entry | the experiment run and what was observed | recorded from a run, not from reading code |
| `status` | `open`, `confirmed`, `rejected` or `inconclusive` | confirmed or rejected needs a test and evidence |
| `fix` entry | a fix attempt against a confirmed cause | only for confirmed hypotheses |
| `reassess` entry | a note questioning assumptions or architecture | required before the fourth fix |

The ledger is JSON Lines, one entry per line, appended in order. Entries are never edited. A wrong entry is corrected by a later entry, which keeps the history of what was believed and when.

## 2. Commands

Run `python3 <skill-folder>/scripts/ledger.py --help` first. Every command takes `--ledger <path>` before the command name. Keep the ledger in the session scratch folder, outside the repository, unless the user asks for it to be kept.

```
L="<scratch>/ledger.jsonl"
S="<skill-folder>/scripts/ledger.py"
python3 "$S" --ledger "$L" add --id H1 --claim "..." --prediction "..." --falsifier "..." --experiment "..."
python3 "$S" --ledger "$L" test --id H1 --experiment "..." --observed "..."
python3 "$S" --ledger "$L" set --id H1 --status confirmed --evidence "..."
python3 "$S" --ledger "$L" fix --id H1 --change "one variable changed"
python3 "$S" --ledger "$L" reassess --note "which assumption was questioned and what it showed"
python3 "$S" --ledger "$L" list
```

`list` prints each hypothesis with its status and test count, then the number of fixes since the last reassessment.

## 3. Exit codes and refusals

- 0: the command succeeded.
- 1: a rule refused the command. The message on stderr says which rule and what to do. Nothing is written.
- 2: a usage or ledger error, such as an empty field, an unknown id, a duplicate id, or a corrupt line.

The refusals and their reasons:

- Confirm or reject with no test recorded: run the experiment first. A status set from reasoning alone is a guess.
- Fix a hypothesis that is not confirmed: confirm the cause or go back to testing. A fix against a guess tends to hide the cause.
- Fourth fix since the last reassessment: stop, write what assumption or architecture is wrong, then record it with `reassess`. Three failed fixes usually mean the model of the system is wrong, and a fourth patch adds noise.

## 4. Writing a good hypothesis

Weak: "maybe the cache is stale". It has no mechanism, no prediction and no falsifier, so no experiment can settle it.

Strong:

- claim: "The cache key omits the locale, so two locales share one cached body."
- prediction: "Two requests for the same path with different locales return identical bytes."
- falsifier: "The bodies differ between locales."
- experiment: "Request the same path under two locale settings and compare the bytes."

Write one hypothesis per cause. If the experiment would need two variables changed, split the hypothesis.

## 5. Worked session

A test in a continuous-integration run fails about one time in ten. Locally it never fails.

1. Reproduction: a loop runs the test 200 times and tallies the outcomes. Result: 19 failures, all in one job.
2. Observation: the failure message shows an expected date one day ahead of the actual date. The job runs with a different time zone setting than a developer machine.
3. Hypothesis: `H1` claims the export formats dates in local time, so results differ with the machine's time zone. Prediction: fixing the time zone removes the failures. Falsifier: failures continue with the time zone fixed. Experiment: run the 200-loop with the time zone fixed to UTC.
4. Test: `test --id H1 --experiment "200 runs, time zone UTC" --observed "0 failures in 200"`.
5. Attempt to confirm with `set --status confirmed --evidence "0 of 200 failed with UTC; 19 of 200 failed without it"`. Accepted, because a test exists.
6. Hand off to `bugfix-with-failing-test` with the reproduction loop as the seed of a test. That skill writes the failing test, then fixes the export.

A refusal, for comparison: if step 5 had come before step 4, `set` would exit 1 with "no test is recorded", and the right move is to run the experiment.

## 6. Without Python

If Python 3 is not available, keep a markdown table with the same fields and apply the same rules by hand: no confirmation without a test row, no fix against an unconfirmed row, no fourth fix without a reassessment note. Say in the final report that the ledger was kept by hand.
