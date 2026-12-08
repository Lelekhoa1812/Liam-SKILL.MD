#!/usr/bin/env python3
"""Record verification runs and completion claims in a JSON Lines evidence log.

Standard library only (Python 3.8+). Writes only to the file named by --out.
It never edits other files and makes no network calls. It checks that a
recorded run exists and passed; it cannot judge whether a command tests the
right behaviour.

Subcommands:
  run     run a command after "--", record its exit code and output tail
  claim   record a claim; "verified" is refused unless every cited run is a
          full run that exited 0
  table   print the log and re-check every verified or partial claim

Exit codes:
  0  success
  1  run only: the recorded command failed, timed out or could not start
  2  usage error (bad arguments, missing log for table)
  3  refused: a verified claim lacks a full passing run, a claim is missing
     its not-verified note, or the log is malformed
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

EXIT_OK = 0
EXIT_RUN_FAILED = 1
EXIT_USAGE = 2
EXIT_REFUSED = 3

KINDS = ["tests", "build", "lint", "typecheck", "deploy", "migration", "file", "other"]
STATUSES = ["verified", "partial", "not_verified"]


class Refused(Exception):
    """Raised when the log would hold an unsupported claim."""


def _now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds")


def _load(path: Path) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = []
    if not path.exists():
        return records
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise Refused(f"{path}:{number}: malformed JSON ({exc.msg})")
        if not isinstance(record, dict) or record.get("type") not in {"run", "claim"}:
            raise Refused(f"{path}:{number}: record must be an object with type run or claim")
        records.append(record)
    return records


def _append(path: Path, record: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")


def _next_id(records: List[Dict[str, Any]], kind: str) -> str:
    count = sum(1 for r in records if r["type"] == kind)
    return ("R" if kind == "run" else "C") + str(count + 1)


def _run_index(records: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {r["id"]: r for r in records if r["type"] == "run"}


def check_claim(claim: Dict[str, Any], runs: Dict[str, Dict[str, Any]]) -> None:
    """Raise Refused if a claim is not supported by the recorded runs."""
    status = claim.get("status")
    cid = claim.get("id", "?")
    if status not in STATUSES:
        raise Refused(f"{cid}: unknown status {status!r}")
    if status in {"partial", "not_verified"} and not claim.get("not_verified"):
        raise Refused(f"{cid}: {status} claim must say what was not verified")
    if status != "verified":
        return
    run_ids = claim.get("runs") or []
    if not run_ids:
        raise Refused(f"{cid}: verified claim cites no run; record a run first")
    for rid in run_ids:
        run = runs.get(rid)
        if run is None:
            raise Refused(f"{cid}: cites run {rid}, which is not in the log")
        if run.get("timed_out"):
            raise Refused(f"{cid}: run {rid} timed out, so it is not evidence")
        if run.get("exit_code") != 0:
            raise Refused(f"{cid}: run {rid} exited {run.get('exit_code')}, not 0")
        if run.get("scope") != "full":
            raise Refused(f"{cid}: run {rid} was a subset run; report it as partial, not verified")


def cmd_run(args: argparse.Namespace) -> int:
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        print("error: give the command after --", file=sys.stderr)
        return EXIT_USAGE
    out = Path(args.out)
    records = _load(out)
    timed_out = False
    try:
        proc = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=args.timeout,
            shell=False,
        )
        exit_code: Optional[int] = proc.returncode
        raw = proc.stdout
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = None
        raw = exc.stdout or b""
    except OSError as exc:
        exit_code = None
        raw = str(exc).encode("utf-8")
    text = raw.decode("utf-8", errors="replace")
    lines = text.splitlines()
    tail = "\n".join(lines[-args.tail_lines:])
    record = {
        "type": "run",
        "id": _next_id(records, "run"),
        "ts": _now(),
        "claim": args.claim,
        "kind": args.kind,
        "scope": args.scope,
        "command": command,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "output_lines": len(lines),
        "output_tail": tail,
    }
    _append(out, record)
    passed = exit_code == 0 and not timed_out
    state = "PASSED" if passed else "FAILED"
    print(f"{record['id']} {state} exit={exit_code} kind={args.kind} scope={args.scope}: {args.claim}")
    if tail:
        print(tail)
    return EXIT_OK if passed else EXIT_RUN_FAILED


def cmd_claim(args: argparse.Namespace) -> int:
    out = Path(args.out)
    records = _load(out)
    claim = {
        "type": "claim",
        "id": _next_id(records, "claim"),
        "ts": _now(),
        "text": args.text,
        "status": args.status,
        "runs": list(args.run or []),
        "not_verified": args.not_verified or "",
    }
    try:
        check_claim(claim, _run_index(records))
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    _append(out, claim)
    print(f"{claim['id']} {claim['status']}: {claim['text']}")
    return EXIT_OK


def cmd_table(args: argparse.Namespace) -> int:
    out = Path(args.out)
    if not out.exists():
        print(f"error: no log at {out}", file=sys.stderr)
        return EXIT_USAGE
    try:
        records = _load(out)
        runs = _run_index(records)
        for record in records:
            if record["type"] == "claim":
                check_claim(record, runs)
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    print("id    status        evidence                          claim")
    for record in records:
        if record["type"] == "claim":
            evidence = ", ".join(
                f"{rid}(exit {runs[rid]['exit_code']}, {runs[rid]['scope']})" for rid in record["runs"]
            ) or "none"
            print(f"{record['id']:<5} {record['status']:<13} {evidence:<33} {record['text']}")
            if record["not_verified"]:
                print(f"{'':<5} {'':<13} not verified: {record['not_verified']}")
    run_count = sum(1 for r in records if r["type"] == "run")
    print(f"runs recorded: {run_count}")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Record verification runs and claims in a JSON Lines evidence log. "
        "Exit codes: 0 ok, 1 recorded run failed, 2 usage, 3 refused.",
    )
    sub = parser.add_subparsers(dest="command_name", required=True)

    run = sub.add_parser("run", help="run a command and record exit code and output tail")
    run.add_argument("--out", required=True, help="evidence log file (JSON Lines), created if missing")
    run.add_argument("--claim", required=True, help="the claim this run is meant to prove")
    run.add_argument("--kind", choices=KINDS, default="other")
    run.add_argument("--scope", choices=["full", "subset"], default="full",
                     help="full only if the command covers everything the claim needs")
    run.add_argument("--timeout", type=float, default=600.0, help="seconds before the run is stopped")
    run.add_argument("--tail-lines", type=int, default=40, help="output lines to keep")
    run.add_argument("command", nargs=argparse.REMAINDER, help="the command, after --")
    run.set_defaults(func=cmd_run)

    claim = sub.add_parser("claim", help="record a claim; verified needs a full passing run")
    claim.add_argument("--out", required=True)
    claim.add_argument("--text", required=True, help="the claim as you will report it")
    claim.add_argument("--status", choices=STATUSES, required=True)
    claim.add_argument("--run", action="append", help="a run id such as R1 (repeat for several)")
    claim.add_argument("--not-verified", dest="not_verified", default="",
                       help="what was not checked; required for partial and not_verified")
    claim.set_defaults(func=cmd_claim)

    table = sub.add_parser("table", help="print the log and re-check every claim")
    table.add_argument("--out", required=True)
    table.set_defaults(func=cmd_table)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command_name == "run":
        if args.timeout <= 0 or args.tail_lines < 1:
            print("error: --timeout must be positive and --tail-lines at least 1", file=sys.stderr)
            return EXIT_USAGE
    try:
        return args.func(args)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
