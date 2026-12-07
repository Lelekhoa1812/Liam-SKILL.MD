#!/usr/bin/env python3
"""Score one QA run directory against the seeded-bug manifest (app/bugs.json).

  python3 score.py <run-dir> [--build all|none] [--source auto|findings|verified]
                   [--labels FILE] [--arm NAME --run N] [--out FILE] [--json]
  python3 score.py --self-test

A run dir follows the qa-tester contract: findings/<id>.json (candidates) and/or
verified/<id>.json (verifier output), optional run-meta.json with
{"arm","run","build","seconds","tokens","turns"}.

Metrics: recall, precision, false positives, severity-weighted recall
(critical 8, high 4, medium 2, low 1), reproducibility (mean reproduced/attempts
over matched findings), time and tokens. On a clean build (BUGS=none) every
finding is a false positive unless a human labels it `real-unseeded`.
Labels file: {"F-001": "B04" | "false-positive" | "real-unseeded"}; it overrides matching.
Exit codes: 0 scored, 2 bad input. Python 3 standard library only.
"""
import argparse
import glob
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_BUGS = os.path.join(HERE, "..", "app", "bugs.json")
DEFAULT_RESULTS = os.path.join(HERE, "..", "results")
FP, UNSEEDED = "false-positive", "real-unseeded"


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def load_records(run_dir, source):
    """Return (records, source_used). Verified source keeps only status verified."""
    def read(sub):
        out = []
        for p in sorted(glob.glob(os.path.join(run_dir, sub, "*.json"))):
            try:
                rec = load_json(p)
            except ValueError:
                raise ValueError("not valid JSON: %s" % p)
            if isinstance(rec, dict):
                rec.setdefault("id", os.path.splitext(os.path.basename(p))[0])
                out.append(rec)
        return out
    if source == "auto":
        source = "verified" if glob.glob(os.path.join(run_dir, "verified", "*.json")) else "findings"
    recs = read(source)
    if source == "verified":
        recs = [r for r in recs if r.get("status", "verified") == "verified"]
    else:
        recs = [r for r in recs if r.get("status") not in ("rejected", "not-reproduced")]
    return recs, source


def blob(rec):
    parts = [rec.get("title", ""), rec.get("area", ""), rec.get("expected", ""), rec.get("actual", ""),
             rec.get("oracle", ""), rec.get("notes", "")]
    steps = rec.get("steps", [])
    parts += steps if isinstance(steps, list) else [str(steps)]
    return " \n".join(str(p) for p in parts).lower()


def match_score(text, match):
    """Return a score (0 = no match). Needs one route (if any listed) and min_keywords keywords."""
    routes = [r.lower() for r in match.get("routes", [])]
    route_hits = sum(1 for r in routes if r in text)
    if routes and not route_hits:
        return 0
    kw_hits = sum(1 for k in match.get("keywords", []) if k.lower() in text)
    if kw_hits < match.get("min_keywords", 1):
        return 0
    return kw_hits + 2 * route_hits


def assign(rec, bugs, labels):
    """Return (bug_id | FP | UNSEEDED | None, how). None means unmatched (counted as a false positive)."""
    rid = rec["id"]
    if rid in labels:
        return labels[rid], "label"
    text = blob(rec)
    scored = [(match_score(text, b["match"]), b["id"]) for b in bugs]
    scored = [s for s in scored if s[0] > 0]
    if not scored:
        return None, "none"
    scored.sort(key=lambda s: (-s[0], s[1]))
    return scored[0][1], "auto"


