"""Tests for skills/data-migration/scripts: migration_plan_check.py and migration_numbers.py.

Run from the repository root:
    python3 -m unittest discover -s evals/data-migration -t evals/data-migration
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "data-migration" / "scripts"
PLAN_DOC = ROOT / "skills" / "data-migration" / "references" / "plan-format.md"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


plan_check = load("migration_plan_check")
numbers = load("migration_numbers")


def documented_plan() -> dict:
    text = PLAN_DOC.read_text(encoding="utf-8")
    return json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))


def phase_of(plan: dict, kind: str) -> dict:
    return next(p for p in plan["phases"] if p["kind"] == kind)


class PlanCheck(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = documented_plan()

    def assertFinding(self, plan: dict, fragment: str) -> None:
        findings = plan_check.check_plan(plan)
        self.assertTrue(any(fragment in f for f in findings), f"{fragment!r} not in {findings}")

    def test_documented_example_passes(self) -> None:
        self.assertEqual(plan_check.check_plan(self.plan), [])

    def test_missing_phase_answer_is_reported(self) -> None:
        del phase_of(self.plan, "cutover")["enforcement"]
        self.assertFinding(self.plan, "missing answer to 'what enforces it'")

    def test_placeholder_answer_counts_as_missing(self) -> None:
        phase_of(self.plan, "expand")["on_failure"] = "TBD"
        self.assertFinding(self.plan, "missing answer to 'what happens on failure'")

    def test_bare_lock_is_not_enforcement(self) -> None:
        for vague in ("use a lock", "Advisory lock.", "deploy v2", "fence the writers", "lease"):
            plan = copy.deepcopy(self.plan)
            phase_of(plan, "cutover")["enforcement"] = vague
            self.assertFinding(plan, "names no mechanism")

    def test_specific_lock_based_mechanism_is_accepted(self) -> None:
        phase_of(self.plan, "cutover")["enforcement"] = (
            "trigger rejects sessions below epoch 3; the lock is only coordination"
        )
        self.assertEqual(plan_check.check_plan(self.plan), [])

    def test_no_rollback_decision(self) -> None:
        del self.plan["decision"]
        self.assertFinding(self.plan, "no rollback or forward-fix decision")

    def test_decision_not_recorded_before_start(self) -> None:
        self.plan["decision"]["recorded_before_start"] = False
        self.assertFinding(self.plan, "not recorded before")

    def test_bad_strategy(self) -> None:
        self.plan["decision"]["strategy"] = "hope"
        self.assertFinding(self.plan, "decision.strategy")

    def test_no_rehearsal(self) -> None:
        del self.plan["rehearsal"]
        self.assertFinding(self.plan, "no rehearsal recorded")

    def test_rehearsal_without_rejection_or_unchanged_data(self) -> None:
        self.plan["rehearsal"]["stale_writer_rejected"] = False
        self.plan["rehearsal"]["data_unchanged"] = False
        findings = plan_check.check_plan(self.plan)
        self.assertTrue(any("paused old writer" in f for f in findings))
        self.assertTrue(any("data was unchanged" in f for f in findings))

    def test_rehearsal_in_production_is_rejected(self) -> None:
        self.plan["rehearsal"]["environment"] = "production"
        self.assertFinding(self.plan, "rehearsal ran against production")

    def test_rehearsal_on_copy_of_production_is_fine(self) -> None:
        self.plan["rehearsal"]["environment"] = "disposable copy of production snapshot"
        self.assertEqual(plan_check.check_plan(self.plan), [])

    def test_backfill_not_idempotent(self) -> None:
        phase_of(self.plan, "backfill")["batch"]["idempotent"] = False
        self.assertFinding(self.plan, "not declared idempotent")

    def test_backfill_without_checkpoint_or_batch(self) -> None:
        phase_of(self.plan, "backfill")["batch"]["checkpoint"] = ""
        self.assertFinding(self.plan, "no checkpoint")
        del phase_of(self.plan, "backfill")["batch"]
        self.assertFinding(self.plan, "needs a 'batch' object")

    def test_verify_needs_checksums_per_partition(self) -> None:
        phase_of(self.plan, "verify")["verification"] = {"counts": True}
        findings = plan_check.check_plan(self.plan)
        self.assertTrue(any("checksums" in f for f in findings))
        self.assertTrue(any("per_partition" in f for f in findings))

    def test_contract_before_verify_is_out_of_order(self) -> None:
        phases = self.plan["phases"]
        contract = phases.pop()
        phases.insert(1, contract)
        findings = plan_check.check_plan(self.plan)
        self.assertTrue(any("order is broken" in f for f in findings), findings)
        self.assertTrue(any("no verify phase before it" in f for f in findings), findings)

    def test_plan_without_expand(self) -> None:
        self.plan["phases"] = [p for p in self.plan["phases"] if p["kind"] != "expand"]
        self.assertFinding(self.plan, "does not start with an expand phase")

    def test_unknown_kind(self) -> None:
        phase_of(self.plan, "verify")["kind"] = "yolo"
        self.assertFinding(self.plan, "kind must be one of")

    def test_failure_plan_restarting_old_writer_is_rejected(self) -> None:
        phase_of(self.plan, "cutover")["on_failure"] = "restart the old v1 worker and roll back the API"
        self.assertFinding(self.plan, "restarts an old writer")

    def test_negated_restart_is_accepted(self) -> None:
        phase_of(self.plan, "cutover")["on_failure"] = "fix forward; do not restart the old worker"
        self.assertEqual(plan_check.check_plan(self.plan), [])

    def test_cli_exit_codes(self) -> None:
        script = SCRIPTS / "migration_plan_check.py"
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.json"
            good.write_text(json.dumps(self.plan), encoding="utf-8")
            bad_plan = copy.deepcopy(self.plan)
            del bad_plan["rehearsal"]
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps(bad_plan), encoding="utf-8")
            broken = Path(tmp) / "broken.json"
            broken.write_text("{not json", encoding="utf-8")
            run = lambda p, *extra: subprocess.run(  # noqa: E731
                [sys.executable, str(script), str(p), *extra], capture_output=True, text=True
            )
            self.assertEqual(run(good).returncode, 0)
            result = run(bad, "--json")
            self.assertEqual(result.returncode, 1)
            self.assertFalse(json.loads(result.stdout)["ok"])
            self.assertEqual(run(broken).returncode, 2)
            self.assertEqual(run(Path(tmp) / "missing.json").returncode, 2)


class MigrationNumbers(unittest.TestCase):
    def make_folder(self, tmp: str, files: dict[str, str]) -> Path:
        folder = Path(tmp) / "migrations"
        folder.mkdir()
        for name, body in files.items():
            (folder / name).write_text(body, encoding="utf-8")
        return folder

    def test_parse_number(self) -> None:
        self.assertEqual(numbers.parse_number("0042_add_index.sql"), (42, 4))
        self.assertEqual(numbers.parse_number("db/migrations/20261209010101_x.py"), (20261209010101, 14))
        self.assertIsNone(numbers.parse_number("README.sql"))

    def test_next_number_counts_open_branches(self) -> None:
        result = numbers.analyse(
            ["0040_a.sql", "0041_b.sql"], [("feature/x", "0042_c.sql"), ("feature/y", "0043_d.sql")], []
        )
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["main_highest"], 41)
        self.assertEqual(result["next_free"], "0044")

    def test_duplicate_across_branches(self) -> None:
        result = numbers.analyse(["0041_b.sql"], [("a", "0042_c.sql"), ("b", "0042_other.sql")], [])
        self.assertTrue(any(p.startswith("duplicate number 42") for p in result["problems"]))
        self.assertEqual(result["next_free"], "0043")

    def test_duplicate_with_main(self) -> None:
        result = numbers.analyse(["0041_b.sql", "0042_c.sql"], [("a", "0042_mine.sql")], [])
        self.assertTrue(any("duplicate number 42" in p for p in result["problems"]))

    def test_same_file_on_branch_and_main_is_not_duplicate(self) -> None:
        result = numbers.analyse(["0041_b.sql"], [("a", "0041_b.sql"), ("b", "0042_c.sql"), ("c", "0042_c.sql")], [])
        self.assertEqual(result["problems"], [])

    def test_out_of_order_branch_number(self) -> None:
        result = numbers.analyse(["0040_a.sql", "0045_b.sql"], [("old-branch", "0043_late.sql")], [])
        self.assertTrue(any(p.startswith("out of order: 0043_late.sql") for p in result["problems"]))

    def test_placeholder_names_on_branch(self) -> None:
        result = numbers.analyse(["0040_a.sql"], [("x", "0041_placeholder.sql")], [])
        self.assertTrue(any("placeholder migration" in p for p in result["problems"]))

    def test_cli_reads_folder_and_branch_file(self) -> None:
        script = SCRIPTS / "migration_numbers.py"
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_folder(
                tmp, {"0040_a.sql": "select 1;", "0041_b.sql": "select 1;", "README.md": "notes"}
            )
            branches = Path(tmp) / "branches.txt"
            branches.write_text(
                "# from git diff\nfeature/x\tdb/migrations/0042_c.sql\n\nfeature/y\tdb/migrations/0042_d.sql\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [sys.executable, str(script), "--dir", str(folder), "--branches", str(branches), "--json"],
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            data = json.loads(result.stdout)
            self.assertEqual(data["next_free"], "0043")
            self.assertTrue(any("duplicate number 42" in p for p in data["problems"]))

    def test_cli_empty_file_on_main_is_placeholder(self) -> None:
        script = SCRIPTS / "migration_numbers.py"
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_folder(tmp, {"0040_a.sql": "select 1;", "0041_hold.sql": ""})
            result = subprocess.run(
                [sys.executable, str(script), "--dir", str(folder)], capture_output=True, text=True
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("placeholder migration: 0041_hold.sql", result.stdout)
            self.assertIn("warning", result.stderr)

    def test_cli_clean_and_bad_input(self) -> None:
        script = SCRIPTS / "migration_numbers.py"
        with tempfile.TemporaryDirectory() as tmp:
            folder = self.make_folder(tmp, {"0001_init.sql": "select 1;"})
            clean = subprocess.run(
                [sys.executable, str(script), "--dir", str(folder), "--branches", "-"],
                input="feature/a\t0002_next.sql\n", capture_output=True, text=True,
            )
            self.assertEqual(clean.returncode, 0, clean.stdout)
            self.assertIn("next free number: 0003", clean.stdout)
            missing = subprocess.run(
                [sys.executable, str(script), "--dir", str(Path(tmp) / "nope")], capture_output=True, text=True
            )
            self.assertEqual(missing.returncode, 2)


if __name__ == "__main__":
    unittest.main()
