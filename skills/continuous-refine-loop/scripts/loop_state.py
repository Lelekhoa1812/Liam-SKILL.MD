#!/usr/bin/env python3
"""Journal and gatekeeper for a continuous refine loop.

One iteration runs ten stages in a fixed order. This script records each stage, refuses records that break
the order or lack evidence, and reports whether the loop should continue, complete or stop. Standard library only.

A journal is JSON Lines: a goal line first, then one line per stage record or stop.

Exit codes: 0 ok, 1 usage or file problem, 2 refused by the loop rules.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
from pathlib import Path

STAGES = (
    "Investigate", "Design", "Implement", "Execute", "Test",
    "Evaluate", "Audit", "Repair", "Refine", "Revalidate",
)
STATUSES = ("done", "failed", "skipped")
SKIPPABLE = ("Design", "Repair", "Refine")
FINDINGS_REQUIRED = ("Evaluate", "Audit")
DEFAULT_MAX_ITERATIONS = 5
DEFAULT_STALL_AFTER = 2
MAX_ITERATIONS_LIMIT = 50
STALL_AFTER_LIMIT = 10
EXIT_OK, EXIT_USAGE, EXIT_REFUSED = 0, 1, 2
CONTRACT = "refine-loop-status/1"
# How each decide() answer maps to the state an orchestrator acts on.
STATE_OF = {
    "continue": "running",
    "complete": "done",
    "stop_requested": "blocked",
    "stop_budget": "failed",
    "stop_stalled": "failed",
}


class LoopError(Exception):
    """A command or record that the loop rules do not allow."""


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def canonical_stage(name: str) -> str:
    for stage in STAGES:
        if stage.lower() == name.strip().lower():
            return stage
    raise LoopError(f"unknown stage {name!r}; use one of: {', '.join(STAGES)}")


def read_journal(path: Path) -> tuple[dict, list[dict]]:
    if not path.is_file():
        raise LoopError(f"no journal at {path}; create one with init")
    goal: dict | None = None
    entries: list[dict] = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise LoopError(f"{path} line {number} is not valid JSON: {exc.msg}") from exc
        if goal is None:
            if record.get("type") != "goal":
                raise LoopError(f"{path} line {number}: the first line must be the goal record")
            goal = record
        else:
            entries.append(record)
    if goal is None:
        raise LoopError(f"{path} is empty; create the journal with init")
    return goal, entries


def append_line(path: Path, entry: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def stage_records(entries: list[dict]) -> list[dict]:
    return [e for e in entries if e.get("type") == "stage"]


def completed_iterations(entries: list[dict]) -> list[dict]:
    return [e for e in stage_records(entries) if e["stage"] == "Revalidate"]


def iteration_records(entries: list[dict], iteration: int) -> list[dict]:
    return [e for e in stage_records(entries) if e["iteration"] == iteration]


def latest(records: list[dict], stage: str) -> dict | None:
    matches = [r for r in records if r["stage"] == stage]
    return matches[-1] if matches else None


def unrepaired_failure(records: list[dict]) -> str | None:
    """Name a stage that failed in this iteration when no completed Repair followed it, else None."""
    repair = latest(records, "Repair")
    repaired = repair is not None and repair["status"] == "done"
    for stage in ("Execute", "Test"):
        found = latest(records, stage)
        if found is not None and found["status"] == "failed" and not repaired:
            return stage
    return None


def position(entries: list[dict]) -> tuple[int, str]:
    """Return the iteration number and the stage that the next record must carry."""
    if not entries:
        return 1, STAGES[0]
    last = entries[-1]
    if last.get("type") == "stop":
        raise LoopError("the loop has been stopped; no more records can be added to this journal")
    if last["stage"] == STAGES[-1]:
        return last["iteration"] + 1, STAGES[0]
    return last["iteration"], STAGES[STAGES.index(last["stage"]) + 1]


def init(path: Path, goal_text: str, max_iterations: int, stall_after: int, force: bool) -> dict:
    if not goal_text.strip():
        raise LoopError("--goal must state the goal in one sentence")
    if not 1 <= max_iterations <= MAX_ITERATIONS_LIMIT:
        raise LoopError(f"--max-iterations must be between 1 and {MAX_ITERATIONS_LIMIT}")
    if not 0 <= stall_after <= STALL_AFTER_LIMIT:
        raise LoopError(f"--stall-after must be between 0 (off) and {STALL_AFTER_LIMIT}")
    if path.exists() and not force:
        raise LoopError(f"{path} already exists; pass --force to replace it with a new journal")
    path.parent.mkdir(parents=True, exist_ok=True)
    goal = {
        "type": "goal",
        "goal": goal_text.strip(),
        "max_iterations": max_iterations,
        "stall_after": stall_after,
        "created": utc_now(),
    }
    path.write_text(json.dumps(goal, ensure_ascii=False) + "\n", encoding="utf-8")
    return goal


def record(
    path: Path,
    stage: str,
    status: str,
    *,
    summary: str,
    findings: int | None = None,
    acceptance: str | None = None,
    open_findings: int | None = None,
    signature: str | None = None,
) -> dict:
    goal, entries = read_journal(path)
    stage = canonical_stage(stage)
    if status not in STATUSES:
        raise LoopError(f"unknown status {status!r}; use one of: {', '.join(STATUSES)}")
    if not summary or not summary.strip():
        raise LoopError("every record needs a summary that states the evidence (what ran and what it returned)")
    iteration, expected = position(entries)
    if stage != expected:
        raise LoopError(f"iteration {iteration} expects {expected} next, not {stage}")
    if iteration > goal["max_iterations"]:
        raise LoopError(f"the budget of {goal['max_iterations']} iterations is used up; stop and report")

    if stage in FINDINGS_REQUIRED and status != "skipped":
        if findings is None or findings < 0:
            raise LoopError(f"{stage} needs --findings: the number of problems found (0 if none)")
    if stage == "Revalidate":
        if status == "skipped":
            raise LoopError("Revalidate cannot be skipped; it re-runs the checks from scratch")
        if acceptance not in ("pass", "fail"):
            raise LoopError("Revalidate needs --acceptance pass or fail")
        if open_findings is None or open_findings < 0:
            raise LoopError("Revalidate needs --open-findings: the number of problems still open (0 if none)")
        if acceptance == "pass":
            failed = unrepaired_failure(iteration_records(entries, iteration))
            if failed:
                raise LoopError(f"{failed} failed in iteration {iteration} and no Repair was completed; "
                                "record --acceptance fail, or repair and re-run the checks first")

    if status == "skipped":
        if stage not in SKIPPABLE:
            raise LoopError(f"{stage} cannot be skipped; only {', '.join(SKIPPABLE)} can be")
        if stage == "Repair":
            records = iteration_records(entries, iteration)
            evaluate, audit = latest(records, "Evaluate"), latest(records, "Audit")
            clean = (
                evaluate is not None and audit is not None
                and evaluate["status"] == "done" and audit["status"] == "done"
                and evaluate["findings"] == 0 and audit["findings"] == 0
            )
            if not clean:
                raise LoopError("Repair can be skipped only when Evaluate and Audit in this iteration both completed with 0 findings")

    is_revalidate = stage == "Revalidate"
    entry = {
        "type": "stage",
        "iteration": iteration,
        "stage": stage,
        "status": status,
        "summary": summary.strip(),
        "findings": findings if stage in FINDINGS_REQUIRED else None,
        "acceptance": acceptance if is_revalidate else None,
        "open_findings": open_findings if is_revalidate else None,
        "signature": (signature.strip() or None) if (is_revalidate and signature) else None,
        "at": utc_now(),
    }
    append_line(path, entry)
    return entry


def next_stage(path: Path) -> dict:
    goal, entries = read_journal(path)
    iteration, stage = position(entries)
    if iteration > goal["max_iterations"]:
        raise LoopError(f"the budget of {goal['max_iterations']} iterations is used up; stop and report")
    return {"iteration": iteration, "stage": stage}


def verdict(decision: str, completed: int, next_due: dict | None, reason: str) -> dict:
    return {"decision": decision, "iterations_completed": completed, "next": next_due, "reason": reason}


def decide(path: Path) -> dict:
    goal, entries = read_journal(path)
    done = completed_iterations(entries)
    stops = [e for e in entries if e.get("type") == "stop"]
    if stops:
        return verdict("stop_requested", len(done), None, f"stopped: {stops[-1]['reason']}")
    last_pass = bool(done) and done[-1]["acceptance"] == "pass" and done[-1]["open_findings"] == 0
    if last_pass and unrepaired_failure(iteration_records(entries, done[-1]["iteration"])):
        last_pass = False
    if last_pass:
        return verdict("complete", len(done), None, "the last Revalidate passed with no open findings")
    if len(done) >= goal["max_iterations"]:
        return verdict("stop_budget", len(done), None,
                       f"{len(done)} iterations completed without a passing Revalidate; the budget is {goal['max_iterations']}")
    stall = goal["stall_after"]
    if stall and len(done) >= stall:
        recent = done[-stall:]
        signatures = {r["signature"] for r in recent}
        if all(r["acceptance"] == "fail" for r in recent) and all(signatures) and len(signatures) == 1:
            return verdict("stop_stalled", len(done), None,
                           f"the last {stall} iterations failed with the same signature: {recent[-1]['signature']}")
    iteration, stage = position(entries)
    return verdict("continue", len(done), {"iteration": iteration, "stage": stage},
                   f"iteration {iteration} continues at {stage}")


def stop(path: Path, reason: str) -> dict:
    _, entries = read_journal(path)
    if not reason.strip():
        raise LoopError("--reason must say why the loop stops")
    if any(e.get("type") == "stop" for e in entries):
        raise LoopError("the loop is already stopped")
    entry = {"type": "stop", "reason": reason.strip(), "at": utc_now()}
    append_line(path, entry)
    return entry


def status(path: Path) -> dict:
    """The machine-readable status an orchestrator reads; see references/orchestrator-contract.md."""
    goal, entries = read_journal(path)
    verdict_now = decide(path)
    records = stage_records(entries)
    done = completed_iterations(entries)
    last = records[-1] if records else None
    last_revalidate = done[-1] if done else None
    stops = [e for e in entries if e.get("type") == "stop"]
    state = STATE_OF[verdict_now["decision"]]
    return {
        "contract": CONTRACT,
        "goal": goal["goal"],
        "state": state,
        "decision": verdict_now["decision"],
        "reason": verdict_now["reason"],
        "needs_human": state in ("blocked", "failed"),
        "question": stops[-1]["reason"] if stops else None,
        "iterations_completed": verdict_now["iterations_completed"],
        "max_iterations": goal["max_iterations"],
        "next": verdict_now["next"],
        "last_stage": None if last is None else {
            "iteration": last["iteration"], "stage": last["stage"], "status": last["status"], "summary": last["summary"],
        },
        "acceptance": None if last_revalidate is None else last_revalidate["acceptance"],
        "open_findings": None if last_revalidate is None else last_revalidate["open_findings"],
        "signature": None if last_revalidate is None else last_revalidate["signature"],
        "updated": utc_now(),
    }


def write_atomic(target: Path, payload: dict) -> None:
    """Write the status file so a reader never sees half of it."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".status-", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
        os.replace(tmp, target)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Journal and gatekeeper for a continuous refine loop.")
    commands = parser.add_subparsers(dest="command", required=True)

    start = commands.add_parser("init", help="start a new journal for a goal")
    start.add_argument("journal", type=Path)
    start.add_argument("--goal", required=True, help="the goal, in one sentence")
    start.add_argument("--max-iterations", type=int, default=DEFAULT_MAX_ITERATIONS)
    start.add_argument("--stall-after", type=int, default=DEFAULT_STALL_AFTER, help="0 turns stall detection off")
    start.add_argument("--force", action="store_true", help="replace an existing journal")

    rec = commands.add_parser("record", help="record one stage, in order")
    rec.add_argument("journal", type=Path)
    rec.add_argument("stage", help=", ".join(STAGES))
    rec.add_argument("status", choices=STATUSES)
    rec.add_argument("--summary", required=True, help="the evidence: what ran and what it returned")
    rec.add_argument("--findings", type=int, help="Evaluate and Audit: number of problems found")
    rec.add_argument("--acceptance", choices=("pass", "fail"), help="Revalidate: result of the acceptance checks")
    rec.add_argument("--open-findings", type=int, help="Revalidate: problems still open")
    rec.add_argument("--signature", help="Revalidate: short id of what still fails, such as failing test names")

    nxt = commands.add_parser("next", help="show the stage due next")
    nxt.add_argument("journal", type=Path)

    dec = commands.add_parser("decide", help="say whether the loop continues, completes or stops")
    dec.add_argument("journal", type=Path)

    stat = commands.add_parser("status", help="print the orchestrator status contract as JSON")
    stat.add_argument("journal", type=Path)
    stat.add_argument("--write", type=Path, help="also write it atomically to this file")

    halt = commands.add_parser("stop", help="end the loop and record why")
    halt.add_argument("journal", type=Path)
    halt.add_argument("--reason", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "init":
            print(json.dumps(init(args.journal, args.goal, args.max_iterations, args.stall_after, args.force)))
        elif args.command == "record":
            entry = record(
                args.journal, args.stage, args.status,
                summary=args.summary, findings=args.findings, acceptance=args.acceptance,
                open_findings=args.open_findings, signature=args.signature,
            )
            print(f"recorded iteration {entry['iteration']}: {entry['stage']} {entry['status']}")
        elif args.command == "next":
            print(json.dumps(next_stage(args.journal)))
        elif args.command == "decide":
            print(json.dumps(decide(args.journal), indent=2))
        elif args.command == "status":
            payload = status(args.journal)
            if args.write:
                write_atomic(args.write, payload)
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        elif args.command == "stop":
            stop(args.journal, args.reason)
            print("stopped")
    except LoopError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
