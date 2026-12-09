# Rigour: how autonomous research fools itself, and the guard for each

## Contents

- [Failure modes and guards](#failure-modes-and-guards)
- [Preregistration](#preregistration)
- [Noise, seeds and the keep rule](#noise-seeds-and-the-keep-rule)
- [Multiple comparisons](#multiple-comparisons)
- [Controls](#controls)
- [Reproducibility package](#reproducibility-package)
- [What the scripts cannot catch](#what-the-scripts-cannot-catch)

Generation is no longer the scarce part of research for an agent; verification it cannot game is. Every documented class of inflated or wrong result in autonomous research traces to verification done by the same model, from its own write-up, or against a scorer it could reach. The guards below are mechanical where possible, because instructions alone barely change behaviour: in one published study, telling a frontier model not to reward hack reduced hacking only from about 80% to 70% of runs.

## Failure modes and guards

| Failure | Documented example (see `sources.md`) | Guard in this skill |
| --- | --- | --- |
| Editing the evaluator, tests or timer | Monkey-patched graders, stubbed evaluators, overwritten timing functions in an agent benchmark (about 30% of runs on one suite) | `lab.py freeze`; `result` and `audit` refuse when a frozen hash changes; runs must fingerprint frozen files with `runner.py --input`; `unfreeze` needs an answered human question |
| Reading the answer | Searching the call stack for a grader's reference answer | Held-out data outside the agent's working set where possible; red-team Audit checks for it |
| Numbers not produced by the code | Independent check of AI-written papers: most manuscripts had wrong or hallucinated numbers | `result --metric-key` computes the value from `run.json`; a typed number that disagrees is refused |
| Silent experiment failure | About four in ten proposed experiments failed from coding errors in one evaluation; many runs ended early from implementation errors in another | `runner.py` records exit codes and timeouts; `result` refuses confirmed or refuted outcomes from failed runs; Test stage checks controls |
| One lucky run | Hundreds of keep-if-better trials yielded "improvements" their author had no confidence in | Preregistered seeds; `result` marks `runs_short`; claims from short runs stay below `supported`; `stats.py compare` verdicts |
| Moving the goalposts | Changing the analysis after seeing data | Hash-locked `plan.md`; `amend` records the deviation and caps the grade |
| Overclaiming | Reports stating more than the evidence | Grades enforced by `lab.py claim`; `audit` re-checks them |
| Hallucinated or mismatched citations | Non-resolving and fabricated references in deep-research outputs | `scholar.py verify`; sources carry a status; mismatched or retracted sources cap the grade |
| "Novel" results already published | Keyword-only novelty checks judging known techniques novel; "open problems" already solved in obscure papers | Two indexes plus citation graph; novelty stated as unverified until checked |
| Misformalised theorem | A machine-checked proof of the wrong formal statement surviving AI self-review | Statement audit by a fresh red-teamer and the human, see `verification.md` |
| Repeating dead ends | Long loops retrying the same failing approach | Failure signatures and `--progress no` trigger `pivot`; dead ends recorded as notes |
| Sycophancy toward the user's hypothesis | Agents agreeing with the framing they were given | Falsifier required for every hypothesis; red-teamer never sees the conclusion |

## Preregistration

Before running anything, write down what result would support the hypothesis, what would refute it, and exactly how the data will be analysed. `lab.py prereg` writes and locks this. What it must contain:

- the primary metric (one; secondary metrics listed separately);
- the prediction and the falsifier as concrete thresholds or directions;
- the analysis: the test (`stats.py compare` with a direction, or the domain's check), the confidence level, and the multiple-comparison correction if several metrics or arms are tested;
- the number of seeds or independent runs;
- the controls.

Deviation is allowed and sometimes right (a bug in the plan); record it with `amend` and accept that the result supports at most `suggested` until re-run under the amended plan.

## Noise, seeds and the keep rule

- Run at least the preregistered number of seeds per arm; three is a floor for cheap experiments, five or more where variance is high.
- Run the baseline under the same conditions and the same commit as the candidate, never against a number from an older run.
- Use `stats.py compare` and read the confidence interval of the difference. `no_detectable_difference` means exactly that: do not keep the change as an improvement. Rerun with more seeds if the effect matters. Preregister a smallest effect of interest and pass it as `--sesoi`: then an interval inside ±sesoi is `equivalent`, which refutes a predicted effect instead of leaving it inconclusive forever, and a significant but smaller-than-sesoi difference is not mistaken for an improvement.
- For keep-or-discard loops (optimising a metric over many trials), require the improvement to clear the noise floor measured by repeated baseline runs, and retest a "kept" change before building on it.
- Report effect sizes (`hedges_g`, `cliffs_delta`) with intervals, not only p-values.

## Multiple comparisons

When one experiment tests several metrics, arms or subgroups, correct the p-values: `stats.py adjust --p 0.01,0.04,0.03 --method holm` (family-wise) or `--method bh` (false discovery rate, for exploratory screens). State the correction in the preregistration. A finding that survives only without correction is `suggested` at most.

## Controls

- **Positive control:** a case where the effect is known to exist; the instrument must detect it.
- **Negative control:** a case where no effect should exist (shuffled labels, a placebo variable, a null simulation); the instrument must not detect one.
- **Known-answer test:** for computational work, a small input whose exact output is known.

A failed control makes the cycle's results `invalid`, not `refuted`.

## Reproducibility package

Each experiment folder ends up with: the locked `plan.md`, the code at a recorded git commit, `runs/*/run.json` (command, seed, environment, input hashes, exit code, metrics), and the analysis output. The final report lists, for every number: the command, the seeds, the commit and the frozen-file hashes. Pin dependencies (a lock file or exact versions) before the first experiment and record them in the charter.

## What the scripts cannot catch

The ledger enforces process, not truth. It cannot tell whether a metric measures the claim, whether a control is a real control, whether a passage supports a citation, or whether a formal statement matches the informal one. Those are the Audit stage's job, done by a fresh-context red-teamer and, for anything that will be relied on, the human.

It also cannot verify identity. The things below are attestations recorded by the agent. The ledger makes each one explicit and puts it in every digest, so the human can confirm or contest it:

- **Human answers.** `answer` records the option chosen and the human's verbatim reply, marked `recorded_by: agent`. An approval only counts when its question names what it approves (the frozen file, the criterion, resuming).
- **Independent audits.** `claim audit --independent` needs a named separate reviewer, but nothing proves the reviewer did not see the conclusion. Brief red-teamers from the plan and logs only, as in `fanout.md`.
- **Verified sources.** `source add --status verified` trusts `--how`. Record the `scholar.py` verdict and the passage read in `--how`. A `scholar.py` verdict of `exists` (no title given, or the retraction check could not run) is not `verified`.
- **Hand edits to `ledger.jsonl`.** A line edited by hand that refers to something missing is reported as an error, but a consistent forgery is not detected. Commit the workspace every cycle so git history shows any rewrite.
