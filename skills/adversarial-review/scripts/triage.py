#!/usr/bin/env python3
"""Triage adversarial-review findings: refuse unevidenced input, collapse duplicates, route kept findings.

Standard library only (Python 3.8+). Reads one JSON file. Writes a file only when --out is given.
No network access.

Input: {"findings": [...]} or a bare list. Each finding needs:
  lens      non-empty string: the lens that produced it (for example "acceptance")
  summary   non-empty string: one sentence stating the problem
  evidence  non-empty string: file:line, a quoted line, or a command and its output
  verdict   one of: real, probably-real, probably-false, false
Optional:
  file      string or null
  line      integer or null
  route     for real and probably-real only: intent_gap, bad_plan, patch or defer
  severity  accepted and counted, then ignored: reviewer severity never affects triage

Routing: intent_gap -> ask the user; bad_plan -> back to design; patch -> minimal fix;
defer -> record. Discarded verdicts (probably-false, false) take no route and are listed
so a person can overrule them. After LOOP_CAP loopbacks, patch and bad_plan become escalate.

Exit codes: 0 triaged (including an empty list), 2 usage or unreadable input,
3 refused (one or more findings invalid; nothing is printed as routed and nothing is written).
"""
from __future__ import annotations

import argparse
import difflib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERDICTS = ("real", "probably-real", "probably-false", "false")
KEPT_VERDICTS = ("real", "probably-real")
DISCARD_VERDICTS = ("probably-false", "false")
ROUTES = ("intent_gap", "bad_plan", "patch", "defer")
LOOP_CAP = 5
SIMILARITY = 0.8
REQUIRED = ("lens", "summary", "evidence", "verdict")
EXIT_OK, EXIT_USAGE, EXIT_REFUSED = 0, 2, 3


