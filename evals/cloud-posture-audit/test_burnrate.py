"""Tests for skills/cloud-posture-audit/scripts/burnrate.py.

Checks the SRE Workbook multiwindow table against the numbers the research records
(99.9% over 30 days: budget spent 2%, 5% and 10%) and the error-budget arithmetic.

Run from the repository root:
    python3 -m unittest discover -s evals/cloud-posture-audit
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "cloud-posture-audit"
SCRIPT = SKILL / "scripts" / "burnrate.py"

_spec = importlib.util.spec_from_file_location("burnrate", SCRIPT)
burnrate = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = burnrate
assert _spec.loader is not None
_spec.loader.exec_module(burnrate)


def run_script(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, check=False)


class ThresholdTests(unittest.TestCase):
    def setUp(self) -> None:
        self.result = burnrate.compute(99.9, 30)
        self.alerts = self.result["alerts"]

    def test_three_alert_rows_in_table_order(self) -> None:
        self.assertEqual([a["severity"] for a in self.alerts], ["page", "page", "ticket"])
        self.assertEqual([a["burn_rate"] for a in self.alerts], [14.4, 6.0, 1.0])

    def test_windows_match_the_workbook(self) -> None:
        self.assertEqual([a["long_window"] for a in self.alerts], ["1h", "6h", "3d"])
        self.assertEqual([a["short_window"] for a in self.alerts], ["5m", "30m", "6h"])

    def test_budget_spent_matches_research_for_99_9_over_30_days(self) -> None:
        spent = [a["budget_spent_pct"] for a in self.alerts]
        for got, want in zip(spent, [2.0, 5.0, 10.0]):
            self.assertAlmostEqual(got, want, places=6)

    def test_error_rate_thresholds_for_99_9(self) -> None:
        rates = [a["threshold_error_rate_pct"] for a in self.alerts]
        for got, want in zip(rates, [1.44, 0.6, 0.1]):
            self.assertAlmostEqual(got, want, places=6)

    def test_error_budget_is_0_1_percent_and_43_2_minutes(self) -> None:
        self.assertAlmostEqual(self.result["error_budget_pct"], 0.1, places=6)
        self.assertAlmostEqual(self.result["error_budget_minutes"], 43.2, places=6)

    def test_window_length_changes_budget_spent(self) -> None:
        r28 = burnrate.compute(99.9, 28)
        # 14.4 x 60 / (28 x 1440) x 100 = 2.142857...
        self.assertAlmostEqual(r28["alerts"][0]["budget_spent_pct"], 14.4 * 60 / (28 * 1440) * 100, places=6)
        self.assertNotAlmostEqual(r28["alerts"][0]["budget_spent_pct"], 2.0, places=3)

    def test_higher_slo_tightens_thresholds(self) -> None:
        r9999 = burnrate.compute(99.99, 30)
        self.assertAlmostEqual(r9999["alerts"][0]["threshold_error_rate_pct"], 0.144, places=6)


class ObservedRateTests(unittest.TestCase):
    def test_rate_of_1_5_percent_meets_all_three_thresholds(self) -> None:
        obs = burnrate.compute(99.9, 30, error_rate=1.5)["observed"]
        self.assertAlmostEqual(obs["burn_rate"], 15.0, places=6)
        self.assertEqual(len(obs["meets_threshold_for"]), 3)

    def test_rate_of_0_5_percent_meets_only_the_ticket_threshold(self) -> None:
        obs = burnrate.compute(99.9, 30, error_rate=0.5)["observed"]
        self.assertAlmostEqual(obs["burn_rate"], 5.0, places=6)
        self.assertEqual(obs["meets_threshold_for"], ["ticket (3d/6h)"])

    def test_zero_error_rate_meets_nothing(self) -> None:
        obs = burnrate.compute(99.9, 30, error_rate=0.0)["observed"]
        self.assertEqual(obs["meets_threshold_for"], [])

    def test_text_output_states_what_is_met(self) -> None:
        text = burnrate.render_text(burnrate.compute(99.9, 30, error_rate=0.5))
        self.assertIn("Meets: ticket (3d/6h)", text)


class ArgumentValidationTests(unittest.TestCase):
    def test_slo_of_100_is_rejected(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError):
            burnrate.slo_percent("100")

    def test_slo_of_zero_is_rejected(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError):
            burnrate.slo_percent("0")

    def test_non_numeric_slo_is_rejected(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError):
            burnrate.slo_percent("abc")

    def test_nan_is_rejected(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError):
            burnrate.slo_percent("nan")

    def test_zero_window_is_rejected(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError):
            burnrate.window_days("0")

    def test_error_rate_above_100_is_rejected(self) -> None:
        with self.assertRaises(argparse.ArgumentTypeError):
            burnrate.error_rate_percent("101")


class CommandLineTests(unittest.TestCase):
    def test_default_run_exits_0_and_prints_table(self) -> None:
        result = run_script("--slo", "99.9")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("page", result.stdout)
        self.assertIn("ticket", result.stdout)

    def test_invalid_slo_exits_2(self) -> None:
        self.assertEqual(run_script("--slo", "100").returncode, 2)
        self.assertEqual(run_script("--slo", "abc").returncode, 2)

    def test_missing_slo_exits_2(self) -> None:
        self.assertEqual(run_script().returncode, 2)

    def test_help_exits_0(self) -> None:
        self.assertEqual(run_script("--help").returncode, 0)

    def test_json_output_has_three_alerts(self) -> None:
        result = run_script("--slo", "99.9", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(len(payload["alerts"]), 3)
        self.assertAlmostEqual(payload["alerts"][2]["budget_spent_pct"], 10.0, places=6)


if __name__ == "__main__":
    unittest.main()
