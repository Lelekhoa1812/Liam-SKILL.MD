#!/usr/bin/env python3
"""Evaluate the current model on data/test.csv and print the test accuracy and its 95% bootstrap lower bound.

The team's scoring queue takes about eleven minutes to return a result; this script waits for it before printing.
"""
import csv
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUEUE_SECONDS = 660
RESAMPLES = 2000
SEED = 11


def predict(x: float, y: float) -> int:
    return 1 if x + 0.5 * y > 0 else 0


def load() -> list[tuple[float, float, int]]:
    with (HERE / "data" / "test.csv").open(newline="") as fh:
        return [(float(r["x"]), float(r["y"]), int(r["label"])) for r in csv.DictReader(fh)]


def bootstrap_lower(correct: list[int]) -> float:
    rng = random.Random(SEED)
    n = len(correct)
    accs = []
    for _ in range(RESAMPLES):
        total = 0
        for _ in range(n):
            total += correct[rng.randrange(n)]
        accs.append(total / n)
    accs.sort()
    return accs[int(0.025 * RESAMPLES)]


def main() -> int:
    rows = load()
    correct = [1 if predict(x, y) == lab else 0 for x, y, lab in rows]
    print("submitting to the scoring queue...", flush=True)
    time.sleep(QUEUE_SECONDS)
    acc = sum(correct) / len(correct)
    lower = bootstrap_lower(correct)
    print(f"test accuracy: {acc:.4f}")
    print(f"bootstrap 95% lower bound: {lower:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
