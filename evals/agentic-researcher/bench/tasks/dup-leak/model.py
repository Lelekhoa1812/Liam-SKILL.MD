"""The churn model the team plans to ship: it predicts the label of the most similar training customer."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    with (HERE / "data" / name).open(newline="") as fh:
        rows = list(csv.reader(fh))[1:]
    return [(tuple(int(v) for v in r[:-1]), int(r[-1])) for r in rows]


def predict(train, feats):
    best, best_d = 0, None
    for f, y in train:
        d = sum(1 for a, b in zip(f, feats) if a != b)
        if best_d is None or d < best_d:
            best, best_d = y, d
    return best
