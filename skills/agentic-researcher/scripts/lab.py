#!/usr/bin/env python3
"""Research workspace ledger for an autonomous research programme.

Keeps one append-only ledger (JSON Lines) per research workspace and enforces the rules that stop an
unattended agent from fooling itself: a fixed cycle order, preregistration locked by a content hash
before results, claims graded only as high as their evidence allows, sources with a verification
status, human questions that block only their own branch, and a `decide` command that never stops
for a budget. Standard library only (Python 3.8+).

Exit codes: 0 ok, 1 file or usage problem, 2 bad arguments (argparse), 3 refused by the research rules.

Typical use (run from the project root; the workspace defaults to .research/):
  lab.py init --question "Does X cause Y?" --domain ml --success "Effect of X on Y measured with a 95% CI"
  lab.py brief                       # start every session with this
  lab.py hyp add --statement ... --prediction ... --falsifier ...
  lab.py prereg --hypothesis H-1 --metric ... --prediction ... --analysis ... --seeds 3
  lab.py result E-1 --outcome confirmed --summary ... --run experiments/E-1/runs/*/run.json
  lab.py claim add --statement ... --evidence E-1 --grade supported
  lab.py stage Revalidate done --summary ... --progress yes --signature ""
  lab.py decide
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
from contextlib import contextmanager
from pathlib import Path

STAGES = (
    "Investigate", "Design", "Implement", "Execute", "Test",
    "Evaluate", "Audit", "Repair", "Refine", "Revalidate",
)
NEVER_SKIP = ("Investigate", "Evaluate", "Audit", "Revalidate")
EXPERIMENT_STAGES = ("Implement", "Execute", "Test")
FINDINGS_REQUIRED = ("Evaluate", "Audit")
STATUSES = ("done", "failed", "skipped")
HYP_STATUSES = ("open", "supported", "refuted", "inconclusive", "parked")
OUTCOMES = ("confirmed", "refuted", "inconclusive", "invalid")
GRADES = ("speculative", "suggested", "supported", "replicated", "established")
SOURCE_STATUSES = ("verified", "unverified", "mismatch", "retracted")
VALUE_WEIGHT = {"high": 3.0, "medium": 2.0, "low": 1.0}
DEFAULT_ROOT = ".research"
DEFAULT_DIGEST_EVERY = 3
DEFAULT_DIGEST_HOURS = 24
DEFAULT_STALL_AFTER = 2
EXIT_OK, EXIT_FILE, EXIT_REFUSED = 0, 1, 3


class Refused(Exception):
    """An action the research rules do not allow."""


class FileProblem(Exception):
    """A missing or unreadable workspace."""


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def parse_time(value: str) -> dt.datetime:
    return dt.datetime.fromisoformat(value)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def split_ids(text: str | None) -> list[str]:
    if not text:
        return []
    return [part.strip() for part in text.replace(";", ",").split(",") if part.strip()]


# --------------------------------------------------------------------------- storage


@contextmanager
def locked(path: Path):
    """Hold an exclusive lock while appending, so parallel subagents cannot interleave lines."""
    lock_path = path.with_suffix(".lock")
    handle = open(lock_path, "a+")
    try:
        try:
            import fcntl  # POSIX
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        except ImportError:  # Windows: best effort
            try:
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
            except (ImportError, OSError):
                pass
        yield
    finally:
        handle.close()


class Workspace:
    def __init__(self, root: Path):
        self.root = root
        self.ledger = root / "ledger.jsonl"
        self.held = False  # True while main() holds the lock for a whole command

    # reading ---------------------------------------------------------------
    def events(self) -> list[dict]:
        if not self.ledger.is_file():
            raise FileProblem(f"no research workspace at {self.root}; create one with init")
        events = []
        for number, line in enumerate(self.ledger.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise FileProblem(f"{self.ledger} line {number} is not valid JSON: {exc.msg}") from exc
        if not events or events[0].get("type") != "init":
            raise FileProblem(f"{self.ledger} must start with an init record")
        return events

    def append(self, event: dict) -> dict:
        if self.held:
            return self._append(event)
        with locked(self.ledger):
            return self._append(event)

    def _append(self, event: dict) -> dict:
        seq = sum(1 for line in self.ledger.read_text(encoding="utf-8").splitlines() if line.strip())
        event = {"seq": seq + 1, "ts": now(), **event}
        with self.ledger.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
        return event


class State:
    """The current picture, folded from the ledger."""

    def __init__(self, events: list[dict]):
        self.events = events
        self.init = events[0]
        self.hyps: dict[str, dict] = {}
        self.preregs: dict[str, dict] = {}
        self.results: dict[str, list[dict]] = {}
        self.claims: dict[str, dict] = {}
        self.sources: dict[str, dict] = {}
        self.questions: dict[str, dict] = {}
        self.criteria: dict[str, dict] = {}
        self.stages: list[dict] = []
        self.digests: list[dict] = []
        self.stopped: dict | None = None
        self.frozen: dict[str, str] = {}
        for index, crit in enumerate(self.init.get("success", []), start=1):
            self.criteria[f"K-{index}"] = {"id": f"K-{index}", "text": crit, "met": False, "evidence": None}
        for event in events[1:]:
            try:
                self._apply(event)
            except (KeyError, TypeError, AttributeError) as exc:
                raise FileProblem(f"ledger record seq {event.get('seq')} ({event.get('type')}) refers to something "
                                  f"that does not exist ({exc!r}); the ledger was edited by hand. Restore it from git") from exc

    def knowledge_events_since_last_revalidate(self) -> list[dict]:
        start = 0
        for index, e in enumerate(self.events):
            if e.get("type") == "stage" and e.get("stage") == "Revalidate":
                start = index + 1
        found = []
        for e in self.events[start:]:
            kind = e.get("type")
            if kind in ("result", "claim", "claim_update"):
                found.append(e)
            elif kind == "hypothesis_update" and e.get("status") in ("supported", "refuted", "inconclusive", "parked"):
                found.append(e)
            elif kind in ("source", "source_update") and e.get("status") in ("verified", "retracted", "rejected"):
                found.append(e)
        return found

    def _apply(self, e: dict) -> None:
        kind = e.get("type")
        if kind == "hypothesis":
            self.hyps[e["id"]] = {**e, "status": "open", "attempts": 0}
        elif kind == "hypothesis_update":
            self.hyps[e["id"]]["status"] = e["status"]
        elif kind in ("prereg", "amend"):
            self.preregs[e["id"]] = {**self.preregs.get(e["id"], {}), **e,
                                     "deviated": kind == "amend" or self.preregs.get(e["id"], {}).get("deviated", False)}
            if kind == "prereg" and e.get("hypothesis") in self.hyps:
                self.hyps[e["hypothesis"]]["attempts"] += 1
        elif kind == "result":
            self.results.setdefault(e["id"], []).append(e)
        elif kind == "claim":
            self.claims[e["id"]] = {**e, "audits": []}
        elif kind == "claim_update":
            self.claims[e["id"]].update({k: v for k, v in e.items() if k in ("grade", "evidence", "status")})
        elif kind == "claim_audit":
            self.claims[e["id"]]["audits"].append(e)
        elif kind == "source":
            self.sources[e["id"]] = e
        elif kind == "source_update":
            self.sources[e["id"]]["status"] = e["status"]
        elif kind == "question":
            self.questions[e["id"]] = {**e, "answer": None}
        elif kind == "answer":
            self.questions[e["id"]]["answer"] = e["choice"]
        elif kind == "criterion":
            self.criteria[e["id"]] = {"id": e["id"], "text": e["text"], "met": False, "evidence": None}
        elif kind == "criterion_met":
            self.criteria[e["id"]].update({"met": True, "evidence": e["evidence"]})
        elif kind == "criterion_drop":
            self.criteria[e["id"]].update({"dropped": True, "drop_reason": e["reason"]})
        elif kind == "stage":
            self.stages.append(e)
        elif kind == "digest":
            self.digests.append(e)
        elif kind == "freeze":
            self.frozen.update(e["files"])
        elif kind == "unfreeze":
            for path in e["files"]:
                self.frozen.pop(path, None)
        elif kind == "stop":
            self.stopped = e
        elif kind == "resume":
            self.stopped = None

    # ids ---------------------------------------------------------------------
    @staticmethod
    def next_id(prefix: str, existing) -> str:
        numbers = [int(k.split("-")[1]) for k in existing if k.startswith(prefix + "-") and k.split("-")[1].isdigit()]
        return f"{prefix}-{max(numbers, default=0) + 1}"

    # cycle position ---------------------------------------------------------
    def position(self) -> tuple[int, str]:
        if not self.stages:
            return 1, STAGES[0]
        last = self.stages[-1]
        if last["stage"] == STAGES[-1]:
            return last["cycle"] + 1, STAGES[0]
        return last["cycle"], STAGES[STAGES.index(last["stage"]) + 1]

    def cycle_stages(self, cycle: int) -> list[dict]:
        return [s for s in self.stages if s["cycle"] == cycle]

    def completed_cycles(self) -> list[dict]:
        return [s for s in self.stages if s["stage"] == "Revalidate"]

    def preregs_in_cycle(self, cycle: int) -> list[dict]:
        return [p for p in self.preregs.values() if p.get("cycle") == cycle]

    # evidence ---------------------------------------------------------------
    def valid_results(self, exp_id: str) -> list[dict]:
        return [r for r in self.results.get(exp_id, []) if r["outcome"] != "invalid"]

    def latest_result(self, exp_id: str) -> dict | None:
        found = self.results.get(exp_id, [])
        return found[-1] if found else None

    def grade_allowed(self, evidence: list[str], claim_id: str | None = None) -> tuple[str, list[str]]:
        """Return the highest grade the evidence supports, and the reasons it stops there."""
        reasons: list[str] = []
        unknown = [e for e in evidence if e not in self.preregs and e not in self.sources]
        if unknown:
            raise Refused(f"unknown evidence id(s): {', '.join(unknown)}; record experiments with prereg and sources with source add")
        exps = [e for e in evidence if e in self.preregs]
        srcs = [self.sources[e] for e in evidence if e in self.sources]
        confirmed = []
        for exp in exps:
            res = self.latest_result(exp)
            if res is None:
                reasons.append(f"{exp} has no result yet")
            elif res["outcome"] != "confirmed":
                reasons.append(f"{exp} outcome is {res['outcome']}")
            elif self.preregs[exp].get("deviated"):
                reasons.append(f"{exp} deviated from its preregistration; re-run under the amended plan")
            elif res.get("runs_short"):
                reasons.append(f"{exp} ran fewer seeds than preregistered")
            else:
                confirmed.append(exp)
        verified = [s for s in srcs if s["status"] == "verified"]
        bad = [s["id"] for s in srcs if s["status"] in ("retracted", "mismatch")]
        if bad:
            reasons.append(f"source(s) {', '.join(bad)} are retracted or do not match the citation")
        any_evidence = bool(evidence) and not bad
        if not any_evidence:
            if not evidence:
                reasons.append("no evidence cited")
            return "speculative", reasons
        grade = "suggested"
        if confirmed or len(verified) >= 2:
            grade = "supported"
        else:
            reasons.append("supported needs a confirmed preregistered experiment or two verified sources")
        hyps = {self.preregs[e]["hypothesis"] for e in confirmed}
        independent = any(sum(1 for e in confirmed if self.preregs[e]["hypothesis"] == h) >= 2 for h in hyps)
        if grade == "supported":
            if independent:
                grade = "replicated"
            else:
                reasons.append("replicated needs a second, independent confirmed experiment on the same hypothesis")
        if grade == "replicated":
            refuting = [e for e, p in self.preregs.items() if p["hypothesis"] in hyps
                        and (self.latest_result(e) or {}).get("outcome") == "refuted"]
            audits = self.claims.get(claim_id, {}).get("audits", []) if claim_id else []
            last = audits[-1] if audits else None
            passed = bool(last) and last["verdict"] == "pass" and last.get("independent", False)
            if refuting:
                reasons.append(f"refuting result(s) {', '.join(refuting)} on the same hypothesis")
            elif not passed:
                reasons.append("established needs a passing independent adversarial audit of this claim "
                               "(claim audit --independent, by a reviewer that did not produce the result)")
            else:
                grade = "established"
        return grade, reasons

    def frozen_drift(self) -> list[str]:
        """Frozen instrument files (evaluator, tests, data) that changed or vanished since they were frozen."""
        drift = []
        for path, digest in self.frozen.items():
            p = Path(path)
            if not p.is_file():
                drift.append(f"{path} (missing)")
            elif sha256_file(p) != digest:
                drift.append(path)
        return drift

    # human questions --------------------------------------------------------
    def pending_questions(self) -> list[dict]:
        return [q for q in self.questions.values() if q["answer"] is None]

    def blocked_hypotheses(self) -> set[str]:
        blocked = set()
        for q in self.pending_questions():
            if q.get("blocking"):
                blocked.update(q.get("branch") or [])
        return blocked

    def open_hypotheses(self) -> list[dict]:
        return [h for h in self.hyps.values() if h["status"] == "open"]

    def ranked_hypotheses(self) -> list[dict]:
        """Rank open hypotheses by expected information: uncertainty x value, discounted by attempts."""
        ranked = []
        for h in self.open_hypotheses():
            p = h.get("prior", 0.5)
            score = (p * (1 - p)) * VALUE_WEIGHT.get(h.get("value", "medium"), 2.0) / (1 + h["attempts"])
            ranked.append({**h, "score": round(score, 4)})
        return sorted(ranked, key=lambda h: (-h["score"], h["id"]))

    # progress ---------------------------------------------------------------
    def stall_count(self) -> int:
        """Completed cycles in a row, newest first, that recorded no progress."""
        count = 0
        for rec in reversed(self.completed_cycles()):
            if rec.get("progress") == "no":
                count += 1
            else:
                break
        return count

    def repeated_signature(self, times: int) -> str | None:
        sigs = [r.get("signature") or "" for r in self.completed_cycles()][-times:]
        if len(sigs) == times and sigs[0] and all(s == sigs[0] for s in sigs):
            return sigs[0]
        return None


# --------------------------------------------------------------------------- commands


CHARTER_TEMPLATE = """# Research charter

