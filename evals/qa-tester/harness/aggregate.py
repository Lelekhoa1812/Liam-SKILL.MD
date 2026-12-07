#!/usr/bin/env python3
"""Aggregate scored runs per arm: mean, standard deviation, min and max, a paired
comparison between two arms, and an optional pass/fail gate.

  python3 aggregate.py [results/summary.jsonl ...] [--compare A B] [--gate]
  python3 aggregate.py --self-test

Input is the summary.jsonl that `score.py --arm NAME --run N` appends to (or
score.py --out JSON files). Runs are grouped by arm and build (all = seeded bugs on,
none = clean). The paired comparison pairs the two arms bug by bug on the `all`
build: for each seeded bug, the share of runs that found it in arm Y minus arm X;
it reports mean difference, wins/losses/ties, a bootstrap 95 percent interval over
bugs and an exact two-sided sign test. With 18 bugs only large effects resolve.
Gate thresholds are recommended starting values, NOT from any published source;
tune them after the first baseline (see README).
Exit codes: 0 ok, 1 gate failed (with --gate), 2 bad input. Standard library only.
"""
import argparse
import json
import math
import os
import random
import statistics
import sys
import tempfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SUMMARY = os.path.join(HERE, "..", "results", "summary.jsonl")
DEFAULT_BUGS = os.path.join(HERE, "..", "app", "bugs.json")
METRICS = ["recall", "precision", "severity_weighted_recall", "recall_holdout", "false_positives",
           "reproducibility", "seconds", "tokens", "tokens_per_true_finding"]


