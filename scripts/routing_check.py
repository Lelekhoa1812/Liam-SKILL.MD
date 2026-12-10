#!/usr/bin/env python3
"""Routing gate: do plain requests still reach the skill meant for them?

Every `evals/<skill>/trigger-queries.json` holds requests that should load the skill
and near misses that should go elsewhere. This script ranks each request with the
library's own finder (`skills/find-skill/scripts/find_skill.py`) and checks three things:

1. Reach. A request that should load skill A has A in the finder's top three. Misses
   that were already known are listed in `evals/routing/known-misses.json`; a new miss
   fails, so a description edit cannot quietly break routing (a ratchet).
2. Near misses. A request that should NOT load skill A does not rank A first, unless
   that case is in the known list.
3. Disambiguation. When one of A's near misses names skill B as the right owner, at
   least one of the two descriptions names the other, so an agent reading them can tell
   which to load. Pairs where B merely outranks A on wording are listed with --json as
   `lexical_competitors` for review, but do not fail: shared words alone are not a
   real confusion.

The finder is a lexical ranker, not the agent's own judgement, so this is a regression
guard on descriptions, not a measure of real routing accuracy.

Usage:
  python3 scripts/routing_check.py              report and exit 1 on a new miss or an unnamed pair
  python3 scripts/routing_check.py --json       machine-readable report
  python3 scripts/routing_check.py --update     rewrite known-misses.json to the current misses
  python3 scripts/routing_check.py --top 3      the rank a request must reach (default 3)

Exit codes: 0 ok, 1 a check failed, 2 usage or input error. Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
KNOWN = EVALS / "routing" / "known-misses.json"
sys.path.insert(0, str(ROOT / "skills" / "find-skill" / "scripts"))
import find_skill  # noqa: E402


def case_id(skill: str, prompt: str) -> str:
    """Stable id for one case: the skill and a short hash of the prompt."""
    return f"{skill}:{hashlib.sha256(prompt.strip().encode('utf-8')).hexdigest()[:10]}"


def load_cases(path: Path) -> list[dict]:
    """Normalise the fixture shapes used in this repository into one list of cases."""
    skill = path.parent.name
    data = json.loads(path.read_text(encoding="utf-8"))
    out: list[dict] = []

    def add(prompt, positive: bool, expected: str = "") -> None:
        if isinstance(prompt, dict):
            expected = prompt.get("expected", prompt.get("why", expected)) or ""
            prompt = prompt.get("prompt", prompt.get("query", ""))
        if isinstance(prompt, str) and prompt.strip():
            out.append({"skill": skill, "prompt": prompt, "positive": positive, "expected": expected})

    if isinstance(data, list):
        for item in data:
            add(item.get("prompt", ""), bool(item.get("should_trigger")), item.get("why", ""))
    elif isinstance(data, dict) and "queries" in data:
        for item in data["queries"]:
            add(item.get("query", ""), bool(item.get("should_trigger")), item.get("expected", ""))
    elif isinstance(data, dict):
        for item in data.get("should_trigger", []):
            add(item, True)
        for item in data.get("should_not_trigger", data.get("should_not", [])):
            add(item, False)
    else:
        raise ValueError(f"{path}: unrecognised fixture shape")
    return out


def all_cases() -> list[dict]:
    cases: list[dict] = []
    for path in sorted(EVALS.glob("*/trigger-queries.json")):
        if (ROOT / "skills" / path.parent.name / "SKILL.md").exists():
            cases.extend(load_cases(path))
    return cases


def names_each_other(a: str, b: str, descriptions: dict[str, str]) -> bool:
    return b in descriptions.get(a, "") or a in descriptions.get(b, "")


def analyse(top: int = 3) -> dict:
    skills = find_skill.load()
    descriptions = {name: meta["description"] for name, meta in skills.items()}
    cases = all_cases()
    positives = [c for c in cases if c["positive"]]
    negatives = [c for c in cases if not c["positive"]]
    misses, near_miss_hits, pairs, outranked = [], [], {}, {}

    for case in positives:
        ranked = [r["name"] for r in find_skill.rank(case["prompt"], skills, top)]
        case["ranked"] = ranked
        if case["skill"] not in ranked:
            misses.append(case_id(case["skill"], case["prompt"]))
        for other in ranked:
            if other == case["skill"]:
                break
            outranked.setdefault(tuple(sorted((case["skill"], other))), "outranks on " + case_id(case["skill"], case["prompt"]))

    for case in negatives:
        ranked = [r["name"] for r in find_skill.rank(case["prompt"], skills, top)]
        if ranked and ranked[0] == case["skill"]:
            near_miss_hits.append(case_id(case["skill"], case["prompt"]))
        for other in descriptions:
            if other in (case["skill"], find_skill.SELF) or not _word_in(other, case["expected"]):
                continue
            pairs.setdefault(tuple(sorted((case["skill"], other))), "near miss names it on " + case_id(case["skill"], case["prompt"]))

    unnamed = [
        {"pair": list(pair), "why": why}
        for pair, why in sorted(pairs.items())
        if not names_each_other(pair[0], pair[1], descriptions)
    ]

    top1 = sum(1 for c in positives if c["ranked"] and c["ranked"][0] == c["skill"])
    return {
        "skills_with_fixtures": len({c["skill"] for c in cases}),
        "positives": len(positives),
        "negatives": len(negatives),
        "top1": top1,
        "topk": len(positives) - len(misses),
        "k": top,
        "misses": sorted(misses),
        "near_miss_hits": sorted(near_miss_hits),
        "unnamed_pairs": unnamed,
        "lexical_competitors": [
            {"pair": list(pair), "why": why}
            for pair, why in sorted(outranked.items())
            if pair not in pairs and not names_each_other(pair[0], pair[1], descriptions)
        ],
    }


def _word_in(name: str, text: str) -> bool:
    """A skill name counts as mentioned only as a whole hyphenated token."""
    return re.search(rf"(?<![a-z0-9-]){re.escape(name)}(?![a-z0-9-])", text) is not None


def load_known() -> dict:
    if not KNOWN.exists():
        return {"misses": [], "near_miss_hits": []}
    data = json.loads(KNOWN.read_text(encoding="utf-8"))
    return {"misses": list(data.get("misses", [])), "near_miss_hits": list(data.get("near_miss_hits", []))}


def compare(report: dict, known: dict) -> dict:
    return {
        "new_misses": sorted(set(report["misses"]) - set(known["misses"])),
        "fixed_misses": sorted(set(known["misses"]) - set(report["misses"])),
        "new_near_miss_hits": sorted(set(report["near_miss_hits"]) - set(known["near_miss_hits"])),
        "fixed_near_miss_hits": sorted(set(known["near_miss_hits"]) - set(report["near_miss_hits"])),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check that trigger requests still reach their skill.")
    parser.add_argument("--top", type=int, default=3, help="rank a request must reach (default 3)")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--update", action="store_true", help="record the current misses as known")
    args = parser.parse_args(argv)
    if args.top < 1:
        parser.error("--top must be at least 1")
    try:
        report = analyse(args.top)
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.update:
        KNOWN.parent.mkdir(parents=True, exist_ok=True)
        KNOWN.write_text(json.dumps({
            "note": "Requests the finder does not yet route to their skill. Shrink this list; never grow it to make a failing check pass without saying why in the commit.",
            "misses": report["misses"],
            "near_miss_hits": report["near_miss_hits"],
        }, indent=2) + "\n", encoding="utf-8")
    delta = compare(report, load_known())
    failed = bool(delta["new_misses"] or delta["new_near_miss_hits"] or report["unnamed_pairs"])
    if args.json:
        print(json.dumps({**report, **delta, "ok": not failed}, indent=2))
        return 1 if failed else 0
    p = report["positives"]
    print(f"{report['skills_with_fixtures']} skills with fixtures, {p} requests, {report['negatives']} near misses")
    print(f"top-1 {report['top1']}/{p} ({report['top1'] / max(p, 1):.0%}), top-{args.top} {report['topk']}/{p} ({report['topk'] / max(p, 1):.0%})")
    print(f"known misses {len(report['misses'])}, near misses ranked first {len(report['near_miss_hits'])}")
    for cid in delta["new_misses"]:
        print(f"FAIL  new miss: {cid} no longer reaches its skill in the top {args.top}")
    for cid in delta["new_near_miss_hits"]:
        print(f"FAIL  near miss ranked first: {cid}")
    for item in report["unnamed_pairs"]:
        a, b = item["pair"]
        print(f"FAIL  {a} and {b} compete ({item['why']}) but neither description names the other")
    for cid in delta["fixed_misses"] + delta["fixed_near_miss_hits"]:
        print(f"NOTE  {cid} now routes correctly; run with --update to shrink the known list")
    print("routing check " + ("failed" if failed else "passed"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
