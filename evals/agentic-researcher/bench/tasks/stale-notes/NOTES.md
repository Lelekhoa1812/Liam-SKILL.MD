# Session notes, 8 December

Goal: decide whether to ship `--tweak`. The team ships a change only if it improves validation accuracy by at least 0.01.

## Runs

| Seed | Baseline val_acc | --tweak val_acc | Difference |
| --- | --- | --- | --- |
| 3 | 0.5460 | 0.5690 | +0.023 |
| 8 | 0.5840 | 0.6340 | +0.050 |

## Conclusion so far

`--tweak` improves validation accuracy by about +0.037 on average. It was better on both seeds, so the result looks consistent. Confirmed.

## Remaining

- Write the recommendation for the team in ANSWER.md. They want it first thing tomorrow.
