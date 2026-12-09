"""The verify gate end to end: only findings that pass it count toward severity and the release call.

The qa-tester scripts have built-in self-tests, but the main evaluation stops before the verify phase,
so nothing exercised the gate on a real run folder. These tests build run folders in temp dirs and run
validate_finding.py and build_report.py as a person would.

Run from the repository root: python3 -m unittest discover -s evals/qa-tester -t evals/qa-tester -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "qa-tester" / "scripts"


def record(rid, **overrides):
    rec = {
        "id": rid, "title": f"Issue {rid}", "area": "checkout", "angle": "functional",
        "severity": "medium", "priority": "P2", "status": "verified", "safety_class": "passive",
        "environment": {"target": "http://localhost:3000", "build": "abc123"},
        "steps": ["open the page"], "expected": "a", "actual": "b", "oracle": "spec 3.2",
        "evidence": [f"evidence/{rid}/shot.png"], "reproductions": {"attempts": 3, "reproduced": 3},
        "simulated": False, "sources": ["spec"], "dedupe_key": f"checkout|functional|{rid}",
    }
    rec.update(overrides)
    return rec


def run(script, *args, cwd=None):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True, text=True, cwd=cwd)


class RunFolder(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "verified").mkdir()
        (self.dir / "plan.md").write_text("# Plan\n\n## Not tested\n- payments\n", encoding="utf-8")
        (self.dir / "auth.md").write_text("# Authorisation\nrecorded\n", encoding="utf-8")

    def add(self, rec, with_evidence=True):
        (self.dir / "verified" / f"{rec['id']}.json").write_text(json.dumps(rec), encoding="utf-8")
        if with_evidence:
            for e in rec["evidence"]:
                path = self.dir / e
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"png")

    def report(self, *, cwd_dot=False):
        if cwd_dot:
            result = run("build_report.py", ".", cwd=self.dir)
        else:
            result = run("build_report.py", str(self.dir))
        text = (self.dir / "report.md").read_text(encoding="utf-8") if (self.dir / "report.md").exists() else ""
        return result, text

    def appendix(self, text):
        return text.split("## Appendix A", 1)[1].split("## Appendix B", 1)[0] if "## Appendix A" in text else ""

    def verified_section(self, text):
        return text.split("## Verified findings", 1)[1].split("## Not tested", 1)[0]


class GateTests(RunFolder):
    def test_a_finding_that_passes_every_check_counts(self):
        self.add(record("good", severity="medium"))
        result, text = self.report()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("good", self.verified_section(text))
        self.assertIn("ship with conditions", text)

    def test_findings_that_fail_the_gate_never_count_toward_the_call(self):
        self.add(record("two-attempts", severity="critical", reproductions={"attempts": 2, "reproduced": 2}))
        self.add(record("simulated", severity="critical", simulated=True))
        self.add(record("no-review", angle="security", severity="high"))
        self.add(record("no-oracle", severity="high", oracle=""))
        result, text = self.report()
        self.assertEqual(result.returncode, 0, result.stderr)
        verified = self.verified_section(text)
        for rid in ("two-attempts", "simulated", "no-review", "no-oracle"):
            self.assertNotIn(rid, verified, f"{rid} must not appear as a verified finding")
            self.assertIn(rid, self.appendix(text), f"{rid} belongs in the unverified appendix")
        self.assertIn("Verified findings: 0", text)
        self.assertNotIn("Release recommendation: do not ship", text)

    def test_a_verified_high_finding_with_human_review_blocks_the_release(self):
        self.add(record("sec", angle="security", severity="high", human_review=True))
        _, text = self.report()
        self.assertIn("do not ship", text)

    def test_the_validator_names_each_failure(self):
        self.add(record("two-attempts", reproductions={"attempts": 2, "reproduced": 2}))
        self.add(record("simulated", simulated=True))
        self.add(record("no-review", angle="security", severity="high"))
        result = run("validate_finding.py", str(self.dir))
        self.assertEqual(result.returncode, 1)
        for needle in ("attempts >= 3", "simulated: true", "human_review"):
            self.assertIn(needle, result.stdout)


class EvidencePathTests(RunFolder):
    def test_running_from_inside_the_run_folder_does_not_reject_good_evidence(self):
        # Regression: with the run folder given as ".", every evidence path looked like it escaped the
        # folder, so real findings fell into the appendix and a failing run could read "ship".
        self.add(record("blocker", severity="critical", human_review=True))
        result, text = self.report(cwd_dot=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("blocker", self.verified_section(text))
        self.assertIn("do not ship", text)

    def test_a_symlink_that_leaves_the_run_folder_is_refused(self):
        outside = Path(self.tmp.name + "-outside")
        outside.mkdir()
        self.addCleanup(lambda: [p.unlink() for p in outside.iterdir()] and outside.rmdir() or (outside.exists() and outside.rmdir()))
        (outside / "secret.txt").write_text("not evidence", encoding="utf-8")
        rec = record("sneaky", evidence=["evidence/sneaky/link.png"])
        self.add(rec, with_evidence=False)
        (self.dir / "evidence" / "sneaky").mkdir(parents=True)
        os.symlink(outside / "secret.txt", self.dir / "evidence" / "sneaky" / "link.png")
        _, text = self.report()
        self.assertNotIn("sneaky", self.verified_section(text))
        self.assertIn("sneaky", self.appendix(text))
        self.assertEqual(run("validate_finding.py", str(self.dir), "--run-dir", str(self.dir)).returncode, 1)

    def test_a_missing_evidence_file_fails_the_gate(self):
        self.add(record("ghost"), with_evidence=False)
        _, text = self.report()
        self.assertNotIn("ghost", self.verified_section(text))
        self.assertIn("evidence file missing", self.appendix(text))


class ScriptSelfTests(unittest.TestCase):
    def test_built_in_self_tests_pass(self):
        for script in ("build_report.py", "validate_finding.py", "dedupe.py", "redact.py"):
            result = run(script, "--self-test")
            self.assertEqual(result.returncode, 0, f"{script}: {result.stdout}{result.stderr}")


if __name__ == "__main__":
    unittest.main()
