#!/usr/bin/env python3
"""Decide the result of a required aggregate CI job from the results of the jobs it needs.

Run it in a final job that always runs (for example `if: always()`), so it still
reports when a needed job failed. It fails when:
- any needed job failed, was cancelled, timed out or has an unknown result;
- an expected job was skipped or is missing (many hosts count a skipped required
  job as passing, so a skip must be judged here);
- the job results cannot be read.

Expected jobs come from --expect (always required) plus, when --lanes and
--lane-jobs are given, the jobs of each selected lane. When the lanes include the
full lane (or cannot be read), every job in the lane-jobs map is expected.

--needs takes JSON shaped like {"job": {"result": "success"}} or {"job": "success"};
results are success, failure, cancelled, skipped (others count as failure).

Exit codes: 0 pass, 1 fail, 2 usage error. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PASSING = "success"
SKIPPED = "skipped"


def read_json(value: str) -> object:
    """Read JSON from a file path, '-' for stdin, or an inline JSON string."""
    if value == "-":
        return json.loads(sys.stdin.read())
    stripped = value.strip()
    if stripped.startswith(("{", "[", '"')):
        return json.loads(stripped)
    return json.loads(Path(value).read_text(encoding="utf-8"))


def results_of(needs: object) -> dict[str, str]:
    if not isinstance(needs, dict):
        raise ValueError("needs must be a JSON object of job -> result")
    out: dict[str, str] = {}
    for job, value in needs.items():
        result = value.get("result") if isinstance(value, dict) else value
        out[str(job)] = str(result).lower() if result is not None else "missing"
    return out


def expected_jobs(expect: list[str], lanes: list[str] | None, lane_jobs: dict | None, full_lane: str) -> tuple[set[str], list[str]]:
    notes: list[str] = []
    expected = set(expect)
    if lane_jobs is None:
        return expected, notes
    all_lane_jobs = {job for jobs in lane_jobs.values() for job in jobs}
    if lanes is None:
        notes.append("selected lanes unreadable; expecting every lane job")
        return expected | all_lane_jobs, notes
    if full_lane in lanes:
        return expected | all_lane_jobs, notes
    for lane in lanes:
        if lane not in lane_jobs:
            notes.append(f"lane '{lane}' has no jobs in the lane-jobs map; expecting every lane job")
            return expected | all_lane_jobs, notes
        expected |= set(lane_jobs[lane])
    return expected, notes


def decide(results: dict[str, str], expected: set[str]) -> list[str]:
    failures: list[str] = []
    for job, result in sorted(results.items()):
        if result == PASSING:
            continue
        if result == SKIPPED:
            if job in expected:
                failures.append(f"{job}: skipped but expected to run")
            continue
        failures.append(f"{job}: {result}")
    for job in sorted(expected - set(results)):
        failures.append(f"{job}: expected but not among the needed jobs' results")
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pass or fail a required aggregate CI job from its needed jobs' results. "
        "Failed, cancelled, unknown and unexpectedly skipped jobs fail the gate.",
        epilog="Exit codes: 0 pass, 1 fail, 2 usage error. Example: "
        "ci_gate.py --needs needs.json --expect scope,lint --lanes '[\"api\"]' --lane-jobs lane-jobs.json",
    )
    parser.add_argument("--needs", required=True, help="needed jobs' results as JSON (file, inline JSON or '-')")
    parser.add_argument("--expect", default="", help="comma-separated jobs that must always succeed")
    parser.add_argument("--lanes", help="selected lanes as a JSON list (file or inline), as printed by ci_scope.py --json")
    parser.add_argument("--lane-jobs", help="JSON map of lane -> list of jobs (file or inline)")
    parser.add_argument("--full-lane", default="full", help="name of the full lane (default 'full')")
    args = parser.parse_args(argv)

    expect = [job.strip() for job in args.expect.split(",") if job.strip()]
    try:
        results = results_of(read_json(args.needs))
    except (OSError, ValueError) as exc:
        print(f"FAIL cannot read needed jobs' results: {exc}")
        return 1
    lane_jobs = None
    if args.lane_jobs:
        try:
            lane_jobs = read_json(args.lane_jobs)
            if not isinstance(lane_jobs, dict) or not all(isinstance(v, list) for v in lane_jobs.values()):
                raise ValueError("lane-jobs must map lane names to lists of jobs")
        except (OSError, ValueError) as exc:
            print(f"FAIL cannot read lane-jobs map: {exc}")
            return 1
    lanes = None
    if args.lanes:
        try:
            data = read_json(args.lanes)
            if isinstance(data, dict):
                data = data.get("lanes")
            if isinstance(data, list) and all(isinstance(x, str) for x in data):
                lanes = data
        except (OSError, ValueError):
            lanes = None  # unreadable lanes widen to every lane job

    expected, notes = expected_jobs(expect, lanes, lane_jobs, args.full_lane)
    for note in notes:
        print(f"note: {note}")
    failures = decide(results, expected)
    for failure in failures:
        print(f"FAIL {failure}")
    if failures:
        return 1
    print(f"PASS {len(results)} needed job(s); expected and succeeded: {', '.join(sorted(expected)) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
