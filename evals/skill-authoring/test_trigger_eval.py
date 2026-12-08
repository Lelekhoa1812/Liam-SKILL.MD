"""Tests for skills/skill-authoring/scripts/trigger_eval.py: the proxy logic and its exit codes.

These tests check the arithmetic and the input handling of the proxy. They do not show that a
real agent triggers a skill; that needs an agent run (see references/evaluation.md).

Run from the repository root:
    python3 -m unittest discover -s evals/skill-authoring -v
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "skill-authoring" / "scripts" / "trigger_eval.py"

spec = importlib.util.spec_from_file_location("trigger_eval", SCRIPT)
te = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = te
spec.loader.exec_module(te)

DESCRIPTION = (
    "Reconciles bank statements against supplier invoices and flags duplicate payments. "
    "Use when the user asks to match statement lines to invoices, find unpaid bills, "
    "or check for double payments. Not for writing payment code (use the payments skill)."
)


class Terms(unittest.TestCase):
    def test_stemming_joins_plural_and_gerund_forms(self) -> None:
        self.assertEqual(te.stem("invoices"), te.stem("invoice"))
        self.assertEqual(te.stem("invoiced"), te.stem("invoice"))
        self.assertEqual(te.stem("processes"), te.stem("process"))
        self.assertEqual(te.stem("reconciling"), te.stem("reconciles"))
        self.assertEqual(te.stem("pay"), "pay")

    def test_stop_words_and_generic_words_are_dropped(self) -> None:
        found = te.terms("Use when the skill should help with the invoices")
        self.assertEqual(found, {te.stem("invoice")})

    def test_not_for_clause_is_excluded_from_positive_scope(self) -> None:
        scope = te.positive_scope(DESCRIPTION)
        self.assertIn("statement", scope)
        self.assertNotIn("payment code", scope)
        self.assertNotIn("payments", te.terms(scope))


class Evaluate(unittest.TestCase):
    def queries(self, should, should_not):
        return {"should_trigger": should, "should_not": should_not}

    def test_matching_queries_pass_and_unrelated_queries_pass(self) -> None:
        rows = te.evaluate(
            DESCRIPTION,
            self.queries(["match these bank statement lines to the supplier invoices"],
                         ["write a haiku about autumn leaves"]),
            min_hits=2,
        )
        self.assertTrue(all(r["passed"] for r in rows), rows)

    def test_should_trigger_query_with_no_shared_vocabulary_fails(self) -> None:
        rows = te.evaluate(DESCRIPTION, self.queries(["paint the kitchen walls blue"], ["x y z"]), min_hits=2)
        self.assertFalse(rows[0]["passed"])
        self.assertEqual(rows[0]["hits"], 0)

    def test_should_not_query_that_shares_vocabulary_fails(self) -> None:
        rows = te.evaluate(
            DESCRIPTION,
            self.queries(["match invoices"], ["match the invoices to the statement lines"]),
            min_hits=2,
        )
        self.assertFalse(rows[1]["passed"])
        self.assertTrue(rows[1]["predicted_trigger"])

    def test_threshold_controls_the_prediction(self) -> None:
        query = "unpaid bills and kitchen walls"
        strict = te.evaluate(DESCRIPTION, self.queries([query], ["paint walls"]), min_hits=3)[0]
        loose = te.evaluate(DESCRIPTION, self.queries([query], ["paint walls"]), min_hits=1)[0]
        self.assertFalse(strict["predicted_trigger"])
        self.assertTrue(loose["predicted_trigger"])


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.skill = self.root / "bank-recon"
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text(
            f"---\nname: bank-recon\ndescription: {DESCRIPTION}\n---\n\nBody.\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_queries(self, data) -> Path:
        path = self.root / "queries.json"
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_all_matching_exits_zero_and_states_proxy(self) -> None:
        q = self.write_queries({
            "should_trigger": ["match statement lines to invoices", "find unpaid bills"],
            "should_not": ["paint the kitchen walls"],
        })
        result = self.run_cli(str(self.skill), str(q))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PROXY", result.stdout)
        self.assertIn("agreement: 3/3", result.stdout)

    def test_any_mismatch_exits_one(self) -> None:
        q = self.write_queries({
            "should_trigger": ["paint the kitchen walls"],
            "should_not": ["paint the kitchen walls"],
        })
        result = self.run_cli(str(self.skill), str(q))
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL", result.stdout)

    def test_json_output_is_parseable(self) -> None:
        q = self.write_queries({"should_trigger": ["find unpaid bills"], "should_not": ["paint walls"]})
        result = self.run_cli("--json", str(self.skill), str(q))
        data = json.loads(result.stdout)
        self.assertTrue(data["all_passed"])
        self.assertEqual(len(data["rows"]), 2)
        self.assertIn("PROXY", data["notice"])

    def test_bad_json_is_a_usage_error(self) -> None:
        self.assertEqual(self.run_cli(str(self.skill), str(self.write_queries("{not json"))).returncode, 2)

    def test_missing_list_is_a_usage_error(self) -> None:
        q = self.write_queries({"should_trigger": ["find unpaid bills"]})
        self.assertEqual(self.run_cli(str(self.skill), str(q)).returncode, 2)

    def test_empty_list_is_a_usage_error(self) -> None:
        q = self.write_queries({"should_trigger": [], "should_not": ["paint walls"]})
        self.assertEqual(self.run_cli(str(self.skill), str(q)).returncode, 2)

    def test_non_string_query_is_a_usage_error(self) -> None:
        q = self.write_queries({"should_trigger": [42], "should_not": ["paint walls"]})
        self.assertEqual(self.run_cli(str(self.skill), str(q)).returncode, 2)

    def test_folder_without_skill_md_is_a_usage_error(self) -> None:
        empty = self.root / "empty"
        empty.mkdir()
        q = self.write_queries({"should_trigger": ["find unpaid bills"], "should_not": ["paint walls"]})
        self.assertEqual(self.run_cli(str(empty), str(q)).returncode, 2)

    def test_min_hits_below_one_is_a_usage_error(self) -> None:
        q = self.write_queries({"should_trigger": ["find unpaid bills"], "should_not": ["paint walls"]})
        self.assertEqual(self.run_cli("--min-hits", "0", str(self.skill), str(q)).returncode, 2)

    def test_help_exits_zero(self) -> None:
        self.assertEqual(self.run_cli("--help").returncode, 0)


if __name__ == "__main__":
    unittest.main()
