"""Tests for skills/security-remediation/scripts/findings_ledger.py.

Run from the repository root:
    python3 -m unittest discover -s evals/security-remediation -t evals/security-remediation
"""
from __future__ import annotations

import copy
import csv
import datetime as dt
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "security-remediation" / "scripts" / "findings_ledger.py"
FORMAT_DOC = ROOT / "skills" / "security-remediation" / "references" / "ledger-format.md"
TODAY = dt.date(2026, 12, 11)


def load():
    spec = importlib.util.spec_from_file_location("findings_ledger", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["findings_ledger"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


ledger = load()


def documented() -> dict:
    text = FORMAT_DOC.read_text(encoding="utf-8")
    block = re.search(r"```json\n(.*?)```", text, re.S)
    assert block, "ledger-format.md has no json example"
    return json.loads(block.group(1))


def fixed(**extra) -> dict:
    base = {
        "id": "F-1",
        "source": "sast",
        "class": "CWE-89",
        "severity": "high",
        "status": "fixed",
        "fix_ref": "change 10",
        "regression_test": "tests/test_q.py::test_injection_refused",
        "preventive_control": "static rule banning string-built queries",
        "fixer": "engineer-a",
    }
    base.update(extra)
    return base


def opened(days_ago: int, severity: str = "high", status: str = "open", fid: str = "O-1") -> dict:
    return {
        "id": fid,
        "source": "pentest",
        "class": "CWE-639",
        "severity": severity,
        "status": status,
        "opened": (TODAY - dt.timedelta(days=days_ago)).isoformat(),
    }


def problems(findings: list[dict], **kwargs) -> list[str]:
    return [p["problem"] for p in ledger.check_ledger(findings, TODAY, **kwargs)["problems"]]


class DocumentedExample(unittest.TestCase):
    def test_documented_example_passes(self) -> None:
        data = documented()
        report = ledger.check_ledger(data["findings"], TODAY, ledger.parse_sla(
            ",".join(f"{k}={v}" for k, v in data["sla_days"].items())))
        self.assertEqual(report["problems"], [])
        self.assertEqual(report["sla_breaches"], [])
        self.assertEqual(report["awaiting_verification"], ["PT-2026-04"])

    def test_documented_example_breaches_later(self) -> None:
        data = documented()
        report = ledger.check_ledger(data["findings"], dt.date(2027, 1, 5))
        self.assertEqual([b["id"] for b in report["gate_breaches"]], ["SAST-1450"])


class RequiredFields(unittest.TestCase):
    def test_complete_fixed_passes(self) -> None:
        self.assertEqual(problems([fixed()]), [])

    def test_missing_basic_fields(self) -> None:
        found = problems([{"id": "X", "status": "open", "opened": "2026-12-01"}])
        for field in ("source", "class", "severity"):
            self.assertTrue(any(f"needs {field}" in p for p in found), field)

    def test_missing_id(self) -> None:
        item = fixed()
        del item["id"]
        self.assertTrue(any("no id" in p for p in problems([item])))

    def test_duplicate_ids(self) -> None:
        self.assertTrue(any("more than once" in p for p in problems([fixed(), fixed()])))

    def test_unknown_severity(self) -> None:
        self.assertTrue(any("severity 'urgent'" in p for p in problems([fixed(severity="urgent")])))

    def test_moderate_is_medium(self) -> None:
        self.assertEqual(problems([fixed(severity="Moderate")]), [])

    def test_unknown_status(self) -> None:
        self.assertTrue(any("status 'parked'" in p for p in problems([fixed(status="parked")])))

    def test_closed_is_rejected_with_advice(self) -> None:
        found = problems([fixed(status="Closed")])
        self.assertTrue(any("'closed' is not a ledger status" in p and "verified" in p for p in found))

    def test_wontfix_points_to_accepted_risk(self) -> None:
        found = problems([fixed(status="wontfix")])
        self.assertTrue(any("accepted-risk" in p for p in found))

    def test_status_alias_with_underscore(self) -> None:
        item = {"id": "A", "source": "sca", "class": "CWE-502", "severity": "low",
                "status": "false_positive", "evidence": "only safe_load is called, config/read.py:12"}
        self.assertEqual(problems([item]), [])

    def test_malformed_cwe(self) -> None:
        self.assertTrue(any("CWE-<number>" in p for p in problems([fixed(**{"class": "CWE79"})])))

    def test_lowercase_cwe_is_accepted(self) -> None:
        self.assertEqual(problems([fixed(**{"class": "cwe-79"})]), [])

    def test_non_cwe_class_is_accepted(self) -> None:
        self.assertEqual(problems([fixed(**{"class": "open redirect"})]), [])


class FixedAndVerified(unittest.TestCase):
    def test_fixed_needs_fix_ref_and_test(self) -> None:
        found = problems([fixed(fix_ref="", regression_test="TBD")])
        self.assertTrue(any("fix_ref" in p for p in found))
        self.assertTrue(any("regression_test" in p for p in found))

    def test_fixed_needs_control_or_reason(self) -> None:
        item = fixed()
        del item["preventive_control"]
        self.assertTrue(any("preventive_control" in p for p in problems([item])))
        item["no_control_reason"] = "one-off migration script, deleted after use"
        self.assertEqual(problems([item]), [])

    def test_none_is_not_a_reason(self) -> None:
        item = fixed(preventive_control="n/a", no_control_reason="none")
        self.assertTrue(any("no_control_reason" in p for p in problems([item])))

    def test_code_review_is_not_a_control(self) -> None:
        for weak in ("code review", "Peer review", "training", "be careful", "documentation"):
            found = problems([fixed(preventive_control=weak)])
            self.assertTrue(any("does not stop the class" in p for p in found), weak)

    def test_review_inside_real_control_is_fine(self) -> None:
        self.assertEqual(problems([fixed(preventive_control="CI gate: custom rule reviewed on every PR")]), [])

    def test_verified_needs_independent_verifier(self) -> None:
        found = problems([fixed(status="verified", verifier="Engineer-A ")])
        self.assertTrue(any("is the fixer" in p for p in found))

    def test_verified_needs_fixer_and_verifier(self) -> None:
        item = fixed(status="verified")
        del item["fixer"]
        found = problems([item])
        self.assertTrue(any("needs fixer" in p for p in found))
        self.assertTrue(any("needs verifier" in p for p in found))

    def test_verified_also_needs_fix_fields(self) -> None:
        found = problems([fixed(status="verified", verifier="reviewer-b", regression_test="")])
        self.assertTrue(any("regression_test" in p for p in found))

    def test_good_verified_passes(self) -> None:
        self.assertEqual(problems([fixed(status="verified", verifier="reviewer-b")]), [])

    def test_secret_needs_rotation(self) -> None:
        found = problems([fixed(**{"class": "CWE-798"})])
        self.assertTrue(any("rotation" in p for p in found))
        self.assertEqual(problems([fixed(**{"class": "CWE-798", "rotation": "ticket 4: revoked"})]), [])

    def test_secret_exposed_flag_needs_rotation(self) -> None:
        found = problems([fixed(**{"class": "CWE-532", "secret_exposed": "yes"})])
        self.assertTrue(any("rotation" in p for p in found))

    def test_open_secret_needs_no_rotation_yet(self) -> None:
        item = opened(1)
        item["class"] = "CWE-798"
        self.assertEqual(problems([item]), [])

    def test_regression_test_must_exist_under_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            found = problems([fixed()], root=root)
            self.assertTrue(any("does not exist" in p for p in found))
            (root / "tests").mkdir()
            (root / "tests" / "test_q.py").write_text("", encoding="utf-8")
            self.assertEqual(problems([fixed()], root=root), [])


class OtherStatuses(unittest.TestCase):
    def base(self, status: str, **extra) -> dict:
        item = {"id": "S-1", "source": "sca", "class": "CWE-502", "severity": "critical", "status": status}
        item.update(extra)
        return item

    def test_false_positive_needs_evidence(self) -> None:
        self.assertTrue(any("needs evidence" in p for p in problems([self.base("false-positive")])))

    def test_verdict_only_evidence_is_rejected(self) -> None:
        for weak in ("Not exploitable.", "scanner noise", "FP", "unreachable"):
            found = problems([self.base("false-positive", evidence=weak)])
            self.assertTrue(any("restates the verdict" in p for p in found), weak)

    def test_accepted_risk_needs_owner_reason_expiry(self) -> None:
        found = problems([self.base("accepted-risk")])
        for field in ("owner", "reason", "expiry"):
            self.assertTrue(any(f"needs {field}" in p for p in found), field)

    def test_accepted_risk_expired(self) -> None:
        item = self.base("accepted-risk", owner="product owner", reason="retiring", expiry="2026-12-10")
        self.assertTrue(any("expired" in p for p in problems([item])))

    def test_accepted_risk_expiring_today_is_fine(self) -> None:
        item = self.base("accepted-risk", owner="product owner", reason="retiring", expiry="2026-12-11")
        self.assertEqual(problems([item]), [])

    def test_accepted_risk_too_far_ahead(self) -> None:
        item = self.base("accepted-risk", owner="product owner", reason="retiring", expiry="2030-01-01")
        self.assertTrue(any("silent wontfix" in p for p in problems([item])))
        self.assertEqual(problems([item], max_accept=2000), [])

    def test_accepted_risk_bad_date(self) -> None:
        item = self.base("accepted-risk", owner="o", reason="r", expiry="next quarter")
        self.assertTrue(any("not a date" in p for p in problems([item])))

    def test_duplicate_needs_target(self) -> None:
        self.assertTrue(any("duplicate_of" in p for p in problems([self.base("duplicate")])))

    def test_duplicate_of_missing_id(self) -> None:
        found = problems([self.base("duplicate", duplicate_of="S-404")])
        self.assertTrue(any("not an id" in p for p in found))

    def test_duplicate_of_itself(self) -> None:
        found = problems([self.base("duplicate", duplicate_of="S-1")])
        self.assertTrue(any("itself" in p for p in found))

    def test_duplicate_cycle(self) -> None:
        a = self.base("duplicate", duplicate_of="S-2")
        b = dict(self.base("duplicate", duplicate_of="S-1"), id="S-2")
        found = problems([a, b])
        self.assertTrue(any("loops" in p for p in found))

    def test_duplicate_chain_to_real_finding(self) -> None:
        root_item = dict(opened(1), id="S-3")
        a = self.base("duplicate", duplicate_of="S-2")
        b = dict(self.base("duplicate", duplicate_of="S-3"), id="S-2")
        self.assertEqual(problems([a, b, root_item]), [])


class Deadlines(unittest.TestCase):
    def test_open_needs_opened_date(self) -> None:
        item = opened(1)
        del item["opened"]
        self.assertTrue(any("needs opened" in p for p in problems([item])))

    def test_bad_and_future_opened(self) -> None:
        item = opened(1)
        item["opened"] = "11/12/2026"
        self.assertTrue(any("not a date" in p for p in problems([item])))
        self.assertTrue(any("future" in p for p in problems([opened(-3)])))

    def test_breach_reported(self) -> None:
        report = ledger.check_ledger([opened(31)], TODAY)
        self.assertEqual(report["sla_breaches"][0]["overdue_days"], 1)
        self.assertEqual(len(report["gate_breaches"]), 1)

    def test_on_the_deadline_is_not_a_breach(self) -> None:
        self.assertEqual(ledger.check_ledger([opened(30)], TODAY)["sla_breaches"], [])

    def test_medium_breach_not_in_gate(self) -> None:
        report = ledger.check_ledger([opened(200, severity="medium")], TODAY)
        self.assertEqual(len(report["sla_breaches"]), 1)
        self.assertEqual(report["gate_breaches"], [])

    def test_info_has_no_deadline(self) -> None:
        self.assertEqual(ledger.check_ledger([opened(999, severity="info")], TODAY)["sla_breaches"], [])

    def test_fixed_stops_the_clock(self) -> None:
        item = fixed(opened="2025-01-01")
        self.assertEqual(ledger.check_ledger([item], TODAY)["sla_breaches"], [])

    def test_sla_override(self) -> None:
        report = ledger.check_ledger([opened(5, severity="critical")], TODAY, ledger.parse_sla("critical=3"))
        self.assertEqual(len(report["gate_breaches"]), 1)

    def test_breaches_sorted_by_severity(self) -> None:
        items = [opened(400, "low", fid="L"), opened(40, "high", fid="H"), opened(10, "critical", fid="C")]
        report = ledger.check_ledger(items, TODAY)
        self.assertEqual([b["id"] for b in report["sla_breaches"]], ["C", "H", "L"])

    def test_parse_sla_errors(self) -> None:
        for bad in ("critical", "urgent=3", "high=soon", "high=-1"):
            with self.assertRaises(ledger.InputError, msg=bad):
                ledger.parse_sla(bad)


class Cli(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def write(self, tmp: str, name: str, body: str) -> str:
        path = Path(tmp) / name
        path.write_text(body, encoding="utf-8")
        return str(path)

    def test_clean_ledger_exits_0(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "l.json", json.dumps([fixed()]))
            self.assertEqual(self.run_cli(path, "--today", "2026-12-11").returncode, 0)

    def test_problems_exit_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "l.json", json.dumps([fixed(fix_ref="")]))
            result = self.run_cli(path, "--today", "2026-12-11")
            self.assertEqual(result.returncode, 1)
            self.assertIn("fix_ref", result.stdout)

    def test_gate_changes_exit_for_high_breach(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "l.json", json.dumps([opened(45)]))
            self.assertEqual(self.run_cli(path, "--today", "2026-12-11").returncode, 0)
            result = self.run_cli(path, "--today", "2026-12-11", "--gate")
            self.assertEqual(result.returncode, 1)
            self.assertIn("[gate]", result.stdout)

    def test_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "l.json", json.dumps({"sla_days": {"high": 10}, "findings": [opened(12)]}))
            result = self.run_cli(path, "--today", "2026-12-11", "--gate", "--json")
            data = json.loads(result.stdout)
            self.assertEqual(data["result"], "fail")
            self.assertEqual(data["sla_days"]["high"], 10)

    def test_cli_sla_overrides_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "l.json", json.dumps({"sla_days": {"high": 10}, "findings": [opened(12)]}))
            result = self.run_cli(path, "--today", "2026-12-11", "--gate", "--sla", "high=20")
            self.assertEqual(result.returncode, 0)

    def test_csv_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "l.csv"
            fields = ["id", "source", "class", "severity", "status", "opened", "fix_ref",
                      "regression_test", "preventive_control", "fixer", "verifier", "secret_exposed", "rotation"]
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                writer.writerow({k: v for k, v in fixed(status="verified", verifier="engineer-a").items() if k in fields})
                writer.writerow({"id": "C-2", "source": "secret-scan", "class": "CWE-532", "severity": "high",
                                 "status": "fixed", "fix_ref": "c1", "regression_test": "tests/t.py",
                                 "preventive_control": "secret scanning on push", "secret_exposed": "true"})
                writer.writerow({k: "" for k in fields})
            result = self.run_cli(str(path), "--today", "2026-12-11", "--json")
            self.assertEqual(result.returncode, 1)
            found = [p["problem"] for p in json.loads(result.stdout)["problems"]]
            self.assertTrue(any("is the fixer" in p for p in found))
            self.assertTrue(any("rotation" in p for p in found))
            self.assertEqual(json.loads(result.stdout)["findings"], 2)

    def test_csv_without_required_header(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "l.csv", "name,severity\nx,high\n")
            self.assertEqual(self.run_cli(path).returncode, 2)

    def test_input_errors_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_json = self.write(tmp, "bad.json", "{not json")
            wrong_shape = self.write(tmp, "shape.json", json.dumps({"items": []}))
            not_objects = self.write(tmp, "rows.json", json.dumps(["F-1"]))
            good = self.write(tmp, "good.json", "[]")
            cases = [
                [str(Path(tmp) / "missing.json")],
                [bad_json],
                [wrong_shape],
                [not_objects],
                [good, "--today", "yesterday"],
                [good, "--sla", "urgent=1"],
                [good, "--root", str(Path(tmp) / "nope")],
                [good, "--max-acceptance-days", "-1"],
            ]
            for args in cases:
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2, args)
                self.assertIn("error:", result.stderr)

    def test_empty_ledger_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "l.json", "[]")
            result = self.run_cli(path, "--gate")
            self.assertEqual(result.returncode, 0)
            self.assertIn("No problems", result.stdout)

    def test_input_not_mutated(self) -> None:
        items = [fixed(), opened(40)]
        before = copy.deepcopy(items)
        ledger.check_ledger(items, TODAY)
        self.assertEqual(items, before)


if __name__ == "__main__":
    unittest.main()
