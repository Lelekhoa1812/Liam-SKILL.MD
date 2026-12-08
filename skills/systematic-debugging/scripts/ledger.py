#!/usr/bin/env python3
"""Keep a hypothesis ledger for one debugging session, stored as JSON Lines.

Standard library only (Python 3.8+). Makes no network calls. Writes only to the
file named by --ledger, and only by appending one line per command.

Rules the script enforces, and why:
- A hypothesis needs a claim, a prediction, a falsifier and a cheapest experiment.
  Without a falsifier the hypothesis cannot lose, so it cannot teach anything.
- Confirming or rejecting a hypothesis needs evidence text and at least one
  recorded test. A status set from memory is a guess, not a finding.
- A fix is recorded only against a confirmed cause. Fixing an unconfirmed guess
  is how symptoms get patched while the cause stays hidden.
- After FIX_LIMIT fixes without a reassessment, the next fix is refused. Repeated
  failed fixes usually mean a wrong assumption or architecture, so the session
  must write down a reassessment before it tries again.

Commands (all take --ledger PATH before the command name):
  add         open a hypothesis
  test        record an experiment and its observed result
  set         mark a hypothesis confirmed, rejected or inconclusive, with evidence
  fix         record a fix attempt against a confirmed hypothesis
  reassess    record a reassessment of assumptions or architecture
  list        print hypotheses, their status, and fixes since the last reassessment

Exit codes: 0 success, 1 refused by a rule, 2 usage or ledger error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

FIX_LIMIT = 3
STATUSES = ("confirmed", "rejected", "inconclusive")


class Refused(Exception):
    """A rule in this script blocked the command. Exit code 1."""


class LedgerError(Exception):
    """The ledger file or the arguments are unusable. Exit code 2."""


def now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def load(path: Path) -> List[Dict[str, Any]]:
    if path.is_dir():
        raise LedgerError(f"--ledger points at a directory: {path}")
    if not path.exists():
        return []
    entries: List[Dict[str, Any]] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError as exc:
            raise LedgerError(f"line {number} of the ledger is not valid JSON ({exc})")
        if not isinstance(entry, dict) or "type" not in entry:
            raise LedgerError(f"line {number} of the ledger has no 'type' field")
        entries.append(entry)
    return entries


def append(path: Path, entry: Dict[str, Any], existing: int) -> None:
    if not path.parent.exists():
        raise LedgerError(f"folder for the ledger does not exist: {path.parent}")
    record = dict(entry, seq=existing + 1, time=now())
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def require(name: str, value: str) -> str:
    if value is None or not value.strip():
        raise LedgerError(f"--{name} must not be empty")
    return value.strip()


def hypothesis_ids(entries: List[Dict[str, Any]]) -> List[str]:
    return [e["id"] for e in entries if e["type"] == "hypothesis"]


def current_status(entries: List[Dict[str, Any]], hid: str) -> str:
    status = "open"
    for e in entries:
        if e["type"] == "status" and e.get("id") == hid:
            status = e["status"]
    return status


def require_known(entries: List[Dict[str, Any]], hid: str) -> None:
    if hid not in hypothesis_ids(entries):
        raise LedgerError(f"no hypothesis with id '{hid}' in the ledger")


def fixes_since_reassessment(entries: List[Dict[str, Any]]) -> int:
    count = 0
    for e in entries:
        if e["type"] == "reassess":
            count = 0
        elif e["type"] == "fix":
            count += 1
    return count


def cmd_add(path: Path, args: argparse.Namespace) -> str:
    entries = load(path)
    hid = require("id", args.id)
    if hid in hypothesis_ids(entries):
        raise LedgerError(f"hypothesis '{hid}' already exists")
    entry = {
        "type": "hypothesis",
        "id": hid,
        "claim": require("claim", args.claim),
        "prediction": require("prediction", args.prediction),
        "falsifier": require("falsifier", args.falsifier),
        "experiment": require("experiment", args.experiment),
    }
    append(path, entry, len(entries))
    return f"added hypothesis {hid} (status open)"


def cmd_test(path: Path, args: argparse.Namespace) -> str:
    entries = load(path)
    require_known(entries, args.id)
    entry = {
        "type": "test",
        "id": args.id,
        "experiment": require("experiment", args.experiment),
        "observed": require("observed", args.observed),
    }
    append(path, entry, len(entries))
    return f"recorded test for {args.id}"


def cmd_set(path: Path, args: argparse.Namespace) -> str:
    entries = load(path)
    require_known(entries, args.id)
    if args.status not in STATUSES:
        raise LedgerError(f"--status must be one of: {', '.join(STATUSES)}")
    evidence = require("evidence", args.evidence)
    if args.status in ("confirmed", "rejected"):
        has_test = any(e["type"] == "test" and e.get("id") == args.id for e in entries)
        if not has_test:
            raise Refused(
                f"cannot mark {args.id} {args.status}: no test is recorded for it. "
                "Run the cheapest experiment first with the 'test' command."
            )
    append(path, {"type": "status", "id": args.id, "status": args.status, "evidence": evidence}, len(entries))
    return f"{args.id} is now {args.status}"


def cmd_fix(path: Path, args: argparse.Namespace) -> str:
    entries = load(path)
    require_known(entries, args.id)
    status = current_status(entries, args.id)
    if status != "confirmed":
        raise Refused(
            f"refusing fix for {args.id}: its status is '{status}', not 'confirmed'. "
            "Fix only a confirmed cause."
        )
    done = fixes_since_reassessment(entries)
    if done >= FIX_LIMIT:
        raise Refused(
            f"refusing fix attempt {done + 1}: {done} fixes have failed since the last "
            "reassessment. Record a reassessment (what assumption or architecture is "
            "wrong) with the 'reassess' command before trying again."
        )
    append(path, {"type": "fix", "id": args.id, "change": require("change", args.change)}, len(entries))
    return f"recorded fix attempt {done + 1} for {args.id} (limit {FIX_LIMIT} before reassessment)"


def cmd_reassess(path: Path, args: argparse.Namespace) -> str:
    entries = load(path)
    note = require("note", args.note)
    append(path, {"type": "reassess", "note": note, "fixes_before": fixes_since_reassessment(entries)}, len(entries))
    return "recorded reassessment; fix count reset"


def cmd_list(path: Path, args: argparse.Namespace) -> str:
    entries = load(path)
    lines = []
    for hid in hypothesis_ids(entries):
        claim = next(e["claim"] for e in entries if e["type"] == "hypothesis" and e["id"] == hid)
        tests = sum(1 for e in entries if e["type"] == "test" and e.get("id") == hid)
        lines.append(f"{hid}\t{current_status(entries, hid)}\ttests={tests}\t{claim}")
    lines.append(f"fixes since last reassessment: {fixes_since_reassessment(entries)} (limit {FIX_LIMIT})")
    return "\n".join(lines)


COMMANDS = {
    "add": cmd_add,
    "test": cmd_test,
    "set": cmd_set,
    "fix": cmd_fix,
    "reassess": cmd_reassess,
    "list": cmd_list,
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Keep a hypothesis ledger (JSON Lines) for a debugging session. "
        "Refuses unsupported status changes and fix attempts beyond the limit.",
    )
    parser.add_argument("--ledger", required=True, help="path to the .jsonl ledger file (created if missing)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("add", help="open a hypothesis with a falsifier and a cheap experiment")
    p.add_argument("--id", required=True)
    p.add_argument("--claim", required=True, help="the suspected cause, in one sentence")
    p.add_argument("--prediction", required=True, help="what must be observed if the claim is true")
    p.add_argument("--falsifier", required=True, help="an observation that would prove the claim wrong")
    p.add_argument("--experiment", required=True, help="the cheapest check that tests the prediction")

    p = sub.add_parser("test", help="record an experiment and what it showed")
    p.add_argument("--id", required=True)
    p.add_argument("--experiment", required=True)
    p.add_argument("--observed", required=True)

    p = sub.add_parser("set", help="confirm, reject or mark a hypothesis inconclusive")
    p.add_argument("--id", required=True)
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--evidence", required=True, help="the observation that supports the status")

    p = sub.add_parser("fix", help="record a fix attempt against a confirmed hypothesis")
    p.add_argument("--id", required=True)
    p.add_argument("--change", required=True, help="the one variable changed in this attempt")

    p = sub.add_parser("reassess", help="record a reassessment after repeated failed fixes")
    p.add_argument("--note", required=True, help="which assumption or architecture was questioned, and the outcome")

    sub.add_parser("list", help="print hypotheses and the fix count")
    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    path = Path(args.ledger)
    try:
        message = COMMANDS[args.command](path, args)
    except Refused as exc:
        print(f"REFUSED: {exc}", file=sys.stderr)
        return 1
    except LedgerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    print(message)
    return 0


if __name__ == "__main__":
    sys.exit(main())