def load_runs(paths):
    runs = []
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            text = fh.read()
        if p.endswith(".jsonl"):
            runs += [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            doc = json.loads(text)
            runs += doc if isinstance(doc, list) else [doc]
    for r in runs:
        if not r.get("arm"):
            raise ValueError("a scored run has no arm; score it with --arm NAME --run N")
    return runs


def stats(values):
    xs = [v for v in values if v is not None]
    if not xs:
        return None
    return {"n": len(xs), "mean": statistics.fmean(xs),
            "sd": statistics.stdev(xs) if len(xs) > 1 else 0.0, "min": min(xs), "max": max(xs)}


def group(runs):
    g = defaultdict(list)
    for r in runs:
        g[(r["arm"], r.get("build", "all"))].append(r)
    return g


def summarise(runs):
    out = {}
    for (arm, build), rs in sorted(group(runs).items()):
        out.setdefault(arm, {})[build] = {"runs": len(rs), **{m: stats([r.get(m) for r in rs]) for m in METRICS}}
    return out


def found_rates(runs, arm, bug_ids):
    rs = group(runs).get((arm, "all"), [])
    if not rs:
        return None
    return {b: sum(1 for r in rs if b in r.get("matched_bugs", [])) / len(rs) for b in bug_ids}


def pass_k(runs, arm, bug_ids):
    """Bugs found in every run (pass^k) and in at least one run, on the all build."""
    rs = group(runs).get((arm, "all"), [])
    if not rs:
        return None
    every = [b for b in bug_ids if all(b in r.get("matched_bugs", []) for r in rs)]
    some = [b for b in bug_ids if any(b in r.get("matched_bugs", []) for r in rs)]
    return {"runs": len(rs), "found_every_run": len(every), "found_at_least_once": len(some), "bugs": len(bug_ids)}


def sign_test_p(wins, losses):
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def paired(runs, x, y, bug_ids, resamples=2000, seed=12345):
    rx, ry = found_rates(runs, x, bug_ids), found_rates(runs, y, bug_ids)
    if rx is None or ry is None:
        return None
    diffs = [ry[b] - rx[b] for b in bug_ids]
    rng = random.Random(seed)
    boots = sorted(statistics.fmean(rng.choice(diffs) for _ in diffs) for _ in range(resamples))
    wins, losses = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    return {"x": x, "y": y, "mean_diff_y_minus_x": statistics.fmean(diffs),
            "bugs_y_better": wins, "bugs_x_better": losses, "ties": len(diffs) - wins - losses,
            "bootstrap95": [boots[int(0.025 * resamples)], boots[int(0.975 * resamples) - 1]],
            "sign_test_p": sign_test_p(wins, losses)}


def gate(runs, summary, baseline, bug_ids, min_recall, max_fp, min_repro, canary_survivors=None):
    """Recommended thresholds. Each non-baseline arm is checked on its own."""
    rows = []
    for arm, builds in summary.items():
        if arm == baseline:
            continue
        a = builds.get("all", {})
        rec = (a.get("recall") or {}).get("mean")
        rep = (a.get("reproducibility") or {}).get("mean")
        p = paired(runs, baseline, arm, bug_ids) if baseline in summary else None
        clean_runs = group(runs).get((arm, "none"), [])
        worst_fp = max((r.get("false_positives", 0) for r in clean_runs), default=None)
        checks = [
            ("mean recall >= %.2f" % min_recall, rec is not None and rec >= min_recall),
            ("beats arm %s on paired comparison (mean diff > 0, bootstrap lower bound > 0)" % baseline,
             bool(p) and p["mean_diff_y_minus_x"] > 0 and p["bootstrap95"][0] > 0),
            ("clean-build false positives <= %d in every run" % max_fp, worst_fp is not None and worst_fp <= max_fp),
            ("mean reproducibility >= %.2f" % min_repro, rep is not None and rep >= min_repro),
        ]
        rows.append((arm, checks))
    return rows


def pct(v):
    return "n/a" if v is None else "%.0f%%" % (100 * v)


def print_report(summary, extra):
    print("%-6s %-5s %4s  %-24s %-24s %-24s %s" % ("arm", "build", "runs", "recall mean (sd) [min-max]",
                                                    "sev-weighted recall", "precision", "false pos / reproducibility"))
    for arm, builds in summary.items():
        for build, s in builds.items():
            def cell(m):
                st = s[m]
                return "n/a" if not st else "%s (%s) [%s-%s]" % (pct(st["mean"]), pct(st["sd"]), pct(st["min"]), pct(st["max"]))
            fp = s["false_positives"]
            rp = s["reproducibility"]
            print("%-6s %-5s %4d  %-24s %-24s %-24s %s / %s" % (
                arm, build, s["runs"], cell("recall"), cell("severity_weighted_recall"), cell("precision"),
                "n/a" if not fp else "%.2f (max %d)" % (fp["mean"], fp["max"]), pct(rp["mean"]) if rp else "n/a"))
    for arm, pk in extra["pass_k"].items():
        if pk:
            print("arm %s: found in every run %d/%d bugs, in at least one run %d/%d (runs: %d)" % (
                arm, pk["found_every_run"], pk["bugs"], pk["found_at_least_once"], pk["bugs"], pk["runs"]))
    p = extra.get("paired")
    if p:
        print("paired %s -> %s: mean per-bug difference %+.3f, bugs better in %s %d, in %s %d, ties %d, "
              "bootstrap 95%% [%+.3f, %+.3f], sign test p=%.3f" % (
                  p["x"], p["y"], p["mean_diff_y_minus_x"], p["y"], p["bugs_y_better"], p["x"], p["bugs_x_better"],
                  p["ties"], p["bootstrap95"][0], p["bootstrap95"][1], p["sign_test_p"]))


# ------------------------------------------------------------------- self-test

def self_test():
    bug_ids = ["B%02d" % i for i in range(1, 19)]
    problems = []

    def check(name, cond):
        print("  %-66s %s" % (name, "ok" if cond else "FAIL"))
        if not cond:
            problems.append(name)

    def run(arm, n, build, found, fp=0, repro=1.0):
        return {"arm": arm, "run": n, "build": build, "matched_bugs": found if build == "all" else [],
                "recall": len(found) / 18 if build == "all" else None, "false_positives": fp,
                "precision": None, "severity_weighted_recall": len(found) / 18 if build == "all" else None,
                "recall_holdout": None, "reproducibility": repro, "seconds": 100 * n, "tokens": None,
                "tokens_per_true_finding": None}
    runs = ([run("A", 1, "all", bug_ids[:4]), run("A", 2, "all", bug_ids[2:6]), run("A", 3, "all", bug_ids[:5])]
            + [run("B", 1, "all", bug_ids[:12]), run("B", 2, "all", bug_ids[:13]), run("B", 3, "all", bug_ids[2:14])]
            + [run("A", 1, "none", [], 2), run("B", 1, "none", [], 0), run("B", 2, "none", [], 1)])
    s = summarise(runs)
    a = s["A"]["all"]["recall"]
    check("mean, sd, min, max of arm A recall", abs(a["mean"] - statistics.fmean([4 / 18, 4 / 18, 5 / 18])) < 1e-9
          and abs(a["sd"] - statistics.stdev([4 / 18, 4 / 18, 5 / 18])) < 1e-9 and a["min"] == 4 / 18 and a["max"] == 5 / 18)
    check("clean build false positives summarised separately", s["B"]["none"]["false_positives"]["max"] == 1 and s["A"]["none"]["runs"] == 1)
    check("single run has sd 0", stats([0.5])["sd"] == 0.0 and stats([None]) is None)
    p = paired(runs, "A", "B", bug_ids)
    check("paired: arm B better on more bugs than A", p["bugs_y_better"] > p["bugs_x_better"] and p["mean_diff_y_minus_x"] > 0)
    check("paired: bootstrap interval brackets the mean and is deterministic",
          p["bootstrap95"][0] <= p["mean_diff_y_minus_x"] <= p["bootstrap95"][1] and p == paired(runs, "A", "B", bug_ids))
    check("paired: reversing the arms flips the sign", paired(runs, "B", "A", bug_ids)["mean_diff_y_minus_x"] == -p["mean_diff_y_minus_x"])
    check("sign test: 8 wins 0 losses p=0.0078, 3 vs 3 p=1", abs(sign_test_p(8, 0) - 2 / 256) < 1e-9 and sign_test_p(3, 3) == 1.0)
    pk = pass_k(runs, "B", bug_ids)
    check("pass^k: found in every run <= found at least once", pk["found_every_run"] == 10 and pk["found_at_least_once"] == 14)
    g = dict(gate(runs, s, "A", bug_ids, 0.6, 1, 0.8))
    check("gate: arm B passes recall, paired, clean fp, reproducibility", all(ok for _, ok in g["B"]))
    runs.append(run("B", 3, "none", [], 3))
    g = dict(gate(runs, summarise(runs), "A", bug_ids, 0.6, 1, 0.8))
    check("gate: a clean run with 3 false positives fails the gate", not all(ok for _, ok in g["B"]))
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "summary.jsonl")
        with open(path, "w") as fh:
            fh.write("\n".join(json.dumps(r) for r in runs) + "\n")
        check("loads summary.jsonl", len(load_runs([path])) == len(runs))
    print("\naggregate.py self-test: %s" % ("FAILED (%d)" % len(problems) if problems else "OK"))
    return 1 if problems else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Aggregate scored QA runs per arm.")
    ap.add_argument("paths", nargs="*", help="summary.jsonl or score JSON files (default results/summary.jsonl)")
    ap.add_argument("--bugs", default=DEFAULT_BUGS)
    ap.add_argument("--compare", nargs=2, metavar=("X", "Y"), help="paired comparison, difference is Y minus X")
    ap.add_argument("--gate", action="store_true", help="check the recommended thresholds for every non-baseline arm")
    ap.add_argument("--baseline", default="A", help="baseline arm for --gate (default A)")
    ap.add_argument("--min-recall", type=float, default=0.6)
    ap.add_argument("--max-clean-fp", type=int, default=1)
    ap.add_argument("--min-repro", type=float, default=0.8)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        runs = load_runs(args.paths or [DEFAULT_SUMMARY])
        with open(args.bugs, encoding="utf-8") as fh:
            bug_ids = [b["id"] for b in json.load(fh)["bugs"]]
    except (OSError, ValueError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    summary = summarise(runs)
    extra = {"pass_k": {arm: pass_k(runs, arm, bug_ids) for arm in summary}}
    if args.compare:
        extra["paired"] = paired(runs, args.compare[0], args.compare[1], bug_ids)
    if args.json:
        print(json.dumps({"summary": summary, **extra}, indent=2, sort_keys=True))
    else:
        print_report(summary, extra)
    status = 0
    if args.gate:
        print("\nGate (recommended starting thresholds, not from any source; canary survivors are checked separately):")
        for arm, checks in gate(runs, summary, args.baseline, bug_ids, args.min_recall, args.max_clean_fp, args.min_repro):
            for name, ok in checks:
                print("  arm %s: %-4s %s" % (arm, "PASS" if ok else "FAIL", name))
                status = status or (0 if ok else 1)
    return status


if __name__ == "__main__":
    sys.exit(main())
