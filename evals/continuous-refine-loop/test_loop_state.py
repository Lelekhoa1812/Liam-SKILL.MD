"""Tests for skills/continuous-refine-loop/scripts/loop_state.py.

Run from the repository root: python3 -m unittest discover -s evals/continuous-refine-loop -v
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "continuous-refine-loop" / "scripts" / "loop_state.py"
_spec = importlib.util.spec_from_file_location("loop_state", SCRIPT)
loop = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = loop
_spec.loader.exec_module(loop)


def run_until(path, stop_before="Repair", evaluate_findings=0, audit_findings=0):
    """Record the stages of one iteration up to, not including, stop_before."""
    steps = [
        ("Investigate", "done", {"summary": "read the export module and the failing test output"}),
        ("Design", "done", {"summary": "smallest change: keep the filter in the query, stream the rows"}),
        ("Implement", "done", {"summary": "edited export.py, added stream_rows()"}),
        ("Execute", "done", {"summary": "python3 -m app --check exited 0"}),
        ("Test", "done", {"summary": "pytest: 12 passed, 0 failed"}),
        ("Evaluate", "done", {"summary": "acceptance checks compared with results", "findings": evaluate_findings}),
        ("Audit", "done", {"summary": "reviewed memory use and SQL parameters", "findings": audit_findings}),
    ]
    for stage, status, extra in steps:
        if stage == stop_before:
            return
        loop.record(path, stage, status, **extra)


def run_iteration(path, *, acceptance="pass", open_findings=0, signature=None, evaluate_findings=0, audit_findings=0):
    """Run a full iteration. Repair is recorded as done when there are findings, and skipped when there are none."""
    run_until(path, "Repair", evaluate_findings=evaluate_findings, audit_findings=audit_findings)
    if evaluate_findings or audit_findings:
        loop.record(path, "Repair", "done", summary="fixed the reported problems in export.py")
    else:
        loop.record(path, "Repair", "skipped", summary="Evaluate and Audit found nothing to repair")
    loop.record(path, "Refine", "skipped", summary="no simplification needed after the repair")
    loop.record(
        path, "Revalidate", "done",
        summary="pytest: 13 passed; build ok", acceptance=acceptance,
        open_findings=open_findings, signature=signature,
    )


class LoopTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.journal = Path(tmp.name) / "loop" / "journal.jsonl"
        loop.init(self.journal, "make the export tests pass", 5, 2, False)

    def test_init_writes_goal_and_refuses_to_overwrite(self):
        goal, entries = loop.read_journal(self.journal)
        self.assertEqual(goal["max_iterations"], 5)
        self.assertEqual(goal["stall_after"], 2)
        self.assertEqual(entries, [])
        with self.assertRaisesRegex(loop.LoopError, "already exists"):
            loop.init(self.journal, "again", 5, 2, False)
        loop.init(self.journal, "replacement goal", 3, 2, True)
        self.assertEqual(loop.read_journal(self.journal)[0]["goal"], "replacement goal")

    def test_init_validates_budgets(self):
        with self.assertRaisesRegex(loop.LoopError, "max-iterations"):
            loop.init(self.journal, "x", 0, 2, True)
        with self.assertRaisesRegex(loop.LoopError, "stall-after"):
            loop.init(self.journal, "x", 5, 11, True)
        with self.assertRaisesRegex(loop.LoopError, "goal"):
            loop.init(self.journal, "   ", 5, 2, True)

    def test_stages_must_run_in_order(self):
        with self.assertRaisesRegex(loop.LoopError, "expects Investigate next, not Design"):
            loop.record(self.journal, "Design", "done", summary="premature design")
        loop.record(self.journal, "investigate", "done", summary="case-insensitive stage names are accepted")
        with self.assertRaisesRegex(loop.LoopError, "expects Design next, not Investigate"):
            loop.record(self.journal, "Investigate", "done", summary="repeated stage")

    def test_unknown_stage_and_status_are_refused(self):
        with self.assertRaisesRegex(loop.LoopError, "unknown stage"):
            loop.record(self.journal, "Deploy", "done", summary="x")
        with self.assertRaisesRegex(loop.LoopError, "unknown status"):
            loop.record(self.journal, "Investigate", "maybe", summary="x")

    def test_every_record_needs_evidence(self):
        for summary in ("", "   "):
            with self.assertRaisesRegex(loop.LoopError, "summary"):
                loop.record(self.journal, "Investigate", "done", summary=summary)

    def test_evaluate_and_audit_need_a_findings_count(self):
        run_until(self.journal, "Evaluate")
        with self.assertRaisesRegex(loop.LoopError, "needs --findings"):
            loop.record(self.journal, "Evaluate", "done", summary="compared results")
        loop.record(self.journal, "Evaluate", "done", summary="compared results", findings=0)
        with self.assertRaisesRegex(loop.LoopError, "needs --findings"):
            loop.record(self.journal, "Audit", "done", summary="reviewed code")

    def test_repair_can_be_skipped_only_when_evaluate_and_audit_are_clean(self):
        run_until(self.journal, "Repair", evaluate_findings=0, audit_findings=2)
        with self.assertRaisesRegex(loop.LoopError, "Repair can be skipped only"):
            loop.record(self.journal, "Repair", "skipped", summary="nothing to fix")
        loop.record(self.journal, "Repair", "done", summary="fixed both audit findings")

    def test_repair_skip_is_allowed_when_clean(self):
        run_until(self.journal, "Repair", evaluate_findings=0, audit_findings=0)
        entry = loop.record(self.journal, "Repair", "skipped", summary="no findings in Evaluate or Audit")
        self.assertEqual(entry["status"], "skipped")

    def test_design_and_refine_skips_need_a_reason(self):
        with self.assertRaisesRegex(loop.LoopError, "Investigate cannot be skipped"):
            loop.record(self.journal, "Investigate", "skipped", summary="already known")
        loop.record(self.journal, "Investigate", "done", summary="read the module")
        loop.record(self.journal, "Design", "skipped", summary="one-line rename; design is the rename itself")
        self.assertEqual(loop.next_stage(self.journal)["stage"], "Implement")

    def test_revalidate_needs_acceptance_and_cannot_be_skipped(self):
        run_until(self.journal, "Repair")
        loop.record(self.journal, "Repair", "skipped", summary="no findings")
        loop.record(self.journal, "Refine", "skipped", summary="nothing to simplify")
        with self.assertRaisesRegex(loop.LoopError, "cannot be skipped"):
            loop.record(self.journal, "Revalidate", "skipped", summary="already green")
        with self.assertRaisesRegex(loop.LoopError, "acceptance"):
            loop.record(self.journal, "Revalidate", "done", summary="green", open_findings=0)
        with self.assertRaisesRegex(loop.LoopError, "open-findings"):
            loop.record(self.journal, "Revalidate", "done", summary="green", acceptance="pass")

    def test_a_failed_test_without_repair_cannot_pass_revalidate(self):
        for stage, extra in (("Execute", {}), ("Test", {})):
            with self.subTest(stage=stage):
                self.setUp()
                order = ["Investigate", "Design", "Implement", "Execute", "Test"]
                for name in order[: order.index(stage)]:
                    loop.record(self.journal, name, "done", summary="ran and returned ok")
                loop.record(self.journal, stage, "failed", summary="exited 1")
                rest = order[order.index(stage) + 1:]
                for name in rest:
                    loop.record(self.journal, name, "done", summary="ran")
                loop.record(self.journal, "Evaluate", "done", summary="compared", findings=0)
                loop.record(self.journal, "Audit", "done", summary="reviewed", findings=0)
                loop.record(self.journal, "Repair", "skipped", summary="nothing found")
                loop.record(self.journal, "Refine", "skipped", summary="nothing")
                with self.assertRaisesRegex(loop.LoopError, "no Repair was completed"):
                    loop.record(self.journal, "Revalidate", "done", summary="green",
                                acceptance="pass", open_findings=0)

    def test_decide_does_not_complete_a_hand_edited_unrepaired_pass(self):
        run_iteration(self.journal, acceptance="pass", open_findings=0)
        lines = self.journal.read_text().splitlines()
        edited = [l.replace('"stage": "Test", "status": "done"', '"stage": "Test", "status": "failed"') for l in lines]
        self.journal.write_text("\n".join(edited) + "\n")
        self.assertNotEqual(loop.decide(self.journal)["decision"], "complete")

    def test_a_failed_test_that_was_repaired_can_pass(self):
        run_until(self.journal, "Test")
        loop.record(self.journal, "Test", "failed", summary="pytest: 1 failed")
        loop.record(self.journal, "Evaluate", "done", summary="compared", findings=1)
        loop.record(self.journal, "Audit", "done", summary="reviewed", findings=0)
        loop.record(self.journal, "Repair", "done", summary="fixed the failing case")
        loop.record(self.journal, "Refine", "skipped", summary="nothing")
        loop.record(self.journal, "Revalidate", "done", summary="pytest: 13 passed",
                    acceptance="pass", open_findings=0)
        self.assertEqual(loop.decide(self.journal)["decision"], "complete")

    def test_a_passing_iteration_completes_the_goal(self):
        run_iteration(self.journal, acceptance="pass", open_findings=0)
        verdict = loop.decide(self.journal)
        self.assertEqual(verdict["decision"], "complete")
        self.assertEqual(verdict["iterations_completed"], 1)

    def test_an_open_iteration_continues_at_the_next_stage(self):
        loop.record(self.journal, "Investigate", "done", summary="read the module")
        verdict = loop.decide(self.journal)
        self.assertEqual(verdict["decision"], "continue")
        self.assertEqual(verdict["next"], {"iteration": 1, "stage": "Design"})

    def test_a_failing_iteration_starts_the_next_one_at_investigate(self):
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="test_rows_streamed", evaluate_findings=1)
        self.assertEqual(loop.next_stage(self.journal), {"iteration": 2, "stage": "Investigate"})
        self.assertEqual(loop.decide(self.journal)["decision"], "continue")

    def test_budget_stops_the_loop_and_blocks_further_records(self):
        loop.init(self.journal, "goal with two iterations", 2, 0, True)
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="a", evaluate_findings=1)
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="b", evaluate_findings=1)
        self.assertEqual(loop.decide(self.journal)["decision"], "stop_budget")
        with self.assertRaisesRegex(loop.LoopError, "budget"):
            loop.record(self.journal, "Investigate", "done", summary="one more try")
        with self.assertRaisesRegex(loop.LoopError, "budget"):
            loop.next_stage(self.journal)

    def test_the_same_failure_twice_stalls_the_loop(self):
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="test_rows_streamed", evaluate_findings=1)
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="test_rows_streamed", evaluate_findings=1)
        verdict = loop.decide(self.journal)
        self.assertEqual(verdict["decision"], "stop_stalled")
        self.assertIn("test_rows_streamed", verdict["reason"])

    def test_different_failures_do_not_stall_the_loop(self):
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="test_a", evaluate_findings=1)
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="test_b", evaluate_findings=1)
        self.assertEqual(loop.decide(self.journal)["decision"], "continue")

    def test_stall_detection_can_be_turned_off(self):
        loop.init(self.journal, "goal without stall detection", 5, 0, True)
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="same", evaluate_findings=1)
        run_iteration(self.journal, acceptance="fail", open_findings=1, signature="same", evaluate_findings=1)
        self.assertEqual(loop.decide(self.journal)["decision"], "continue")

    def test_a_stop_is_final_and_recorded(self):
        loop.stop(self.journal, "needs the user to choose the billing provider")
        verdict = loop.decide(self.journal)
        self.assertEqual(verdict["decision"], "stop_requested")
        self.assertIn("billing provider", verdict["reason"])
        with self.assertRaisesRegex(loop.LoopError, "stopped"):
            loop.record(self.journal, "Investigate", "done", summary="after the stop")
        with self.assertRaisesRegex(loop.LoopError, "already stopped"):
            loop.stop(self.journal, "again")

    def test_a_corrupted_journal_is_refused_with_its_line_number(self):
        with self.journal.open("a", encoding="utf-8") as handle:
            handle.write("{not json\n")
        with self.assertRaisesRegex(loop.LoopError, "line 2 is not valid JSON"):
            loop.read_journal(self.journal)

    def test_the_first_line_must_be_the_goal(self):
        self.journal.write_text('{"type": "stage"}\n', encoding="utf-8")
        with self.assertRaisesRegex(loop.LoopError, "first line must be the goal"):
            loop.read_journal(self.journal)


class HeadlessTrialTests(unittest.TestCase):
    """Drives the real command line through two iterations of a toy fix: fail, repair, pass."""

    def cli(self, *args):
        return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)

    def test_toy_fix_completes_over_two_iterations_via_the_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            journal = str(Path(tmp) / "journal.jsonl")
            self.assertEqual(self.cli("init", journal, "--goal", "pagination returns every row").returncode, 0)

            early = self.cli("record", journal, "Design", "done", "--summary", "too early")
            self.assertEqual(early.returncode, 2)
            self.assertIn("expects Investigate next", early.stderr)

            steps = [
                ("Investigate", "read paginate() and the failing test"),
                ("Design", "fix the off-by-one in the last page"),
                ("Implement", "edited paginate.py"),
                ("Execute", "python3 -m toy exited 0"),
                ("Test", "pytest: 1 failed (test_last_page)"),
            ]
            for stage, summary in steps:
                self.assertEqual(self.cli("record", journal, stage, "done", "--summary", summary).returncode, 0)
            self.assertEqual(self.cli("record", journal, "Evaluate", "done", "--summary", "1 check fails", "--findings", "1").returncode, 0)
            self.assertEqual(self.cli("record", journal, "Audit", "done", "--summary", "no other paths", "--findings", "0").returncode, 0)
            self.assertEqual(self.cli("record", journal, "Repair", "done", "--summary", "adjusted the page bound").returncode, 0)
            self.assertEqual(self.cli("record", journal, "Refine", "skipped", "--summary", "nothing to tidy").returncode, 0)
            failed = self.cli("record", journal, "Revalidate", "failed", "--summary", "pytest: 1 failed",
                              "--acceptance", "fail", "--open-findings", "1", "--signature", "test_last_page")
            self.assertEqual(failed.returncode, 0)
            first = json.loads(self.cli("decide", journal).stdout)
            self.assertEqual(first["decision"], "continue")
            self.assertEqual(first["next"], {"iteration": 2, "stage": "Investigate"})

            for stage, summary in steps:
                self.assertEqual(self.cli("record", journal, stage, "done", "--summary", summary + " (second pass)").returncode, 0)
            self.assertEqual(self.cli("record", journal, "Evaluate", "done", "--summary", "all checks pass", "--findings", "0").returncode, 0)
            self.assertEqual(self.cli("record", journal, "Audit", "done", "--summary", "clean", "--findings", "0").returncode, 0)
            self.assertEqual(self.cli("record", journal, "Repair", "skipped", "--summary", "no findings").returncode, 0)
            self.assertEqual(self.cli("record", journal, "Refine", "skipped", "--summary", "nothing to tidy").returncode, 0)
            self.assertEqual(
                self.cli("record", journal, "Revalidate", "done", "--summary", "pytest: 2 passed; build ok",
                         "--acceptance", "pass", "--open-findings", "0").returncode,
                0,
            )
            final = json.loads(self.cli("decide", journal).stdout)
            self.assertEqual(final["decision"], "complete")
            self.assertEqual(final["iterations_completed"], 2)

    def test_missing_journal_exits_with_refusal_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.cli("decide", str(Path(tmp) / "missing.jsonl"))
            self.assertEqual(result.returncode, 2)
            self.assertIn("no journal", result.stderr)


if __name__ == "__main__":
    unittest.main()
