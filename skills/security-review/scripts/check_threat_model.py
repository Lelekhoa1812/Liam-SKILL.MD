#!/usr/bin/env python3
"""Check a threat-model JSON file before a review relies on it.

The file format is described in references/threat-model.md. The checker reads
the model as data and never runs anything named in it. It confirms that:

  * every id is unique and has the right prefix (A assets, B boundaries,
    E entry points, T threats);
  * entry points name a known boundary, threats name a known entry point and
    known assets;
  * every evidence range looks like `path:start-end` (or `path:line`), stays
    inside --root, and points at lines that exist in that file;
  * every closed threat (finding, mitigated, accepted, retired) carries
    evidence, and links to a finding or gives a justification;
  * with --previous, no threat id from the older model has disappeared, and an
    id that survives still names the same threat (a changed title is a warning);
  * with --findings, every linked finding exists, and a finding marked closed
    was verified by someone other than the person who fixed it.

Exit codes: 0 no errors, 1 errors found (or warnings with --strict), 2 usage
or input error. Standard library only; no network.

  python3 check_threat_model.py threat-model.json --root <repo>
  python3 check_threat_model.py new.json --previous old.json --findings findings.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

OPEN_STATES = {"open", "investigating"}
CLOSED_STATES = {"finding", "mitigated", "accepted", "retired"}
NEEDS_JUSTIFICATION = {"mitigated", "accepted", "retired"}
FINDING_STATES = {"open", "fixed", "closed", "rejected"}
PREFIX = {"assets": "A", "boundaries": "B", "entry_points": "E", "threats": "T"}
EVIDENCE = re.compile(r"^(?P<path>[^:\s][^:]*):(?P<start>\d+)(?:-(?P<end>\d+))?$")


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def warn(self, where: str, message: str) -> None:
        self.warnings.append(f"{where}: {message}")


class InputError(Exception):
    """A file could not be read or parsed; exit code 2."""


def load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc.strerror or exc}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{path} is not valid JSON: line {exc.lineno}: {exc.msg}") from exc


def line_count(path: Path) -> int:
    with path.open("rb") as handle:
        data = handle.read()
    if not data:
        return 0
    return data.count(b"\n") + (0 if data.endswith(b"\n") else 1)


def check_evidence(ref: object, where: str, root: Path, report: Report, cache: dict) -> None:
    if not isinstance(ref, str):
        report.error(where, f"evidence must be a string like path:10-20, got {ref!r}")
        return
    match = EVIDENCE.match(ref.strip())
    if not match:
        report.error(where, f"evidence {ref!r} is not in the form path:start-end")
        return
    rel = match.group("path")
    start = int(match.group("start"))
    end = int(match.group("end") or start)
    if Path(rel).is_absolute() or rel.startswith("~"):
        report.error(where, f"evidence path {rel!r} must be relative to the review root")
        return
    root_resolved = root.resolve()
    target = (root_resolved / rel).resolve()
    if target != root_resolved and root_resolved not in target.parents:
        report.error(where, f"evidence path {rel!r} leaves the review root")
        return
    if not target.is_file():
        report.error(where, f"evidence file {rel!r} does not exist under the review root")
        return
    if start < 1 or end < start:
        report.error(where, f"evidence range {start}-{end} in {rel!r} is not a valid range")
        return
    if target not in cache:
        cache[target] = line_count(target)
    lines = cache[target]
    if end > lines:
        report.error(where, f"evidence {rel}:{start}-{end} runs past the end of the file ({lines} lines)")


def collect_ids(model: dict, report: Report) -> dict[str, dict[str, dict]]:
    seen: dict[str, str] = {}
    sections: dict[str, dict[str, dict]] = {}
    for section, prefix in PREFIX.items():
        items = model.get(section, [])
        sections[section] = {}
        if not isinstance(items, list):
            report.error(section, "must be a list")
            continue
        pattern = re.compile(rf"^{prefix}[1-9][0-9]*$")
        for index, item in enumerate(items):
            where = f"{section}[{index}]"
            if not isinstance(item, dict):
                report.error(where, "must be an object")
                continue
            item_id = item.get("id")
            if not isinstance(item_id, str) or not pattern.match(item_id):
                report.error(where, f"id {item_id!r} must look like {prefix}1, {prefix}2, ...")
                continue
            if item_id in seen:
                report.error(where, f"duplicate id {item_id} (also in {seen[item_id]})")
                continue
            seen[item_id] = section
            sections[section][item_id] = item
    return sections


def check_model(model: object, root: Path, report: Report, findings: dict | None) -> dict[str, dict]:
    if not isinstance(model, dict):
        report.error("model", "the top level must be a JSON object")
        return {}
    sections = collect_ids(model, report)
    if not sections.get("threats"):
        report.error("threats", "the model lists no threats")
    cache: dict = {}
    for eid, entry in sections.get("entry_points", {}).items():
        boundary = entry.get("boundary")
        if boundary not in sections.get("boundaries", {}):
            report.error(eid, f"names unknown boundary {boundary!r}")
        for ref in entry.get("evidence", []) or []:
            check_evidence(ref, eid, root, report, cache)
    for tid, threat in sections.get("threats", {}).items():
        if not str(threat.get("title", "")).strip():
            report.error(tid, "has no title")
        entry = threat.get("entry_point")
        if entry not in sections.get("entry_points", {}):
            report.error(tid, f"names unknown entry point {entry!r}")
        assets = threat.get("assets", [])
        if not isinstance(assets, list) or not assets:
            report.error(tid, "must name at least one asset in 'assets'")
        else:
            for asset in assets:
                if asset not in sections.get("assets", {}):
                    report.error(tid, f"names unknown asset {asset!r}")
        status = threat.get("status")
        if status not in OPEN_STATES | CLOSED_STATES:
            allowed = ", ".join(sorted(OPEN_STATES | CLOSED_STATES))
            report.error(tid, f"status {status!r} is not one of: {allowed}")
            continue
        evidence = threat.get("evidence", []) or []
        if not isinstance(evidence, list):
            report.error(tid, "'evidence' must be a list of path:start-end strings")
            evidence = []
        for ref in evidence:
            check_evidence(ref, tid, root, report, cache)
        if status in OPEN_STATES:
            continue
        if not evidence:
            report.error(tid, f"is {status} but cites no evidence lines")
        if status == "finding":
            link = threat.get("finding")
            if not isinstance(link, str) or not link.strip():
                report.error(tid, "is resolved to a finding but names no finding id in 'finding'")
            elif findings is not None and link not in findings:
                report.error(tid, f"links to finding {link!r}, which is not in the findings file")
        elif not str(threat.get("justification", "")).strip():
            report.error(tid, f"is {status} but gives no justification")
    return sections.get("threats", {})


def check_previous(current: dict[str, dict], previous: object, report: Report) -> None:
    if not isinstance(previous, dict) or not isinstance(previous.get("threats"), list):
        raise InputError("the previous model has no 'threats' list")
    for item in previous["threats"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            continue
        tid = item["id"]
        if tid not in current:
            report.error(tid, "was in the previous model and has been removed; keep it and mark it retired")
            continue
        old_title = " ".join(str(item.get("title", "")).lower().split())
        new_title = " ".join(str(current[tid].get("title", "")).lower().split())
        if old_title and new_title and old_title != new_title:
            report.warn(tid, "title changed since the previous model; confirm the id still names the same threat")


def load_findings(raw: object, report: Report) -> dict[str, dict]:
    items = raw.get("findings") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        raise InputError("the findings file must be a list, or an object with a 'findings' list")
    found: dict[str, dict] = {}
    for index, item in enumerate(items):
        if isinstance(item, str):
            item = {"id": item}
        if not isinstance(item, dict) or not isinstance(item.get("id"), str):
            report.error(f"findings[{index}]", "needs a string 'id'")
            continue
        fid = item["id"]
        if fid in found:
            report.error(fid, "duplicate finding id")
            continue
        found[fid] = item
        status = item.get("status")
        if status is None:
            continue
        if status not in FINDING_STATES:
            report.error(fid, f"finding status {status!r} is not one of: {', '.join(sorted(FINDING_STATES))}")
        if status == "closed":
            fixer = str(item.get("fixed_by", "")).strip()
            verifier = str(item.get("verified_by", "")).strip()
            if not verifier:
                report.error(fid, "is closed but names no 'verified_by'")
            elif fixer and fixer.lower() == verifier.lower():
                report.error(fid, "was closed by the same party that fixed it; an independent verifier must close it")
    return found


def run(args: argparse.Namespace) -> tuple[Report, dict]:
    report = Report()
    model = load_json(args.model)
    findings = load_findings(load_json(args.findings), report) if args.findings else None
    root = args.root if args.root is not None else Path.cwd()
    if not root.is_dir():
        raise InputError(f"--root {root} is not a folder")
    threats = check_model(model, root, report, findings)
    if args.previous:
        check_previous(threats, load_json(args.previous), report)
    counts: dict[str, int] = {}
    for threat in threats.values():
        status = str(threat.get("status"))
        counts[status] = counts.get(status, 0) + 1
    return report, counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a threat-model JSON file: ids, links, evidence line ranges and closure rules.")
    parser.add_argument("model", type=Path, help="threat-model JSON file")
    parser.add_argument("--root", type=Path, help="folder that evidence paths are relative to (default: current folder)")
    parser.add_argument("--previous", type=Path, help="an earlier version of the model; ids must not disappear")
    parser.add_argument("--findings", type=Path, help="findings JSON: a list of ids or of objects with 'id'")
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)
    try:
        report, counts = run(args)
    except InputError as exc:
        print(f"check_threat_model: {exc}", file=sys.stderr)
        return 2
    failed = bool(report.errors) or (args.strict and bool(report.warnings))
    if args.json:
        print(json.dumps({"errors": report.errors, "warnings": report.warnings,
                          "threats_by_status": counts, "pass": not failed}, indent=2))
    else:
        for line in report.errors:
            print(f"ERROR {line}")
        for line in report.warnings:
            print(f"WARN  {line}")
        summary = ", ".join(f"{count} {status}" for status, count in sorted(counts.items())) or "no threats"
        print(f"{'FAIL' if failed else 'PASS'}: {len(report.errors)} errors, {len(report.warnings)} warnings; threats: {summary}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
