"""Tests for skills/adversarial-review/scripts/triage.py.

Run from the repository root:
    python3 -m unittest discover -s evals/adversarial-review -t evals/adversarial-review

Fixtures are written to temporary directories inside each test. Positive cases must
triage; negative cases must refuse (exit 3), fail usage (exit 2), or route as specified.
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
SCRIPT = ROOT / "skills" / "adversarial-review" / "scripts" / "triage.py"

_spec = importlib.util.spec_from_file_location("triage", SCRIPT)
triage = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = triage
assert _spec.loader is not None
_spec.loader.exec_module(triage)


def finding(**overrides):
    base = {
        "lens": "acceptance",
        "summary": "Retries five times; the spec allows three",
        "file": "pay/client.py",
        "line": 30,
        "evidence": "requirements.md CAP-03 says at most three; pay/client.py:30 sets MAX_TRIES = 5",
        "verdict": "real",
        "route": "patch",
    }
    base.update(overrides)
    return {k: v for k, v in base.items() if v is not None}


class TriageCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, data, name="findings.json"):
        path = self.dir / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def cli(self, *args):
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), *[str(a) for a in args]],
            capture_output=True, text=True,
        )
        return proc.returncode, proc.stdout, proc.stderr


class PositiveTests(TriageCase):
    def test_mixed_findings_triage_and_count(self):
        path = self.write({"findings": [
            finding(),
            finding(lens="blind-intent", summary="Retry may repeat a charge", file="pay/client.py", line=42,
                    evidence="pay/client.py:40 passes idempotency_key to the call", verdict="false", route=None),
            finding(lens="acceptance", summary="Spec silent on timeouts", file=None, line=None,
                    evidence="CAP-03 names only transient errors", verdict="probably-real", route="intent_gap"),
        ]})
        code, out, _ = self.cli(path)
        self.assertEqual(code, 0, out)
        self.assertIn("3 in, 0 duplicate(s) collapsed, 2 kept, 1 discarded", out)
        self.assertIn("PATCH", out)
        self.assertIn("INTENT_GAP", out)
        self.assertIn("DISCARDED", out)

    def test_empty_findings_list_is_triaged_not_refused(self):
        code, out, _ = self.cli(self.write({"findings": []}))
        self.assertEqual(code, 0)
        self.assertIn("No findings were submitted.", out)

    def test_bare_list_is_accepted(self):
        result = triage.build_result([finding()], 0)
        self.assertEqual(result["counts"]["routes"]["patch"], 1)

    def test_duplicates_collapse_and_merge_lenses(self):
        result = triage.build_result([
            finding(lens="edge-case", summary="Empty list raises IndexError in batch"),
            finding(lens="blind-intent", summary="Empty list raises an IndexError in the batch",
                    evidence="batch.py:17 indexes [0] with no length check"),
        ], 0)
        self.assertEqual(result["counts"]["duplicates_collapsed"], 1)
        self.assertEqual(len(result["routed"]["patch"]), 1)
        kept = result["routed"]["patch"][0]
        self.assertEqual(kept["lenses"], ["edge-case", "blind-intent"])
        self.assertEqual(kept["duplicates"], ["F2"])

    def test_different_lines_are_not_duplicates(self):
        result = triage.build_result([
            finding(line=30),
            finding(line=90),
        ], 0)
        self.assertEqual(result["counts"]["duplicates_collapsed"], 0)

    def test_discarded_verdicts_take_no_route(self):
        result = triage.build_result([
            finding(verdict="false", route=None),
            finding(verdict="probably-false", route=None, summary="Unrelated wording issue"),
        ], 0)
        self.assertEqual(result["counts"]["discarded"], 2)
        self.assertEqual(result["counts"]["kept"], 0)
        self.assertEqual(result["routed"]["patch"], [])
        self.assertEqual({d["verdict"] for d in result["discarded"]}, {"false", "probably-false"})

    def test_reviewer_severity_is_counted_and_ignored(self):
        result = triage.build_result([
            finding(severity="critical", verdict="false", route=None),
            finding(severity="low", verdict="real", route="defer", summary="Logging text is inconsistent"),
        ], 0)
        self.assertEqual(result["counts"]["severity_fields_ignored"], 2)
        self.assertEqual(result["counts"]["discarded"], 1)
        self.assertEqual(len(result["routed"]["defer"]), 1)

    def test_loop_cap_turns_patch_and_plan_routes_into_escalate(self):
        items = [
            finding(summary="Patch item one", route="patch"),
            finding(summary="Plan item two in a different spot", file="other.py", line=5, route="bad_plan"),
            finding(summary="Question item three", file="third.py", line=7, route="intent_gap"),
        ]
        result = triage.build_result(items, triage.LOOP_CAP)
        self.assertEqual(len(result["routed"]["escalate"]), 2)
        self.assertEqual(len(result["routed"]["intent_gap"]), 1)
        self.assertTrue(result["loop"]["cap_reached"])

    def test_below_loop_cap_routes_are_unchanged(self):
        result = triage.build_result([finding()], triage.LOOP_CAP - 1)
        self.assertEqual(len(result["routed"]["patch"]), 1)
        self.assertEqual(result["routed"]["escalate"], [])
        self.assertFalse(result["loop"]["cap_reached"])

    def test_out_file_is_written_only_when_asked(self):
        findings = self.write({"findings": [finding()]})
        out_path = self.dir / "triaged.json"
        code, _, _ = self.cli(findings)
        self.assertEqual(code, 0)
        self.assertFalse(out_path.exists())
        code, _, _ = self.cli(findings, "--out", out_path)
        self.assertEqual(code, 0)
        written = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertEqual(set(written), {"counts", "loop", "routed", "discarded"})
        self.assertEqual(written["counts"]["routes"]["patch"], 1)

    def test_help_exits_zero(self):
        code, out, _ = self.cli("--help")
        self.assertEqual(code, 0)
        self.assertIn("--loop-count", out)
        self.assertIn("Exit codes", out)


class NegativeTests(TriageCase):
    def assertRefused(self, data, needle):
        code, out, err = self.cli(self.write(data))
        self.assertEqual(code, 3, err)
        self.assertIn(needle, err)
        self.assertEqual(out, "", "a refused run must not print a routed list")

    def test_missing_evidence_is_refused(self):
        bad = finding()
        del bad["evidence"]
        self.assertRefused({"findings": [bad]}, "'evidence' is missing or empty")

    def test_blank_evidence_is_refused(self):
        self.assertRefused({"findings": [finding(evidence="   ")]}, "'evidence' is missing or empty")

    def test_missing_verdict_is_refused(self):
        bad = finding()
        del bad["verdict"]
        self.assertRefused({"findings": [bad]}, "'verdict' is missing or empty")

    def test_unknown_verdict_is_refused(self):
        self.assertRefused({"findings": [finding(verdict="high")]}, "verdict 'high' is not one of")

    def test_kept_finding_without_route_is_refused(self):
        self.assertRefused({"findings": [finding(route=None)]}, "needs a route")

    def test_unknown_route_is_refused(self):
        self.assertRefused({"findings": [finding(route="fix")]}, "route 'fix' is not one of")

    def test_discarded_finding_with_route_is_refused(self):
        self.assertRefused({"findings": [finding(verdict="false", route="patch")]},
                           "takes no route")

    def test_one_bad_finding_refuses_the_whole_file(self):
        code, out, err = self.cli(self.write({"findings": [
            finding(), finding(summary="No proof here", evidence="")]}))
        self.assertEqual(code, 3)
        self.assertEqual(out, "")
        self.assertIn("finding 2", err)

    def test_refused_run_writes_no_out_file(self):
        out_path = self.dir / "triaged.json"
        code, _, _ = self.cli(self.write({"findings": [finding(evidence="")]}), "--out", out_path)
        self.assertEqual(code, 3)
        self.assertFalse(out_path.exists())

    def test_duplicates_that_disagree_are_refused(self):
        self.assertRefused({"findings": [
            finding(lens="edge-case"),
            finding(lens="blind-intent", verdict="probably-real", route="patch"),
        ]}, "disagrees on verdict or route")

    def test_non_integer_line_is_refused(self):
        self.assertRefused({"findings": [finding(line="30")]}, "'line' must be a positive integer")

    def test_findings_that_are_not_objects_are_usage_errors(self):
        code, _, err = self.cli(self.write({"findings": ["just a string"]}))
        self.assertEqual(code, 2)
        self.assertIn("not a JSON object", err)

    def test_malformed_json_is_usage_error(self):
        code, _, err = self.cli(self.write("{not json", name="broken.json"))
        self.assertEqual(code, 2)
        self.assertIn("not a valid findings file", err)

    def test_missing_file_is_usage_error(self):
        code, _, err = self.cli(self.dir / "absent.json")
        self.assertEqual(code, 2)
        self.assertIn("no such file", err)

    def test_negative_loop_count_is_usage_error(self):
        code, _, err = self.cli(self.write({"findings": []}), "--loop-count", "-1")
        self.assertEqual(code, 2)
        self.assertIn("--loop-count must be 0 or more", err)

    def test_top_level_object_without_findings_is_usage_error(self):
        code, _, _ = self.cli(self.write({"results": []}))
        self.assertEqual(code, 2)

    def test_validate_reports_problems_without_raising(self):
        clean, problems, _ = triage.validate([{"lens": "x"}])
        self.assertEqual(clean, [])
        self.assertTrue(any("summary" in p for p in problems))
        self.assertTrue(any("evidence" in p for p in problems))
        self.assertTrue(any("verdict" in p for p in problems))


if __name__ == "__main__":
    unittest.main()
