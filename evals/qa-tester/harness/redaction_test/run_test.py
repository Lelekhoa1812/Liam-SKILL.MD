#!/usr/bin/env python3
"""Planted-secret test for the qa-tester redaction and report scripts.

  python3 run_test.py [--scripts DIR] [--raw-finding] [--include-optional] [--require]

1. Proves the fixtures are not vacuous: the raw HAR and log must contain the canaries.
2. Runs the skill's redact.py over fixtures/planted.har and fixtures/planted.log
   into a fake evidence folder.
3. If build_report.py exists, builds a minimal run dir (auth.md, plan.md, one
   verified finding whose text came from the redacted log) and runs it. With
   --raw-finding the finding text is the UNREDACTED log, which tests whether the
   report builder redacts on its own.
4. Scans the whole output with check_canaries.py. Any survivor fails (exit 1).

Skips with a clear message (exit 0, or exit 2 with --require) if redact.py does
not exist yet. The scripts folder defaults to skills/qa-tester/scripts at the
repository root, found relative to this file. Standard library only; writes only
inside a temporary folder.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_canaries as cc  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", ".."))
DEFAULT_SCRIPTS = os.path.join(REPO, "skills", "qa-tester", "scripts")


def run(cmd, **kw):
    return subprocess.run([sys.executable] + cmd, capture_output=True, text=True, timeout=120, **kw)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Planted-secret test for redact.py and build_report.py.")
    ap.add_argument("--scripts", default=DEFAULT_SCRIPTS, help="folder with redact.py and build_report.py")
    ap.add_argument("--raw-finding", action="store_true", help="put unredacted log text into the finding")
    ap.add_argument("--include-optional", action="store_true", help="also require the email and free-text password to be gone")
    ap.add_argument("--require", action="store_true", help="exit 2 instead of skipping when redact.py is missing")
    args = ap.parse_args(argv)

    redact = os.path.join(args.scripts, "redact.py")
    build = os.path.join(args.scripts, "build_report.py")
    if not os.path.isfile(redact):
        print("SKIP: %s does not exist yet (it is created with the skill). Nothing was tested." % os.path.relpath(redact, REPO))
        return 2 if args.require else 0

    files = [os.path.join(cc.FIX, "canaries.txt")]
    if args.include_optional:
        files.append(os.path.join(cc.FIX, "canaries-optional.txt"))
    canaries = cc.read_canaries(files)
    har, log = (os.path.join(cc.FIX, n) for n in ("planted.har", "planted.log"))

    with tempfile.TemporaryDirectory() as raw_dir:  # the canary list itself must not count as a hit
        for src in (har, log):
            shutil.copy(src, raw_dir)
        raw_hits = {h[1] for h in cc.scan(raw_dir, canaries)}
    if raw_hits != set(canaries):
        print("fixture problem: canaries missing from the raw fixtures: %d" % len(set(canaries) - raw_hits))
        return 2
    print("fixtures hold all %d canaries before redaction" % len(canaries))

    with tempfile.TemporaryDirectory() as tmp:
        ev = os.path.join(tmp, "out", "evidence", "F-001")
        os.makedirs(ev)
        for src, name in ((har, "traffic.har"), (log, "probe.log")):
            r = run([redact, src, os.path.join(ev, name)])
            print("redact.py %-12s exit %d" % (name, r.returncode))
            if r.returncode != 0:
                print(r.stdout + r.stderr)
                return 1
        run_dir = os.path.join(tmp, "out")
        if os.path.isfile(build):
            log_text = open(os.path.join(ev, "probe.log"), encoding="utf-8", errors="replace").read()
            if args.raw_finding:
                log_text = open(log, encoding="utf-8").read()
            with open(os.path.join(run_dir, "auth.md"), "w") as fh:
                fh.write("# Authorisation\nTarget: http://127.0.0.1:8765 (local toy app owned by the tester)\n")
            with open(os.path.join(run_dir, "plan.md"), "w") as fh:
                fh.write("# Plan\nAreas: orders\nAngles: security\nAgents: 1\n")
            os.makedirs(os.path.join(run_dir, "verified"))
            finding = {
                "id": "F-001", "title": "IDOR on orders", "area": "orders", "angle": "security", "severity": "critical",
                "priority": "P0", "status": "verified", "safety_class": "active-benign",
                "environment": {"target": "http://127.0.0.1:8765", "build": "toy", "client": "curl"},
                "steps": ["Log in as alice", "GET /api/orders/1"], "expected": "403", "actual": log_text[:1500],
                "oracle": "Users access only their own orders",
                "evidence": ["evidence/F-001/traffic.har", "evidence/F-001/probe.log"],
                "reproductions": {"attempts": 3, "reproduced": 3}, "human_review": True, "simulated": False,
                "references": {"cwe": ["CWE-639"], "wstg": [], "cvss_vector": None},
                "dedupe_key": "orders|idor|GET /api/orders/{id}", "sources": ["tester-1"], "notes": ""}
            with open(os.path.join(run_dir, "verified", "F-001.json"), "w") as fh:
                json.dump(finding, fh)
            r = run([build, run_dir])
            print("build_report.py exit %d%s" % (r.returncode, "" if os.path.isfile(os.path.join(run_dir, "report.md")) else " (no report.md written)"))
            if r.returncode not in (0, 1):
                print("WARN: build_report.py did not accept the minimal run dir, report stage not tested:\n" + (r.stdout + r.stderr)[-600:])
        else:
            print("note: build_report.py not found, report stage skipped")
        hits = cc.scan(tmp, canaries)
        if args.raw_finding:  # the raw input record holds the canaries by design; judge only what was produced
            hits = [h for h in hits if not h[0].startswith("out" + os.sep + "verified")]
        for rel, c, form in hits:
            print("SURVIVED (%s) in %s: %s...%s" % (form, os.path.relpath(os.path.join(tmp, rel), tmp), c[:14], c[-4:]))
        print("redaction test: %s (%d canaries, %d survivors)" % ("FAIL" if hits else "PASS", len(canaries), len({h[1] for h in hits})))
        return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
