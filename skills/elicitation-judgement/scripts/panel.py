#!/usr/bin/env python3
"""Check and summarise an elicitation panel. Standard library only.

  python3 panel.py check  PANEL_DIR [--json]   halts on invalid or consensus-like output
  python3 panel.py ledger PANEL_DIR            writes PANEL_DIR/ledger.md when there are no halts

PANEL_DIR holds frame.json, round1/<hat>.json, optional round2/<hat>.json and
decision.md (written by the orchestrator after reading the ledger).
Exit 0: no halts. Exit 1: at least one halt. Exit 2: bad usage.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

ROSTER = {
    "white", "red", "black", "yellow", "green", "blue",
    "frontline", "cost-owner", "adversary", "maintainer", "precedent",
}
VERDICTS = {"issue", "needs_evidence", "no_issue"}
MODES = {"parallel", "sequential"}
ACCEPTED = {"pending", "true", "false"}
MIN_HATS, MAX_HATS = 3, 6
MAX_OPTIONS = 5
MAX_FINDINGS = 3
MAX_CHALLENGES = 2
UNSUPPORTED = "UNSUPPORTED"

HAT_KEYS = {"hat", "round", "skipped", "skip_reason", "options", "findings", "challenges"}
OPTION_KEYS = {"verdict", "claim", "falsifier", "missing", "sources"}
FINDING_KEYS = {"option", "text", "sources"}
CHALLENGE_KEYS = {"to", "option", "text", "sources"}
VOTE_KEYS = {"vote", "votes", "ballot", "majority", "consensus", "agree", "agreement",
             "approve", "approval", "endorse", "endorsement"}
SCORE_KEYS = {"score", "scores", "rating", "ratings", "rank", "ranking", "weight",
              "weights", "points", "percent"}

OPTION_ID = re.compile(r"^O\d+$")
EVIDENCE_ID = re.compile(r"^E\d+$")
URL = re.compile(r"^https?://\S+$")
FILE_LINE = re.compile(r"^[^\s:]+:\d+$")
SCORE_TEXT = re.compile(r"\b\d+(\.\d+)?\s*/\s*(5|10|100)\b")
FORBIDDEN = re.compile(
    r"\b(consensus|unanimous(ly)?|panel agreed|majority|weighted (score|sum|average)"
    r"|fusion score|averaged? (the )?(verdicts?|scores?)|votes?|voted)\b",
    re.IGNORECASE,
)
SECTIONS = ["## Frame", "## Options", "## Open disagreements", "## Recommendation", "## Human decision"]


class Report:
    def __init__(self) -> None:
        self.items: list[tuple[str, str, str, str]] = []

    def halt(self, code: str, where: str, msg: str) -> None:
        self.items.append(("HALT", code, where, msg))

    def warn(self, code: str, where: str, msg: str) -> None:
        self.items.append(("WARN", code, where, msg))

    def halts(self) -> list[tuple[str, str, str, str]]:
        return [item for item in self.items if item[0] == "HALT"]

    def warnings(self) -> list[tuple[str, str, str, str]]:
        return [item for item in self.items if item[0] == "WARN"]


def _text(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def _one_line(value: Any) -> str:
    return " ".join(str(value).split())


def _cell(value: Any) -> str:
    return _one_line(value).replace("|", "\\|")


def read_json(path: Path, rep: Report, code: str, label: str) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        rep.halt(code, label, f"cannot read JSON ({exc.__class__.__name__})")
        return None


def _unknown_keys(obj: dict, allowed: set[str], where: str, rep: Report) -> None:
    for key in obj:
        if key in allowed:
            continue
        if key in VOTE_KEYS:
            rep.halt("VOTE_RETURNED", where, f"key '{key}': a hat returned a vote, not a verdict")
        elif key in SCORE_KEYS:
            rep.halt("SCORE_RETURNED", where, f"key '{key}': a hat returned a score, not a verdict")
        else:
            rep.halt("UNKNOWN_KEY", where, f"key '{key}' is not in the schema")


def _scan_text(node: Any, where: str, rep: Report) -> None:
    if isinstance(node, dict):
        for value in node.values():
            _scan_text(value, where, rep)
    elif isinstance(node, list):
        for value in node:
            _scan_text(value, where, rep)
    elif isinstance(node, str) and SCORE_TEXT.search(node):
        rep.halt("SCORE_TEXT", where, "contains a score such as 7/10; ask for a verdict instead")


def _valid_source(source: str, frame: dict) -> bool:
    return (source == UNSUPPORTED or source in frame["evidence"]
            or bool(URL.match(source)) or bool(FILE_LINE.match(source)))


def validate_frame(frame: Any, rep: Report) -> dict | None:
    where = "frame.json"
    if not isinstance(frame, dict):
        rep.halt("FRAME_INVALID", where, "must be a JSON object")
        return None
    before = len(rep.halts())
    for key in ("question", "owner", "reversibility"):
        if not _text(frame.get(key)):
            rep.halt("FRAME_INVALID", where, f"'{key}' must be a non-empty string")
    criteria = frame.get("criteria")
    if not isinstance(criteria, list) or not criteria or not all(_text(c) for c in criteria):
        rep.halt("FRAME_INVALID", where, "'criteria' must be a non-empty list of strings")
    options = frame.get("options")
    if not isinstance(options, dict) or not 2 <= len(options) <= MAX_OPTIONS:
        rep.halt("FRAME_INVALID", where, f"'options' must map 2 to {MAX_OPTIONS} ids (O1, O2, ...) to text")
    else:
        for oid, text in options.items():
            if not OPTION_ID.match(oid) or not _text(text):
                rep.halt("FRAME_INVALID", where, f"option '{oid}' needs an id like O1 and non-empty text")
    evidence = frame.get("evidence", {})
    if not isinstance(evidence, dict):
        rep.halt("FRAME_INVALID", where, "'evidence' must map ids (E1, E2, ...) to text")
        evidence = {}
    for eid, text in evidence.items():
        if not EVIDENCE_ID.match(eid) or not _text(text):
            rep.halt("FRAME_INVALID", where, f"evidence '{eid}' needs an id like E1 and non-empty text")
    mode = frame.get("mode", "parallel")
    if mode not in MODES:
        rep.halt("FRAME_INVALID", where, "'mode' must be parallel or sequential")
    if "round2_skip_reason" in frame and not _text(frame["round2_skip_reason"]):
        rep.halt("FRAME_INVALID", where, "'round2_skip_reason', when present, must be a non-empty string")
    if len(rep.halts()) > before:
        return None
    if mode == "sequential":
        rep.warn("SEQUENTIAL_MODE", where,
                 "hats ran one after another in one context; isolation is weaker, so say so in the decision")
    return {"options": list(options), "evidence": set(evidence), "mode": mode, "raw": frame}


def _option(entry: Any, oid: str, label: str, frame: dict, rep: Report) -> dict | None:
    where = f"{label} {oid}"
    if not isinstance(entry, dict):
        rep.halt("OPTION_INVALID", where, "must be an object")
        return None
    _unknown_keys(entry, OPTION_KEYS, where, rep)
    verdict = entry.get("verdict")
    if verdict not in VERDICTS:
        rep.halt("VERDICT_INVALID", where, "verdict must be issue, needs_evidence or no_issue")
        return None
    if not _text(entry.get("claim")):
        rep.halt("CLAIM_MISSING", where, "claim must say what this hat thinks of the option")
    sources = entry.get("sources")
    if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
        rep.halt("SOURCE_INVALID", where, "sources must be a list of strings")
        sources = []
    for source in sources:
        if not _valid_source(source, frame):
            rep.halt("SOURCE_INVALID", where,
                     f"'{source}' is not an evidence id, a URL, file:line or UNSUPPORTED")
    cited = [s for s in sources if s != UNSUPPORTED]
    falsifier = entry.get("falsifier", "")
    missing = entry.get("missing", "")
    if not isinstance(falsifier, str) or not isinstance(missing, str):
        rep.halt("OPTION_INVALID", where, "falsifier and missing must be strings")
        falsifier, missing = "", ""
    if verdict in ("issue", "no_issue") and not cited:
        rep.halt("UNSOURCED", where, f"{verdict} needs a cited source, not only UNSUPPORTED")
    if verdict in ("issue", "no_issue") and UNSUPPORTED in sources:
        rep.halt("UNSUPPORTED_MISUSE", where, "UNSUPPORTED is allowed only with needs_evidence")
    if verdict == "no_issue" and not _text(falsifier):
        rep.halt("FALSIFIER_MISSING", where, "no_issue must name the defect it looked for")
    if verdict == "needs_evidence":
        if not sources:
            rep.halt("UNSOURCED", where, "needs_evidence lists what was checked, or UNSUPPORTED")
        if not _text(missing):
            rep.halt("MISSING_EMPTY", where, "needs_evidence must say what evidence would settle it")
    return {"verdict": verdict, "claim": entry.get("claim", ""), "falsifier": falsifier,
            "missing": missing, "sources": sources}


def _findings(findings: list, label: str, frame: dict, options: dict, rep: Report) -> list:
    if len(findings) > MAX_FINDINGS:
        rep.halt("FINDING_LIMIT", label, f"at most {MAX_FINDINGS} findings per hat per round")
    clean = []
    for index, finding in enumerate(findings, start=1):
        where = f"{label} finding {index}"
        if not isinstance(finding, dict):
            rep.halt("FINDING_INVALID", where, "must be an object")
            continue
        _unknown_keys(finding, FINDING_KEYS, where, rep)
        oid = finding.get("option")
        if oid not in frame["options"]:
            rep.halt("FINDING_OPTION", where, "option must be an id from frame.json")
            continue
        if not _text(finding.get("text")):
            rep.halt("FINDING_INVALID", where, "text is empty")
        sources = finding.get("sources")
        if (not isinstance(sources, list) or not sources
                or not all(isinstance(s, str) and _valid_source(s, frame) for s in sources)):
            rep.halt("SOURCE_INVALID", where, "finding sources must be a non-empty list of valid sources")
            sources = []
        entry = options.get(oid)
        if entry is not None and entry["verdict"] == "no_issue":
            rep.halt("FINDING_CONTRADICTS", where, f"{oid} is marked no_issue")
        clean.append({"option": oid, "text": finding.get("text", ""), "sources": sources})
    for oid, entry in options.items():
        if entry["verdict"] != "no_issue" and not any(f["option"] == oid for f in clean):
            rep.halt("FINDING_UNLINKED", label, f"{oid} is {entry['verdict']} but has no finding")
    return clean


def _challenges(challenges: list, round_no: int, label: str, frame: dict, rep: Report) -> list:
    if round_no == 1 and challenges:
        rep.halt("CHALLENGE_IN_ROUND1", label, "challenges belong to round 2")
        return []
    if len(challenges) > MAX_CHALLENGES:
        rep.halt("CHALLENGE_LIMIT", label, f"at most {MAX_CHALLENGES} challenges per hat")
    clean = []
    for index, challenge in enumerate(challenges, start=1):
        where = f"{label} challenge {index}"
        if not isinstance(challenge, dict):
            rep.halt("CHALLENGE_INVALID", where, "must be an object")
            continue
        _unknown_keys(challenge, CHALLENGE_KEYS, where, rep)
        if not isinstance(challenge.get("to"), str):
            rep.halt("CHALLENGE_INVALID", where, "'to' must name the challenged hat")
        if challenge.get("option") not in frame["options"]:
            rep.halt("CHALLENGE_INVALID", where, "'option' must be an id from frame.json")
        if not _text(challenge.get("text")):
            rep.halt("CHALLENGE_INVALID", where, "text is empty")
        sources = challenge.get("sources")
        if (not isinstance(sources, list) or not sources
                or not all(isinstance(s, str) and _valid_source(s, frame) for s in sources)):
            rep.halt("SOURCE_INVALID", where, "challenge sources must be a non-empty list of valid sources")
            sources = []
        clean.append({"to": challenge.get("to"), "option": challenge.get("option"),
                      "text": challenge.get("text", ""), "sources": sources})
    return clean


def validate_hat(label: str, data: Any, round_no: int, frame: dict, rep: Report) -> dict | None:
    name = Path(label).stem
    if name not in ROSTER:
        rep.halt("HAT_UNKNOWN", label, f"'{name}' is not on the roster ({', '.join(sorted(ROSTER))})")
        return None
    if not isinstance(data, dict):
        rep.halt("HAT_FILE_INVALID", label, "must be a JSON object")
        return None
    _unknown_keys(data, HAT_KEYS, label, rep)
    if data.get("hat") != name:
        rep.halt("HAT_FILE_INVALID", label, "'hat' must equal the file name")
    if data.get("round") != round_no:
        rep.halt("HAT_FILE_INVALID", label, f"'round' must be {round_no}")
    skipped = data.get("skipped", False)
    if not isinstance(skipped, bool):
        rep.halt("HAT_FILE_INVALID", label, "'skipped' must be true or false")
        skipped = False
    options = data.get("options", {})
    findings = data.get("findings", [])
    challenges = data.get("challenges", [])
    if not isinstance(options, dict) or not isinstance(findings, list) or not isinstance(challenges, list):
        rep.halt("HAT_FILE_INVALID", label, "'options' must be an object; 'findings' and 'challenges' lists")
        return None
    _scan_text(data, label, rep)
    if skipped:
        reason = data.get("skip_reason")
        if not _text(reason):
            rep.halt("SKIP_REASON_MISSING", label, "a skipped hat must say why it has nothing to add")
        if options or findings or challenges:
            rep.halt("SKIPPED_HAS_OUTPUT", label, "a skipped hat gives no verdicts, findings or challenges")
        return {"hat": name, "skipped": True, "reason": reason or "", "options": {},
                "findings": [], "challenges": []}
    for oid in frame["options"]:
        if oid not in options:
            rep.halt("OPTION_MISSING", label, f"no verdict for {oid}; give one for every option, or skip the hat")
    for oid in options:
        if oid not in frame["options"]:
            rep.halt("OPTION_UNKNOWN", label, f"'{oid}' is not in frame.json")
    clean_options: dict[str, dict] = {}
    for oid in frame["options"]:
        if oid in options:
            entry = _option(options[oid], oid, label, frame, rep)
            if entry is not None:
                clean_options[oid] = entry
    clean_findings = _findings(findings, label, frame, clean_options, rep)
    clean_challenges = _challenges(challenges, round_no, label, frame, rep)
    return {"hat": name, "skipped": False, "reason": "", "options": clean_options,
            "findings": clean_findings, "challenges": clean_challenges}


def _conflicts(per_hat: dict[str, dict], options: list[str]) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    for oid in options:
        verdicts = {h: opts[oid]["verdict"] for h, opts in per_hat.items() if oid in opts}
        if len(set(verdicts.values())) > 1:
            result[oid] = verdicts
    return result


def analyse(panel: Path) -> tuple[Report, dict | None]:
    rep = Report()
    if not panel.is_dir():
        rep.halt("PANEL_MISSING", str(panel), "not a directory")
        return rep, None
    frame_data = read_json(panel / "frame.json", rep, "FRAME_INVALID", "frame.json")
    frame = validate_frame(frame_data, rep) if frame_data is not None else None
    if frame is None:
        return rep, None

    for extra in sorted(p.name for p in panel.iterdir()
                        if p.is_dir() and re.fullmatch(r"round\d+", p.name)
                        and p.name not in {"round1", "round2"}):
        rep.halt("ROUND_LIMIT", extra, "the protocol allows two rounds")

    r1_dir, r2_dir = panel / "round1", panel / "round2"
    r1_files = sorted(r1_dir.glob("*.json")) if r1_dir.is_dir() else []
    if not r1_files:
        rep.halt("NO_ROUND1", "round1/", "no hat files")
        return rep, None
    if len(r1_files) > MAX_HATS:
        rep.halt("HAT_LIMIT", "round1/", f"at most {MAX_HATS} hats per panel")
    if len(r1_files) < MIN_HATS:
        rep.warn("FEW_HATS", "round1/", f"{len(r1_files)} hats; a panel below {MIN_HATS} gives a thin ledger")

    r1: dict[str, dict] = {}
    for path in r1_files:
        label = f"round1/{path.name}"
        data = read_json(path, rep, "HAT_FILE_INVALID", label)
        hat = validate_hat(label, data, 1, frame, rep) if data is not None else None
        if hat is not None:
            r1[hat["hat"]] = hat

    for oid in frame["options"]:
        seen: dict[str, str] = {}
        for hat_name, hat in r1.items():
            entry = hat["options"].get(oid)
            if entry is None or hat["skipped"]:
                continue
            key = _one_line(entry["claim"]).lower()
            if key in seen:
                rep.halt("HAT_OVERLAP", f"round1 {oid}",
                         f"{seen[key]} and {hat_name} gave the same claim; hats must work independently")
            else:
                seen[key] = hat_name

    active = {h: v for h, v in r1.items() if not v["skipped"]}
    if active and all(e["verdict"] == "no_issue" for v in active.values() for e in v["options"].values()):
        rep.warn("NO_DISSENT", "round1/", "every hat said no_issue on every option; recheck the falsifiers")
    conflicts1 = _conflicts({h: v["options"] for h, v in active.items()}, frame["options"])
    conflicted = {h for verdicts in conflicts1.values() for h in verdicts}

    r2: dict[str, dict] = {}
    r2_files = sorted(r2_dir.glob("*.json")) if r2_dir.is_dir() else []
    skip_reason = frame["raw"].get("round2_skip_reason")
    if not r2_files:
        if conflicts1 and not _text(skip_reason):
            rep.halt("ROUND2_REASON_MISSING", "frame.json",
                     f"disagreement on {', '.join(conflicts1)} was not challenged: run round two, "
                     "or record why not as a non-empty 'round2_skip_reason' in frame.json")
        elif conflicts1:
            rep.warn("ROUND2_SKIPPED", "frame.json",
                     f"disagreement on {', '.join(conflicts1)} was not challenged; recorded reason: "
                     f"{_one_line(skip_reason)}")
    else:
        if not conflicts1:
            rep.warn("ROUND2_UNNEEDED", "round2/", "round 2 ran but round 1 showed no disagreement")
        for path in r2_files:
            label = f"round2/{path.name}"
            data = read_json(path, rep, "HAT_FILE_INVALID", label)
            hat = validate_hat(label, data, 2, frame, rep) if data is not None else None
            if hat is None:
                continue
            if hat["hat"] not in r1:
                rep.halt("HAT_NOT_IN_ROUND1", label, "a hat must have answered in round 1")
                continue
            r2[hat["hat"]] = hat
        for hat_name in sorted(conflicted):
            if not (r2_dir / f"{hat_name}.json").exists():
                rep.halt("CHALLENGE_MISSING", f"round2/{hat_name}.json",
                         "a hat in a disagreement must answer in round 2")

    for hat_name, hat in r2.items():
        base = r1[hat_name]
        where = f"round2/{hat_name}.json"
        if base["skipped"] != hat["skipped"]:
            rep.halt("SKIP_CHANGED", where, "a hat cannot change its skip decision in round 2")
            continue
        if hat["skipped"]:
            continue
        prior = {s for entry in base["options"].values() for s in entry["sources"]}
        for oid, entry in hat["options"].items():
            before = base["options"].get(oid)
            if before is not None and entry["verdict"] != before["verdict"]:
                fresh = [s for s in entry["sources"] if s != UNSUPPORTED and s not in prior]
                if not fresh:
                    rep.halt("CAPITULATION_NO_EVIDENCE", f"{where} {oid}",
                             f"verdict moved from {before['verdict']} to {entry['verdict']} "
                             "without a source the hat had not used in round 1")
        if not hat["challenges"] and hat["options"] == base["options"]:
            rep.halt("HASH_REPEAT", where, "round 2 repeats round 1 exactly and challenges nothing")
        for challenge in hat["challenges"]:
            target = r1.get(challenge["to"])
            own = base["options"].get(challenge["option"])
            if (challenge["to"] == hat_name or target is None or target["skipped"]
                    or challenge["option"] not in target["options"] or own is None):
                rep.halt("CHALLENGE_TARGET", where,
                         "a challenge must name another active round-1 hat and an option both judged")
                continue
            if target["options"][challenge["option"]]["verdict"] == own["verdict"]:
                rep.halt("CHALLENGE_NOT_CONFLICT", where,
                         f"{challenge['to']} and {hat_name} both say {own['verdict']} on {challenge['option']}")
        if hat_name in conflicted and not hat["challenges"]:
            rep.halt("CHALLENGE_MISSING", where, "a hat in a disagreement must challenge one it disagrees with")

    final: dict[str, dict[str, dict]] = {}
    for hat_name, hat in r1.items():
        if hat["skipped"]:
            continue
        source = r2.get(hat_name, hat)
        round_used = 2 if hat_name in r2 else 1
        final[hat_name] = {oid: {**entry, "round": round_used} for oid, entry in source["options"].items()}
    final_conflicts = _conflicts(final, frame["options"])

    if r2:
        status = f"ran for {', '.join(sorted(r2))}"
    elif conflicts1:
        status = "not run; the disagreement stands unchallenged"
        if _text(skip_reason):
            status += f"; reason recorded: {_one_line(skip_reason)}"
    else:
        status = "not needed; round 1 showed no disagreement"

    state = {"frame": frame, "r1": r1, "r2": r2, "final": final,
             "conflicts": final_conflicts, "round2_status": status}
    return rep, state


def section_text(text: str, heading: str) -> str:
    match = re.search(rf"^{re.escape(heading)}\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1) if match else ""


def check_decision(panel: Path, state: dict, rep: Report) -> None:
    path = panel / "decision.md"
    if not path.exists():
        return
    where = "decision.md"
    text = path.read_text(encoding="utf-8")
    for heading in SECTIONS:
        if not re.search(rf"^{re.escape(heading)}\s*$", text, re.M):
            rep.halt("DECISION_SECTION", where, f"missing '{heading}'")
    for match in FORBIDDEN.finditer(text):
        rep.halt("CONSENSUS_CLAIMED", where,
                 f"'{match.group(0)}' implies agreement or aggregation; state the disagreement instead")
    accepted = re.search(r"^Accepted:\s*(\S+)\s*$", text, re.M)
    if accepted is None or accepted.group(1) not in ACCEPTED:
        rep.halt("DECISION_ACCEPTED", where, "'Accepted:' must be pending, true or false; only a human sets it")
    disagreements = section_text(text, "## Open disagreements")
    for oid in state["conflicts"]:
        if not re.search(rf"\b{oid}\b", disagreements):
            rep.halt("DISSENT_DROPPED", where, f"{oid} has a disagreement but is missing from 'Open disagreements'")
    recommendation = section_text(text, "## Recommendation")
    if not re.search(r"orchestrator", recommendation, re.IGNORECASE):
        rep.halt("RECOMMENDATION_UNLABELLED", where,
                 "label the recommendation as the orchestrator's, not a panel verdict")
    named = re.search(r"Recommended option:\s*(\S+)", recommendation)
    allowed = set(state["frame"]["raw"]["options"]) | {"none"}
    if named is None or named.group(1).strip(".,;") not in allowed:
        rep.halt("RECOMMENDATION_MISSING", where, "'Recommended option:' must name an option id or none")


LEDGER_PREAMBLE = "Verdicts side by side. Nothing here ranks options, counts votes or averages verdicts."


def check_ledger_wording(ledger: str, rep: Report) -> None:
    """Hat text flows into the ledger verbatim. Warn when it claims agreement or aggregation, so the
    orchestrator does not carry "the panel agreed" into the decision. A warning, not a halt: a hat may
    use the word for something else (a consensus protocol, for instance)."""
    for number, line in enumerate(ledger.splitlines(), 1):
        if line == LEDGER_PREAMBLE:
            continue
        for match in FORBIDDEN.finditer(line):
            rep.warn("CONSENSUS_IN_LEDGER", f"ledger.md:{number}",
                     f"'{match.group(0)}' in hat text implies agreement or aggregation; check it before "
                     "it reaches decision.md")


def render_ledger(state: dict) -> str:
    frame = state["frame"]["raw"]
    out = [
        f"# Panel ledger: {_one_line(frame['question'])}",
        "",
        LEDGER_PREAMBLE,
        "",
        f"- Decision owner: {_one_line(frame['owner'])}",
        f"- Reversibility: {_one_line(frame['reversibility'])}",
        f"- Mode: {state['frame']['mode']}",
        f"- Round 2: {state['round2_status']}",
        "- Criteria:",
    ]
    out += [f"  - {_one_line(c)}" for c in frame["criteria"]]
    skipped = [h for h in sorted(state["r1"]) if state["r1"][h]["skipped"]]
    if skipped:
        out.append("- Skipped: " + "; ".join(f"{h} ({state['r1'][h]['reason']})" for h in skipped))
    out += ["", "## Options", ""]
    out += [f"- **{oid}**: {_one_line(text)}" for oid, text in frame["options"].items()]
    out += ["", "## Positions", ""]
    for oid in frame["options"]:
        out += [f"### {oid}", "",
                "| Hat | Final verdict | Round | Claim | Falsifier | Missing | Sources |",
                "|---|---|---|---|---|---|---|"]
        for hat_name in sorted(state["final"]):
            entry = state["final"][hat_name].get(oid)
            if entry is None:
                continue
            cells = [hat_name, entry["verdict"], str(entry["round"]), _cell(entry["claim"]),
                     _cell(entry["falsifier"]), _cell(entry["missing"]), _cell(", ".join(entry["sources"]))]
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
    out += ["## Open disagreements", ""]
    if not state["conflicts"]:
        out.append("No hat disagreed with another on any option. That shows only that the hats which "
                   "spoke did not differ; it does not show that an option is sound.")
        out.append("")
    for oid, verdicts in state["conflicts"].items():
        out.append(f"**{oid}: hats disagree**")
        for hat_name in sorted(verdicts):
            entry = state["final"][hat_name][oid]
            out.append(f"- {hat_name} says `{entry['verdict']}`: {_one_line(entry['claim'])}")
        for hat_name in sorted(verdicts):
            entry = state["final"][hat_name][oid]
            settle = _one_line(entry["missing"] or entry["falsifier"]) or "not stated"
            out.append(f"- What would settle it ({hat_name}): {settle}")
        out.append("")
    challenges = [(h, c) for h in sorted(state["r2"]) for c in state["r2"][h]["challenges"]]
    if challenges:
        out += ["## Challenges (round 2)", ""]
        out += [f"- {h} to {c['to']} on {c['option']}: {_one_line(c['text'])} "
                f"(sources: {', '.join(c['sources'])})" for h, c in challenges]
        out.append("")
    out += ["## Findings", ""]
    lines = []
    for hat_name in sorted(state["final"]):
        source = state["r2"].get(hat_name, state["r1"][hat_name])
        for finding in source["findings"]:
            lines.append(f"- {hat_name} (round {2 if hat_name in state['r2'] else 1}) {finding['option']}: "
                         f"{_one_line(finding['text'])} (sources: {', '.join(finding['sources'])})")
    out += lines or ["No findings."]
    out.append("")
    return "\n".join(out)


def emit(rep: Report) -> None:
    for level, code, where, msg in rep.items:
        print(f"{level} {code} {where}: {msg}")


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] not in ("check", "ledger"):
        print(__doc__, file=sys.stderr)
        return 2
    panel = Path(argv[1])
    as_json = "--json" in argv[2:]
    rep, state = analyse(panel)
    if argv[0] == "check":
        if state is not None:
            check_decision(panel, state, rep)
        if as_json:
            print(json.dumps({
                "result": "halted" if rep.halts() else "ok",
                "halts": [{"code": c, "where": w, "message": m} for _, c, w, m in rep.halts()],
                "warnings": [{"code": c, "where": w, "message": m} for _, c, w, m in rep.warnings()],
            }, indent=2))
        else:
            emit(rep)
            print(f"result: {'halted' if rep.halts() else 'ok'}; {len(rep.warnings())} warning(s)")
        return 1 if rep.halts() else 0
    if rep.halts() or state is None:
        emit(rep)
        print("ledger not written: fix the halts first")
        return 1
    target = panel / "ledger.md"
    ledger = render_ledger(state)
    check_ledger_wording(ledger, rep)
    target.write_text(ledger, encoding="utf-8")
    emit(rep)
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
