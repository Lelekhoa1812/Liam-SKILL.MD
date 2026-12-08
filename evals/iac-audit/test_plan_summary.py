"""Tests for skills/iac-audit/scripts/plan_summary.py.

Run from the repository root:
    python3 -m unittest discover -s evals/iac-audit

Plan fixtures are built as Python objects inside each test. The planned values
include secret-looking strings, and the tests check that none of them is printed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "iac-audit" / "scripts" / "plan_summary.py"

SECRET_A = "planned-secret-" + "alpha-111"
SECRET_B = "planned-secret-" + "beta-222"


def change(address: str, rtype: str, actions: list, after=None, before=None, mode: str = "managed") -> dict:
    return {
        "address": address,
        "mode": mode,
        "type": rtype,
        "change": {"actions": actions, "before": before, "after": after},
    }


def plan(*records) -> dict:
    return {"format_version": "1.2", "terraform_version": "1.9.0", "resource_changes": list(records)}


class PlanSummaryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="iac-plan-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_tool(self, data, *args: str) -> subprocess.CompletedProcess:
        """Write data to a plan file (a dict is dumped as JSON; a str is written as-is) and run the script."""
        path = self.tmp / "plan.json"
        text = data if isinstance(data, str) else json.dumps(data)
        path.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, str(SCRIPT), str(path), *args], capture_output=True, text=True)

    def test_counts_and_replacement_are_reported(self) -> None:
        data = plan(
            change("aws_instance.web", "aws_instance", ["create", "delete"], after={"ami": "x"}),
            change("aws_instance.api", "aws_instance", ["update"], after={"ami": "y"}),
            change("aws_instance.old", "aws_instance", ["delete"]),
            change("aws_instance.same", "aws_instance", ["no-op"]),
        )
        result = self.run_tool(data, "--format", "json")
        report = json.loads(result.stdout)
        self.assertEqual(report["counts"]["replace"], 1)
        self.assertEqual(report["counts"]["update"], 1)
        self.assertEqual(report["counts"]["delete"], 1)
        self.assertEqual(report["counts"]["no-op"], 1)
        addresses = {d["address"]: d["action"] for d in report["destroys_and_replacements"]}
        self.assertEqual(addresses, {"aws_instance.web": "replace", "aws_instance.old": "delete"})
        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["result"], "REVIEW")

    def test_destroy_order_delete_then_create_is_also_replace(self) -> None:
        data = plan(change("aws_instance.web", "aws_instance", ["delete", "create"]))
        report = json.loads(self.run_tool(data, "--format", "json").stdout)
        self.assertEqual(report["counts"]["replace"], 1)

    def test_stateful_destroy_is_marked(self) -> None:
        data = plan(
            change("aws_db_instance.main", "aws_db_instance", ["delete"]),
            change("aws_instance.web", "aws_instance", ["delete"]),
        )
        report = json.loads(self.run_tool(data, "--format", "json").stdout)
        flags = {d["address"]: d["stateful"] for d in report["destroys_and_replacements"]}
        self.assertEqual(flags, {"aws_db_instance.main": True, "aws_instance.web": False})

    def test_iam_wildcard_reported_by_key_name_only(self) -> None:
        policy = json.dumps({"Statement": [{"Effect": "Allow", "Action": "*", "Resource": SECRET_A}]})
        data = plan(change("aws_iam_role_policy.p", "aws_iam_role_policy", ["update"], after={"policy": policy}))
        result = self.run_tool(data, "--format", "json")
        report = json.loads(result.stdout)
        self.assertEqual(report["iam_changes"][0]["wildcard_keys"], ["Action"])
        self.assertEqual(report["result"], "REVIEW")
        self.assertNotIn(SECRET_A, result.stdout)

    def test_iam_change_without_wildcard_still_needs_review(self) -> None:
        data = plan(change("aws_iam_role.r", "aws_iam_role", ["update"], after={"name": "r"}))
        report = json.loads(self.run_tool(data, "--format", "json").stdout)
        self.assertEqual(len(report["iam_changes"]), 1)
        self.assertEqual(report["iam_changes"][0]["wildcard_keys"], [])

    def test_azure_role_assignment_matches_iam_pattern(self) -> None:
        data = plan(change("azurerm_role_assignment.a", "azurerm_role_assignment", ["create"], after={"role": "Owner"}))
        report = json.loads(self.run_tool(data, "--format", "json").stdout)
        self.assertEqual([i["address"] for i in report["iam_changes"]], ["azurerm_role_assignment.a"])

    def test_clean_plan_passes_with_exit_zero(self) -> None:
        data = plan(
            change("aws_instance.web", "aws_instance", ["no-op"]),
            change("aws_s3_bucket.b", "aws_s3_bucket", ["update"], after={"tags": {"a": "b"}}),
            change("aws_ami.x", "aws_ami", ["read"], mode="data"),
        )
        result = self.run_tool(data, "--format", "json")
        self.assertEqual(result.returncode, 0, result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["result"], "PASS")
        self.assertEqual(report["destroys_and_replacements"], [])

    def test_planned_values_are_never_printed(self) -> None:
        data = plan(
            change("aws_db_instance.main", "aws_db_instance", ["delete", "create"],
                   before={"password": SECRET_A}, after={"password": SECRET_B}),
        )
        for args in (["--format", "json"], []):
            result = self.run_tool(data, *args)
            self.assertNotIn(SECRET_A, result.stdout)
            self.assertNotIn(SECRET_B, result.stdout)
            self.assertNotIn(SECRET_A, result.stderr)

    def test_out_writes_summary_without_values(self) -> None:
        data = plan(change("aws_db_instance.main", "aws_db_instance", ["delete"], before={"password": SECRET_A}))
        out = self.tmp / "summary.json"
        self.run_tool(data, "--out", str(out))
        text = out.read_text(encoding="utf-8")
        self.assertNotIn(SECRET_A, text)
        self.assertIn("aws_db_instance.main", text)

    def test_stdin_input_is_read(self) -> None:
        data = plan(change("aws_instance.web", "aws_instance", ["no-op"]))
        result = subprocess.run([sys.executable, str(SCRIPT), "-"], input=json.dumps(data),
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS", result.stdout)

    def test_state_file_is_rejected(self) -> None:
        state = {"format_version": "1.0", "values": {"root_module": {"resources": []}}}
        result = self.run_tool(state)
        self.assertEqual(result.returncode, 2)
        self.assertIn("resource_changes", result.stderr)

    def test_invalid_json_is_usage_error(self) -> None:
        result = self.run_tool("{not json")
        self.assertEqual(result.returncode, 2)

    def test_missing_file_is_usage_error(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.tmp / "absent.json")], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)

    def test_help_exits_zero(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)

    def test_out_into_missing_directory_is_usage_error(self) -> None:
        data = plan(change("aws_instance.web", "aws_instance", ["no-op"]))
        result = self.run_tool(data, "--out", str(self.tmp / "missing" / "s.json"))
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
