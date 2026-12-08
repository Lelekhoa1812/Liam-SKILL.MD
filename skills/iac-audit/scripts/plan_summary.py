#!/usr/bin/env python3
"""Summarise a saved Terraform plan for review: destroys, replacements and IAM changes.

Input is the JSON from `terraform show -json <planfile>` (use "-" to read stdin).
The script only reads that file. It never runs terraform, never reads state, and
never prints planned values, because plan JSON can contain secrets. It reports
action counts, destroys and replacements, changes to IAM resources, and which
wildcard keys (for example 'actions') appear in planned IAM values, by key name only.

Standard library only (Python 3.8+).

Exit codes: 0 PASS (no destroy, replace or IAM change); 1 REVIEW (at least one of
those); 2 usage error or input that is not a plan JSON.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from typing import Any, Dict, List, Optional

VERSION = "1.0"
ACTION_ORDER = ("create", "update", "delete", "replace", "no-op", "read", "other")
STATEFUL_SUFFIXES = ("_db_instance", "_rds_cluster", "_sql_database_instance", "_s3_bucket",
                     "_storage_bucket", "_storage_account", "_kms_key", "_dynamodb_table",
                     "_efs_file_system", "_ebs_volume", "_iam_role")
IAM_TYPE_RE = re.compile(r"(?:^|_)iam(?:_|$)|^azurerm_role_(?:assignment|definition)$")
WILDCARD_KEYS = {"Action", "actions", "Resource", "resources", "Principal", "principals", "identifiers"}


class UsageError(Exception):
    pass


def classify(actions: List[str]) -> str:
    acts = tuple(actions)
    if acts in (("create", "delete"), ("delete", "create")):
        return "replace"
    if len(acts) == 1 and acts[0] in ("create", "update", "delete", "no-op", "read"):
        return acts[0]
    return "other"


def is_stateful(rtype: str) -> bool:
    return rtype.endswith(STATEFUL_SUFFIXES)


def _has_star(value: Any) -> bool:
    if isinstance(value, str):
        return value == "*" or value.endswith(":*")
    if isinstance(value, list):
        return any(_has_star(item) for item in value)
    if isinstance(value, dict):
        return any(_has_star(item) for item in value.values())
    return False


def wildcard_keys(value: Any) -> List[str]:
    """Key names whose planned value holds a wildcard. Values are never returned."""
    found: List[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in WILDCARD_KEYS and _has_star(item):
                found.append(key)
            else:
                found.extend(wildcard_keys(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(wildcard_keys(item))
    elif isinstance(value, str) and value.lstrip().startswith("{"):
        try:
            parsed = json.loads(value)
        except ValueError:
            return found
        found.extend(wildcard_keys(parsed))
    return found


def load_plan(path: str) -> dict:
    try:
        if path == "-":
            raw = sys.stdin.read()
        else:
            with open(path, encoding="utf-8") as handle:
                raw = handle.read()
    except OSError as exc:
        raise UsageError("cannot read input: %s" % (exc.strerror or "unknown error"))
    except UnicodeDecodeError:
        raise UsageError("input is not UTF-8 text")
    try:
        data = json.loads(raw)
    except ValueError:
        raise UsageError("input is not valid JSON")
    if not isinstance(data, dict) or not isinstance(data.get("resource_changes"), list):
        raise UsageError("input has no resource_changes list. Pass the output of `terraform show -json <planfile>`, "
                         "not a state file or a configuration.")
    return data


def analyse(data: dict) -> dict:
    counts: Counter = Counter()
    by_type: Dict[str, Counter] = {}
    destroys: List[dict] = []
    iam: List[dict] = []
    records = 0
    for rc in data["resource_changes"]:
        if not isinstance(rc, dict):
            continue
        records += 1
        address = str(rc.get("address", "?"))
        rtype = str(rc.get("type", "?"))
        mode = rc.get("mode", "managed")
        change = rc.get("change") if isinstance(rc.get("change"), dict) else {}
        actions = change.get("actions") if isinstance(change.get("actions"), list) else []
        cls = classify([str(a) for a in actions])
        counts[cls] += 1
        by_type.setdefault(rtype, Counter())[cls] += 1
        if mode != "managed":
            continue
        if cls in ("delete", "replace"):
            destroys.append({"address": address, "action": cls, "stateful": is_stateful(rtype)})
        if cls not in ("no-op", "read") and IAM_TYPE_RE.search(rtype):
            iam.append({"address": address, "action": cls,
                        "wildcard_keys": sorted(set(wildcard_keys(change.get("after"))))})
    result = "REVIEW" if (destroys or iam) else "PASS"
    return {
        "tool": "iac-audit plan_summary",
        "version": VERSION,
        "records": records,
        "counts": {name: counts.get(name, 0) for name in ACTION_ORDER},
        "by_type": {t: dict(c) for t, c in sorted(by_type.items())},
        "destroys_and_replacements": destroys,
        "iam_changes": iam,
        "result": result,
        "limits": [
            "Reads the plan file only. Planned values are not printed; wildcard findings show key names only.",
            "Not checked against live cloud state. A plan can differ from what apply later does.",
            "The stateful type list is a heuristic. The IAM type match is a name pattern.",
            "Delete the plan JSON when the audit is finished: it can contain secrets.",
        ],
    }


def render_text(report: dict) -> str:
    counts = report["counts"]
    lines = ["plan_summary: %d resource change record(s) read" % report["records"]]
    lines.append("  " + "  ".join("%s %d" % (name, counts[name]) for name in ACTION_ORDER))
    destroys = report["destroys_and_replacements"]
    lines.append("Destroys and replacements: %d" % len(destroys))
    for item in destroys:
        note = "  stateful type: check prevent_destroy and data recovery first" if item["stateful"] else ""
        lines.append("  [%s] %s%s" % (item["action"], item["address"], note))
    iam = report["iam_changes"]
    lines.append("IAM changes: %d" % len(iam))
    for item in iam:
        note = ("  planned value has wildcard under key(s): %s" % ", ".join(item["wildcard_keys"])
                if item["wildcard_keys"] else "")
        lines.append("  [%s] %s%s" % (item["action"], item["address"], note))
    lines.append("Result: %s (PASS = no destroy, replace or IAM change)" % report["result"])
    lines.append("Limits:")
    lines.extend("  - " + item for item in report["limits"])
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Summarise a Terraform plan JSON (terraform show -json) for destroys, replacements and IAM changes. "
                    "Read-only; never prints planned values.",
        epilog="Exit codes: 0 PASS, 1 REVIEW (destroy, replace or IAM change present), 2 usage or invalid input.")
    parser.add_argument("plan", help="path to the JSON from `terraform show -json <planfile>`, or - for stdin")
    parser.add_argument("--out", metavar="FILE", help="also write the JSON summary to FILE (the only file this script writes)")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="stdout format (default: text)")
    args = parser.parse_args(argv)

    if args.out:
        if os.path.isdir(args.out):
            print("error: --out must be a file path, not a directory", file=sys.stderr)
            return 2
        if not os.path.isdir(os.path.dirname(os.path.abspath(args.out))):
            print("error: the directory for --out does not exist", file=sys.stderr)
            return 2
    try:
        report = analyse(load_plan(args.plan))
    except UsageError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2

    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2)
            handle.write("\n")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))
    return 1 if report["result"] == "REVIEW" else 0


if __name__ == "__main__":
    sys.exit(main())