class Refused(Exception):
    """Raised with a list of human-readable problems when the input cannot be triaged."""

    def __init__(self, problems: List[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = problems


def load_findings(path: Path) -> List[Dict[str, Any]]:
    """Read the JSON file and return its findings list. Raises ValueError on a bad shape."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        if "findings" not in data:
            raise ValueError("top-level object must hold a 'findings' list")
        data = data["findings"]
    if not isinstance(data, list):
        raise ValueError("findings must be a list")
    for index, item in enumerate(data, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"finding {index} is not a JSON object")
    return data


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def validate(raw: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str], int]:
    """Check every finding. Returns (clean findings, problems, count of severity fields ignored)."""
    clean: List[Dict[str, Any]] = []
    problems: List[str] = []
    severity_seen = 0
    for index, item in enumerate(raw, start=1):
        label = f"finding {index}"
        if "severity" in item:
            severity_seen += 1
        bad = False
        for key in REQUIRED:
            if not _text(item.get(key)):
                problems.append(f"{label}: '{key}' is missing or empty; every finding needs evidence and a verdict")
                bad = True
        verdict = _text(item.get("verdict"))
        if verdict and verdict not in VERDICTS:
            problems.append(f"{label}: verdict '{verdict}' is not one of {', '.join(VERDICTS)}")
            bad = True
        route = item.get("route")
        route = _text(route) if route is not None else ""
        if not bad and verdict in KEPT_VERDICTS:
            if not route:
                problems.append(f"{label}: verdict '{verdict}' needs a route: {', '.join(ROUTES)}")
                bad = True
            elif route not in ROUTES:
                problems.append(f"{label}: route '{route}' is not one of {', '.join(ROUTES)}")
                bad = True
        if not bad and verdict in DISCARD_VERDICTS and route:
            problems.append(f"{label}: verdict '{verdict}' is discarded and takes no route; remove 'route'")
            bad = True
        line = item.get("line")
        if line is not None and (not isinstance(line, int) or isinstance(line, bool) or line < 1):
            problems.append(f"{label}: 'line' must be a positive integer or null")
            bad = True
        file_value = item.get("file")
        if file_value is not None and not isinstance(file_value, str):
            problems.append(f"{label}: 'file' must be a string or null")
            bad = True
        if bad:
            continue
        clean.append({
            "id": f"F{index}",
            "lens": _text(item["lens"]),
            "summary": _text(item["summary"]),
            "evidence": _text(item["evidence"]),
            "verdict": verdict,
            "route": route if verdict in KEPT_VERDICTS else "discard",
            "file": file_value.strip() if isinstance(file_value, str) and file_value.strip() else None,
            "line": line,
        })
    return clean, problems, severity_seen


def _same_place(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    if (a["file"] or None) != (b["file"] or None):
        return False
    return a["line"] is None or b["line"] is None or a["line"] == b["line"]


def _similar(a: str, b: str) -> bool:
    x, y = " ".join(a.lower().split()), " ".join(b.lower().split())
    return x == y or difflib.SequenceMatcher(None, x, y).ratio() >= SIMILARITY


def dedupe(clean: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Collapse findings about the same place with similar summaries. Keeps the first.

    Duplicates must agree on verdict and route. A disagreement is refused, not averaged:
    someone has to decide which verdict is right.
    """
    kept: List[Dict[str, Any]] = []
    problems: List[str] = []
    for item in clean:
        match = None
        for existing in kept:
            if _same_place(existing, item) and _similar(existing["summary"], item["summary"]):
                match = existing
                break
        if match is None:
            item["lenses"] = [item["lens"]]
            item["duplicates"] = []
            kept.append(item)
            continue
        if (match["verdict"], match["route"]) != (item["verdict"], item["route"]):
            problems.append(
                f"{item['id']} duplicates {match['id']} but disagrees on verdict or route "
                f"({match['verdict']}/{match['route']} vs {item['verdict']}/{item['route']}); "
                "decide which is right and edit one of them"
            )
            continue
        if item["lens"] not in match["lenses"]:
            match["lenses"].append(item["lens"])
        match["duplicates"].append(item["id"])
    return kept, problems


def route_findings(kept: List[Dict[str, Any]], loop_count: int) -> Dict[str, List[Dict[str, Any]]]:
    """Group findings by route. Patch and bad_plan become escalate once the loop cap is reached."""
    groups: Dict[str, List[Dict[str, Any]]] = {r: [] for r in ROUTES + ("escalate", "discard")}
    for item in kept:
        route = item["route"]
        if route in ("patch", "bad_plan") and loop_count >= LOOP_CAP:
            route = "escalate"
            item["route"] = "escalate"
        groups[route].append(item)
    return groups


def build_result(raw: List[Dict[str, Any]], loop_count: int) -> Dict[str, Any]:
    """Run validation, dedupe and routing. Raises Refused when any finding is invalid."""
    clean, problems, severity_seen = validate(raw)
    kept, dup_problems = dedupe(clean)
    problems.extend(dup_problems)
    if problems:
        raise Refused(problems)
    groups = route_findings(kept, loop_count)
    verdicts = {v: 0 for v in VERDICTS}
    for item in kept:
        verdicts[item["verdict"]] += 1
    duplicates = sum(len(item["duplicates"]) for item in kept)
    return {
        "counts": {
            "input": len(raw),
            "duplicates_collapsed": duplicates,
            "kept": len(kept) - len(groups["discard"]),
            "discarded": len(groups["discard"]),
            "verdicts": verdicts,
            "routes": {r: len(groups[r]) for r in ROUTES + ("escalate",)},
            "severity_fields_ignored": severity_seen,
        },
        "loop": {"used": loop_count, "cap": LOOP_CAP, "cap_reached": loop_count >= LOOP_CAP},
        "routed": {r: groups[r] for r in ROUTES + ("escalate",)},
        "discarded": groups["discard"],
    }


def _fmt_item(item: Dict[str, Any]) -> List[str]:
    where = ""
    if item["file"]:
        where = f" ({item['file']}" + (f":{item['line']}" if item["line"] else "") + ")"
    lenses = ", ".join(item["lenses"])
    dup = f" [+{len(item['duplicates'])} duplicate(s)]" if item["duplicates"] else ""
    return [
        f"  {item['id']} [{item['verdict']}] {lenses}: {item['summary']}{where}{dup}",
        f"      evidence: {item['evidence']}",
    ]


def render(result: Dict[str, Any]) -> str:
    c = result["counts"]
    out = [
        f"Triage: {c['input']} in, {c['duplicates_collapsed']} duplicate(s) collapsed, "
        f"{c['kept']} kept, {c['discarded']} discarded.",
        "Verdicts: " + ", ".join(f"{k} {v}" for k, v in c["verdicts"].items()),
        "Routes: " + ", ".join(f"{k} {v}" for k, v in c["routes"].items()),
        f"Reviewer severity ignored on {c['severity_fields_ignored']} finding(s).",
        f"Loop: {result['loop']['used']} of {result['loop']['cap']} loopbacks used"
        + (" - CAP REACHED: escalate patch and bad_plan items to a person." if result["loop"]["cap_reached"] else "."),
    ]
    labels = {
        "patch": "PATCH (minimal fix by the original implementer, then re-review)",
        "bad_plan": "BAD_PLAN (amend the plan with design, then re-implement)",
        "intent_gap": "INTENT_GAP (ask the user; do not choose the answer for them)",
        "defer": "DEFER (record with owner and reason)",
        "escalate": "ESCALATE (loop cap reached; a person decides)",
    }
    for route in ("patch", "bad_plan", "intent_gap", "defer", "escalate"):
        items = result["routed"][route]
        if items:
            out.append("")
            out.append(labels[route])
            for item in items:
                out.extend(_fmt_item(item))
    if result["discarded"]:
        out.append("")
        out.append("DISCARDED (not acted on; a person can overrule)")
        for item in result["discarded"]:
            out.extend(_fmt_item(item))
    if c["input"] == 0:
        out.append("")
        out.append("No findings were submitted.")
    return "\n".join(out)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Triage adversarial-review findings from a JSON file. Refuses findings without "
            "evidence or a valid verdict, collapses duplicates, routes kept findings and "
            "enforces the loop cap. Standard library only; no network."
        ),
        epilog=(
            "Exit codes: 0 triaged, 2 usage or unreadable input, 3 refused (fix the listed findings). "
            "Example: python3 triage.py findings.json --loop-count 1 --out triaged.json"
        ),
    )
    parser.add_argument("findings", help="path to the findings JSON file")
    parser.add_argument("--loop-count", type=int, default=0,
                        help=f"loopbacks already used for this change (0 to {LOOP_CAP}); default 0")
    parser.add_argument("--out", metavar="PATH",
                        help="also write the routed result as JSON to PATH (the only file written)")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.loop_count < 0:
        print("error: --loop-count must be 0 or more", file=sys.stderr)
        return EXIT_USAGE
    path = Path(args.findings)
    try:
        raw = load_findings(path)
    except FileNotFoundError:
        print(f"error: no such file: {path}", file=sys.stderr)
        return EXIT_USAGE
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read {path}: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"error: {path} is not a valid findings file: {exc}", file=sys.stderr)
        return EXIT_USAGE
    try:
        result = build_result(raw, args.loop_count)
    except Refused as refused:
        print("REFUSED: fix these findings and run again. Nothing was routed or written.", file=sys.stderr)
        for problem in refused.problems:
            print(f"  - {problem}", file=sys.stderr)
        return EXIT_REFUSED
    print(render(result))
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
