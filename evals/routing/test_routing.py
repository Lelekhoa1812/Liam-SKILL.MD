"""Run the routing gate (scripts/routing_check.py) as part of the eval suite.

The gate ranks every trigger-queries.json prompt with find-skill's ranker. It fails when
a prompt that used to reach its skill in the top 3 no longer does, when a new near miss
ranks its skill first, or when two skills a near miss names do not name each other.
Known misses are recorded in evals/routing/known-misses.json; after fixing one, or after
adding fixtures, run `python3 scripts/routing_check.py --update` and commit the file.

Run from the repository root:
    python3 -m unittest discover -s evals/routing -t evals/routing
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "routing_check.py"
KNOWN = ROOT / "evals" / "routing" / "known-misses.json"


class RoutingGate(unittest.TestCase):
    def test_baseline_exists_and_is_json(self):
        data = json.loads(KNOWN.read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)

    def test_gate_passes(self):
        result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, cwd=ROOT)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_json_report_shape(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--json"], capture_output=True, text=True, cwd=ROOT)
        report = json.loads(result.stdout)
        for key in ("positives", "negatives", "top1", "topk", "new_misses", "unnamed_pairs", "ok"):
            self.assertIn(key, report)
        self.assertEqual(report["new_misses"], [])


if __name__ == "__main__":
    unittest.main()
