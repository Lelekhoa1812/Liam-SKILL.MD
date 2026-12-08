#!/usr/bin/env python3
"""Run every evaluation suite under evals/ and report one line each.

Suites found: Python (`test_*.py`, run with unittest) and Node (`*.test.mjs`, run with `node --test`).
Standard library only. Exit code 0 means every suite passed; 1 means a suite failed or crashed.
A suite whose runner is missing (for example no `node`) is reported as skipped, not passed.

  python3 scripts/run_evals.py            run everything
  python3 scripts/run_evals.py --list     show what would run
  python3 scripts/run_evals.py NAME ...   run only the named suites
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / "evals"
TIMEOUT = 600


def discover(names: list[str]) -> list[tuple[str, str, list[str]]]:
    suites = []
    for folder in sorted(p for p in EVALS.iterdir() if p.is_dir()):
        if names and folder.name not in names:
            continue
        if any(folder.rglob("test_*.py")):
            suites.append((folder.name, "python", [sys.executable, "-m", "unittest", "discover", "-s", str(folder), "-t", str(folder)]))
        node_tests = sorted(str(p) for p in folder.glob("*.test.mjs"))
        if node_tests:
            suites.append((folder.name, "node", ["node", "--test", *node_tests]))
    return suites


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="suite folders to run (default: all)")
    parser.add_argument("--list", action="store_true", help="list suites and exit")
    args = parser.parse_args()
    suites = discover(args.names)
    if args.list:
        for name, kind, _ in suites:
            print(f"{name}\t{kind}")
        return 0
    if not suites:
        print("no suites found", file=sys.stderr)
        return 1
    failed, skipped = [], []
    for name, kind, command in suites:
        if kind == "node" and shutil.which("node") is None:
            print(f"SKIP  {name} ({kind}): node is not installed")
            skipped.append(name)
            continue
        started = time.time()
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=TIMEOUT)
            ok = result.returncode == 0
            lines = (result.stdout + result.stderr).strip().splitlines()
            # Show the first error and the summary: the first error names the cause, the tail only counts it.
            first = next((i for i, line in enumerate(lines) if line.startswith(("ERROR:", "FAIL:", "Traceback", "not ok", "✖"))), None)
            tail = (lines[first:first + 25] if first is not None else []) + lines[-3:]
        except subprocess.TimeoutExpired:
            ok, tail = False, [f"timed out after {TIMEOUT}s"]
        print(f"{'PASS' if ok else 'FAIL'}  {name} ({kind}) {time.time() - started:.1f}s")
        if not ok:
            failed.append(name)
            for line in tail:
                print(f"      {line}")
    print(f"\n{len(suites) - len(failed) - len(skipped)} passed, {len(failed)} failed, {len(skipped)} skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
