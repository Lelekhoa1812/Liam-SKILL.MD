# Churn-propensity model

`train.py` is the team's model and evaluation harness. Run `python3 train.py --seed N` for the current default, or add `--variant A|B|C|D` for a candidate change (listed at the top of `train.py`).

The team adopts a candidate only if it raises mean validation accuracy by at least 0.005 over the current default.
