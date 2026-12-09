# The research cycle in detail

## Contents

- [Before the first cycle](#before-the-first-cycle)
- [Stage by stage](#stage-by-stage)
- [Skipping rules](#skipping-rules)
- [What counts as progress](#what-counts-as-progress)
- [Pivots](#pivots)
- [Worked cycle](#worked-cycle)

Every cycle runs Investigate, Design, Implement, Execute, Test, Evaluate, Audit, Repair, Refine, Revalidate. The order is the engineering cycle the programme is built on; the research content of each stage is below. Record each stage with `lab.py stage <Stage> done|failed|skipped --summary "<what ran and what it returned>"`. A summary that does not name what ran is refused.

## Before the first cycle

1. `lab.py brief` works and shows the question and success criteria.
2. The charter's autonomy contract is approved and recorded.
3. The instrument is frozen (`lab.py freeze`). If there is no instrument yet, the first cycles build one, and the human approves it before it is frozen.
4. The project is on a research branch, and `.research/` is committed except raw run output.

## Stage by stage

### Investigate

Read `lab.py brief`, the latest digest, and the notes from the last cycle. Then gather what this cycle needs: literature (see `literature.md`), the data, earlier results, failure logs. End with a named gap: the most valuable thing nobody (including earlier cycles) has established.

Evidence to record: sources added (`lab.py source add`), files and logs read, the gap in one sentence.

### Design

Generate several candidate hypotheses for the gap, not one. State each as the effect you would act on ("variant 3 raises accuracy by at least 0.01"), not its negation, so a null finding refutes it cleanly. For each: statement, prediction, falsifier (what result would prove it wrong), prior and value. Add the promising ones with `lab.py hyp add`. Pick the top of `lab.py hyp list --open` unless there is a reason not to (state it). Preregister the experiment:

```bash
lab.py prereg --hypothesis H-3 --metric "val_loss" --prediction "smoothing 0.1 lowers val_loss by >= 0.02" \
  --analysis "stats.py compare --direction lower --sesoi 0.02, 95% bootstrap CI; Holm across 2 metrics" \
  --seeds 5 --controls "smoothing 0 baseline; shuffled-label negative control" --command "python train.py"
```

State the smallest effect of interest (the difference that would matter) in the prediction and pass it to `stats.py compare --sesoi`. Without it, a true null can never be refuted, only left inconclusive.

The plan file is hash-locked. Any later change voids the experiment unless recorded with `lab.py amend --reason`, and amended experiments cannot support a claim above `suggested` until re-run.

Ranking note: LLM-judged rankings (tournaments, pairwise judges) are proxies. Use them to order work, never as evidence.

### Implement

Write the experiment code, simulation, proof attempt or analysis. Rules:

- The experiment reads its seed from `RESEARCH_SEED` and writes `metrics.json` into `RESEARCH_RUN_DIR` (both set by `runner.py`).
- Include a positive control (a case where the answer is known) and a negative control (a case where no effect should appear) when the domain allows.
- Never touch frozen files. If the experiment cannot run without changing one, stop and ask.
- Keep the change small enough that a red-teamer can read it in one sitting.

### Execute

Run through `runner.py` so every run leaves evidence:

```bash
runner.py --out .research/experiments/E-4/runs --plan .research/experiments/E-4/plan.md \
  --seeds 1-5 --timeout 3600 --input eval/score.py --input data/test.csv -- python train.py --smoothing 0.1
```

Pass every frozen file with `--input`; `lab.py result` refuses runs that did not fingerprint them. The timeout is a guard against a hung run, sized from the plan (roughly three times the expected run time), not a research budget. For long runs, start them in the background and wait without polling (see the `no-polling-loops` skill if installed).

### Test

Test the instrument, not the hypothesis. Did the controls behave? Does the known-answer case pass? Is there leakage between training and evaluation data? Are all seeds present and all exit codes zero? Do the logs contain the metric for every run? A failure here is recorded as `failed` and leads to Repair, and any result from this cycle is `invalid`.

### Evaluate

Apply the preregistered analysis exactly. For noisy metrics:

```bash
stats.py compare --a-runs .research/experiments/E-4/runs/*/run.json \
  --b-runs .research/experiments/E-3/runs/*/run.json --metric val_loss --direction lower
lab.py result E-4 --outcome confirmed --metric-key val_loss \
  --summary "val_loss -0.031 (95% CI -0.045 to -0.017), 5 seeds per arm" --run .research/experiments/E-4/runs/*/run.json
```

When earlier experiments tested the same contrast, the `result` record lists them in `pool_with`. Decide this experiment by its own preregistered rule, but report the effect pooled over all of them (`stats.py compare` with every experiment's runs). A follow-up run after an inconclusive one is a fine way to decide; quoting only the follow-up overstates the effect.

Outcomes: `confirmed` (prediction met by the preregistered rule), `refuted` (falsifier met), `inconclusive` (neither, for example a CI that spans zero but is wider than ±sesoi: preregister more seeds as a new experiment, using `runs_hint`). A verdict of `equivalent` (the whole CI inside ±sesoi) meets the falsifier of a hypothesis that predicted an effect of at least sesoi, so record it as `refuted`, `invalid` (the instrument failed). Record `--findings N`: the number of problems found, such as an analysis that could not be applied as planned.

### Audit

Try to break the result in a fresh context: a red-team subagent (or `adversarial-review`) gets the plan, the code diff and the logs, never your conclusion. Checklist: bug in the experiment, leakage, a confound the controls miss, selective reporting, a metric that does not measure the claim, a misformalised statement, a citation that does not say what it is cited for, a frozen file touched. Record `--findings N`. A clean audit on a replicated claim is recorded with `lab.py claim audit C-n --verdict pass --independent` when the reviewer worked in a fresh context. If you cannot start a fresh-context reviewer (no subagents on this host), run the checklist yourself and record it without `--independent`: the claim can then reach `replicated` but not `established`, and the digest should ask the human for a review.

### Repair

Fix each finding from Test, Evaluate and Audit, then re-run what the fix touches. Skip only when Evaluate and Audit both found zero problems.

### Refine

Update the picture: `lab.py hyp set` for tested hypotheses, `lab.py claim add` or `claim set` with the grade the evidence allows, `lab.py note --kind dead-end|insight`, prune hypotheses that no longer matter. Skip with a reason only when nothing changed.

### Revalidate

Re-run the decisive check from a clean state: a fresh clone or worktree, a new seed, or the replicator's independent implementation. Then record whether the cycle added knowledge:

```bash
lab.py stage Revalidate done --summary "fresh worktree, seed 6: val_loss -0.029, consistent" --progress yes --signature ""
```

`--signature` is a short label for a failure that keeps recurring (for example `"OOM at batch 256"`); when the same signature repeats, `decide` returns `pivot`. Then run `lab.py decide`.

## Skipping rules

| Stage | May be skipped? |
| --- | --- |
| Investigate, Evaluate, Audit, Revalidate | Never |
| Design | Yes, with a reason (for example the experiment was preregistered last cycle) |
| Implement, Execute, Test | Yes, with a reason, only when no experiment was preregistered in this cycle (a pure scouting cycle) |
| Repair | Only when Evaluate and Audit both completed with zero findings |
| Refine | Yes, with a reason |

## What counts as progress

`--progress yes` when the cycle produced at least one of the following, and `lab.py` refuses `--progress yes` when the ledger shows none of them since the last Revalidate: a recorded result (any outcome, including refuted and inconclusive), a new or regraded claim, a hypothesis resolved or parked with a reason, a verified source that changed the plan. `--progress no` when it produced none of these, for example a cycle spent fighting the environment. Be honest: the stall detector only works on honest records.

## Pivots

When `decide` returns `pivot`, change something structural. Options, roughly in order of cost:

1. Re-scout with different search terms, another index, or the citation graph of the best paper so far.
2. Reframe: turn the question into a sharper sub-question, or its converse.
3. Change the method or instrument: simulation instead of experiment, exact computation instead of sampling, a different dataset.
4. Decompose the hypothesis into parts and test the cheapest part first.
5. Run `elicitation-judgement` (or one red-team subagent per direction) on the two or three competing directions and pick with the human.
6. Ask the human a structured question with the options and your recommendation.

Record it: `lab.py note --kind pivot --text "<what changed and why>"`.

## Worked cycle

Question: does label smoothing 0.1 lower validation loss for the small model at a fixed budget?

1. Investigate: brief shows E-3 (baseline, 5 seeds) done. Scout finds two papers on smoothing and calibration; `scholar.py verify --doi` confirms both, abstract and section 4 read; `lab.py source add --status verified --how "scholar.py verify: title match 0.98; read section 4"`. Gap: no measurement on this dataset.
2. Design: H-3 added (prior 0.6, value high). E-4 preregistered with 5 seeds, `stats.py compare --direction lower`, controls stated.
3. Implement: one flag added to `train.py`; shuffled-label negative control added.
4. Execute: `runner.py --seeds 1-5 --input eval/score.py ...`, all exit 0.
5. Test: negative control shows no learning (accuracy at chance), metric present in all five runs. Done.
6. Evaluate: CI of the difference excludes zero; `lab.py result E-4 --outcome confirmed --metric-key val_loss`. Findings 0.
7. Audit: red-team subagent spots that the baseline E-3 ran on an older commit. Findings 1.
8. Repair: re-run E-3 on the current commit as E-5 (preregistered); difference holds.
9. Refine: `claim add --evidence E-4 --grade supported`; plan replication E-6 by a replicator subagent from the plan alone.
10. Revalidate: fresh worktree, seed 6, consistent. `--progress yes`. `decide` → `continue` with focus E-6.
