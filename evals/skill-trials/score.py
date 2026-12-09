#!/usr/bin/env python3
"""Score with-skill versus without-skill trial answers against a keyword rubric.

Layout:
  specs/<skill>.json      {"skill", "task", "checks": [{"id", "desc", "any": [regex...], "none": [regex...]}]}
  runs/<skill>/<arm>-<n>.md   one answer per run; arm is "with" or "without"

A check passes when at least one "any" pattern matches (or "any" is empty) and no "none" pattern
matches. Patterns are case-insensitive and match across lines. The rubric measures whether the
answer states the behaviour the skill asks for, not whether the agent would later do it.

Usage: score.py [--runs DIR] [--specs DIR] [--json] [skill ...]
Exit status: 0 scored, 2 usage error (no spec or no runs).
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def check_passes(check, text):
    flags = re.IGNORECASE | re.DOTALL
    anys = check.get("any") or []
    if anys and not any(re.search(p, text, flags) for p in anys):
        return False
    return not any(re.search(p, text, flags) for p in check.get("none") or [])


def load_spec(path):
    spec = json.loads(path.read_text(encoding="utf-8"))
    ids = [c["id"] for c in spec["checks"]]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path.name}: duplicate check ids")
    for c in spec["checks"]:
        for p in (c.get("any") or []) + (c.get("none") or []):
            re.compile(p)
    return spec


def score_skill(spec, runs_dir):
    result = {"skill": spec["skill"], "checks": {c["id"]: {"with": [], "without": []} for c in spec["checks"]}, "runs": {"with": 0, "without": 0}}
    for path in sorted((runs_dir / spec["skill"]).glob("*.md")) if (runs_dir / spec["skill"]).is_dir() else []:
        arm = path.name.split("-", 1)[0]
        if arm not in ("with", "without"):
            continue
        text = path.read_text(encoding="utf-8")
        result["runs"][arm] += 1
        for c in spec["checks"]:
            result["checks"][c["id"]][arm].append(check_passes(c, text))
    return result


def rate(values):
    return sum(values) / len(values) if values else None


def summarise(result):
    totals = {}
    for arm in ("with", "without"):
        flat = [v for per in result["checks"].values() for v in per[arm]]
        totals[arm] = rate(flat)
    return totals


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skills", nargs="*")
    ap.add_argument("--runs", default=str(HERE / "runs"))
    ap.add_argument("--specs", default=str(HERE / "specs"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    specs_dir, runs_dir = Path(args.specs), Path(args.runs)
    paths = [specs_dir / f"{s}.json" for s in args.skills] if args.skills else sorted(specs_dir.glob("*.json"))
    if not paths or not all(p.exists() for p in paths):
        print("no spec found", file=sys.stderr)
        return 2
    results = []
    for p in paths:
        try:
            results.append(score_skill(load_spec(p), runs_dir))
        except (ValueError, KeyError, re.error, json.JSONDecodeError) as exc:
            print(f"bad spec {p.name}: {exc}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(results, indent=2))
        return 0
    for r in results:
        totals = summarise(r)
        fmt = lambda v: "n/a" if v is None else f"{v:.0%}"
        print(f"{r['skill']}: with {fmt(totals['with'])} ({r['runs']['with']} runs), without {fmt(totals['without'])} ({r['runs']['without']} runs)")
        for cid, per in r["checks"].items():
            w, wo = rate(per["with"]), rate(per["without"])
            print(f"  {cid:<22} with {fmt(w):>4}  without {fmt(wo):>4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
