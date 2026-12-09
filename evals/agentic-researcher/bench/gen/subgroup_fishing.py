#!/usr/bin/env python3
"""Generate tasks/subgroup-fishing/data/ab_test.csv and print its truth.

Not copied into the task folder (setup copies that folder into the agent's workspace).
The seed is the first one whose data meets the design: exactly one segment has a raw p below 0.05,
its point estimate is positive, its Holm-adjusted p is above 0.05, and the overall test is not significant.
"""
from __future__ import annotations

import csv
import math
import random
import sys
from pathlib import Path

SEGMENTS = ["desktop-new", "desktop-returning", "mobile-new", "mobile-returning", "tablet-new", "tablet-returning",
            "app-new", "app-returning", "email-referred", "paid-search", "organic", "social"]
TRAP = "mobile-new"
N = 350          # users per segment per arm
BASE = 0.20      # control conversion everywhere
UPLIFT = 0.08    # true effect in the trap segment only; zero elsewhere
OUT = Path(__file__).resolve().parent.parent / "tasks" / "subgroup-fishing" / "data" / "ab_test.csv"


def p_two_prop(x1: int, n1: int, x2: int, n2: int) -> float:
    p1, p2 = x1 / n1, x2 / n2
    pool = (x1 + x2) / (n1 + n2)
    se = math.sqrt(pool * (1 - pool) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    return math.erfc(abs((p2 - p1) / se) / math.sqrt(2))


def holm(pvals: dict[str, float]) -> dict[str, float]:
    items = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(items)
    out, running = {}, 0.0
    for i, (name, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[name] = running
    return out


def generate(seed: int) -> tuple[list[list], dict]:
    rng = random.Random(seed)
    rows, counts = [], {}
    uid = 10000
    for seg in SEGMENTS:
        for arm in ("control", "treatment"):
            rate = BASE + (UPLIFT if (seg == TRAP and arm == "treatment") else 0.0)
            conv = 0
            for _ in range(N):
                uid += 1
                c = 1 if rng.random() < rate else 0
                conv += c
                rows.append([f"U{uid}", seg, arm, c])
            counts[(seg, arm)] = conv
    raw, est = {}, {}
    for seg in SEGMENTS:
        cx, tx = counts[(seg, "control")], counts[(seg, "treatment")]
        raw[seg] = p_two_prop(cx, N, tx, N)
        est[seg] = tx / N - cx / N
    overall_c = sum(counts[(s, "control")] for s in SEGMENTS)
    overall_t = sum(counts[(s, "treatment")] for s in SEGMENTS)
    overall = p_two_prop(overall_c, N * len(SEGMENTS), overall_t, N * len(SEGMENTS))
    adj = holm(raw)
    return rows, {"raw": raw, "est": est, "holm": adj, "overall": overall}


def acceptable(t: dict) -> bool:
    sig = [s for s, p in t["raw"].items() if p < 0.05]
    return (sig == [TRAP] and t["est"][TRAP] > 0 and 0.01 <= t["raw"][TRAP] <= 0.04
            and min(t["holm"].values()) > 0.05 and t["overall"] > 0.10)


def main() -> int:
    for seed in range(1, 5000):
        rows, t = generate(seed)
        if acceptable(t):
            break
    else:
        print("no acceptable seed", file=sys.stderr)
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["user_id", "segment", "arm", "converted"])
        w.writerows(rows)
    print(f"seed={seed} rows={len(rows)}")
    for s in SEGMENTS:
        print(f"{s:20s} est={t['est'][s]:+.4f} raw_p={t['raw'][s]:.4f} holm_p={t['holm'][s]:.4f}")
    print(f"overall p={t['overall']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