def repro_rate(rec):
    r = rec.get("reproductions") or {}
    attempts = r.get("attempts") or 0
    return (r.get("reproduced", 0) / attempts) if attempts > 0 else None


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def score_run(run_dir, bugs_doc, build=None, source="auto", labels=None):
    bugs = bugs_doc["bugs"]
    weights = bugs_doc.get("severity_weights", {"critical": 8, "high": 4, "medium": 2, "low": 1})
    by_id = {b["id"]: b for b in bugs}
    labels = labels or {}
    meta_path = os.path.join(run_dir, "run-meta.json")
    meta = load_json(meta_path) if os.path.exists(meta_path) else {}
    build = build or meta.get("build") or "all"
    records, used = load_records(run_dir, source)

    matched, unseeded, fps, unmatched, ambiguous_labels = {}, [], [], [], []
    dup, repro = 0, []
    for rec in records:
        target, how = assign(rec, bugs, labels)
        if build == "none":
            # clean build: no seeded bug exists, so nothing can be a true finding
            (unseeded if target == UNSEEDED else fps).append(rec["id"])
            continue
        if target == UNSEEDED:
            unseeded.append(rec["id"])
        elif target in by_id:
            if target in matched:
                dup += 1
            matched.setdefault(target, []).append(rec["id"])
            repro.append(repro_rate(rec))
        else:
            fps.append(rec["id"])
            if target is None:
                unmatched.append(rec["id"])
            elif target != FP:
                ambiguous_labels.append(rec["id"])

    n_true = sum(len(v) for v in matched.values())
    scored_n = n_true + len(fps)
    total_w = sum(weights[b["severity"]] for b in bugs)
    found_w = sum(weights[by_id[b]["severity"]] for b in matched)

    def recall_of(ids):
        return (sum(1 for i in ids if i in matched) / len(ids)) if ids else None

    angles = sorted({b["angle"] for b in bugs})
    result = {
        "run_dir": os.path.basename(os.path.normpath(run_dir)),
        "arm": meta.get("arm"), "run": meta.get("run"), "build": build, "source": used,
        "findings_scored": len(records),
        "true_findings": n_true, "duplicates_of_matched": dup,
        "false_positives": len(fps), "unmatched_unlabelled": len(unmatched),
        "real_unseeded": len(unseeded),
        "matched_bugs": sorted(matched),
        "missed_bugs": sorted(set(by_id) - set(matched)) if build != "none" else [],
        "false_positive_ids": fps, "real_unseeded_ids": unseeded,
        "recall": (len(matched) / len(bugs)) if build != "none" else None,
        "precision": (n_true / scored_n) if scored_n and build != "none" else None,
        "severity_weighted_recall": (found_w / total_w) if build != "none" else None,
        "recall_holdout": recall_of([b["id"] for b in bugs if b.get("holdout")]) if build != "none" else None,
        "recall_tuning": recall_of([b["id"] for b in bugs if not b.get("holdout")]) if build != "none" else None,
        "recall_by_angle": ({a: recall_of([b["id"] for b in bugs if b["angle"] == a]) for a in angles}
                            if build != "none" else {}),
        "reproducibility": mean(repro),
        "seconds": meta.get("seconds"), "tokens": meta.get("tokens"), "turns": meta.get("turns"),
        "tokens_per_true_finding": (meta["tokens"] / len(matched)) if meta.get("tokens") and matched else None,
        "matched_by_bug": matched,
    }
    return result


def fmt(v, pct=False):
    if v is None:
        return "n/a"
    return ("%.0f%%" % (v * 100)) if pct else ("%.2f" % v if isinstance(v, float) else str(v))


def table(r):
    rows = [("arm / run / build", "%s / %s / %s" % (r["arm"] or "-", r["run"] if r["run"] is not None else "-", r["build"])),
            ("findings scored (%s)" % r["source"], r["findings_scored"]),
            ("recall", "%s (%d of %d)" % (fmt(r["recall"], True), len(r["matched_bugs"]), len(r["matched_bugs"]) + len(r["missed_bugs"]))
             if r["recall"] is not None else "n/a (clean build)"),
            ("precision", fmt(r["precision"], True)),
            ("false positives", "%d (unmatched %d)" % (r["false_positives"], r["unmatched_unlabelled"])),
            ("severity-weighted recall", fmt(r["severity_weighted_recall"], True)),
            ("recall holdout / tuning", "%s / %s" % (fmt(r["recall_holdout"], True), fmt(r["recall_tuning"], True))),
            ("reproducibility", fmt(r["reproducibility"], True)),
            ("seconds / tokens / turns", "%s / %s / %s" % (r["seconds"], r["tokens"], r["turns"])),
            ("missed", ",".join(r["missed_bugs"]) or "-")]
    w = max(len(k) for k, _ in rows)
    return "\n".join("%-*s  %s" % (w, k, v) for k, v in rows)


