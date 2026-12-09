# <Research question, as a statement of the answer>

**Answer:** <one or two sentences> — grade: <established | replicated | supported | suggested>.

**Status:** <cycles completed>, <experiments run> (<confirmed> confirmed, <refuted> refuted, <inconclusive> inconclusive, <invalid> invalid), <sources verified>. Written <date> from ledger seq <n>; `lab.py audit` clean.

## What we found

| Claim | Grade | Experiments | Sources |
| --- | --- | --- | --- |
| C-1 <statement> | replicated | E-4, E-6 | S-2 |

## How we know

For each claim graded supported or higher: the preregistered prediction, the measured result with its interval and seeds, the controls, and what the adversarial audit tried.

## What was refuted or did not work

Refuted hypotheses, invalid experiments and dead ends, each with the reason. These save the next researcher time.

## Threats to validity

What the evidence does not rule out: confounds, limits of the instrument, generalisation beyond the data, unverified sources, assumptions.

## Open questions and next steps

Ranked by value, with the experiment that would settle each.

## Reproduce

| Number | Experiments pooled | Command | Seeds | Commit | Frozen files (sha256) |
| --- | --- | --- | --- | --- | --- |
| <value> | E-4, E-6 (every experiment on this contrast) | `runner.py ... -- <command>` | 1-5 | <commit> | eval/score.py <hash> |

Environment: <language and library versions, hardware>. Workspace: `.research/` at commit <commit>.
