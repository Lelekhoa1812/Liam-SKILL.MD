#!/usr/bin/env python3
"""Validate qa-tester finding records.

Checks every record against the canonical finding record (required fields,
enums, types) and enforces the verification-gate rules this skill recommends:

  * status "verified" needs reproductions.attempts >= 3, reproductions.reproduced
    >= 1 and <= attempts, non-empty evidence and a non-empty oracle.
  * human_review must be true when the angle is security or the severity is
    high or critical (checked for verified records, warned for the rest).
  * simulated: true (persona or LLM-simulated user) can never be verified.
  * evidence paths must be relative, free of "..", and, with --run-dir, exist
    under the run folder and stay inside it.
  * a missing dedupe_key is a warning (the deduper computes one).

Exit codes: 0 all records valid, 1 validation errors (or warnings with
--strict), 2 bad input (path missing, no records found).
"""
import argparse
import contextlib
import io
import json
import os
import re
import sys
import tempfile

ANGLES = ["functional", "property", "fuzz", "mutation", "concurrency", "contract",
          "a11y", "responsive", "i18n", "performance", "resilience", "security",
          "network", "exploratory", "production-smoke"]
SEVERITIES = ["critical", "high", "medium", "low", "info"]
PRIORITIES = ["P0", "P1", "P2", "P3"]
STATUSES = ["candidate", "verified", "rejected", "not-reproduced"]
SAFETY_CLASSES = ["passive", "active-benign", "disruptive"]
MIN_ATTEMPTS = 3  # recommended default for the verification gate

REQUIRED = ["id", "title", "area", "angle", "severity", "priority", "status",
            "safety_class", "environment", "steps", "expected", "actual",
            "oracle", "evidence", "reproductions", "simulated", "sources"]
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _nonempty_str(v):
    return isinstance(v, str) and v.strip() != ""


def check_evidence_path(p, run_dir):
    """Return a list of error strings for one evidence path."""
    errs = []
    if not _nonempty_str(p):
        return ["evidence entry must be a non-empty string"]
    norm = p.replace("\\", "/")
    if norm.startswith("/") or norm.startswith("~") or re.match(r"^[A-Za-z]:", norm):
        errs.append("evidence path %r is absolute; use a path relative to the run folder" % p)
    if ".." in norm.split("/"):
        errs.append("evidence path %r contains '..'" % p)
    if errs:
        return errs
    if run_dir:
        full = os.path.normpath(os.path.join(run_dir, norm))
        root = os.path.normpath(run_dir)
        if not (full == root or full.startswith(root + os.sep)):
            errs.append("evidence path %r escapes the run folder" % p)
        elif not os.path.exists(full):
            errs.append("evidence path %r does not exist under the run folder" % p)
    return errs


