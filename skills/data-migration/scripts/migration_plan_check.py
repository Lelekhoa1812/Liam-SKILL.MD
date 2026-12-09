#!/usr/bin/env python3
"""Check a data-migration plan file against the cutover gates.

The plan is a JSON file (format in references/plan-format.md). The checker reports:

- a phase missing any of the five cutover answers, or answering with a placeholder;
- an enforcement answer that only says "lock" or similar without naming a mechanism;
- phases out of expand -> migrate -> contract order, or a contract with no verify before it;
- a backfill phase whose batches are not declared idempotent and resumable with a checkpoint;
- a verify phase without counts, checksums and per-partition comparison;
- no rollback or forward-fix decision, or one not recorded before the start;
- no rehearsal of a paused old writer being rejected with data unchanged, or one run
  against production;
- a failure plan that restarts old writers against the new format.

Exit codes: 0 no findings, 1 findings, 2 the file could not be read or parsed.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ANSWER_FIELDS = {
    "writers": "who may write",
    "allowed_writes": "what each writer may write",
    "enforcement": "what enforces it",
    "readiness_evidence": "what evidence proves readiness",
    "on_failure": "what happens on failure",
}

# Phase kinds in the order they may appear. Equal ranks may repeat or interleave.
KIND_RANK = {
    "expand": 0,
    "dual-write": 1,
    "backfill": 2,
    "verify": 3,
    "switch-reads": 4,
    "cutover": 4,
    "contract": 5,
}

PLACEHOLDER = re.compile(r"^\s*(tbd|tbc|todo|n/?a|none|unknown|\?+|-+|\.+)\s*\.?\s*$", re.I)
# An enforcement answer that is only a lock or a slogan, with no mechanism named.
VAGUE_ENFORCEMENT = re.compile(
    r"^\s*(we\s+)?(will\s+)?(use|take|hold|acquire|add)?\s*(an?\s+|the\s+)?"
    r"(advisory\s+|distributed\s+|global\s+|table\s+)?(lock|locks|locking|mutex|lease)\s*\.?\s*$"
    r"|^\s*(deploy\s+(the\s+)?(new|v\d+)(\s+version)?|fence\s+(the\s+)?writers?|be\s+careful)\s*\.?\s*$",
    re.I,
)
RESTART_OLD = re.compile(
    r"\b(restart|redeploy|re-?enable|bring\s+back|roll\s+back\s+to|start)\b.{0,30}"
    r"\b(old|previous|legacy|v1|prior)\b.{0,20}\b(writer|writers|worker|workers|service|binary|version|deploy)",
    re.I,
)
NEGATION = re.compile(r"\b(not|never|no|don't|do not|must not|without)\b[^.;]{0,40}$", re.I)
PRODUCTION = re.compile(r"\b(prod|production|live)\b", re.I)
NON_PROD = re.compile(r"\b(copy|clone|snapshot|replica of|disposable|staging|scratch|local)\b", re.I)


def is_blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip() or bool(PLACEHOLDER.match(value))
    if isinstance(value, (list, dict)):
        return not value
    return False


def mentions_old_writer_restart(text: str) -> bool:
    for match in RESTART_OLD.finditer(text):
        if not NEGATION.search(text[: match.start()]):
            return True
    return False


def check_phase(index: int, phase: object, findings: list[str]) -> str | None:
    if not isinstance(phase, dict):
        findings.append(f"phase[{index}]: must be an object")
        return None
    label = f"phase[{index}] {phase.get('name') or '(unnamed)'}"
    kind = phase.get("kind")
    if kind not in KIND_RANK:
        findings.append(f"{label}: kind must be one of {', '.join(KIND_RANK)} (got {kind!r})")
        kind = None
    for field, question in ANSWER_FIELDS.items():
        if is_blank(phase.get(field)):
            findings.append(f"{label}: missing answer to '{question}' ({field})")
    enforcement = phase.get("enforcement")
    if isinstance(enforcement, str) and enforcement.strip() and VAGUE_ENFORCEMENT.match(enforcement):
        findings.append(
            f"{label}: enforcement '{enforcement.strip()}' names no mechanism; say what rejects a "
            "wrong write, where it is checked and which paths could bypass it"
        )
    on_failure = phase.get("on_failure")
    if isinstance(on_failure, str) and mentions_old_writer_restart(on_failure):
        findings.append(
            f"{label}: failure plan restarts an old writer; old writers must not run against the new "
            "format (forward-fix or restore instead)"
        )
    if kind == "backfill":
        batch = phase.get("batch")
        if not isinstance(batch, dict):
            findings.append(f"{label}: backfill needs a 'batch' object (idempotent, resumable, checkpoint)")
        else:
            if batch.get("idempotent") is not True:
                findings.append(f"{label}: backfill batch step is not declared idempotent")
            if batch.get("resumable") is not True:
                findings.append(f"{label}: backfill is not declared resumable")
            if is_blank(batch.get("checkpoint")):
                findings.append(f"{label}: backfill has no checkpoint (where progress is stored)")
    if kind == "verify":
        verification = phase.get("verification")
        if not isinstance(verification, dict):
            findings.append(f"{label}: verify needs a 'verification' object (counts, checksums, per_partition)")
        else:
            for key in ("counts", "checksums", "per_partition"):
                if verification.get(key) is not True:
                    findings.append(f"{label}: verification does not declare {key}")
    return kind


def check_order(kinds: list[tuple[int, str]], findings: list[str]) -> None:
    highest = -1
    highest_kind = ""
    for index, kind in kinds:
        rank = KIND_RANK[kind]
        if rank < highest:
            findings.append(f"phase[{index}] {kind}: comes after {highest_kind}; expand, migrate, contract order is broken")
        if rank > highest:
            highest, highest_kind = rank, kind
    seen = [kind for _, kind in kinds]
    if "contract" in seen:
        first_contract = seen.index("contract")
        if "verify" not in seen[:first_contract]:
            findings.append("contract phase has no verify phase before it")
    if seen and seen[0] != "expand" and any(k in seen for k in ("backfill", "cutover", "switch-reads")):
        findings.append("plan does not start with an expand phase")


def check_decision(plan: dict, findings: list[str]) -> None:
    decision = plan.get("decision")
    if not isinstance(decision, dict):
        findings.append("no rollback or forward-fix decision ('decision' object)")
        return
    if decision.get("strategy") not in ("rollback", "forward-fix"):
        findings.append("decision.strategy must be 'rollback' or 'forward-fix'")
    if is_blank(decision.get("reason")):
        findings.append("decision.reason is empty; say why this strategy is safe for this change")
    if decision.get("recorded_before_start") is not True:
        findings.append("decision is not recorded before the migration starts (recorded_before_start)")


def check_rehearsal(plan: dict, findings: list[str]) -> None:
    rehearsal = plan.get("rehearsal")
    if not isinstance(rehearsal, dict):
        findings.append("no rehearsal recorded ('rehearsal' object)")
        return
    environment = rehearsal.get("environment")
    if is_blank(environment):
        findings.append("rehearsal.environment is empty")
    elif PRODUCTION.search(str(environment)) and not NON_PROD.search(str(environment)):
        findings.append("rehearsal ran against production; rehearse in a disposable copy")
    if rehearsal.get("stale_writer_rejected") is not True:
        findings.append("rehearsal does not record that a paused old writer was rejected after resuming")
    if rehearsal.get("data_unchanged") is not True:
        findings.append("rehearsal does not record that stored data was unchanged by the rejected write")
    if rehearsal.get("current_writer_control") is not True:
        findings.append("rehearsal does not record a successful write by the current writer as a control")


def check_plan(plan: object) -> list[str]:
    findings: list[str] = []
    if not isinstance(plan, dict):
        return ["plan must be a JSON object"]
    if is_blank(plan.get("migration")):
        findings.append("plan has no 'migration' name")
    phases = plan.get("phases")
    if not isinstance(phases, list) or not phases:
        findings.append("plan has no phases")
        phases = []
    kinds: list[tuple[int, str]] = []
    for index, phase in enumerate(phases):
        kind = check_phase(index, phase, findings)
        if kind:
            kinds.append((index, kind))
    check_order(kinds, findings)
    if phases and not any(kind == "verify" for _, kind in kinds):
        findings.append("plan has no verify phase")
    check_decision(plan, findings)
    check_rehearsal(plan, findings)
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a data-migration plan (JSON) for missing cutover answers, ordering, "
        "backfill, verification, decision and rehearsal gates.",
        epilog="Exit codes: 0 no findings, 1 findings, 2 unreadable or invalid JSON.",
    )
    parser.add_argument("plan", help="path to the plan JSON file")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    args = parser.parse_args(argv)
    try:
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"error: cannot read plan: {exc}", file=sys.stderr)
        return 2
    findings = check_plan(plan)
    if args.json:
        print(json.dumps({"ok": not findings, "findings": findings}, indent=2))
    elif findings:
        for finding in findings:
            print(f"FAIL {finding}")
        print(f"{len(findings)} finding(s)")
    else:
        print("OK: every gate is answered")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
