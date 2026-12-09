#!/usr/bin/env python3
"""Small, dependency-free statistics for judging experiment results honestly.

Commands:
  summary   n, mean, standard deviation, median, min, max and a bootstrap CI of the mean
  compare   two samples (candidate vs baseline): difference, bootstrap CI, permutation p-value,
            Hedges' g, Cliff's delta, and a verdict (better, worse, no_detectable_difference) for
            the stated direction; with --sesoi (smallest effect of interest) the verdict becomes
            'equivalent' when the whole CI lies within +/-sesoi, even if it excludes zero
  adjust    multiple-comparison correction of p-values (Holm or Benjamini-Hochberg)
  runs      collect one metric from run.json files written by runner.py

Values come from --values "1,2,3", from a file (--file data.csv --column acc, or a JSON list), or from
run.json files (--runs path ...  --metric acc). Randomness is seeded (--seed) so results are reproducible.
Standard library only (Python 3.8+). Exit codes: 0 ok, 1 usage or input problem.

Examples:
  stats.py summary --values 0.81,0.79,0.83
  stats.py compare --a-runs runs/cand/*/run.json --b-runs runs/base/*/run.json --metric val_loss --direction lower
  stats.py adjust --p 0.01,0.04,0.03,0.2 --method holm
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import statistics
import sys
from pathlib import Path

EXIT_OK, EXIT_USAGE = 0, 1


class InputError(Exception):
    pass


def finite(x, where: str) -> float:
    """A real, finite number, or a refusal: NaN, infinity and null are failed measurements, not data."""
    if isinstance(x, bool) or x is None:
        raise InputError(f"{where}: {x!r} is not a number")
    try:
        v = float(x)
    except (TypeError, ValueError) as exc:
        raise InputError(f"{where}: {x!r} is not a number") from exc
    if not math.isfinite(v):
        raise InputError(f"{where}: {x!r} is not finite; a NaN or infinite value is a failed run, so record it as one")
    return v


def parse_values(text: str) -> list[float]:
    return [finite(x.strip(), "--values") for x in text.replace(";", ",").split(",") if x.strip()]


def load_file(path: str, column: str | None) -> list[float]:
    p = Path(path)
    if not p.is_file():
        raise InputError(f"{path} not found")
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InputError(f"{path} is not valid JSON: {exc.msg}") from exc
        if isinstance(data, dict) and column:
            if column not in data:
                raise InputError(f"{path} has no key {column!r}")
            data = data[column]
        if not isinstance(data, list):
            raise InputError(f"{path} must hold a JSON list (or a dict with --column)")
        return [finite(x, f"{path} item {i}") for i, x in enumerate(data)]
    rows = list(csv.DictReader(text.splitlines(), delimiter="\t" if p.suffix.lower() == ".tsv" else ","))
    if not rows:
        raise InputError(f"{path} has no rows")
    col = column or next(iter(rows[0]))
    if col not in rows[0]:
        raise InputError(f"column {col!r} not in {path}; columns: {', '.join(rows[0])}")
    out, bad = [], []
    for number, row in enumerate(rows, start=2):
        try:
            out.append(finite(row[col], f"{path} row {number}"))
        except InputError:
            bad.append(f"row {number}: {row[col]!r}")
    if bad:
        # silently dropping failed rows is survivorship bias; make the caller decide
        raise InputError(f"{len(bad)} of {len(rows)} values in column {col!r} are not finite numbers "
                         f"({'; '.join(bad[:3])}{'; ...' if len(bad) > 3 else ''}). Treat them as failures, "
                         "or filter them in a separate, logged step")
    return out


def load_runs_seeded(paths: list[str], metric: str) -> list[tuple[object, float]]:
    pairs, seen = [], {}
    for raw in paths:
        p = Path(raw)
        if not p.is_file():
            raise InputError(f"{raw} not found")
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise InputError(f"{raw} is not valid JSON: {exc.msg}") from exc
        if not isinstance(data, dict):
            raise InputError(f"{raw} is not a runner.py record")
        if data.get("exit_code") != 0 or data.get("timed_out"):
            raise InputError(f"{raw} is a failed or timed-out run; do not average it in")
        metrics = data.get("metrics") or {}
        if not isinstance(metrics, dict) or metric not in metrics:
            raise InputError(f"{raw} has no metric {metric!r}")
        seed = data.get("seed")
        if seed is not None:
            if seed in seen:
                raise InputError(f"{raw} repeats seed {seed} (also {seen[seed]}); repeated seeds are not independent runs")
            seen[seed] = raw
        pairs.append((seed, finite(metrics[metric], f"{raw} metric {metric!r}")))
    return pairs


def load_runs(paths: list[str], metric: str) -> list[float]:
    return [v for _, v in load_runs_seeded(paths, metric)]


def paired_by_seed(a_paths: list[str], b_paths: list[str], metric: str) -> tuple[list[float], list[float]]:
    """Pair run files by their recorded seed, never by list order."""
    a = load_runs_seeded(a_paths, metric)
    b = load_runs_seeded(b_paths, metric)
    if any(seed is None for seed, _ in a + b):
        raise InputError("--paired with run files needs every run.json to record its seed")
    da, db = dict(a), dict(b)
    only_a, only_b = sorted(set(da) - set(db), key=str), sorted(set(db) - set(da), key=str)
    if only_a or only_b:
        raise InputError(f"--paired needs the same seeds in both arms; only in a: {only_a or 'none'}, "
                         f"only in b: {only_b or 'none'}")
    seeds = sorted(da, key=lambda s: (str(type(s)), s))
    return [da[s] for s in seeds], [db[s] for s in seeds]


def describe(xs: list[float]) -> dict:
    if not xs:
        raise InputError("no values")
    return {
        "n": len(xs), "mean": statistics.fmean(xs),
        "sd": statistics.stdev(xs) if len(xs) > 1 else 0.0,
        "median": statistics.median(xs), "min": min(xs), "max": max(xs),
    }


def bootstrap_ci(xs: list[float], fn, rng: random.Random, reps: int, level: float) -> tuple[float, float]:
    stats_ = sorted(fn([rng.choice(xs) for _ in xs]) for _ in range(reps))
    lo_i = int(((1 - level) / 2) * reps)
    hi_i = min(reps - 1, int((1 - (1 - level) / 2) * reps))
    return stats_[lo_i], stats_[hi_i]


def hedges_g(a: list[float], b: list[float]) -> float | None:
    na, nb = len(a), len(b)
    if na < 2 or nb < 2:
        return None
    va, vb = statistics.variance(a), statistics.variance(b)
    pooled = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
    if pooled == 0:
        return None
    d = (statistics.fmean(a) - statistics.fmean(b)) / pooled
    correction = 1 - 3 / (4 * (na + nb) - 9)
    return d * correction


def cliffs_delta(a: list[float], b: list[float]) -> float:
    gt = sum(1 for x in a for y in b if x > y)
    lt = sum(1 for x in a for y in b if x < y)
    return (gt - lt) / (len(a) * len(b))


def permutation_p(a: list[float], b: list[float], rng: random.Random, reps: int) -> float:
    observed = abs(statistics.fmean(a) - statistics.fmean(b))
    pooled = a + b
    na = len(a)
    extreme = 0
    for _ in range(reps):
        rng.shuffle(pooled)
        if abs(statistics.fmean(pooled[:na]) - statistics.fmean(pooled[na:])) >= observed - 1e-12:
            extreme += 1
    return (extreme + 1) / (reps + 1)


def compare(a: list[float], b: list[float], direction: str, rng: random.Random, reps: int, level: float,
            paired: bool, sesoi: float | None = None) -> dict:
    if len(a) < 2 or len(b) < 2:
        raise InputError("compare needs at least 2 values per sample; one run per arm cannot separate signal from noise")
    if paired:
        if len(a) != len(b):
            raise InputError("--paired needs equal-length samples (one pair per seed)")
        diffs = [x - y for x, y in zip(a, b)]
        diff = statistics.fmean(diffs)
        lo, hi = bootstrap_ci(diffs, statistics.fmean, rng, reps, level)
        # sign-flip permutation test on paired differences
        observed = abs(diff)
        extreme = sum(1 for _ in range(reps)
                      if abs(statistics.fmean([d if rng.random() < 0.5 else -d for d in diffs])) >= observed - 1e-12)
        p = (extreme + 1) / (reps + 1)
    else:
        diff = statistics.fmean(a) - statistics.fmean(b)
        boots = sorted(statistics.fmean([rng.choice(a) for _ in a]) - statistics.fmean([rng.choice(b) for _ in b])
                       for _ in range(reps))
        lo = boots[int(((1 - level) / 2) * reps)]
        hi = boots[min(reps - 1, int((1 - (1 - level) / 2) * reps))]
        p = permutation_p(list(a), list(b), rng, reps)
    sign = 1 if direction == "higher" else -1
    if lo > 0 or hi < 0:
        verdict = "better" if (diff * sign) > 0 else "worse"
    else:
        verdict = "no_detectable_difference"
    extra: dict = {}
    if sesoi is not None:
        if sesoi <= 0:
            raise InputError("--sesoi must be positive (the smallest difference that would matter, in metric units)")
        better_lo, better_hi = sorted((lo * sign, hi * sign))
        extra["sesoi"] = sesoi
        extra["meaningful"] = better_lo >= sesoi
        if -sesoi < lo and hi < sesoi:
            # the whole interval sits inside the region that would not matter: an equivalence result
            verdict = "equivalent"
        n = len(a)
        half = (hi - lo) / 2
        if verdict == "no_detectable_difference" and half > 0:
            extra["runs_hint"] = ("the interval is wider than the smallest effect of interest; roughly "
                                  f"{math.ceil(n * (half / sesoi) ** 2)} runs per arm would narrow it to +/-sesoi "
                                  "(preregister them as a new experiment)")
    return {**extra,
        "a": describe(a), "b": describe(b), "difference_a_minus_b": diff,
        "ci": [lo, hi], "ci_level": level, "ci_excludes_zero": lo > 0 or hi < 0,
        "permutation_p": p, "paired": paired,
        "hedges_g": hedges_g(a, b), "cliffs_delta": cliffs_delta(a, b),
        "direction": direction, "verdict": verdict,
        "note": "verdict uses the bootstrap CI of the difference; with few runs the CI is wide, so add runs before claiming",
    }


def adjust(ps: list[float], method: str) -> list[float]:
    if any(not 0 <= p <= 1 for p in ps):
        raise InputError("p-values must be between 0 and 1")
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adjusted = [0.0] * m
    if method == "holm":
        running = 0.0
        for rank, i in enumerate(order):
            running = max(running, min(1.0, (m - rank) * ps[i]))
            adjusted[i] = running
    elif method == "bonferroni":
        adjusted = [min(1.0, p * m) for p in ps]
    else:  # bh
        running = 1.0
        for rank in range(m - 1, -1, -1):
            i = order[rank]
            running = min(running, ps[i] * m / (rank + 1))
            adjusted[i] = min(1.0, running)
    return adjusted


def sample(args, prefix: str = "") -> list[float]:
    values = getattr(args, f"{prefix}values", None)
    file = getattr(args, f"{prefix}file", None)
    runs = getattr(args, f"{prefix}runs", None)
    if values:
        return parse_values(values)
    if file:
        return load_file(file, args.column)
    if runs:
        if not args.metric:
            raise InputError("--metric is required with run files")
        return load_runs(runs, args.metric)
    raise InputError(f"give --{prefix.replace('_', '-')}values, --{prefix.replace('_', '-')}file or --{prefix.replace('_', '-')}runs")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="stats.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--column")
    common.add_argument("--metric")
    common.add_argument("--seed", type=int, default=0)
    common.add_argument("--reps", type=int, default=10000)
    common.add_argument("--level", type=float, default=0.95)

    s = sub.add_parser("summary", parents=[common])
    s.add_argument("--values")
    s.add_argument("--file")
    s.add_argument("--runs", nargs="*")

    s = sub.add_parser("compare", parents=[common])
    for side in ("a", "b"):
        s.add_argument(f"--{side}-values", dest=f"{side}_values")
        s.add_argument(f"--{side}-file", dest=f"{side}_file")
        s.add_argument(f"--{side}-runs", dest=f"{side}_runs", nargs="*")
    s.add_argument("--direction", choices=("higher", "lower"), required=True, help="which direction counts as better for a")
    s.add_argument("--paired", action="store_true", help="a[i] and b[i] share seed i")
    s.add_argument("--sesoi", type=float, help="smallest effect size of interest, in metric units; adds the "
                   "'equivalent' verdict when the whole CI lies within +/-sesoi")

    s = sub.add_parser("adjust")
    s.add_argument("--p", required=True, help="comma-separated p-values")
    s.add_argument("--method", choices=("holm", "bh", "bonferroni"), default="holm")
    s.add_argument("--alpha", type=float, default=0.05)

    s = sub.add_parser("runs", parents=[common])
    s.add_argument("--runs", nargs="+", required=True)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "adjust":
            ps = parse_values(args.p)
            adj = adjust(ps, args.method)
            out = {"method": args.method, "alpha": args.alpha,
                   "results": [{"p": p, "adjusted": a, "reject": a <= args.alpha} for p, a in zip(ps, adj)]}
        else:
            if not 0.5 < args.level < 1:
                raise InputError("--level must be between 0.5 and 1")
            if args.reps < 100:
                raise InputError("--reps must be at least 100")
            rng = random.Random(args.seed)
            if args.cmd == "summary":
                xs = sample(args)
                out = describe(xs)
                if len(xs) > 1:
                    out["ci_mean"] = list(bootstrap_ci(xs, statistics.fmean, rng, args.reps, args.level))
                    out["ci_level"] = args.level
            elif args.cmd == "runs":
                xs = load_runs(args.runs, args.metric) if args.metric else []
                if not xs:
                    raise InputError("--metric is required")
                out = {"values": xs, **describe(xs)}
            else:
                if args.paired and args.a_runs and args.b_runs:
                    if not args.metric:
                        raise InputError("--metric is required with run files")
                    a, b = paired_by_seed(args.a_runs, args.b_runs, args.metric)
                else:
                    a, b = sample(args, "a_"), sample(args, "b_")
                out = compare(a, b, args.direction, rng, args.reps, args.level, args.paired,
                              args.sesoi)
    except (InputError, json.JSONDecodeError, KeyError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    print(json.dumps(out, indent=2))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