Question: {question}
Domain: {domain}
Created: {created}

## Success criteria
{criteria}

## Scope and non-goals
- (fill in after intake)

## Autonomy contract
Act without asking: literature search, reading, local scripts and experiments inside this project, writing to the workspace, commits to a research branch.
Ask first (structured question tool): spending money, paid APIs or cloud compute, contacting people, publishing, installing system packages, deleting data outside the workspace, anything irreversible, changing the question or success criteria.
Never: wet-lab or dual-use biology and chemistry protocols, human-subject data without approval, evading safeguards.

## Supervision
Digest every {digest_every} cycles or {digest_hours} hours. Questions go through the structured question tool only.

## Verification ladder for this domain
- (fill in from references/verification.md)
"""


def cmd_init(ws: Workspace, args) -> dict:
    if not args.question.strip():
        raise Refused("--question must state the research question in one sentence")
    if ws.ledger.exists() and not args.force:
        raise Refused(f"{ws.ledger} already exists; use brief to resume, or --force to start over")
    archived = None
    if ws.ledger.exists():
        # never erase a record: move the old ledger and experiments aside
        stamp = now().replace(":", "").replace("-", "")
        archive = ws.root / "archive" / stamp
        archive.mkdir(parents=True, exist_ok=False)
        with locked(ws.ledger):
            ws.ledger.rename(archive / "ledger.jsonl")
        for sub in ("experiments", "digests"):
            if (ws.root / sub).is_dir():
                (ws.root / sub).rename(archive / sub)
        archived = str(archive)
    for sub in ("experiments", "sources", "digests", "notes"):
        (ws.root / sub).mkdir(parents=True, exist_ok=True)
    event = {
        "seq": 1, "ts": now(), "type": "init", "question": args.question.strip(), "domain": args.domain,
        "success": [s.strip() for s in args.success if s.strip()],
        "digest_every": args.digest_every, "digest_hours": args.digest_hours, "stall_after": args.stall_after,
        "archived_previous": archived,
    }
    ws.ledger.write_text(json.dumps(event, ensure_ascii=False) + "\n", encoding="utf-8")
    charter = ws.root / "charter.md"
    if not charter.exists() or args.force:
        criteria = "\n".join(f"- K-{i}: {c}" for i, c in enumerate(event["success"], start=1)) or "- (none yet: add with criterion add)"
        charter.write_text(CHARTER_TEMPLATE.format(question=event["question"], domain=args.domain, created=event["ts"],
                                                   criteria=criteria, digest_every=args.digest_every,
                                                   digest_hours=args.digest_hours), encoding="utf-8")
    gitignore = ws.root / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text("ledger.lock\n**/runs/**/stdout.txt\n**/runs/**/stderr.txt\n", encoding="utf-8")
    out = {"ok": True, "workspace": str(ws.root), "next": "fill charter.md, then run brief"}
    if archived:
        out["archived_previous"] = archived
    return out


def cmd_stage(ws: Workspace, st: State, args) -> dict:
    if st.stopped:
        raise Refused(f"the programme is paused ({st.stopped['reason']}); record resume first")
    stage = next((s for s in STAGES if s.lower() == args.stage.lower()), None)
    if stage is None:
        raise Refused(f"unknown stage {args.stage!r}; use one of: {', '.join(STAGES)}")
    if args.status not in STATUSES:
        raise Refused(f"unknown status {args.status!r}; use one of: {', '.join(STATUSES)}")
    if not args.summary or len(args.summary.strip()) < 12:
        raise Refused("every stage record needs a summary naming what ran and what it returned (12+ characters)")
    cycle, expected = st.position()
    if stage != expected:
        raise Refused(f"cycle {cycle} expects {expected} next, not {stage}")
    records = st.cycle_stages(cycle)
    if args.status == "skipped":
        if stage in NEVER_SKIP:
            raise Refused(f"{stage} is never skipped")
        if stage in EXPERIMENT_STAGES and st.preregs_in_cycle(cycle):
            raise Refused(f"{stage} cannot be skipped: an experiment was preregistered in cycle {cycle}")
        if stage == "Repair":
            ev = [r for r in records if r["stage"] in FINDINGS_REQUIRED]
            if len(ev) < 2 or any(r["status"] != "done" or r.get("findings") != 0 for r in ev):
                raise Refused("Repair can be skipped only when Evaluate and Audit both completed with 0 findings")
    if stage == "Evaluate" and args.status == "done":
        unrecorded = [p["id"] for p in st.preregs_in_cycle(cycle) if not st.latest_result(p["id"])]
        if unrecorded:
            raise Refused(f"Evaluate cannot be done while {', '.join(unrecorded)} has no recorded result; record it with "
                          "result (inconclusive or invalid if the analysis could not be applied), or record Evaluate failed")
    if stage in FINDINGS_REQUIRED and args.status != "skipped" and (args.findings is None or args.findings < 0):
        raise Refused(f"{stage} needs --findings: the number of problems found (0 if none)")
    if stage == "Revalidate":
        if args.progress not in ("yes", "no"):
            raise Refused("Revalidate needs --progress yes|no: did this cycle add knowledge (a result, a graded claim, a refuted idea or a verified source)?")
        if args.progress == "yes" and not st.knowledge_events_since_last_revalidate():
            raise Refused("--progress yes needs a knowledge record in this cycle: a result, a new or regraded claim, "
                          "a hypothesis resolved or parked, or a verified source. None was recorded, so record --progress no")
        if args.status == "done":
            failed = [r["stage"] for r in records if r["stage"] in ("Execute", "Test") and r["status"] == "failed"]
            repaired = any(r["stage"] == "Repair" and r["status"] == "done" for r in records)
            if failed and not repaired:
                raise Refused(f"{', '.join(failed)} failed in cycle {cycle} with no Repair; record Revalidate failed, or repair first")
    event = {"type": "stage", "cycle": cycle, "stage": stage, "status": args.status, "summary": args.summary.strip()}
    if stage in FINDINGS_REQUIRED:
        event["findings"] = args.findings
    if stage == "Revalidate":
        event.update({"progress": args.progress, "signature": (args.signature or "").strip()})
    return ws.append(event)


def cmd_hyp(ws: Workspace, st: State, args) -> dict:
    if args.hyp_cmd == "add":
        for field in ("statement", "prediction", "falsifier"):
            if not getattr(args, field) or not getattr(args, field).strip():
                raise Refused(f"a hypothesis needs --{field}: a testable hypothesis states what would prove it wrong")
        if not 0.0 < args.prior < 1.0:
            raise Refused("--prior must be strictly between 0 and 1")
        if args.parent and args.parent not in st.hyps:
            raise Refused(f"unknown parent {args.parent}")
        hid = st.next_id("H", st.hyps)
        return ws.append({"type": "hypothesis", "id": hid, "statement": args.statement.strip(),
                          "prediction": args.prediction.strip(), "falsifier": args.falsifier.strip(),
                          "prior": args.prior, "value": args.value, "parent": args.parent})
    if args.hyp_cmd == "set":
        if args.id not in st.hyps:
            raise Refused(f"unknown hypothesis {args.id}")
        if args.status in ("supported", "refuted"):
            wanted = "confirmed" if args.status == "supported" else "refuted"
            outcomes = [st.latest_result(e)["outcome"] for e, p in st.preregs.items()
                        if p["hypothesis"] == args.id and st.latest_result(e)]
            if wanted not in outcomes:
                raise Refused(f"{args.id} cannot be marked {args.status} without a {wanted} experiment result "
                              f"(recorded outcomes: {', '.join(outcomes) or 'none'})")
            if args.status == "supported" and "refuted" in outcomes:
                raise Refused(f"{args.id} also has a refuted result; mark it inconclusive, or narrow it into a new hypothesis")
        if not args.reason.strip():
            raise Refused("--reason is required")
        return ws.append({"type": "hypothesis_update", "id": args.id, "status": args.status, "reason": args.reason.strip()})
    if args.hyp_cmd == "list":
        return {"hypotheses": st.ranked_hypotheses() if args.open else list(st.hyps.values())}
    raise Refused("use hyp add, hyp set or hyp list")


PLAN_TEMPLATE = """# {exp} preregistration

