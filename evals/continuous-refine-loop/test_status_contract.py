"""Tests for the orchestrator status contract (`loop_state.py status`).

Run from the repository root: python3 -m unittest discover -s evals/continuous-refine-loop -t evals/continuous-refine-loop
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_loop_state import SCRIPT, loop, run_iteration, run_until  # noqa: E402

REQUIRED_KEYS = {
    "contract", "goal", "state", "decision", "reason", "needs_human", "question",
    "iterations_completed", "max_iterations", "next", "last_stage", "acceptance",
    "open_findings", "signature", "updated",
}


class StatusContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.journal = Path(self.tmp.name) / "journal.jsonl"
        loop.init(self.journal, "make the export pass its tests", 3, 2, False)

    def tearDown(self):
        self.tmp.cleanup()

    def test_fresh_journal_is_running_with_no_stage(self):
        s = loop.status(self.journal)
        self.assertEqual(set(s), REQUIRED_KEYS)
        self.assertEqual(s["contract"], loop.CONTRACT)
        self.assertEqual(s["state"], "running")
        self.assertFalse(s["needs_human"])
        self.assertIsNone(s["last_stage"])
        self.assertIsNone(s["acceptance"])
        self.assertEqual(s["next"], {"iteration": 1, "stage": "Investigate"})

    def test_mid_iteration_reports_last_stage_and_next(self):
        run_until(self.journal, "Evaluate")
        s = loop.status(self.journal)
        self.assertEqual(s["state"], "running")
        self.assertEqual(s["last_stage"]["stage"], "Test")
        self.assertEqual(s["last_stage"]["status"], "done")
        self.assertIn("12 passed", s["last_stage"]["summary"])
        self.assertEqual(s["next"]["stage"], "Evaluate")

    def test_passing_revalidate_is_done(self):
        run_iteration(self.journal, acceptance="pass", open_findings=0)
        s = loop.status(self.journal)
        self.assertEqual(s["state"], "done")
        self.assertEqual(s["decision"], "complete")
        self.assertEqual(s["acceptance"], "pass")
        self.assertEqual(s["open_findings"], 0)
        self.assertFalse(s["needs_human"])
        self.assertIsNone(s["next"])

    def test_failing_revalidate_keeps_running_and_reports_signature(self):
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="test_last_page")
        s = loop.status(self.journal)
        self.assertEqual(s["state"], "running")
        self.assertEqual(s["acceptance"], "fail")
        self.assertEqual(s["signature"], "test_last_page")
        self.assertEqual(s["next"], {"iteration": 2, "stage": "Investigate"})

    def test_stall_is_failed_and_needs_a_human(self):
        for _ in range(2):
            run_iteration(self.journal, acceptance="fail", open_findings=1, signature="test_last_page")
        s = loop.status(self.journal)
        self.assertEqual(s["decision"], "stop_stalled")
        self.assertEqual(s["state"], "failed")
        self.assertTrue(s["needs_human"])

    def test_budget_used_is_failed(self):
        for sig in ("a", "b", "c"):
            run_iteration(self.journal, acceptance="fail", open_findings=1, signature=sig)
        s = loop.status(self.journal)
        self.assertEqual(s["decision"], "stop_budget")
        self.assertEqual(s["state"], "failed")
        self.assertTrue(s["needs_human"])

    def test_stop_is_blocked_with_the_question(self):
        run_until(self.journal, "Implement")
        loop.stop(self.journal, "needs the user's choice between two database schemas")
        s = loop.status(self.journal)
        self.assertEqual(s["state"], "blocked")
        self.assertTrue(s["needs_human"])
        self.assertIn("database schemas", s["question"])

    def test_every_decision_maps_to_a_state(self):
        for decision in ("continue", "complete", "stop_requested", "stop_budget", "stop_stalled"):
            self.assertIn(decision, loop.STATE_OF)
        self.assertEqual(set(loop.STATE_OF.values()), {"running", "done", "blocked", "failed"})

    def test_status_is_json_serialisable_and_has_a_timestamp(self):
        s = loop.status(self.journal)
        json.dumps(s)
        self.assertRegex(s["updated"], r"^\d{4}-\d\d-\d\dT")

    def test_status_does_not_change_the_journal(self):
        before = self.journal.read_text(encoding="utf-8")
        loop.status(self.journal)
        self.assertEqual(self.journal.read_text(encoding="utf-8"), before)

    def test_missing_journal_is_refused(self):
        with self.assertRaises(loop.LoopError):
            loop.status(Path(self.tmp.name) / "nope.jsonl")


class StatusCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.journal = self.dir / "journal.jsonl"
        loop.init(self.journal, "goal", 2, 2, False)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_cli_prints_the_contract(self):
        result = self.run_cli("status", str(self.journal))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["contract"], "refine-loop-status/1")

    def test_cli_writes_the_file_atomically(self):
        target = self.dir / "out" / "status.json"
        result = self.run_cli("status", str(self.journal), "--write", str(target))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["state"], "running")
        self.assertEqual([p.name for p in target.parent.iterdir()], ["status.json"])

    def test_cli_overwrites_an_old_status(self):
        target = self.dir / "status.json"
        target.write_text('{"state": "stale"}', encoding="utf-8")
        self.run_cli("status", str(self.journal), "--write", str(target))
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["state"], "running")

    def test_cli_missing_journal_exits_refused(self):
        result = self.run_cli("status", str(self.dir / "missing.jsonl"))
        self.assertEqual(result.returncode, loop.EXIT_REFUSED)
        self.assertIn("no journal", result.stderr)


if __name__ == "__main__":
    unittest.main()