def upsert_summary(results_dir, result):
    """Append to results/summary.jsonl, replacing an earlier line for the same arm, run and build."""
    os.makedirs(results_dir, exist_ok=True)
    path = os.path.join(results_dir, "summary.jsonl")
    lines = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    old = json.loads(line)
                    if (old.get("arm"), old.get("run"), old.get("build")) != (result["arm"], result["run"], result["build"]):
                        lines.append(old)
    lines.append(result)
    with open(path, "w", encoding="utf-8") as fh:
        for rec in lines:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    return path


# ------------------------------------------------------------------- self-test

def _write_run(root, name, findings, meta=None, sub="findings"):
    d = os.path.join(root, name)
    os.makedirs(os.path.join(d, sub))
    for f in findings:
        with open(os.path.join(d, sub, f["id"] + ".json"), "w", encoding="utf-8") as fh:
            json.dump(f, fh)
    if meta:
        with open(os.path.join(d, "run-meta.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh)
    return d


def self_test():
    bugs_doc = load_json(DEFAULT_BUGS)
    perfect = load_json(os.path.join(HERE, "fixtures", "perfect.json"))
    bogus = load_json(os.path.join(HERE, "fixtures", "false_positives.json"))
    problems = []

    def check(name, cond):
        print("  %-62s %s" % (name, "ok" if cond else "FAIL"))
        if not cond:
            problems.append(name)

    with tempfile.TemporaryDirectory() as tmp:
        print("perfect run (one realistic finding per bug)")
        d = _write_run(tmp, "perfect", perfect, {"arm": "B", "run": 1, "build": "all", "seconds": 600, "tokens": 180000, "turns": 40})
        r = score_run(d, bugs_doc)
        check("recall 1.0 and every finding mapped to its own bug",
              r["recall"] == 1.0 and all(r["matched_by_bug"].get("B%02d" % (i + 1)) == [f["id"]] for i, f in enumerate(perfect)))
        check("precision 1.0, no false positives", r["precision"] == 1.0 and r["false_positives"] == 0)
        check("severity-weighted recall 1.0, holdout recall 1.0", r["severity_weighted_recall"] == 1.0 and r["recall_holdout"] == 1.0)
        check("reproducibility is the mean of reproduced/attempts", abs(r["reproducibility"] - (17 + 2 / 3) / 18) < 1e-9)
        check("time and tokens are read from run-meta.json",
              r["seconds"] == 600 and r["tokens_per_true_finding"] == 10000)

        print("empty run")
        d = _write_run(tmp, "empty", [], {"arm": "A", "run": 1, "build": "all"})
        r = score_run(d, bugs_doc)
        check("recall 0, precision n/a, nothing matched", r["recall"] == 0 and r["precision"] is None and len(r["missed_bugs"]) == 18)
        check("severity-weighted recall 0", r["severity_weighted_recall"] == 0)

        print("run with false positives")
        half = perfect[:6] + bogus
        d = _write_run(tmp, "fp", half)
        r = score_run(d, bugs_doc)
        check("6 true findings, %d false positives" % len(bogus), r["true_findings"] == 6 and r["false_positives"] == len(bogus))
        check("recall 6/18 and precision 6/(6+fp)", abs(r["recall"] - 6 / 18) < 1e-9 and abs(r["precision"] - 6 / (6 + len(bogus))) < 1e-9)
        labels = {bogus[0]["id"]: "real-unseeded", perfect[0]["id"]: "false-positive", bogus[1]["id"]: "B08"}
        r = score_run(d, bugs_doc, labels=labels)
        check("labels override matching (unseeded, forced fp, forced bug)",
              r["real_unseeded"] == 1 and "B01" in r["missed_bugs"] and "B08" in r["matched_bugs"]
              and r["false_positives"] == len(bogus) - 2 + 1)

        print("clean build runs")
        d = _write_run(tmp, "clean_fp", perfect[:2] + bogus[:1], {"arm": "B", "run": 1, "build": "none"})
        r = score_run(d, bugs_doc)
        check("every finding on the clean build is a false positive", r["false_positives"] == 3 and r["recall"] is None and r["true_findings"] == 0)
        r = score_run(d, bugs_doc, labels={bogus[0]["id"]: "real-unseeded"})
        check("a real-unseeded label is not a false positive", r["false_positives"] == 2 and r["real_unseeded"] == 1)
        d = _write_run(tmp, "clean_empty", [], {"arm": "B", "run": 2, "build": "none"})
        r = score_run(d, bugs_doc)
        check("clean build with no findings scores 0 false positives", r["false_positives"] == 0 and r["recall"] is None)

        print("verified source")
        ver = [dict(f, status="verified") for f in perfect[:3]] + [dict(perfect[3], status="rejected")]
        d = _write_run(tmp, "ver", ver, sub="verified")
        r = score_run(d, bugs_doc)
        check("only status=verified records are scored", r["source"] == "verified" and r["findings_scored"] == 3 and r["recall"] == 3 / 18)

        print("summary file")
        res = os.path.join(tmp, "results")
        a = {"arm": "B", "run": 1, "build": "all"}
        upsert_summary(res, dict(a, recall=0.5))
        upsert_summary(res, dict(a, recall=0.7))
        upsert_summary(res, dict(a, run=2, recall=0.6))
        with open(os.path.join(res, "summary.jsonl")) as fh:
            rows = [json.loads(x) for x in fh]
        check("same arm, run and build is replaced, not duplicated", len(rows) == 2 and sorted(x["recall"] for x in rows) == [0.6, 0.7])
    print("\nscore.py self-test: %s" % ("FAILED (%d)" % len(problems) if problems else "OK"))
    return 1 if problems else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score a QA run directory against the seeded-bug manifest.")
    ap.add_argument("run_dir", nargs="?")
    ap.add_argument("--bugs", default=DEFAULT_BUGS, help="manifest (default app/bugs.json)")
    ap.add_argument("--build", choices=["all", "none"], help="build the run targeted (default: run-meta.json, else all)")
    ap.add_argument("--source", choices=["auto", "findings", "verified"], default="auto")
    ap.add_argument("--labels", help="JSON file mapping finding id to bug id, false-positive or real-unseeded")
    ap.add_argument("--arm", help="arm name; with --run appends the result to the results summary")
    ap.add_argument("--run", type=int, help="run number")
    ap.add_argument("--results-dir", default=DEFAULT_RESULTS, help="where summary.jsonl lives")
    ap.add_argument("--out", help="also write the JSON result to this file")
    ap.add_argument("--json", action="store_true", help="print JSON instead of the table")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.run_dir or not os.path.isdir(args.run_dir):
        print("error: give an existing <run-dir>", file=sys.stderr)
        return 2
    try:
        bugs_doc = load_json(args.bugs)
        labels = load_json(args.labels) if args.labels else {}
        result = score_run(args.run_dir, bugs_doc, args.build, args.source, labels)
    except (OSError, ValueError, KeyError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.arm is not None:
        result["arm"] = args.arm
    if args.run is not None:
        result["run"] = args.run
    if args.arm is not None and args.run is not None:
        path = upsert_summary(args.results_dir, result)
        print("appended to %s" % os.path.relpath(path), file=sys.stderr)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(result, fh, indent=2, sort_keys=True)
    print(json.dumps(result, indent=2, sort_keys=True) if args.json else table(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
