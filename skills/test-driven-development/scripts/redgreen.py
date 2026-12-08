#!/usr/bin/env python3
"""Record red-then-green evidence for one test command around a change.

Standard library only (Python 3.8+). No network. Writes only inside --out.

Usage (run from the project root, after `--`, give the test command as
separate arguments, no shell):

    redgreen.py red   --out DIR -- <test-command> [args ...]
    redgreen.py green --out DIR -- <test-command> [args ...]

red   Runs the command before you change production code. It must FAIL, and
      the failure must look like a behaviour failure (an assertion, or a
      missing method or feature). It refuses a pass, a run that executed no
      tests, and a failure caused by SyntaxError, IndentationError,
      ImportError, ModuleNotFoundError or NameError (usually a typo or a
      missing stub, not the behaviour under test).
green Runs the same command after the change. The argv must match the red run
      exactly. It must exit 0 and run at least one test.

Files written: DIR/red.log, DIR/green.log and DIR/redgreen-state.json.

Exit codes: 0 gate passed, 1 gate failed (see the printed reason),
2 usage error or the command could not start, 3 the command timed out.

Warning: this runs the test command you give it, with your permissions. Use it
only on test commands you would run anyway, in a repository you trust.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

STATE_NAME = "redgreen-state.json"
RED_LOG = "red.log"
GREEN_LOG = "green.log"

WRONG_REASON = re.compile(
    r"\b(SyntaxError|IndentationError|ImportError|ModuleNotFoundError|NameError)\b"
)
NO_TESTS = re.compile(r"(Ran 0 tests|collected 0 items|no tests ran|\b0 tests? (?:ran|collected)\b)", re.I)

EXIT_PASS, EXIT_FAIL, EXIT_USAGE, EXIT_TIMEOUT = 0, 1, 2, 3


def split_command(argv: List[str]) -> Tuple[List[str], List[str]]:
    """Split the script's own options from the test command given after `--`."""
    if "--" not in argv:
        return argv, []
    idx = argv.index("--")
    return argv[:idx], argv[idx + 1:]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Record red-then-green evidence for one test command. "
            "Give the test command after `--` as separate arguments."
        ),
        epilog="Example: redgreen.py red --out /tmp/rg -- python3 -m unittest tests.test_cart",
    )
    parser.add_argument("phase", choices=["red", "green"], help="red before the change, green after it")
    parser.add_argument("--out", required=True, type=Path, help="directory for logs and state; created if missing")
    parser.add_argument("--timeout", type=float, default=300.0, help="seconds before the command is killed (default: 300)")
    return parser


def run_command(argv: List[str], timeout: float) -> Tuple[int, str]:
    """Run argv without a shell and return (exit code, combined output)."""
    proc = subprocess.run(
        argv,
        shell=False,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def gate_red(code: int, output: str) -> Optional[str]:
    """Return a reason the red run is not valid, or None if it is valid."""
    if code == 0:
        return "the command passed before any change, so there is no red failure to record"
    if NO_TESTS.search(output):
        return "the command ran no tests, so the failure says nothing about the behaviour"
    found = WRONG_REASON.search(output)
    if found:
        return (
            f"the failure is a {found.group(1)}, not a behaviour failure; "
            "fix the test or create an empty stub so the test fails on an assertion"
        )
    return None


def gate_green(code: int, output: str) -> Optional[str]:
    """Return a reason the green run is not valid, or None if it is valid."""
    if code != 0:
        return f"the command exited {code}; it must exit 0 after the change"
    if NO_TESTS.search(output):
        return "the command ran no tests, so a pass proves nothing"
    return None


def main(argv: Optional[List[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    own, command = split_command(raw)
    parser = build_parser()
    args = parser.parse_args(own)  # exits 0 on --help, 2 on usage errors

    if not command:
        print("usage error: give the test command after `--`", file=sys.stderr)
        return EXIT_USAGE
    if args.timeout <= 0:
        print("usage error: --timeout must be positive", file=sys.stderr)
        return EXIT_USAGE

    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    state_path = out / STATE_NAME

    try:
        code, output = run_command(command, args.timeout)
    except subprocess.TimeoutExpired:
        print(f"TIMEOUT: the command did not finish within {args.timeout:g} seconds", file=sys.stderr)
        return EXIT_TIMEOUT
    except OSError as exc:
        print(f"usage error: the command could not start: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.phase == "red":
        log = out / RED_LOG
        log.write_text(output, encoding="utf-8")
        reason = gate_red(code, output)
        if reason:
            print(f"RED REFUSED: {reason}. Log: {log}")
            return EXIT_FAIL
        state = {
            "argv": command,
            "red_exit_code": code,
            "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        state_path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        print(f"RED OK: the command failed with exit code {code} for a behaviour reason. Log: {log}")
        return EXIT_PASS

    # green
    if not state_path.exists():
        print("GREEN REFUSED: no red record found; run the red phase first")
        return EXIT_FAIL
    try:
        state = json.loads(state_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print(f"GREEN REFUSED: the red record at {state_path} is unreadable; run red again")
        return EXIT_FAIL
    if state.get("argv") != command:
        print("GREEN REFUSED: the test command differs from the red run; use the same argv")
        return EXIT_FAIL

    log = out / GREEN_LOG
    log.write_text(output, encoding="utf-8")
    reason = gate_green(code, output)
    if reason:
        print(f"GREEN REFUSED: {reason}. Log: {log}")
        return EXIT_FAIL
    print(f"GREEN OK: the command passed after the change (red exit code was {state.get('red_exit_code')}). Log: {log}")
    return EXIT_PASS


if __name__ == "__main__":
    sys.exit(main())