def validate_record(rec, run_dir=None):
    """Return (errors, warnings) for one finding record."""
    errors, warnings = [], []
    if not isinstance(rec, dict):
        return ["record is not a JSON object"], []
    for f in REQUIRED:
        if f not in rec:
            errors.append("missing required field %r" % f)
    # types and enums
    if "id" in rec and not (_nonempty_str(rec["id"]) and ID_RE.match(rec["id"])):
        errors.append("id must match %s" % ID_RE.pattern)
    for f in ("title", "area", "expected", "actual"):
        if f in rec and not _nonempty_str(rec[f]):
            errors.append("%s must be a non-empty string" % f)
    if "oracle" in rec and not isinstance(rec["oracle"], str):
        errors.append("oracle must be a string")
    for f, allowed in (("angle", ANGLES), ("severity", SEVERITIES), ("priority", PRIORITIES),
                       ("status", STATUSES), ("safety_class", SAFETY_CLASSES)):
        if f in rec and rec[f] not in allowed:
            errors.append("%s %r is not one of %s" % (f, rec[f], "|".join(allowed)))
    env = rec.get("environment")
    if "environment" in rec:
        if not isinstance(env, dict):
            errors.append("environment must be an object with target, build, client")
        else:
            if not _nonempty_str(env.get("target")):
                errors.append("environment.target must be a non-empty string")
            for k in ("build", "client"):
                if k in env and not isinstance(env[k], str):
                    errors.append("environment.%s must be a string" % k)
            if not _nonempty_str(env.get("build")):
                warnings.append("environment.build is empty; reproducibility needs a commit or version")
    steps = rec.get("steps")
    if "steps" in rec:
        if not isinstance(steps, list) or not steps or not all(_nonempty_str(s) for s in steps):
            errors.append("steps must be a non-empty list of non-empty strings")
    for f in ("evidence", "sources"):
        if f in rec and (not isinstance(rec[f], list) or not all(isinstance(x, str) for x in rec[f])):
            errors.append("%s must be a list of strings" % f)
    if isinstance(rec.get("sources"), list) and not rec["sources"]:
        errors.append("sources must name at least one tester id")
    if "simulated" in rec and not isinstance(rec["simulated"], bool):
        errors.append("simulated must be true or false")
    if "human_review" in rec and rec["human_review"] is not None and not isinstance(rec["human_review"], bool):
        errors.append("human_review must be true, false or null")
    refs = rec.get("references")
    if refs is not None:
        if not isinstance(refs, dict):
            errors.append("references must be an object")
        else:
            for k in ("cwe", "wstg"):
                if k in refs and (not isinstance(refs[k], list) or not all(isinstance(x, str) for x in refs[k])):
                    errors.append("references.%s must be a list of strings" % k)
            cv = refs.get("cvss_vector")
            if cv is not None and not isinstance(cv, str):
                errors.append("references.cvss_vector must be a string or null")
            elif isinstance(cv, str) and not cv.startswith("CVSS:4.0/"):
                warnings.append("references.cvss_vector should start with CVSS:4.0/ (CVSS v4.0 recommended)")
    # reproductions
    rep = rec.get("reproductions")
    attempts = reproduced = None
    if "reproductions" in rec:
        if not isinstance(rep, dict) or not _is_int(rep.get("attempts")) or not _is_int(rep.get("reproduced")):
            errors.append("reproductions must be an object with integer attempts and reproduced")
        else:
            attempts, reproduced = rep["attempts"], rep["reproduced"]
            if attempts < 0 or reproduced < 0:
                errors.append("reproductions values must not be negative")
            elif reproduced > attempts:
                errors.append("reproductions.reproduced (%d) exceeds attempts (%d)" % (reproduced, attempts))
    # evidence paths
    if isinstance(rec.get("evidence"), list):
        for p in rec["evidence"]:
            errors.extend(check_evidence_path(p, run_dir))
            if _nonempty_str(p) and not p.replace("\\", "/").startswith("evidence/"):
                warnings.append("evidence path %r is not under evidence/<id>/" % p)
    # dedupe key
    if not _nonempty_str(rec.get("dedupe_key")):
        warnings.append("dedupe_key is missing; dedupe.py will compute area|angle|normalised title")
    # gate rules
    high_risk = rec.get("angle") == "security" or rec.get("severity") in ("high", "critical")
    if rec.get("status") == "verified":
        if rec.get("simulated") is True:
            errors.append("simulated: true findings can never be verified (persona findings are hypotheses)")
        if attempts is not None:
            if attempts < MIN_ATTEMPTS:
                errors.append("verified needs reproductions.attempts >= %d (got %d)" % (MIN_ATTEMPTS, attempts))
            if reproduced is not None and reproduced < 1:
                errors.append("verified needs reproductions.reproduced >= 1 (got %d)" % reproduced)
        if not rec.get("evidence"):
            errors.append("verified needs non-empty evidence")
        if not _nonempty_str(rec.get("oracle")):
            errors.append("verified needs a non-empty oracle (the requirement or claim violated)")
        if high_risk and rec.get("human_review") is not True:
            errors.append("verified security, high or critical findings need human_review: true")
    elif high_risk and rec.get("human_review") is not True:
        warnings.append("security, high or critical finding: human_review must be true before it can be verified")
    return errors, warnings