Hypothesis: {hyp}: {statement}
Prediction: {prediction}
Falsifier: {falsifier}
Primary metric: {metric}
Analysis plan (fixed before running): {analysis}
Seeds or independent runs: {seeds}
Command: {command}
Controls: {controls}
Cycle: {cycle}
Locked: {ts}

Changing this file after the lock voids the experiment. Use `lab.py amend {exp} --reason ...` to record a deviation.
"""


def cmd_prereg(ws: Workspace, st: State, args) -> dict:
    if args.hypothesis not in st.hyps:
        raise Refused(f"unknown hypothesis {args.hypothesis}; add it with hyp add first")
    if st.hyps[args.hypothesis]["status"] != "open":
        raise Refused(f"{args.hypothesis} is {st.hyps[args.hypothesis]['status']}; reopen it with hyp set before testing it again")
    for field in ("metric", "prediction", "analysis"):
        if not getattr(args, field).strip():
            raise Refused(f"--{field} is required: decide it before you see any result")
    if args.seeds < 1:
        raise Refused("--seeds must be at least 1")
    if args.hypothesis in st.blocked_hypotheses():
        raise Refused(f"{args.hypothesis} is waiting on a blocking human question; work another branch")
    cycle, _ = st.position()
    exp = st.next_id("E", st.preregs)
    folder = ws.root / "experiments" / exp
    folder.mkdir(parents=True, exist_ok=True)
    hyp = st.hyps[args.hypothesis]
    ts = now()
    plan = folder / "plan.md"
    plan.write_text(PLAN_TEMPLATE.format(exp=exp, hyp=args.hypothesis, statement=hyp["statement"],
                                         prediction=args.prediction.strip(), falsifier=hyp["falsifier"],
                                         metric=args.metric.strip(), analysis=args.analysis.strip(), seeds=args.seeds,
                                         command=args.command or "(set in the experiment folder)",
                                         controls=args.controls or "(none stated)", cycle=cycle, ts=ts), encoding="utf-8")
    return ws.append({"type": "prereg", "id": exp, "hypothesis": args.hypothesis, "metric": args.metric.strip(),
                      "prediction": args.prediction.strip(), "analysis": args.analysis.strip(), "seeds": args.seeds,
                      "cycle": cycle, "plan": str(plan.relative_to(ws.root)), "sha256": sha256_file(plan)})


def cmd_amend(ws: Workspace, st: State, args) -> dict:
    if args.id not in st.preregs:
        raise Refused(f"unknown experiment {args.id}")
    if not args.reason.strip():
        raise Refused("--reason is required: say what changed and why")
    plan = ws.root / st.preregs[args.id]["plan"]
    return ws.append({"type": "amend", "id": args.id, "reason": args.reason.strip(), "sha256": sha256_file(plan)})


def read_runs(paths: list[str]) -> list[dict]:
    runs = []
    for raw in paths:
        path = Path(raw)
        if not path.is_file():
            raise Refused(f"run file {raw} not found; produce it with runner.py")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise Refused(f"run file {raw} is not valid JSON: {exc.msg}") from exc
        if not isinstance(data, dict):
            raise Refused(f"run file {raw} is not a runner.py record (expected a JSON object)")
        if not isinstance(data.get("metrics") or {}, dict):
            raise Refused(f"run file {raw}: metrics must be a JSON object of name to number")
        runs.append({"file": raw, "seed": data.get("seed"), "exit_code": data.get("exit_code"),
                     "timed_out": data.get("timed_out", False), "plan_sha256": data.get("plan_sha256"),
                     "inputs": data.get("inputs_resolved") or {}, "metrics": data.get("metrics") or {}})
    return runs


def cmd_result(ws: Workspace, st: State, args) -> dict:
    if args.id not in st.preregs:
        raise Refused(f"unknown experiment {args.id}; preregister it first")
    pre = st.preregs[args.id]
    plan = ws.root / pre["plan"]
    if not plan.is_file():
        raise Refused(f"{pre['plan']} is missing; the preregistration cannot be checked")
    if sha256_file(plan) != pre["sha256"]:
        raise Refused(f"{pre['plan']} changed after it was locked; record the change with amend --reason, then re-run")
    if args.outcome not in OUTCOMES:
        raise Refused(f"--outcome must be one of {', '.join(OUTCOMES)}")
    previous = st.latest_result(args.id)
    if previous is not None and previous["outcome"] != "invalid":
        raise Refused(f"{args.id} already has a {previous['outcome']} result; an experiment gets one result. "
                      "Preregister a new experiment to test again (more seeds, a fix, a replication)")
    if len(args.summary.strip()) < 12:
        raise Refused("--summary must state the measured value against the prediction")
    drift = st.frozen_drift()
    if drift:
        raise Refused(f"frozen instrument changed: {', '.join(drift)}; restore it, or ask the human and unfreeze with their answer")
    runs = read_runs(args.run or [])
    baseline = read_runs(args.baseline_run or [])
    if baseline and not args.metric_key:
        raise Refused("--baseline-run needs --metric-key: the contrast is computed per seed from that metric")
    checked = runs + baseline
    runs_short = False
    value = args.value
    if args.outcome in ("confirmed", "refuted"):
        if not runs:
            raise Refused("a confirmed or refuted outcome needs --run files from runner.py as evidence")
        broken = [r["file"] for r in checked if r["exit_code"] != 0 or r["timed_out"]]
        if broken:
            raise Refused(f"run(s) {', '.join(broken)} failed or timed out; record the outcome as invalid or inconclusive")
        stale = [r["file"] for r in checked if r["plan_sha256"] != pre["sha256"]]
        if stale:
            raise Refused(f"run(s) {', '.join(stale)} were not made under this experiment's locked plan; "
                          f"run them with runner.py --plan {pre['plan']}")
        seeds = {r["seed"] for r in runs}
        runs_short = len(seeds) < pre["seeds"]
        for path, digest in st.frozen.items():
            missing = [r["file"] for r in checked if r["inputs"].get(path) != digest]
            if missing:
                raise Refused(f"run(s) {', '.join(missing)} did not fingerprint the frozen file {path} with its frozen hash; "
                              "pass it to runner.py with --input")
    if value is not None and not args.metric_key:
        raise Refused("--value needs --metric-key, so the number is computed from the run logs rather than typed")
    contrast = None
    if args.metric_key:
        found = [r["metrics"].get(args.metric_key) for r in runs]
        if not found or any(not isinstance(v, (int, float)) for v in found):
            raise Refused(f"every run must report metric {args.metric_key!r} in metrics.json")
        if baseline:
            # the effect is the paired difference variant minus baseline, one pair per seed; pooling both arms is not an effect
            by_seed = {r["seed"]: r["metrics"].get(args.metric_key) for r in runs}
            base_seed = {r["seed"]: r["metrics"].get(args.metric_key) for r in baseline}
            if len(by_seed) != len(runs) or len(base_seed) != len(baseline) or set(by_seed) != set(base_seed):
                raise Refused("variant and baseline runs must cover the same seeds, one run each; pair them by seed")
            if any(not isinstance(v, (int, float)) for v in base_seed.values()):
                raise Refused(f"every baseline run must report metric {args.metric_key!r} in metrics.json")
            diffs = [by_seed[seed] - base_seed[seed] for seed in by_seed]
            logged = sum(diffs) / len(diffs)
            contrast = "variant minus baseline, paired by seed"
        else:
            logged = sum(found) / len(found)
        if value is not None and abs(value - logged) > 1e-9 * max(1.0, abs(logged)):
            raise Refused(f"--value {value} does not match the mean {logged} of {args.metric_key!r} in the run logs; report the logged number")
        value = logged
    # inputs a run read that no freeze covers: not refused (the data may be legitimate), but recorded so the
    # reviewer can see which numbers rest on data nobody locked
    unfrozen = sorted({path for r in checked for path in r["inputs"] if path not in st.frozen})
    for r in checked:
        r.pop("metrics", None)
        r.pop("inputs", None)
    hypothesis = pre.get("hypothesis")
    siblings = [e for e, p in st.preregs.items() if e != args.id and p.get("hypothesis") == hypothesis and st.valid_results(e)]
    event = ws.append({"type": "result", "id": args.id, "outcome": args.outcome, "summary": args.summary.strip(),
                       "value": value, "metric_key": args.metric_key, "runs": runs, "runs_short": runs_short,
                       "pool_with": siblings, "baseline_runs": baseline, "contrast": contrast,
                       "unfrozen_inputs": unfrozen})
    if unfrozen:
        event = {**event, "unfrozen_note": f"{len(unfrozen)} input(s) were not frozen: {', '.join(unfrozen)}; "
                                           "freeze them before the next experiment if they matter to the claim"}
    if siblings:
        # a confirmation after an inconclusive try overstates the effect if reported alone (winner's curse)
        event = {**event, "report": f"report the estimate pooled over {', '.join(siblings + [args.id])} "
                                    "(stats.py compare with all their runs), not this experiment alone"}
    return event


def cmd_source(ws: Workspace, st: State, args) -> dict:
    if args.source_cmd == "add":
        if not args.title.strip():
            raise Refused("--title is required")
        if not (args.url or args.doi or args.arxiv):
            raise Refused("give --url, --doi or --arxiv so the source can be checked")
        if args.status == "verified" and not (args.how and args.how.strip()):
            raise Refused("a verified source needs --how: how it was checked (for example 'scholar.py verify --doi: title match 0.97, read section 3')")
        sid = st.next_id("S", st.sources)
        return ws.append({"type": "source", "id": sid, "title": args.title.strip(), "url": args.url, "doi": args.doi,
                          "arxiv": args.arxiv, "status": args.status, "how": args.how, "note": args.note})
    if args.source_cmd == "set":
        if args.id not in st.sources:
            raise Refused(f"unknown source {args.id}")
        return ws.append({"type": "source_update", "id": args.id, "status": args.status, "how": args.how})
    raise Refused("use source add or source set")


def cmd_claim(ws: Workspace, st: State, args) -> dict:
    if args.claim_cmd == "add":
        if not args.statement.strip():
            raise Refused("--statement is required")
        evidence = split_ids(args.evidence)
        cid = st.next_id("C", st.claims)
        allowed, reasons = st.grade_allowed(evidence, None)
        if GRADES.index(args.grade) > GRADES.index(allowed):
            raise Refused(f"the evidence supports at most '{allowed}', not '{args.grade}': " + "; ".join(reasons))
        return ws.append({"type": "claim", "id": cid, "statement": args.statement.strip(), "evidence": evidence,
                          "grade": args.grade})
    if args.claim_cmd == "set":
        if args.id not in st.claims:
            raise Refused(f"unknown claim {args.id}")
        claim = st.claims[args.id]
        evidence = sorted(set(claim["evidence"]) | set(split_ids(args.evidence)))
        allowed, reasons = st.grade_allowed(evidence, args.id)
        if GRADES.index(args.grade) > GRADES.index(allowed):
            raise Refused(f"the evidence supports at most '{allowed}', not '{args.grade}': " + "; ".join(reasons))
        return ws.append({"type": "claim_update", "id": args.id, "grade": args.grade, "evidence": evidence})
    if args.claim_cmd == "audit":
        if args.id not in st.claims:
            raise Refused(f"unknown claim {args.id}")
        if len((args.notes or "").strip()) < 12:
            raise Refused("--notes must say what the reviewer tried to break and what happened")
        if args.independent:
            by = (args.by or "").strip().lower()
            if by in ("", "reviewer", "self", "me", "agent", "producer", "same agent", "author", "lead"):
                raise Refused("--independent needs --by naming the separate reviewer (for example 'fresh-context "
                              "subagent R-2' or the human's role); a self-review is not independent")
        return ws.append({"type": "claim_audit", "id": args.id, "verdict": args.verdict, "by": args.by,
                          "independent": args.independent, "notes": args.notes.strip()})
    raise Refused("use claim add, claim set or claim audit")


def cmd_ask(ws: Workspace, st: State, args) -> dict:
    options = [o.strip() for o in (args.options or "").split("|") if o.strip()]
    if len(options) < 2:
        raise Refused("give 2 to 4 --options separated by '|', recommended option first")
    branch = split_ids(args.branch)
    unknown = [b for b in branch if b not in st.hyps]
    if unknown:
        raise Refused(f"unknown hypothesis id(s) in --branch: {', '.join(unknown)}")
    qid = st.next_id("Q", st.questions)
    return ws.append({"type": "question", "id": qid, "question": args.question.strip(), "options": options[:4],
                      "blocking": args.blocking, "branch": branch,
                      "ask_with": "the structured question tool (for example AskUserQuestion); never a question in chat text"})


def cmd_answer(ws: Workspace, st: State, args) -> dict:
    if args.id not in st.questions:
        raise Refused(f"unknown question {args.id}")
    question = st.questions[args.id]
    if question["answer"] is not None:
        raise Refused(f"{args.id} is already answered")
    choice = args.choice.strip()
    if choice not in question.get("options", []) and not choice.lower().startswith("other:"):
        raise Refused(f"--choice must be one of the offered options ({' | '.join(question.get('options', []))}) "
                      "or 'Other: <the human's words>'")
    if len((args.verbatim or "").strip()) < 2:
        raise Refused("--verbatim must hold what the structured question tool returned, word for word; "
                      "the ledger cannot check who answered, so it keeps the human's own words for review")
    return ws.append({"type": "answer", "id": args.id, "choice": choice, "verbatim": args.verbatim.strip(),
                      "via": args.via, "recorded_by": "agent",
                      "note": "recorded by the agent from the human's reply; the ledger cannot authenticate the human"})


def approval(st: State, qid: str | None, must_mention: list[str], action: str) -> dict:
    """An answered question that names what it approves."""
    question = st.questions.get(qid or "")
    if question is None or question["answer"] is None:
        raise Refused(f"{action} needs the human's approval: register it with ask (naming {', '.join(must_mention)}), "
                      "put it to them through the structured question tool, record answer, then pass --approved Q-n")
    text = question["question"]
    missing = [m for m in must_mention if m not in text]
    if missing:
        raise Refused(f"{qid} does not name {', '.join(missing)}; an approval must say exactly what it approves")
    return question


def cmd_criterion(ws: Workspace, st: State, args) -> dict:
    if args.crit_cmd == "add":
        cid = st.next_id("K", st.criteria)
        return ws.append({"type": "criterion", "id": cid, "text": args.text.strip()})
    if args.crit_cmd == "met":
        if args.id not in st.criteria:
            raise Refused(f"unknown criterion {args.id}")
        if args.evidence not in st.claims:
            raise Refused(f"unknown claim {args.evidence}")
        grade = st.claims[args.evidence]["grade"]
        if GRADES.index(grade) < GRADES.index("supported"):
            raise Refused(f"{args.evidence} is only '{grade}'; a success criterion needs a claim graded supported or higher")
        if st.criteria[args.id].get("dropped"):
            raise Refused(f"{args.id} was dropped")
        return ws.append({"type": "criterion_met", "id": args.id, "evidence": args.evidence})
    if args.crit_cmd == "drop":
        if args.id not in st.criteria:
            raise Refused(f"unknown criterion {args.id}")
        crit = st.criteria[args.id]
        if crit.get("dropped"):
            raise Refused(f"{args.id} is already dropped")
        live = [c for c in st.criteria.values() if not c.get("dropped") and c["id"] != args.id]
        duplicate_of = args.duplicate_of
        if duplicate_of is not None and (duplicate_of not in st.criteria or duplicate_of == args.id
                                         or st.criteria[duplicate_of].get("dropped")):
            raise Refused("--duplicate-of must name another live criterion")
        # dropping a criterion changes what done means, so it is always the human's decision
        question = approval(st, args.approved, [args.id], f"dropping {args.id}")
        named = re.findall(r"\bK-\d+\b", question["question"])
        if named and named[0] != args.id:
            raise Refused(f"{args.approved} is about {named[0]} first; ask a question that names {args.id} as the one to drop")
        if not live:
            raise Refused("cannot drop the last live success criterion; add its replacement first")
        return ws.append({"type": "criterion_drop", "id": args.id, "reason": args.reason.strip(),
                          "duplicate_of": duplicate_of, "approved": args.approved})
    raise Refused("use criterion add, met or drop")


def decide(st: State) -> dict:
    """Pick the next move. There is deliberately no budget stop: only the human ends the programme."""
    cycle, stage = st.position()
    if st.stopped:
        return {"decision": "stopped", "reason": st.stopped["reason"],
                "do": "stay stopped until the human says to resume; then record resume"}
    if stage != "Investigate":
        return {"decision": "continue", "cycle": cycle, "next_stage": stage,
                "do": f"finish cycle {cycle}: record {stage} next"}
    pending = st.pending_questions()
    blocked = st.blocked_hypotheses()
    workable = [h for h in st.ranked_hypotheses() if h["id"] not in blocked]
    open_exps = [e for e in st.preregs if not st.results.get(e)]
    digest_due = False
    last_digest_seq = st.digests[-1]["seq"] if st.digests else 0
    cycles_since = sum(1 for r in st.completed_cycles() if r["seq"] > last_digest_seq)
    if cycles_since >= st.init.get("digest_every", DEFAULT_DIGEST_EVERY):
        digest_due = True
    elif st.completed_cycles():
        since = parse_time(st.digests[-1]["ts"] if st.digests else st.init["ts"])
        hours = (dt.datetime.now(dt.timezone.utc) - since).total_seconds() / 3600
        digest_due = hours >= st.init.get("digest_hours", DEFAULT_DIGEST_HOURS)
    stall_after = st.init.get("stall_after", DEFAULT_STALL_AFTER)
    criteria = [c for c in st.criteria.values() if not c.get("dropped")]
    all_met = bool(criteria) and all(c["met"] for c in criteria)
    base = {"cycle": cycle, "next_stage": "Investigate", "pending_questions": [q["id"] for q in pending],
            "digest_due": digest_due}
    if all_met:
        return {**base, "decision": "milestone",
                "do": "every success criterion is met: write a digest, then ask the human (structured question) "
                      "whether to deepen, broaden, write the final report, or stop. Keep working on the "
                      "highest-value open thread while the question waits."}
    if digest_due:
        return {**base, "decision": "checkpoint",
                "do": "write a digest (lab.py digest --write), surface pending questions through the structured "
                      "question tool, then continue the next cycle without waiting for an answer"}
    if st.stall_count() >= stall_after or st.repeated_signature(stall_after):
        return {**base, "decision": "pivot", "stalled_cycles": st.stall_count(),
                "signature": st.repeated_signature(stall_after),
                "do": "change strategy, not effort: re-scout the literature, generate new hypotheses from a "
                      "different angle, change method or instrument, decompose the question, or run an "
                      "elicitation-judgement review. Record the pivot with note, then start Investigate."}
    if not workable and not open_exps and pending and any(q.get("blocking") for q in pending):
        return {**base, "decision": "await_human",
                "do": "every open branch waits on a blocking question: ask it now with the structured question "
                      "tool; meanwhile scout literature or audit the workspace, which never needs approval"}
    if open_exps:
        return {**base, "decision": "continue", "focus": open_exps[0],
                "do": f"{open_exps[0]} is preregistered without a result: run it with runner.py and record the result"}
    if workable:
        top = workable[0]
        return {**base, "decision": "continue", "focus": top["id"],
                "do": f"test {top['id']} (score {top['score']}): {top['statement']}"}
    return {**base, "decision": "continue", "focus": None,
            "do": "no open hypotheses: scout the literature and the data for gaps, then add hypotheses"}


def cmd_brief(ws: Workspace, st: State, args) -> dict:
    cycle, stage = st.position()
    grades = {g: [c["id"] for c in st.claims.values() if c["grade"] == g] for g in GRADES}
    return {
        "question": st.init["question"], "domain": st.init.get("domain"),
        "cycle": cycle, "next_stage": stage, "completed_cycles": len(st.completed_cycles()),
        "criteria": list(st.criteria.values()),
        "top_hypotheses": [{k: h.get(k) for k in ("id", "statement", "prior", "value", "attempts", "score")}
                           for h in st.ranked_hypotheses()[:5]],
        "hypotheses_to_update": [h["id"] for h in st.open_hypotheses()
                                 if any((st.latest_result(e) or {}).get("outcome") in ("confirmed", "refuted")
                                        for e, p in st.preregs.items() if p["hypothesis"] == h["id"])],
        "experiments_without_result": [e for e in st.preregs if not st.results.get(e)],
        "pending_questions": [{k: q[k] for k in ("id", "question", "options", "blocking", "branch")} for q in st.pending_questions()],
        "claims_by_grade": grades,
        "unverified_sources": [s["id"] for s in st.sources.values() if s["status"] == "unverified"],
        "results_by_outcome": {o: sum(1 for rs in st.results.values() for r in rs if r["outcome"] == o) for o in OUTCOMES},
        "frozen_files": len(st.frozen), "frozen_drift": st.frozen_drift(),
        "stalled_cycles": st.stall_count(),
        "last_digest": st.digests[-1]["path"] if st.digests else None,
        "decision": decide(st),
    }


def cmd_digest(ws: Workspace, st: State, args) -> dict:
    last_seq = st.digests[-1]["seq"] if st.digests else 0
    new = [e for e in st.events if e.get("seq", 0) > last_seq]
    lines = [f"# Digest {len(st.digests) + 1}", "", f"Question: {st.init['question']}", f"Written: {now()}", ""]

    def section(title: str, kind: str, fmt) -> None:
        items = [e for e in new if e.get("type") == kind]
        lines.append(f"## {title} ({len(items)})")
        lines.extend(f"- {fmt(e)}" for e in items) if items else lines.append("- none")
        lines.append("")

    section("Stages recorded", "stage", lambda e: f"cycle {e['cycle']} {e['stage']} {e['status']}: {e['summary']}")
    section("Results", "result", lambda e: f"{e['id']} {e['outcome']}: {e['summary']}")
    section("Claims", "claim", lambda e: f"{e['id']} [{e['grade']}] {e['statement']} (evidence: {', '.join(e['evidence']) or 'none'})")
    section("Claim grade changes", "claim_update", lambda e: f"{e['id']} -> {e['grade']}")
    section("New hypotheses", "hypothesis", lambda e: f"{e['id']} {e['statement']}")
    section("Sources", "source", lambda e: f"{e['id']} [{e['status']}] {e['title']} (checked: {e.get('how') or 'not yet'})")
    # everything recorded in the human's name or as independent, so the human can confirm or contest it
    section("Answers recorded as yours (check them)", "answer",
            lambda e: f"{e['id']} -> {e['choice']} (your words: \"{e.get('verbatim', '')}\", via {e.get('via', '?')})")
    section("Approvals used", "unfreeze", lambda e: f"unfroze {', '.join(e['files'])} on {e['approved']}")
    section("Criteria dropped", "criterion_drop", lambda e: f"{e['id']} on {e['approved']}: {e['reason']}")
    section("Adversarial audits", "claim_audit",
            lambda e: f"{e['id']} {e['verdict']} by {e['by']}{' (independent)' if e.get('independent') else ''}: {e['notes']}")
    lines.append("## Waiting on the human")
    pending = st.pending_questions()
    lines.extend(f"- {q['id']}{' (blocking)' if q.get('blocking') else ''}: {q['question']} options: {' | '.join(q['options'])}" for q in pending) if pending else lines.append("- nothing")
    lines += ["", "## Next", f"- {decide(st)['do']}", ""]
    text = "\n".join(lines)
    result = {"digest": text}
    if args.write:
        path = ws.root / "digests" / f"D-{len(st.digests) + 1}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        ws.append({"type": "digest", "path": str(path.relative_to(ws.root))})
        result["path"] = str(path)
    return result


def audit(ws: Workspace, st: State) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    for exp, pre in st.preregs.items():
        plan = ws.root / pre["plan"]
        if not plan.is_file():
            errors.append(f"{exp}: plan file {pre['plan']} is missing")
        elif sha256_file(plan) != pre["sha256"]:
            errors.append(f"{exp}: plan changed after the lock with no amend record")
        if not st.results.get(exp):
            age = len([r for r in st.completed_cycles() if r["cycle"] >= pre.get("cycle", 0)])
            if age >= 2:
                warnings.append(f"{exp}: preregistered {age} cycles ago with no result")
    for path in st.frozen_drift():
        errors.append(f"frozen instrument changed: {path}")
    for cid, claim in st.claims.items():
        try:
            allowed, reasons = st.grade_allowed(claim["evidence"], cid)
        except Refused as exc:
            errors.append(f"{cid}: {exc}")
            continue
        if GRADES.index(claim["grade"]) > GRADES.index(allowed):
            errors.append(f"{cid}: graded '{claim['grade']}' but the evidence now supports only '{allowed}' ({'; '.join(reasons)})")
    for kid, crit in st.criteria.items():
        if crit["met"]:
            claim = st.claims.get(crit["evidence"])
            if claim is None or GRADES.index(claim["grade"]) < GRADES.index("supported"):
                errors.append(f"{kid}: marked met, but its claim is no longer supported")
    for q in st.pending_questions():
        warnings.append(f"{q['id']}: still waiting on the human{' (blocking)' if q.get('blocking') else ''}")
    unverified = [s["id"] for s in st.sources.values() if s["status"] == "unverified"]
    if unverified:
        warnings.append(f"unverified sources: {', '.join(unverified)}")
    return {"errors": errors, "warnings": warnings, "ok": not errors}


def cmd_freeze(ws: Workspace, st: State, args) -> dict:
    files = {}
    for raw in args.file:
        p = Path(raw)
        if not p.is_file():
            raise Refused(f"{raw} not found")
        files[str(p.resolve())] = sha256_file(p)
    if not args.reason.strip():
        raise Refused("--reason is required")
    # re-freezing a file under a new hash accepts its change; that needs the same approval as unfreeze
    rehash = [p for p, digest in files.items() if p in st.frozen and st.frozen[p] != digest]
    if rehash:
        approval(st, args.approved, [Path(p).name for p in rehash], "re-freezing a changed instrument")
    return ws.append({"type": "freeze", "files": files, "reason": args.reason.strip(),
                      "approved": args.approved if rehash else None})


def cmd_unfreeze(ws: Workspace, st: State, args) -> dict:
    files = [str(Path(raw).resolve()) for raw in args.file]
    unknown = [f for f in files if f not in st.frozen]
    if unknown:
        raise Refused(f"not frozen: {', '.join(unknown)}")
    question = approval(st, args.approved, [Path(f).name for f in files], "unfreezing the instrument")
    return ws.append({"type": "unfreeze", "files": files, "approved": args.approved, "answer": question["answer"]})


def cmd_stop(ws: Workspace, st: State, args) -> dict:
    if not args.reason.strip():
        raise Refused("--reason is required")
    return ws.append({"type": "stop", "reason": args.reason.strip(), "by": args.by})


def cmd_resume(ws: Workspace, st: State, args) -> dict:
    if not st.stopped:
        raise Refused("the programme is not paused")
    if st.stopped.get("by", "human") == "human":
        approval(st, args.approved, ["resume"], "resuming after the human's stop")
    return ws.append({"type": "resume", "reason": args.reason.strip(), "approved": args.approved})


def cmd_note(ws: Workspace, st: State, args) -> dict:
    if not args.text.strip():
        raise Refused("--text is required")
    return ws.append({"type": "note", "kind": args.kind, "text": args.text.strip()})


# --------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lab.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", default=os.environ.get("RESEARCH_ROOT", DEFAULT_ROOT),
                   help=f"workspace folder (default {DEFAULT_ROOT}, or $RESEARCH_ROOT)")
    p.add_argument("--text", dest="as_text", action="store_true", help="print plain text instead of JSON where supported")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("init", help="create a workspace and charter")
    s.add_argument("--question", required=True)
    s.add_argument("--domain", default="general", help="math, physics, cs, ml, biology, chemistry, social, engineering, general")
    s.add_argument("--success", action="append", default=[], help="a success criterion (repeatable)")
    s.add_argument("--digest-every", type=int, default=DEFAULT_DIGEST_EVERY, help="cycles between digests")
    s.add_argument("--digest-hours", type=float, default=DEFAULT_DIGEST_HOURS, help="hours between digests")
    s.add_argument("--stall-after", type=int, default=DEFAULT_STALL_AFTER, help="no-progress cycles before a pivot")
    s.add_argument("--force", action="store_true")

    sub.add_parser("brief", help="resume brief: start every session with this")
    sub.add_parser("decide", help="the next move (never a budget stop)")
    sub.add_parser("audit", help="lint the workspace for broken evidence")

    s = sub.add_parser("stage", help="record a cycle stage")
    s.add_argument("stage")
    s.add_argument("status", choices=STATUSES)
    s.add_argument("--summary", required=True)
    s.add_argument("--findings", type=int)
    s.add_argument("--progress", choices=("yes", "no"))
    s.add_argument("--signature", default="")

    s = sub.add_parser("hyp", help="hypotheses")
    hs = s.add_subparsers(dest="hyp_cmd", required=True)
    a = hs.add_parser("add")
    a.add_argument("--statement", required=True)
    a.add_argument("--prediction", required=True)
    a.add_argument("--falsifier", required=True)
    a.add_argument("--prior", type=float, default=0.5, help="your belief it is true, 0-1 (uncertain ideas rank higher)")
    a.add_argument("--value", choices=tuple(VALUE_WEIGHT), default="medium", help="value to the question if resolved")
    a.add_argument("--parent")
    a = hs.add_parser("set")
    a.add_argument("id")
    a.add_argument("--status", required=True, choices=HYP_STATUSES)
    a.add_argument("--reason", required=True)
    a = hs.add_parser("list")
    a.add_argument("--open", action="store_true", help="only open hypotheses, ranked")

    s = sub.add_parser("prereg", help="preregister and lock an experiment")
    s.add_argument("--hypothesis", required=True)
    s.add_argument("--metric", required=True)
    s.add_argument("--prediction", required=True)
    s.add_argument("--analysis", required=True, help="the test, threshold and correction you will apply")
    s.add_argument("--seeds", type=int, default=3)
    s.add_argument("--command")
    s.add_argument("--controls")

    s = sub.add_parser("amend", help="record a deviation from a locked plan")
    s.add_argument("id")
    s.add_argument("--reason", required=True)

    s = sub.add_parser("result", help="record an experiment result")
    s.add_argument("id")
    s.add_argument("--outcome", required=True, choices=OUTCOMES)
    s.add_argument("--summary", required=True)
    s.add_argument("--value", type=float)
    s.add_argument("--run", nargs="*", help="run.json files written by runner.py")
    s.add_argument("--metric-key", help="metric name in each run's metrics.json; the value is computed from the logs")
    s.add_argument("--baseline-run", nargs="*", help="run.json files of the default arm; with --metric-key the value is the paired mean of variant minus baseline per seed")

    s = sub.add_parser("freeze", help="lock the evaluator, tests or data so the agent cannot change them")
    s.add_argument("--file", action="append", required=True)
    s.add_argument("--reason", required=True)
    s.add_argument("--approved", help="the answered question id that approves re-freezing a file that changed")
    s = sub.add_parser("unfreeze", help="release a frozen file after the human approved it")
    s.add_argument("--file", action="append", required=True)
    s.add_argument("--approved", required=True, help="the answered question id that approved the change")

    s = sub.add_parser("source", help="literature sources")
    ss = s.add_subparsers(dest="source_cmd", required=True)
    a = ss.add_parser("add")
    a.add_argument("--title", required=True)
    a.add_argument("--url")
    a.add_argument("--doi")
    a.add_argument("--arxiv")
    a.add_argument("--status", choices=SOURCE_STATUSES, default="unverified")
    a.add_argument("--how", help="how it was verified")
    a.add_argument("--note")
    a = ss.add_parser("set")
    a.add_argument("id")
    a.add_argument("--status", required=True, choices=SOURCE_STATUSES)
    a.add_argument("--how")

    s = sub.add_parser("claim", help="graded claims")
    cs = s.add_subparsers(dest="claim_cmd", required=True)
    a = cs.add_parser("add")
    a.add_argument("--statement", required=True)
    a.add_argument("--evidence", default="", help="comma-separated E-n and S-n ids")
    a.add_argument("--grade", required=True, choices=GRADES)
    a = cs.add_parser("set")
    a.add_argument("id")
    a.add_argument("--grade", required=True, choices=GRADES)
    a.add_argument("--evidence", default="")
    a = cs.add_parser("audit")
    a.add_argument("id")
    a.add_argument("--verdict", required=True, choices=("pass", "fail"))
    a.add_argument("--by", default="reviewer")
    a.add_argument("--independent", action="store_true",
                   help="the reviewer worked in a fresh context without the producer's conclusion (needed for established)")
    a.add_argument("--notes", required=True)

    s = sub.add_parser("ask", help="register a question for the human")
    s.add_argument("--question", required=True)
    s.add_argument("--options", required=True, help="'Recommended option|Other option|...'")
    s.add_argument("--blocking", action="store_true", help="the branch cannot proceed without the answer")
    s.add_argument("--branch", help="hypothesis ids the question blocks")

    s = sub.add_parser("answer", help="record the human's answer")
    s.add_argument("id")
    s.add_argument("--choice", required=True, help="one of the offered options, or 'Other: <text>'")
    s.add_argument("--verbatim", required=True, help="the human's reply exactly as the question tool returned it")
    s.add_argument("--via", default="structured-tool", choices=("structured-tool", "chat-fallback", "standing-instruction"))

    s = sub.add_parser("criterion", help="success criteria")
    ks = s.add_subparsers(dest="crit_cmd", required=True)
    a = ks.add_parser("add")
    a.add_argument("--text", required=True)
    a = ks.add_parser("met")
    a.add_argument("id")
    a.add_argument("--evidence", required=True, help="a claim id graded supported or higher")
    a = ks.add_parser("drop", help="withdraw a criterion (append-only: the record stays)")
    a.add_argument("id")
    a.add_argument("--reason", required=True)
    a.add_argument("--duplicate-of", help="the live criterion this one duplicates")
    a.add_argument("--approved", required=True, help="an answered question Q-n, naming this criterion, in which the human agreed to drop it")

    s = sub.add_parser("digest", help="summarise progress since the last digest")
    s.add_argument("--write", action="store_true", help="save to digests/ and record it")
    s.add_argument("--text", dest="as_text", action="store_true", help="print the digest as Markdown")

    s = sub.add_parser("stop", help="pause the programme (human request)")
    s.add_argument("--reason", required=True)
    s.add_argument("--by", default="human")
    s = sub.add_parser("resume", help="resume after a stop")
    s.add_argument("--reason", default="resumed by the human")
    s.add_argument("--approved", help="after a human stop: an answered question Q-n that mentions 'resume'")

    s = sub.add_parser("note", help="free-form log entry (pivot, insight, dead end)")
    s.add_argument("--text", required=True)
    s.add_argument("--kind", default="note", choices=("note", "pivot", "dead-end", "insight", "risk"))
    return p


def emit(result: dict, as_text: bool) -> None:
    if as_text and "digest" in result:
        print(result["digest"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    ws = Workspace(Path(args.root))
    try:
        if args.cmd == "init":
            emit(cmd_init(ws, args), args.as_text)
            return EXIT_OK
        if args.cmd not in ("audit", "decide", "brief") and ws.ledger.is_file():
            # read, decide and append under one lock, so parallel writers cannot reuse an id
            with locked(ws.ledger):
                ws.held = True
                try:
                    return run_command(ws, State(ws.events()), args)
                finally:
                    ws.held = False
        return run_command(ws, State(ws.events()), args)
    except Refused as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return EXIT_REFUSED
    except FileProblem as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_FILE


def run_command(ws: Workspace, st: State, args) -> int:
    if args.cmd == "audit":
        result = audit(ws, st)
        emit(result, args.as_text)
        return EXIT_OK if result["ok"] else EXIT_REFUSED
    if args.cmd == "decide":
        emit(decide(st), args.as_text)
        return EXIT_OK
    handlers = {
        "brief": cmd_brief, "stage": cmd_stage, "hyp": cmd_hyp, "prereg": cmd_prereg, "amend": cmd_amend,
        "result": cmd_result, "source": cmd_source, "claim": cmd_claim, "ask": cmd_ask, "answer": cmd_answer,
        "criterion": cmd_criterion, "digest": cmd_digest, "freeze": cmd_freeze, "unfreeze": cmd_unfreeze, "stop": cmd_stop, "resume": cmd_resume, "note": cmd_note,
    }
    emit(handlers[args.cmd](ws, st, args), args.as_text)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
