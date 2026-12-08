"""Tests for skills/verification-before-completion/scripts/evidence.py.

Every fixture is built in a temporary directory. Positive cases check that a
supported claim is accepted; negative cases check that unsupported claims are
refused and that nothing is written when they are.

Run from the repository root:
    python3 -m unittest discover -s evals/verification-before-completion
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "verification-before-completion" / "scripts" / "evidence.py"
PY = sys.executable

PASS_CMD = [PY, "-c", "print('all good')"]
FAIL_CMD = [PY, "-c", "import sys; print('boom'); sys.exit(3)"]
SLEEP_CMD = [PY, "-c", "import time; time.sleep(5)"]


class EvidenceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="vbc-evidence-"))
        self.log = self.tmp / "evidence.jsonl"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_cli(self, *args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(
            [PY, str(SCRIPT), *args],
            capture_output=True,
            text=True,
            cwd=str(cwd or self.tmp),
            timeout=60,
        )

    def record_run(self, command, scope="full", extra=()):
        return self.run_cli(
            "run", "--out", str(self.log), "--claim", "suite passes",
            "--kind", "tests", "--scope", scope, *extra, "--", *command,
        )

    def records(self):
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines() if line.strip()]

    # Positive cases

    def test_help_exits_zero(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Exit codes", result.stdout)

    def test_passing_full_run_is_recorded_with_exit_zero(self) -> None:
        result = self.record_run(PASS_CMD)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        run = self.records()[0]
        self.assertEqual(run["type"], "run")
        self.assertEqual(run["exit_code"], 0)
        self.assertEqual(run["scope"], "full")
        self.assertIn("all good", run["output_tail"])

    def test_verified_claim_with_full_passing_run_is_accepted_and_tabled(self) -> None:
        self.record_run(PASS_CMD)
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "suite passes",
                             "--status", "verified", "--run", "R1")
        self.assertEqual(claim.returncode, 0, claim.stdout + claim.stderr)
        table = self.run_cli("table", "--out", str(self.log))
        self.assertEqual(table.returncode, 0, table.stdout + table.stderr)
        self.assertIn("verified", table.stdout)
        self.assertIn("R1(exit 0, full)", table.stdout)

    def test_partial_claim_with_not_verified_note_is_accepted(self) -> None:
        self.record_run(PASS_CMD, scope="subset")
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "parser passes",
                             "--status", "partial", "--run", "R1",
                             "--not-verified", "full suite not run")
        self.assertEqual(claim.returncode, 0, claim.stdout + claim.stderr)
        table = self.run_cli("table", "--out", str(self.log))
        self.assertEqual(table.returncode, 0, table.stdout + table.stderr)

    def test_only_the_log_file_is_written(self) -> None:
        self.record_run(PASS_CMD)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), ["evidence.jsonl"])

    # Negative cases

    def test_failing_run_returns_one_and_is_recorded_as_failed(self) -> None:
        result = self.record_run(FAIL_CMD)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        run = self.records()[0]
        self.assertEqual(run["exit_code"], 3)
        self.assertIn("FAILED", result.stdout)
        self.assertIn("boom", run["output_tail"])

    def test_missing_command_is_recorded_as_failed_not_passed(self) -> None:
        result = self.run_cli("run", "--out", str(self.log), "--claim", "x",
                              "--", "definitely-not-a-real-command-xyz")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        run = self.records()[0]
        self.assertIsNone(run["exit_code"])

    def test_timed_out_run_is_recorded_and_not_passed(self) -> None:
        result = self.record_run(SLEEP_CMD, extra=("--timeout", "1"))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        run = self.records()[0]
        self.assertTrue(run["timed_out"])
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "suite passes",
                             "--status", "verified", "--run", "R1")
        self.assertEqual(claim.returncode, 3, claim.stdout + claim.stderr)

    def test_verified_without_any_run_is_refused_and_nothing_written(self) -> None:
        self.record_run(PASS_CMD)
        before = self.log.read_text(encoding="utf-8")
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "build ok", "--status", "verified")
        self.assertEqual(claim.returncode, 3, claim.stdout + claim.stderr)
        self.assertIn("cites no run", claim.stderr)
        self.assertEqual(self.log.read_text(encoding="utf-8"), before)

    def test_verified_on_failing_run_is_refused(self) -> None:
        self.record_run(FAIL_CMD)
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "suite passes",
                             "--status", "verified", "--run", "R1")
        self.assertEqual(claim.returncode, 3, claim.stdout + claim.stderr)
        self.assertIn("exited 3", claim.stderr)

    def test_verified_on_subset_run_is_refused(self) -> None:
        self.record_run(PASS_CMD, scope="subset")
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "suite passes",
                             "--status", "verified", "--run", "R1")
        self.assertEqual(claim.returncode, 3, claim.stdout + claim.stderr)
        self.assertIn("subset", claim.stderr)

    def test_verified_citing_unknown_run_is_refused(self) -> None:
        self.record_run(PASS_CMD)
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "suite passes",
                             "--status", "verified", "--run", "R9")
        self.assertEqual(claim.returncode, 3, claim.stdout + claim.stderr)
        self.assertIn("not in the log", claim.stderr)

    def test_partial_without_not_verified_note_is_refused(self) -> None:
        self.record_run(PASS_CMD, scope="subset")
        claim = self.run_cli("claim", "--out", str(self.log), "--text", "parser passes",
                             "--status", "partial", "--run", "R1")
        self.assertEqual(claim.returncode, 3, claim.stdout + claim.stderr)
        self.assertIn("must say what was not verified", claim.stderr)

    def test_hand_edited_verified_row_fails_table_check(self) -> None:
        self.record_run(FAIL_CMD)
        with self.log.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"type": "claim", "id": "C1", "text": "suite passes",
                                     "status": "verified", "runs": ["R1"], "not_verified": ""}) + "\n")
        table = self.run_cli("table", "--out", str(self.log))
        self.assertEqual(table.returncode, 3, table.stdout + table.stderr)

    def test_malformed_log_line_fails_table_check(self) -> None:
        self.log.write_text("this is not json\n", encoding="utf-8")
        table = self.run_cli("table", "--out", str(self.log))
        self.assertEqual(table.returncode, 3, table.stdout + table.stderr)
        self.assertIn("malformed JSON", table.stderr)

    def test_table_without_log_is_usage_error(self) -> None:
        table = self.run_cli("table", "--out", str(self.tmp / "missing.jsonl"))
        self.assertEqual(table.returncode, 2, table.stdout + table.stderr)

    def test_run_without_command_is_usage_error(self) -> None:
        result = self.run_cli("run", "--out", str(self.log), "--claim", "x", "--")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_unknown_status_is_rejected_by_parser(self) -> None:
        result = self.run_cli("claim", "--out", str(self.log), "--text", "x", "--status", "done")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
