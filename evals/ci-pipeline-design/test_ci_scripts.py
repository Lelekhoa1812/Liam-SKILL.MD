"""Tests for skills/ci-pipeline-design/scripts: ci_scope.py, ci_gate.py and junit_summary.py.

Run from the repository root:
    python3 -m unittest discover -s evals/ci-pipeline-design -t evals/ci-pipeline-design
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
SCRIPTS = ROOT / "skills" / "ci-pipeline-design" / "scripts"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


scope = load("ci_scope")
gate = load("ci_gate")
junit = load("junit_summary")

LANE_MAP = {
    "full_lane": "full",
    "always": ["lint"],
    "full_triggers": [".github/**", "**/package-lock.json"],
    "lanes": {
        "docs": ["docs/**", "**/*.md"],
        "web": ["apps/web/**"],
        "api": ["services/api/**", "libs/shared/**"],
    },
}


def run(script: str, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args], input=stdin, capture_output=True, text=True
    )


class Glob(unittest.TestCase):
    def test_patterns(self) -> None:
        rx = scope.glob_to_regex
        self.assertTrue(rx("docs/**").match("docs/a/b.md"))
        self.assertTrue(rx("**/*.md").match("README.md"))
        self.assertTrue(rx("**/*.md").match("a/b/c.md"))
        self.assertFalse(rx("*.md").match("a/b.md"))
        self.assertTrue(rx("src/?.py").match("src/a.py"))
        self.assertFalse(rx("src/?.py").match("src/ab.py"))
        self.assertFalse(rx("docs/**").match("docsx/a"))


class Scope(unittest.TestCase):
    def setUp(self) -> None:
        self.lane_map = scope.load_map(json.dumps(LANE_MAP))

    def test_known_paths_choose_lanes_plus_always(self) -> None:
        lanes, reasons = scope.choose(["docs/guide.md", "services/api/app.py"], self.lane_map)
        self.assertEqual(reasons, [])
        self.assertEqual(lanes, ["api", "docs", "lint"])

    def test_unknown_path_falls_back_to_full(self) -> None:
        lanes, reasons = scope.choose(["docs/guide.md", "scripts/deploy-helpers/run.sh"], self.lane_map)
        self.assertEqual(lanes, ["full"])
        self.assertIn("no lane claims scripts/deploy-helpers/run.sh", reasons[0])

    def test_full_trigger(self) -> None:
        lanes, reasons = scope.choose(["apps/web/package-lock.json"], self.lane_map)
        self.assertEqual(lanes, ["full"])
        self.assertIn("full trigger", reasons[0])

    def test_empty_change_list_is_full(self) -> None:
        self.assertEqual(scope.choose(["", "  "], self.lane_map)[0], ["full"])

    def test_paths_outside_repo_are_full(self) -> None:
        for bad in ("/etc/passwd", "docs/../../x.md", "C:/x.md"):
            self.assertEqual(scope.choose([bad], self.lane_map)[0], ["full"], bad)

    def test_dot_slash_is_normalised(self) -> None:
        self.assertEqual(scope.choose(["./apps/web/x.ts"], self.lane_map)[0], ["lint", "web"])

    def test_malformed_maps_raise(self) -> None:
        for bad in ('[]', '{"lanes": {}}', '{"lanes": {"a": []}}', '{"lanes": {"a": ["x"]}, "always": "lint"}'):
            with self.assertRaises((ValueError, scope.MapError)):
                scope.load_map(bad)

    def test_base_missing_detection(self) -> None:
        self.assertTrue(scope.base_is_missing(""))
        self.assertTrue(scope.base_is_missing("0000000000000000000000000000000000000000"))
        self.assertFalse(scope.base_is_missing("abc123"))
        self.assertFalse(scope.base_is_missing(None))


class ScopeCli(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.map = self.dir / "lanes.json"
        self.map.write_text(json.dumps(LANE_MAP), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_stdin_and_json_output(self) -> None:
        result = run("ci_scope.py", "--map", str(self.map), "--json", stdin="apps/web/a.ts\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout), {"lanes": ["lint", "web"], "full": False, "reasons": []})

    def test_text_output_from_file(self) -> None:
        changed = self.dir / "changed.txt"
        changed.write_text("docs/a.md\n", encoding="utf-8")
        result = run("ci_scope.py", "--map", str(self.map), "--changed", str(changed))
        self.assertEqual(result.stdout.split(), ["docs", "lint"])

    def test_base_missing_flag_and_zero_base(self) -> None:
        for extra in (["--base-missing"], ["--base", "0" * 40], ["--base", ""]):
            result = run("ci_scope.py", "--map", str(self.map), *extra, "--json", stdin="docs/a.md\n")
            data = json.loads(result.stdout)
            self.assertEqual(data["lanes"], ["full"], extra)
            self.assertTrue(data["full"])
            self.assertIn("base revision missing", result.stderr)

    def test_missing_map_falls_back(self) -> None:
        result = run("ci_scope.py", "--map", str(self.dir / "nope.json"), stdin="docs/a.md\n")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "full")
        self.assertIn("classifier error", result.stderr)

    def test_invalid_map_falls_back_to_named_full_lane(self) -> None:
        self.map.write_text("{broken", encoding="utf-8")
        result = run("ci_scope.py", "--map", str(self.map), "--full-lane", "everything", stdin="docs/a.md\n")
        self.assertEqual(result.stdout.strip(), "everything")

    def test_unreadable_changed_file_falls_back(self) -> None:
        result = run("ci_scope.py", "--map", str(self.map), "--changed", str(self.dir / "missing.txt"))
        self.assertEqual(result.stdout.strip(), "full")
        self.assertIn("classifier error", result.stderr)

    def test_custom_full_lane_name_from_map(self) -> None:
        data = dict(LANE_MAP, full_lane="all")
        self.map.write_text(json.dumps(data), encoding="utf-8")
        result = run("ci_scope.py", "--map", str(self.map), stdin="unknown/x\n")
        self.assertEqual(result.stdout.strip(), "all")


class Gate(unittest.TestCase):
    LANE_JOBS = {"docs": ["docs-build"], "web": ["web-unit"], "api": ["api-tests"]}

    def test_all_success_passes(self) -> None:
        results = {"scope": "success", "lint": "success", "web-unit": "success"}
        expected, _ = gate.expected_jobs(["scope", "lint"], ["web", "lint"], {**self.LANE_JOBS, "lint": ["lint"]}, "full")
        self.assertEqual(gate.decide(results, expected), [])

    def test_failure_and_cancelled_fail(self) -> None:
        failures = gate.decide({"a": "failure", "b": "cancelled", "c": "success"}, set())
        self.assertEqual(failures, ["a: failure", "b: cancelled"])

    def test_unknown_result_fails(self) -> None:
        self.assertEqual(gate.decide({"a": "timed_out"}, set()), ["a: timed_out"])

    def test_expected_skip_fails_unexpected_skip_passes(self) -> None:
        expected, _ = gate.expected_jobs(["scope"], ["web"], self.LANE_JOBS, "full")
        results = {"scope": "success", "web-unit": "skipped", "api-tests": "skipped", "docs-build": "skipped"}
        self.assertEqual(gate.decide(results, expected), ["web-unit: skipped but expected to run"])

    def test_full_lane_expects_every_lane_job(self) -> None:
        expected, _ = gate.expected_jobs([], ["full"], self.LANE_JOBS, "full")
        self.assertEqual(expected, {"docs-build", "web-unit", "api-tests"})

    def test_unreadable_or_unknown_lanes_widen(self) -> None:
        expected, notes = gate.expected_jobs([], None, self.LANE_JOBS, "full")
        self.assertEqual(len(expected), 3)
        self.assertTrue(notes)
        expected, notes = gate.expected_jobs([], ["mobile"], self.LANE_JOBS, "full")
        self.assertEqual(len(expected), 3)

    def test_expected_job_missing_from_results(self) -> None:
        self.assertEqual(gate.decide({}, {"scope"}), ["scope: expected but not among the needed jobs' results"])

    def test_cli_with_github_needs_shape(self) -> None:
        needs = json.dumps({"scope": {"result": "success", "outputs": {}}, "api-tests": {"result": "skipped"}})
        lanes = json.dumps({"lanes": ["api"], "full": False, "reasons": []})
        result = run("ci_gate.py", "--needs", needs, "--expect", "scope", "--lanes", lanes,
                     "--lane-jobs", json.dumps(self.LANE_JOBS))
        self.assertEqual(result.returncode, 1)
        self.assertIn("api-tests: skipped but expected to run", result.stdout)
        ok = run("ci_gate.py", "--needs", needs, "--expect", "scope", "--lanes", '["docs"]',
                 "--lane-jobs", json.dumps({"docs": [], "api": ["api-tests"]}))
        self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_cli_skipped_scope_fails(self) -> None:
        result = run("ci_gate.py", "--needs", '{"scope": {"result": "skipped"}}', "--expect", "scope")
        self.assertEqual(result.returncode, 1)

    def test_cli_unreadable_needs_fails_closed(self) -> None:
        self.assertEqual(run("ci_gate.py", "--needs", "{not json").returncode, 1)
        self.assertEqual(run("ci_gate.py", "--needs", "[1, 2]").returncode, 1)

    def test_cli_needs_from_file_and_stdin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "needs.json"
            path.write_text('{"a": "success"}', encoding="utf-8")
            self.assertEqual(run("ci_gate.py", "--needs", str(path)).returncode, 0)
        self.assertEqual(run("ci_gate.py", "--needs", "-", stdin='{"a": "failure"}').returncode, 1)


def junit_xml(cases: list[tuple[str, str]], wrap: bool = True) -> str:
    body = []
    for name, status in cases:
        inner = {"fail": "<failure message='x'/>", "error": "<error/>", "skip": "<skipped/>"}.get(status, "")
        body.append(f"<testcase classname='suite' name='{name}'>{inner}</testcase>")
    suite = f"<testsuite name='s' tests='{len(cases)}'>{''.join(body)}</testsuite>"
    return f"<testsuites>{suite}</testsuites>" if wrap else suite


class JunitSummary(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, rel: str, text: str) -> Path:
        path = self.dir / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_counts_and_totals_match_expected(self) -> None:
        a = self.write("shard-1.xml", junit_xml([("a", "pass"), ("b", "skip")]))
        b = self.write("shard-2/report.xml", junit_xml([("c", "pass")], wrap=False))
        result = junit.summarise([junit.parse_spec(str(a)), junit.parse_spec(str(b.parent))], 3)
        self.assertEqual(result["problems"], [])
        self.assertEqual(result["totals"]["tests"], 3)
        self.assertEqual(result["totals"]["skipped"], 1)
        self.assertEqual([r["shard"] for r in result["shards"]], ["shard-1", "shard-2"])

    def test_empty_shard_is_a_problem(self) -> None:
        a = self.write("s1.xml", junit_xml([("a", "pass")]))
        b = self.write("s2.xml", "<testsuites><testsuite name='s' tests='0'/></testsuites>")
        result = junit.summarise([("s1", a), ("s2", b)], None)
        self.assertIn("shard s2: ran zero tests", result["problems"])

    def test_count_mismatch(self) -> None:
        a = self.write("s1.xml", junit_xml([("a", "pass"), ("b", "pass")]))
        result = junit.summarise([("s1", a)], 5)
        self.assertTrue(any("3 missing" in p for p in result["problems"]), result["problems"])
        result = junit.summarise([("s1", a)], 1)
        self.assertTrue(any("1 extra" in p for p in result["problems"]))

    def test_duplicate_across_shards(self) -> None:
        a = self.write("s1.xml", junit_xml([("a", "pass")]))
        b = self.write("s2.xml", junit_xml([("a", "pass")]))
        result = junit.summarise([("s1", a), ("s2", b)], None)
        self.assertTrue(any("more than one shard" in p for p in result["problems"]))

    def test_unreadable_and_missing_reports(self) -> None:
        bad = self.write("bad.xml", "<testsuites><testcase")
        empty_dir = self.dir / "empty"
        empty_dir.mkdir()
        result = junit.summarise([("bad", bad), ("empty", empty_dir), ("gone", self.dir / "gone.xml")], None)
        problems = " | ".join(result["problems"])
        self.assertIn("cannot read bad.xml", problems)
        self.assertIn("no XML reports", problems)
        self.assertIn("does not exist", problems)

    def test_failures_and_errors_listed(self) -> None:
        a = self.write("s1.xml", junit_xml([("a", "fail"), ("b", "error"), ("c", "pass")]))
        result = junit.summarise([("s1", a)], None)
        self.assertEqual(result["totals"]["failures"], 1)
        self.assertEqual(result["totals"]["errors"], 1)
        self.assertEqual(result["shards"][0]["failed_tests"], ["suite::a", "suite::b"])

    def test_cli_exit_codes(self) -> None:
        good = self.write("good.xml", junit_xml([("a", "pass")]))
        failing = self.write("failing.xml", junit_xml([("b", "fail")]))
        empty = self.write("empty.xml", "<testsuite name='s'/>")
        self.assertEqual(run("junit_summary.py", str(good), "--expected", "1").returncode, 0)
        self.assertEqual(run("junit_summary.py", str(failing)).returncode, 1)
        result = run("junit_summary.py", f"third={empty}", str(good), "--json")
        self.assertEqual(result.returncode, 1)
        self.assertIn("shard third: ran zero tests", json.loads(result.stdout)["problems"])
        self.assertEqual(run("junit_summary.py", str(good), "--expected", "-1").returncode, 2)
        self.assertEqual(run("junit_summary.py").returncode, 2)


if __name__ == "__main__":
    unittest.main()
