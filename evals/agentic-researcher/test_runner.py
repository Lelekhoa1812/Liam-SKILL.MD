"""Tests for skills/agentic-researcher/scripts/runner.py.

Run from the repository root:
    python3 -m unittest discover -s evals/agentic-researcher

Each test runs real child processes (always sys.executable, never a bare "python") inside a temporary
folder. Exit codes: 0 every run exited 0, 1 usage or file problem, 4 at least one run failed or timed out.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "agentic-researcher" / "scripts" / "runner.py"

_spec = importlib.util.spec_from_file_location("agentic_runner", SCRIPT)
runner = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(runner)

# A child that reports what the runner gave it: the seed, its own run folder, and a metric.
CHILD_OK = (
    "import json, os, pathlib\n"
    "seed = int(os.environ['RESEARCH_SEED'])\n"
    "run_dir = pathlib.Path(os.environ['RESEARCH_RUN_DIR'])\n"
    "(run_dir / 'metrics.json').write_text(json.dumps({'acc': 0.5 + seed / 100, 'seed_seen': seed, 'run_dir': str(run_dir)}))\n"
    "print('seed', seed)\n"
)


def run(*args: str):
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = runner.main(list(args))
        except SystemExit as exc:  # argparse exits with 2 on bad usage
            code = int(exc.code or 0)
    return code, out.getvalue(), err.getvalue()


class RunnerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="agentic-runner-"))
        self.out = self.tmp / "runs"
        self.cwd = self.tmp / "work"
        self.cwd.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def base_args(self, seeds: str = "1,2,3") -> list[str]:
        return ["--out", str(self.out), "--seeds", seeds, "--cwd", str(self.cwd)]

    def run_records(self) -> list[tuple[Path, dict]]:
        """Every run.json under the output folder, as (run folder, parsed record)."""
        found = []
        for path in sorted(self.out.glob("seed-*/run.json")):
            found.append((path.parent, json.loads(path.read_text(encoding="utf-8"))))
        return found


class SuccessfulRuns(RunnerTestCase):
    def test_three_seeds_write_three_run_records(self) -> None:
        code, out, _ = run(*self.base_args(), "--", sys.executable, "-c", CHILD_OK)
        self.assertEqual(code, 0)
        records = self.run_records()
        self.assertEqual(len(records), 3)
        seeds = [rec["seed"] for _, rec in records]
        self.assertEqual(sorted(seeds), [1, 2, 3])
        self.assertEqual(len(set(seeds)), 3, "each run must get a distinct seed")
        for folder, rec in records:
            self.assertEqual(rec["exit_code"], 0)
            self.assertFalse(rec["timed_out"])
            self.assertEqual(rec["command"], [sys.executable, "-c", CHILD_OK])
            self.assertIsNone(rec["plan_sha256"])
            self.assertEqual(rec["stdout"], "stdout.txt")
            self.assertTrue((folder / "stdout.txt").is_file())
        summary = json.loads(out)
        self.assertEqual([r["seed"] for r in summary["runs"]], seeds)
        self.assertTrue(all(r["exit_code"] == 0 for r in summary["runs"]))

    def test_metrics_come_from_child_and_seed_is_passed_through(self) -> None:
        self.assertEqual(run(*self.base_args("4,9"), "--", sys.executable, "-c", CHILD_OK)[0], 0)
        for folder, rec in self.run_records():
            self.assertEqual(rec["metrics"]["seed_seen"], rec["seed"], "RESEARCH_SEED must equal the run's seed")
            self.assertAlmostEqual(rec["metrics"]["acc"], 0.5 + rec["seed"] / 100)
            self.assertEqual(Path(rec["metrics"]["run_dir"]), folder.resolve(),
                             "RESEARCH_RUN_DIR must be this run's own folder")

    def test_seed_range_expands_to_every_seed(self) -> None:
        self.assertEqual(run(*self.base_args("1-3"), "--", sys.executable, "-c", CHILD_OK)[0], 0)
        self.assertEqual(sorted(rec["seed"] for _, rec in self.run_records()), [1, 2, 3])

    def test_plan_hash_is_recorded_as_plan_sha256(self) -> None:
        plan = self.tmp / "plan.md"
        plan.write_text("H1: the cache key ignores the locale\n", encoding="utf-8")
        expected = hashlib.sha256(plan.read_bytes()).hexdigest()
        code, _, _ = run(*self.base_args("7"), "--plan", str(plan), "--", sys.executable, "-c", CHILD_OK)
        self.assertEqual(code, 0)
        (_, rec), = self.run_records()
        self.assertEqual(rec["plan_sha256"], expected)

    def test_input_hash_is_keyed_by_resolved_absolute_path(self) -> None:
        data = self.tmp / "train.csv"
        data.write_text("x,y\n1,2\n", encoding="utf-8")
        expected = hashlib.sha256(data.read_bytes()).hexdigest()
        saved = os.getcwd()
        os.chdir(self.tmp)  # pass a relative path so the resolution is really tested
        try:
            code, _, _ = run(*self.base_args("1"), "--input", "train.csv", "--", sys.executable, "-c", CHILD_OK)
        finally:
            os.chdir(saved)
        self.assertEqual(code, 0)
        (_, rec), = self.run_records()
        self.assertEqual(rec["inputs_resolved"], {str(data.resolve()): expected})

    def test_recorded_env_variable_is_captured(self) -> None:
        os.environ["AGENTIC_TEST_COHORT"] = "cohort-A"
        try:
            code, _, _ = run(*self.base_args("1"), "--env", "AGENTIC_TEST_COHORT",
                             "--", sys.executable, "-c", CHILD_OK)
        finally:
            del os.environ["AGENTIC_TEST_COHORT"]
        self.assertEqual(code, 0)
        (_, rec), = self.run_records()
        self.assertEqual(rec["env"], {"AGENTIC_TEST_COHORT": "cohort-A"})


class FailureExitCodes(RunnerTestCase):
    def test_failing_child_gives_exit_4(self) -> None:
        code, _, _ = run(*self.base_args("1,2"), "--", sys.executable, "-c", "import sys; sys.exit(3)")
        self.assertEqual(code, 4)
        records = self.run_records()
        self.assertEqual(len(records), 2, "a failed run is still recorded")
        for _, rec in records:
            self.assertEqual(rec["exit_code"], 3)
            self.assertFalse(rec["timed_out"])

    def test_timeout_kills_sleeping_child(self) -> None:
        code, _, _ = run(*self.base_args("1"), "--timeout", "1",
                         "--", sys.executable, "-c", "import time; time.sleep(30)")
        self.assertEqual(code, 4)
        (_, rec), = self.run_records()
        self.assertTrue(rec["timed_out"])
        self.assertEqual(rec["timeout_seconds"], 1.0)
        self.assertLess(rec["wall_seconds"], 20, "the child must be killed, not waited for")


class UsageErrors(RunnerTestCase):
    def test_duplicate_seeds_are_a_usage_error(self) -> None:
        code, _, err = run(*self.base_args("1,1"), "--", sys.executable, "-c", CHILD_OK)
        self.assertEqual(code, 1)
        self.assertIn("distinct", err)
        self.assertEqual(self.run_records(), [], "nothing must run when the seeds are invalid")

    def test_missing_command_is_a_usage_error(self) -> None:
        code, _, err = run(*self.base_args("1"))
        self.assertEqual(code, 1)
        self.assertIn("give the command after --", err)
        self.assertEqual(self.run_records(), [])

    def test_secret_looking_env_names_are_refused(self) -> None:
        for name in ("GITHUB_TOKEN", "OPENAI_API_KEY", "db_password", "CLIENT_SECRET", "DB_CREDENTIALS", "SESSION_AUTH"):
            with self.subTest(name=name):
                code, _, err = run(*self.base_args("1"), "--env", name, "--", sys.executable, "-c", CHILD_OK)
                self.assertEqual(code, 1)
                self.assertIn("refusing to record secret-looking variables", err)
        self.assertFalse(self.out.exists(), "a refused command must not create the output folder")


    def test_env_value_with_url_credentials_is_refused(self) -> None:
        os.environ["AGENTIC_TEST_DATABASE_URL"] = "postgres://user:pw@host/db"
        try:
            code, _, err = run(*self.base_args("1"), "--env", "AGENTIC_TEST_DATABASE_URL", "--",
                               sys.executable, "-c", CHILD_OK)
        finally:
            del os.environ["AGENTIC_TEST_DATABASE_URL"]
        self.assertEqual(code, 1)
        self.assertIn("refusing to record secret-looking variables", err)

if __name__ == "__main__":
    unittest.main()
