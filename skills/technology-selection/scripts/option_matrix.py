#!/usr/bin/env python3
"""Validate and score a technology decision matrix, then test how fragile the winner is.

The matrix is a JSON or CSV file (format in references/matrix-format.md). The script:

- checks the weights of the scored criteria sum to 1 or to 100, and that must-have
  criteria carry no weight (they are pass/fail gates, not points);
- vetoes any option that fails a must-have, whatever its score;
- requires every score to carry an evidence note and the ISO date the evidence was
  read, rejects placeholders and "from memory" notes, rejects future dates, and warns
  when evidence is older than --max-age-days (or a criterion's own max_age_days);
- computes each surviving option's weighted total on the score scale (default 0 to 5);
- flags straw men (an option scored at the bottom of the scale on every criterion),
  a matrix where only one option is real, a missing baseline (keep the current stack
  or build in-house), too few or too many options, a criterion named after an option,
  and a winner whose lead is inside --tie-margin;
- runs a sensitivity analysis: each scored weight is moved up and down by --swing
  percent (or by --swing-by weight units) with the other weights rescaled to keep the
  sum, reporting whether the winner changes and the smallest weight change that
  flips it.

Usage:
    option_matrix.py matrix.json
    option_matrix.py matrix.csv --scale-min 1 --scale-max 5 --as-of 2026-12-01
    option_matrix.py matrix.json --swing 30 --max-age-days 90 --json
    option_matrix.py matrix.json --strict      # warnings also fail

Exit codes: 0 no errors (warnings allowed unless --strict), 1 the check found
problems, 2 usage or input error (unreadable file, wrong shape, duplicate ids).
Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(
    r"^\s*(tbd|tbc|todo|n/?a|none|nil|unknown|\?+|-+|\.+|x|see above|same|ditto|"
    r"same as above|obviously|trust me|fine|ok|good|bad)\s*\.?\s*$",
    re.I,
)
MEMORY = re.compile(
    r"\b(from memory|recalled|as i recall|i believe|i think|i assume|common knowledge|"
    r"everyone knows|as far as i know|afaik|iirc|well[- ]known)\b",
    re.I,
)
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TRUE_WORDS = {"yes", "y", "true", "1", "must", "must-have", "must_have"}
FALSE_WORDS = {"no", "n", "false", "0", ""}
PASS_WORDS = {"pass", "passes", "yes", "y", "true", "1", "met", "ok"}
FAIL_WORDS = {"fail", "fails", "no", "n", "false", "0", "not met"}
UNKNOWN_WORDS = {"unknown", "unverified", "?"}
# Names too generic to count as an option named inside a criterion.
GENERIC_NAMES = {
    "keep", "current", "baseline", "build", "buy", "in-house", "inhouse", "managed",
    "self-hosted", "hosted", "status quo", "status-quo", "none", "existing", "default",
}
CSV_REQUIRED = ["criterion", "weight", "must_have", "option", "score", "evidence", "date"]


class InputError(Exception):
    """The file cannot be read as a matrix at all (exit 2)."""


def finding(severity: str, code: str, message: str) -> dict:
    return {"severity": severity, "code": code, "message": message}


def parse_number(value, what: str):
    if isinstance(value, bool):
        raise ValueError(f"{what} is a boolean, not a number")
    if isinstance(value, (int, float)):
        number = float(value)
    elif isinstance(value, str) and value.strip():
        number = float(value.strip().rstrip("%"))
    else:
        raise ValueError(f"{what} is missing")
    if math.isnan(number) or math.isinf(number):
        raise ValueError(f"{what} is not a finite number")
    return number


# --------------------------------------------------------------------------- loading

def load_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise InputError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise InputError("the top level must be an object with 'criteria' and 'options'")
    criteria = data.get("criteria")
    options = data.get("options")
    if not isinstance(criteria, list) or not isinstance(options, list):
        raise InputError("'criteria' and 'options' must both be lists")
    out_criteria = []
    for index, item in enumerate(criteria):
        if not isinstance(item, dict) or not str(item.get("id", "")).strip():
            raise InputError(f"criterion {index + 1} must be an object with an 'id'")
        must = item.get("must_have", False)
        if not isinstance(must, bool):
            raise InputError(f"criterion '{item['id']}': must_have must be true or false")
        out_criteria.append({
            "id": str(item["id"]).strip(),
            "name": str(item.get("name") or item["id"]).strip(),
            "weight": item.get("weight"),
            "must_have": must,
            "max_age_days": item.get("max_age_days"),
        })
    out_options = []
    for index, item in enumerate(options):
        if not isinstance(item, dict) or not str(item.get("id", "")).strip():
            raise InputError(f"option {index + 1} must be an object with an 'id'")
        scores = item.get("scores", {})
        if not isinstance(scores, dict):
            raise InputError(f"option '{item['id']}': 'scores' must be an object keyed by criterion id")
        out_options.append({
            "id": str(item["id"]).strip(),
            "name": str(item.get("name") or item["id"]).strip(),
            "baseline": bool(item.get("baseline", False)),
            "cells": dict(scores),
        })
    scale = data.get("scale") or {}
    if not isinstance(scale, dict):
        raise InputError("'scale' must be an object with 'min' and 'max'")
    return {
        "decision": str(data.get("decision", "")).strip(),
        "as_of": data.get("as_of"),
        "scale": scale,
        "criteria": out_criteria,
        "options": out_options,
    }


def load_csv(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    reader = csv.DictReader(text.splitlines())
    header = [h.strip().lower() for h in (reader.fieldnames or [])]
    missing = [col for col in CSV_REQUIRED if col not in header]
    if missing:
        raise InputError(f"CSV is missing column(s): {', '.join(missing)}")
    criteria: dict[str, dict] = {}
    options: dict[str, dict] = {}
    for line_no, raw in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k is not None}
        if not any(row.values()):
            continue
        cid, oid = row["criterion"], row["option"]
        if not cid or not oid:
            raise InputError(f"line {line_no}: 'criterion' and 'option' must not be empty")
        must_text = row["must_have"].lower()
        if must_text in TRUE_WORDS:
            must = True
        elif must_text in FALSE_WORDS:
            must = False
        else:
            raise InputError(f"line {line_no}: must_have '{row['must_have']}' is not yes or no")
        weight = row["weight"] if row["weight"] != "" else None
        crit = criteria.setdefault(cid, {
            "id": cid, "name": row.get("criterion_name") or cid, "weight": weight,
            "must_have": must, "max_age_days": row.get("max_age_days") or None,
            "_conflict": False,
        })
        if crit["weight"] != weight or crit["must_have"] != must:
            crit["_conflict"] = True
        opt = options.setdefault(oid, {
            "id": oid, "name": row.get("option_name") or oid, "baseline": False, "cells": {},
        })
        if row.get("baseline", "").lower() in TRUE_WORDS:
            opt["baseline"] = True
        if cid in opt["cells"]:
            raise InputError(f"line {line_no}: option '{oid}' has two rows for criterion '{cid}'")
        cell = {"evidence": row["evidence"], "date": row["date"]}
        if row.get("source"):
            cell["source"] = row["source"]
        if must:
            cell["pass"] = row["score"]
        else:
            cell["score"] = row["score"]
        opt["cells"][cid] = cell
    if not criteria:
        raise InputError("CSV has no data rows")
    return {
        "decision": "",
        "as_of": None,
        "scale": {},
        "criteria": list(criteria.values()),
        "options": list(options.values()),
    }


def load(path: Path, fmt: str | None) -> dict:
    if not path.exists():
        raise InputError(f"{path} does not exist")
    kind = fmt or ("csv" if path.suffix.lower() == ".csv" else "json")
    return load_csv(path) if kind == "csv" else load_json(path)


# --------------------------------------------------------------------------- checks

def parse_pass(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return "missing"
    text = str(value).strip().lower()
    if text in PASS_WORDS:
        return True
    if text in FAIL_WORDS:
        return False
    if text in UNKNOWN_WORDS:
        return "unknown"
    return "invalid"


def check_evidence(cell: dict, where: str, as_of: dt.date, max_age: int, findings: list) -> bool:
    """Return True when the evidence note and date are usable."""
    ok = True
    evidence = cell.get("evidence")
    if not isinstance(evidence, str) or not evidence.strip():
        findings.append(finding("error", "evidence-missing",
                                f"{where}: no evidence note; a score without evidence is an opinion"))
        ok = False
    elif PLACEHOLDER.match(evidence):
        findings.append(finding("error", "evidence-placeholder",
                                f"{where}: evidence '{evidence.strip()}' is a placeholder"))
        ok = False
    elif MEMORY.search(evidence):
        findings.append(finding("error", "evidence-memory",
                                f"{where}: evidence is from memory; read the primary source and date it"))
        ok = False
    date_text = cell.get("date")
    if date_text is None or (isinstance(date_text, str) and not date_text.strip()):
        findings.append(finding("error", "date-missing",
                                f"{where}: no date; record the day the evidence was read"))
        return False
    date_text = str(date_text).strip()
    if not ISO_DATE.match(date_text):
        findings.append(finding("error", "date-invalid",
                                f"{where}: date '{date_text}' is not YYYY-MM-DD"))
        return False
    try:
        read_on = dt.date.fromisoformat(date_text)
    except ValueError:
        findings.append(finding("error", "date-invalid", f"{where}: date '{date_text}' does not exist"))
        return False
    if read_on > as_of:
        findings.append(finding("error", "date-future",
                                f"{where}: date {date_text} is after the as-of date {as_of.isoformat()}"))
        return False
    age = (as_of - read_on).days
    if age > max_age:
        findings.append(finding("warning", "evidence-stale",
                                f"{where}: evidence read {age} days ago (limit {max_age}); re-read it"))
    return ok


def word_in(needle: str, haystack: str) -> bool:
    needle = needle.strip().lower()
    if len(needle) < 3 or needle in GENERIC_NAMES:
        return False
    return re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", haystack.lower()) is not None


def totals_for(weights: dict, scores: dict, total_weight: float) -> dict:
    return {oid: sum(weights[c] * s[c] for c in weights) / total_weight for oid, s in scores.items()}


def ranking(totals: dict, order: list) -> list:
    # Stable: equal totals keep file order, so the result never depends on dict hashing.
    return sorted(totals, key=lambda oid: (-round(totals[oid], 9), order.index(oid)))


def winner_with(crit_id: str, new_weight: float, weights: dict, scores: dict, order: list) -> str:
    total = sum(weights.values())
    rest = total - weights[crit_id]
    moved = {}
    for cid, w in weights.items():
        moved[cid] = new_weight if cid == crit_id else w * (total - new_weight) / rest
    return ranking(totals_for(moved, scores, total), order)[0]


def flip_point(crit_id: str, winner: str, weights: dict, scores: dict):
    """Smallest weight for crit_id (others rescaled) at which another option draws level."""
    total = sum(weights.values())
    w = weights[crit_id]
    rest = total - w
    best = None
    for oid, s in scores.items():
        if oid == winner:
            continue
        # total(t) * S = t * s_i + (S - t) / rest * R, which is linear in t.
        d_i = scores[winner][crit_id] - s[crit_id]
        d_r = sum(weights[c] * (scores[winner][c] - s[c]) for c in weights if c != crit_id)
        slope = d_i - d_r / rest
        intercept = total * d_r / rest
        if abs(slope) < 1e-12:
            continue
        t = -intercept / slope
        if t < -1e-9 or t > total + 1e-9 or abs(t - w) < 1e-9:
            continue
        change = t - w
        if best is None or abs(change) < abs(best["change"]):
            best = {"weight": round(t, 4), "change": round(change, 4), "to": oid}
    if best is not None:
        best["change_pct"] = round(100 * best["change"] / w, 1) if w else None
    return best


def analyse(matrix: dict, args) -> dict:
    findings: list = []
    as_of = args.as_of_date
    criteria = matrix["criteria"]
    options = matrix["options"]

    seen = set()
    for crit in criteria:
        if crit["id"] in seen:
            raise InputError(f"criterion id '{crit['id']}' appears twice")
        seen.add(crit["id"])
    seen = set()
    for opt in options:
        if opt["id"] in seen:
            raise InputError(f"option id '{opt['id']}' appears twice")
        seen.add(opt["id"])

    # Scale.
    scale = matrix.get("scale") or {}
    try:
        lo = parse_number(args.scale_min if args.scale_min is not None else scale.get("min", 0), "scale min")
        hi = parse_number(args.scale_max if args.scale_max is not None else scale.get("max", 5), "scale max")
    except ValueError as exc:
        raise InputError(str(exc)) from exc
    if lo >= hi:
        raise InputError(f"scale min {lo:g} must be below scale max {hi:g}")

    # Criteria and weights.
    weights: dict[str, float] = {}
    must_haves = []
    for crit in criteria:
        where = f"criterion '{crit['id']}'"
        if crit.pop("_conflict", False):
            findings.append(finding("error", "criterion-inconsistent",
                                    f"{where}: rows disagree on weight or must_have"))
        if crit["must_have"]:
            must_haves.append(crit["id"])
            if crit["weight"] not in (None, "", 0, 0.0, "0"):
                findings.append(finding("error", "must-have-weighted",
                                        f"{where}: a must-have is a pass/fail gate; remove its weight "
                                        "so a score cannot argue with a veto"))
            continue
        try:
            weight = parse_number(crit["weight"], "weight")
        except ValueError as exc:
            findings.append(finding("error", "weight-invalid", f"{where}: {exc}"))
            continue
        if weight < 0:
            findings.append(finding("error", "weight-invalid", f"{where}: weight {weight:g} is negative"))
            continue
        if weight == 0:
            findings.append(finding("warning", "weight-zero",
                                    f"{where}: zero weight changes nothing; drop it or weight it"))
            continue
        weights[crit["id"]] = weight
    total_weight = sum(weights.values())
    weight_scale = None
    if not weights:
        findings.append(finding("error", "no-weighted-criteria",
                                "no criterion carries weight, so nothing can be scored"))
    elif abs(total_weight - 1) <= 0.005:
        weight_scale = "fraction"
    elif abs(total_weight - 100) <= 0.5:
        weight_scale = "percent"
    else:
        findings.append(finding("error", "weights-sum",
                                f"weights sum to {total_weight:g}; they must sum to 1 or to 100"))

    # Criterion named after an option: the criterion was written with an answer in mind.
    for crit in criteria:
        text = f"{crit['id']} {crit['name']}"
        for opt in options:
            if word_in(opt["name"], text) or word_in(opt["id"], text):
                findings.append(finding("warning", "criterion-names-option",
                                        f"criterion '{crit['id']}' names option '{opt['id']}'; state the need, "
                                        "not a product, or the criteria favour that option"))
                break

    # Options.
    if len(options) < 2:
        findings.append(finding("error", "too-few-options",
                                f"{len(options)} option(s); compare at least the baseline and one alternative"))
    elif len(options) > 4:
        findings.append(finding("warning", "too-many-options",
                                f"{len(options)} options; cut to two to four before gathering evidence"))
    if options and not any(opt["baseline"] for opt in options):
        findings.append(finding("warning", "no-baseline",
                                "no option is marked baseline; include keeping the current stack "
                                "(or building in-house) and score it honestly"))

    crit_ids = {c["id"] for c in criteria}
    crit_by_id = {c["id"]: c for c in criteria}
    scores: dict[str, dict] = {}
    status: dict[str, dict] = {}
    for opt in options:
        oid = opt["id"]
        info = {"vetoed_by": [], "unknown_must": [], "scored": True}
        status[oid] = info
        for cid in opt["cells"]:
            if cid not in crit_ids:
                findings.append(finding("error", "unknown-criterion",
                                        f"option '{oid}' scores unknown criterion '{cid}'"))
        row = {}
        for crit in criteria:
            cid = crit["id"]
            where = f"option '{oid}' / '{cid}'"
            cell = opt["cells"].get(cid)
            if cell is None:
                if crit["must_have"] or cid in weights:
                    findings.append(finding("error", "missing-cell", f"{where}: no entry"))
                    if cid in weights:
                        info["scored"] = False
                continue
            if not isinstance(cell, dict):
                findings.append(finding("error", "evidence-missing",
                                        f"{where}: bare value with no evidence note or date"))
                if cid in weights:
                    info["scored"] = False
                continue
            max_age = crit.get("max_age_days")
            try:
                max_age = int(parse_number(max_age, "max_age_days")) if max_age not in (None, "") else args.max_age_days
            except ValueError:
                findings.append(finding("error", "max-age-invalid", f"criterion '{cid}': max_age_days is not a number"))
                max_age = args.max_age_days
            check_evidence(cell, where, as_of, max_age, findings)
            if crit["must_have"]:
                verdict = parse_pass(cell.get("pass"))
                if verdict is False:
                    info["vetoed_by"].append(cid)
                elif verdict == "unknown":
                    info["unknown_must"].append(cid)
                elif verdict in ("missing", "invalid"):
                    findings.append(finding("error", "pass-invalid",
                                            f"{where}: must-have needs pass true, false or unknown"))
                    info["unknown_must"].append(cid)
                continue
            if cid not in weights:
                continue
            try:
                value = parse_number(cell.get("score"), "score")
            except ValueError as exc:
                findings.append(finding("error", "score-invalid", f"{where}: {exc}"))
                info["scored"] = False
                continue
            if value < lo or value > hi:
                findings.append(finding("error", "score-out-of-range",
                                        f"{where}: score {value:g} is outside {lo:g} to {hi:g}"))
                info["scored"] = False
                continue
            row[cid] = value
        if info["vetoed_by"]:
            names = ", ".join(crit_by_id[c]["name"] for c in info["vetoed_by"])
            findings.append(finding("note", "vetoed", f"option '{oid}' fails must-have: {names}"))
        elif info["scored"] and weights:
            scores[oid] = row

    surviving = [o["id"] for o in options if not status[o["id"]]["vetoed_by"]]
    if options and not surviving:
        findings.append(finding("error", "all-vetoed",
                                "every option fails a must-have; widen the options or revisit the must-haves "
                                "with the user"))
    elif len(options) >= 2 and len(surviving) == 1:
        findings.append(finding("warning", "one-survivor",
                                f"only '{surviving[0]}' passes the must-haves; the gates decided, not the "
                                "weights; say so in the recommendation"))

    # Straw men: scored at the bottom of the scale on every weighted criterion.
    straw = [oid for oid, row in scores.items() if row and all(v == lo for v in row.values())]
    real = [oid for oid in scores if oid not in straw]
    for oid in straw:
        findings.append(finding("warning", "straw-man",
                                f"option '{oid}' scores {lo:g} on every criterion; score it honestly or drop it"))
    if len(scores) >= 2 and len(real) <= 1 and straw:
        findings.append(finding("error", "single-real-option",
                                "only one option is real; the others are straw men, so the matrix "
                                "justifies a choice already made instead of making one"))

    # Criteria that do not separate the options.
    if len(scores) >= 2:
        for cid in weights:
            values = {row[cid] for row in scores.values()}
            if len(values) == 1:
                findings.append(finding("note", "non-discriminating",
                                        f"criterion '{cid}' scores every option the same; it cannot change the result"))

    order = [o["id"] for o in options]
    totals = totals_for(weights, scores, total_weight) if scores and total_weight else {}
    ranked = ranking(totals, order) if totals else []
    winner = ranked[0] if ranked else None
    runner = ranked[1] if len(ranked) > 1 else None
    margin = totals[winner] - totals[runner] if runner else None

    if winner and status[winner]["unknown_must"]:
        findings.append(finding("error", "winner-unverified-must-have",
                                f"winner '{winner}' has unverified must-have(s): "
                                f"{', '.join(status[winner]['unknown_must'])}; verify before recommending"))
    for oid in surviving:
        if oid != winner and status[oid]["unknown_must"]:
            findings.append(finding("warning", "must-have-unknown",
                                    f"option '{oid}' has unverified must-have(s): {', '.join(status[oid]['unknown_must'])}"))

    tie_band = (hi - lo) * args.tie_margin / 100
    if margin is not None and margin <= tie_band + 1e-9:
        findings.append(finding("warning", "tie",
                                f"'{winner}' leads '{runner}' by {margin:.3f} (tie band {tie_band:.3f}); the "
                                "matrix does not decide; retire the deciding unknown with a spike"))

    # Sensitivity.
    sensitivity = []
    if winner and len(ranked) >= 2 and len(weights) >= 2:
        for cid, w in weights.items():
            step = args.swing_by if args.swing_by is not None else w * args.swing / 100
            up = min(w + step, total_weight)
            down = max(w - step, 0.0)
            up_winner = winner_with(cid, up, weights, scores, order)
            down_winner = winner_with(cid, down, weights, scores, order)
            flip = flip_point(cid, winner, weights, scores)
            entry = {
                "criterion": cid, "weight": w,
                "up": {"weight": round(up, 4), "winner": up_winner},
                "down": {"weight": round(down, 4), "winner": down_winner},
                "flip": flip,
                "winner_changes": up_winner != winner or down_winner != winner,
            }
            sensitivity.append(entry)
            if entry["winner_changes"]:
                other = up_winner if up_winner != winner else down_winner
                how = f"{flip['change']:+g}" if flip else f"{step:g}"
                findings.append(finding("warning", "fragile",
                                        f"moving the weight of '{cid}' by {how} hands the win to '{other}'; "
                                        "the recommendation rests on that weight, so say why it is right"))

    errors = sum(1 for f in findings if f["severity"] == "error")
    warnings = sum(1 for f in findings if f["severity"] == "warning")
    ok = errors == 0 and not (args.strict and warnings)
    option_rows = []
    for opt in options:
        oid = opt["id"]
        info = status[oid]
        if info["vetoed_by"]:
            state = "vetoed"
        elif oid in totals:
            state = "ranked"
        else:
            state = "unscored"
        option_rows.append({
            "id": oid, "name": opt["name"], "baseline": opt["baseline"], "status": state,
            "total": round(totals[oid], 4) if oid in totals else None,
            "rank": ranked.index(oid) + 1 if oid in ranked else None,
            "vetoed_by": info["vetoed_by"], "unverified_must_haves": info["unknown_must"],
        })
    return {
        "decision": matrix.get("decision", ""),
        "as_of": as_of.isoformat(),
        "scale": {"min": lo, "max": hi},
        "weight_scale": weight_scale,
        "weight_sum": round(total_weight, 6),
        "must_haves": must_haves,
        "options": option_rows,
        "winner": winner,
        "runner_up": runner,
        "margin": round(margin, 4) if margin is not None else None,
        "sensitivity": sensitivity,
        "findings": findings,
        "errors": errors,
        "warnings": warnings,
        "ok": ok,
    }


# --------------------------------------------------------------------------- output

def render(report: dict, args) -> str:
    lines = []
    if report["decision"]:
        lines.append(f"Decision: {report['decision']}")
    scale = report["scale"]
    lines.append(f"As of {report['as_of']}; scores {scale['min']:g} to {scale['max']:g}; "
                 f"weights sum to {report['weight_sum']:g}"
                 + (f" ({report['weight_scale']})" if report["weight_scale"] else ""))
    lines.append("")
    lines.append("Options:")
    ranked = sorted(report["options"], key=lambda o: (o["rank"] is None, o["rank"] or 0))
    for opt in ranked:
        tag = " [baseline]" if opt["baseline"] else ""
        if opt["status"] == "ranked":
            pct = 100 * (opt["total"] - scale["min"]) / (scale["max"] - scale["min"])
            lines.append(f"  {opt['rank']}. {opt['id']}{tag}: {opt['total']:.2f} ({pct:.0f}% of range)")
        elif opt["status"] == "vetoed":
            lines.append(f"  -  {opt['id']}{tag}: vetoed by {', '.join(opt['vetoed_by'])}")
        else:
            lines.append(f"  -  {opt['id']}{tag}: not scored (fix the errors below)")
    if report["winner"]:
        lead = f", leads '{report['runner_up']}' by {report['margin']:.3f}" if report["runner_up"] else ""
        lines.append(f"Winner: {report['winner']}{lead}")
    if report["sensitivity"]:
        swing = f"+/-{args.swing_by:g} weight" if args.swing_by is not None else f"+/-{args.swing:g}%"
        lines.append("")
        lines.append(f"Sensitivity ({swing}, other weights rescaled):")
        for entry in report["sensitivity"]:
            state = "WINNER CHANGES" if entry["winner_changes"] else "winner holds"
            flip = entry["flip"]
            if flip:
                pct = f", {flip['change_pct']:+.1f}%" if flip["change_pct"] is not None else ""
                where = f"; flips to '{flip['to']}' at weight {flip['weight']:g} ({flip['change']:+g}{pct})"
            else:
                where = "; no weight on this criterion flips it"
            lines.append(f"  {entry['criterion']} ({entry['weight']:g}): {state}{where}")
    if report["findings"]:
        lines.append("")
        lines.append("Findings:")
        order = {"error": 0, "warning": 1, "note": 2}
        for item in sorted(report["findings"], key=lambda f: order[f["severity"]]):
            lines.append(f"  {item['severity']}: [{item['code']}] {item['message']}")
    lines.append("")
    verdict = "OK" if report["ok"] else "PROBLEMS"
    lines.append(f"{verdict}: {report['errors']} error(s), {report['warnings']} warning(s)")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and score a technology decision matrix (JSON or CSV), veto options "
                    "that fail a must-have, check evidence dates, and test how fragile the winner is.",
    )
    parser.add_argument("matrix", help="matrix file (.json or .csv)")
    parser.add_argument("--format", choices=["json", "csv"], help="override detection by file extension")
    parser.add_argument("--as-of", help="reference date YYYY-MM-DD for evidence age (default: file 'as_of' or today)")
    parser.add_argument("--max-age-days", type=int, default=180,
                        help="warn when evidence is older than this many days (default 180)")
    parser.add_argument("--swing", type=float, default=20.0,
                        help="move each weight by this percent of itself in the sensitivity check (default 20)")
    parser.add_argument("--swing-by", type=float,
                        help="move each weight by this absolute amount instead of a percent")
    parser.add_argument("--tie-margin", type=float, default=2.0,
                        help="call a tie when the lead is within this percent of the score range (default 2)")
    parser.add_argument("--scale-min", type=float, help="lowest allowed score (default: file 'scale' or 0)")
    parser.add_argument("--scale-max", type=float, help="highest allowed score (default: file 'scale' or 5)")
    parser.add_argument("--strict", action="store_true", help="warnings also make the check fail")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    for name in ("swing", "tie_margin"):
        if getattr(args, name) < 0:
            print(f"error: --{name.replace('_', '-')} must not be negative", file=sys.stderr)
            return 2
    if args.swing_by is not None and args.swing_by <= 0:
        print("error: --swing-by must be positive", file=sys.stderr)
        return 2
    if args.max_age_days < 0:
        print("error: --max-age-days must not be negative", file=sys.stderr)
        return 2
    try:
        matrix = load(Path(args.matrix), args.format)
        as_of_text = args.as_of or matrix.get("as_of")
        if as_of_text:
            if not ISO_DATE.match(str(as_of_text)):
                raise InputError(f"as-of date '{as_of_text}' is not YYYY-MM-DD")
            try:
                args.as_of_date = dt.date.fromisoformat(str(as_of_text))
            except ValueError as exc:
                raise InputError(f"as-of date '{as_of_text}' does not exist") from exc
        else:
            args.as_of_date = dt.date.today()
        report = analyse(matrix, args)
    except InputError as exc:
        if args.json:
            print(json.dumps({"ok": False, "input_error": str(exc)}, indent=2))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render(report, args))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