def load_records(path):
    """Yield (label, record_or_exception) for a file or directory."""
    files = []
    if os.path.isdir(path):
        direct = sorted(f for f in os.listdir(path) if f.endswith(".json"))
        sub = [d for d in ("findings", "verified") if os.path.isdir(os.path.join(path, d))]
        if sub and not direct:
            for d in sub:
                files += [os.path.join(path, d, f) for f in sorted(os.listdir(os.path.join(path, d))) if f.endswith(".json")]
        else:
            files = [os.path.join(path, f) for f in direct]
    else:
        files = [path]
    for fp in files:
        label = os.path.relpath(fp, path) if os.path.isdir(path) else os.path.basename(fp)
        try:
            with open(fp, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            yield label, exc
            continue
        for i, rec in enumerate(data if isinstance(data, list) else [data]):
            yield (label if not isinstance(data, list) else "%s[%d]" % (label, i)), rec


def run(path, run_dir, strict, out=sys.stdout):
    if not os.path.exists(path):
        print("error: %s does not exist" % path, file=sys.stderr)
        return 2
    if run_dir and not os.path.isdir(run_dir):
        print("error: --run-dir %s is not a directory" % run_dir, file=sys.stderr)
        return 2
    total = bad = warned = 0
    for label, rec in load_records(path):
        total += 1
        if isinstance(rec, Exception):
            print("ERROR %s: cannot read JSON: %s" % (label, rec), file=out)
            bad += 1
            continue
        errs, warns = validate_record(rec, run_dir)
        rid = rec.get("id", "?") if isinstance(rec, dict) else "?"
        for e in errs:
            print("ERROR %s (%s): %s" % (label, rid, e), file=out)
        for w in warns:
            print("%s %s (%s): %s" % ("ERROR" if strict else "WARN ", label, rid, w), file=out)
        if errs or (strict and warns):
            bad += 1
        if warns:
            warned += 1
    if total == 0:
        print("error: no finding records found under %s" % path, file=sys.stderr)
        return 2
    print("%d record(s) checked: %d invalid, %d with warnings%s" %
          (total, bad, warned, " (strict: warnings count as errors)" if strict else ""), file=out)
    return 1 if bad else 0


def self_test():
    ok = True

    def expect(cond, msg):
        nonlocal ok
        if not cond:
            ok = False
            print("SELF-TEST FAIL: " + msg)

    base = {
        "id": "F-001", "title": "Total ignores discount", "area": "checkout", "angle": "functional",
        "severity": "medium", "priority": "P2", "status": "candidate", "safety_class": "passive",
        "environment": {"target": "<target-url>", "build": "abc123", "client": "chromium"},
        "steps": ["open cart", "apply code"], "expected": "total drops", "actual": "unchanged",
        "oracle": "pricing spec 3.2", "evidence": [], "reproductions": {"attempts": 0, "reproduced": 0},
        "human_review": None, "simulated": False,
        "references": {"cwe": [], "wstg": [], "cvss_vector": None},
        "dedupe_key": "checkout|discount ignored|/cart", "sources": ["t1"], "notes": "",
    }
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "evidence", "F-001"))
        with open(os.path.join(td, "evidence", "F-001", "out.txt"), "w") as fh:
            fh.write("x")
        e, w = validate_record(base, td)
        expect(not e and not w, "candidate baseline should be clean: %s %s" % (e, w))
        ver = dict(base, status="verified", evidence=["evidence/F-001/out.txt"],
                   reproductions={"attempts": 3, "reproduced": 3})
        e, _ = validate_record(ver, td)
        expect(not e, "good verified record rejected: %s" % e)
        # the one verified rule: a flaky finding (1 of 3) is verified; "n of m" is recorded in reproductions
        e, _ = validate_record(dict(ver, reproductions={"attempts": 3, "reproduced": 1}), td)
        expect(not e, "flaky 1-of-3 verified record rejected (the verified rule allows it): %s" % e)
        e, _ = validate_record(dict(ver, reproductions={"attempts": 2, "reproduced": 2}), td)
        expect(any("attempts" in x for x in e), "attempts < 3 not caught")
        e, _ = validate_record(dict(ver, reproductions={"attempts": 3, "reproduced": 0}), td)
        expect(any("reproduced" in x for x in e), "reproduced 0 not caught")
        e, _ = validate_record(dict(ver, reproductions={"attempts": 3, "reproduced": 4}), td)
        expect(any("exceeds" in x for x in e), "reproduced > attempts not caught")
        e, _ = validate_record(dict(ver, simulated=True), td)
        expect(any("simulated" in x for x in e), "simulated verified not caught")
        e, _ = validate_record(dict(ver, evidence=["evidence/F-001/missing.png"]), td)
        expect(any("does not exist" in x for x in e), "missing evidence not caught")
        e, _ = validate_record(dict(ver, evidence=["/etc/passwd"]), td)
        expect(any("absolute" in x for x in e), "absolute evidence not caught")
        e, _ = validate_record(dict(ver, evidence=["evidence/../../x"]), td)
        expect(any("'..'" in x for x in e), "dotdot evidence not caught")
        e, _ = validate_record(dict(ver, oracle=""), td)
        expect(any("oracle" in x for x in e), "empty oracle not caught")
        e, _ = validate_record(dict(ver, severity="high"), td)
        expect(any("human_review" in x for x in e), "high without human review not caught")
        e, _ = validate_record(dict(ver, severity="high", human_review=True), td)
        expect(not e, "high with human review rejected: %s" % e)
        e, _ = validate_record(dict(ver, angle="security"), td)
        expect(any("human_review" in x for x in e), "security without human review not caught")
        e, _ = validate_record(dict(base, severity="urgent"), td)
        expect(any("severity" in x for x in e), "bad enum not caught")
        nokey = dict(base)
        del nokey["dedupe_key"]
        e, w = validate_record(nokey, td)
        expect(not e and any("dedupe_key" in x for x in w), "missing dedupe_key should warn only")
        # file and directory handling, strict mode
        d = os.path.join(td, "findings")
        os.makedirs(d)
        with open(os.path.join(d, "F-001.json"), "w") as fh:
            json.dump(nokey, fh)
        sink = open(os.devnull, "w")
        expect(run(d, td, False, sink) == 0, "warning-only run should exit 0")
        expect(run(d, td, True, sink) == 1, "--strict should exit 1 on warnings")
        with contextlib.redirect_stderr(io.StringIO()):
            expect(run(os.path.join(td, "nope"), None, False, sink) == 2, "missing path should exit 2")
        with open(os.path.join(d, "bad.json"), "w") as fh:
            fh.write("{not json")
        expect(run(d, td, False, sink) == 1, "unparseable JSON should exit 1")
        sink.close()
    print("self-test %s" % ("ok" if ok else "FAILED"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?", help="finding JSON file, or a directory of them "
                    "(a run folder is read as findings/ and verified/)")
    ap.add_argument("--run-dir", help="run folder; evidence paths must exist under it")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("--self-test", action="store_true", help="run built-in tests and exit")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.path:
        ap.error("path is required")
    return run(a.path, a.run_dir, a.strict)


if __name__ == "__main__":
    sys.exit(main())
