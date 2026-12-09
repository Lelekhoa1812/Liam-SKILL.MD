"""Tests for skills/agentic-researcher/scripts/stats.py.

Run from the repository root:
    python3 -m unittest discover -s evals/agentic-researcher

Each test passes its values on the command line or writes small files into a temporary folder. Positive
cases expect exit code 0; bad input (too few values, failed runs, unequal pairs) expects 1.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "agentic-researcher" / "scripts" / "stats.py"

_spec = importlib.util.spec_from_file_location("agentic_stats", SCRIPT)
stats = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(stats)

REPS = "2000"  # fewer bootstrap and permutation draws keeps the suite fast; the code path is unchanged


def run(*args: str):
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = stats.main(list(args))
        except SystemExit as exc:  # argparse exits with 2 on bad usage
            code = int(exc.code or 0)
    return code, out.getvalue(), err.getvalue()


def write_run(path: Path, metric: str, value: float, exit_code: int = 0, timed_out: bool = False) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"exit_code": exit_code, "timed_out": timed_out, "metrics": {metric: value}}),
                    encoding="utf-8")
    return path


class StatsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="agentic-stats-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)


class Summary(StatsTestCase):
    def test_mean_sd_and_median_are_exact_on_known_values(self) -> None:
        # 2,4,4,4,5,5,7,9: mean 5, squared deviations sum to 32, sample variance 32/7, median 4.5
        code, out, _ = run("summary", "--values", "2,4,4,4,5,5,7,9", "--reps", REPS)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["n"], 8)
        self.assertAlmostEqual(data["mean"], 5.0)
        self.assertAlmostEqual(data["sd"], math.sqrt(32 / 7), places=12)
        self.assertAlmostEqual(data["median"], 4.5)
        self.assertEqual((data["min"], data["max"]), (2.0, 9.0))
        lo, hi = data["ci_mean"]
        self.assertLessEqual(lo, data["mean"])
        self.assertGreaterEqual(hi, data["mean"])

    def test_summary_reads_a_csv_column(self) -> None:
        path = self.tmp / "scores.csv"
        path.write_text("run,acc\n1,0.8\n2,0.6\n3,0.7\n", encoding="utf-8")
        code, out, _ = run("summary", "--file", str(path), "--column", "acc", "--reps", REPS)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["n"], 3)
        self.assertAlmostEqual(data["mean"], 0.7)
        self.assertAlmostEqual(data["sd"], 0.1)
        self.assertAlmostEqual(data["median"], 0.7)

    def test_non_numeric_value_is_a_usage_error(self) -> None:
        code, _, err = run("summary", "--values", "1,abc")
        self.assertEqual(code, 1)
        self.assertIn("not a number", err)


class Compare(StatsTestCase):
    HIGH = "10.1,10.3,9.9,10.2,10.0"
    LOW = "5.0,5.2,4.9,5.1,4.8"

    def test_clearly_separated_samples_are_better_when_higher_is_wanted(self) -> None:
        code, out, _ = run("compare", "--a-values", self.HIGH, "--b-values", self.LOW,
                           "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "better")
        self.assertEqual(data["direction"], "higher")
        self.assertGreater(data["difference_a_minus_b"], 4.0)
        self.assertGreater(data["ci"][0], 0, "the whole interval must sit above zero")
        self.assertLess(data["permutation_p"], 0.05)

    def test_same_data_is_worse_when_lower_is_wanted(self) -> None:
        code, out, _ = run("compare", "--a-values", self.HIGH, "--b-values", self.LOW,
                           "--direction", "lower", "--reps", REPS)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["verdict"], "worse")

    def test_lower_is_better_when_a_is_the_lower_sample(self) -> None:
        code, out, _ = run("compare", "--a-values", self.LOW, "--b-values", self.HIGH,
                           "--direction", "lower", "--reps", REPS)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["verdict"], "better")

    def test_overlapping_samples_show_no_detectable_difference(self) -> None:
        code, out, _ = run("compare", "--a-values", "0.1,0.4,0.7,0.2,0.9,0.5",
                           "--b-values", "0.3,0.6,0.8,0.15,0.45,0.85",
                           "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "no_detectable_difference")
        self.assertGreater(data["permutation_p"], 0.05)

    def test_fewer_than_two_values_per_sample_is_refused(self) -> None:
        code, _, err = run("compare", "--a-values", "1", "--b-values", "1,2,3", "--direction", "higher")
        self.assertEqual(code, 1)
        self.assertIn("at least 2 values", err)

    def test_same_seed_gives_identical_output(self) -> None:
        args = ("compare", "--a-values", "0.1,0.4,0.7,0.2,0.9", "--b-values", "0.3,0.6,0.8,0.15,0.45",
                "--direction", "higher", "--reps", REPS, "--seed", "3")
        first = run(*args)
        second = run(*args)
        self.assertEqual(first[0], 0)
        self.assertEqual(first[1], second[1])

    def test_paired_samples_with_consistent_gain_are_better(self) -> None:
        code, out, _ = run("compare", "--a-values", "0.91,0.85,0.88,0.90", "--b-values", "0.80,0.77,0.79,0.84",
                           "--paired", "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertTrue(data["paired"])
        self.assertEqual(data["verdict"], "better")

    def test_paired_samples_need_equal_lengths(self) -> None:
        code, _, err = run("compare", "--a-values", "1,2,3", "--b-values", "1,2",
                           "--paired", "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 1)
        self.assertIn("equal-length", err)

    def test_run_files_supply_the_metric(self) -> None:
        for i, value in enumerate((0.91, 0.93, 0.92), start=1):
            write_run(self.tmp / "cand" / f"seed-{i}" / "run.json", "val_acc", value)
        for i, value in enumerate((0.71, 0.70, 0.72), start=1):
            write_run(self.tmp / "base" / f"seed-{i}" / "run.json", "val_acc", value)
        code, out, _ = run("compare",
                           "--a-runs", *map(str, sorted((self.tmp / "cand").glob("*/run.json"))),
                           "--b-runs", *map(str, sorted((self.tmp / "base").glob("*/run.json"))),
                           "--metric", "val_acc", "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["a"]["n"], 3)
        self.assertAlmostEqual(data["a"]["mean"], 0.92)
        self.assertEqual(data["verdict"], "better")

    def test_failed_run_file_is_refused(self) -> None:
        good = write_run(self.tmp / "seed-1" / "run.json", "val_acc", 0.9)
        failed = write_run(self.tmp / "seed-2" / "run.json", "val_acc", 0.1, exit_code=1)
        code, _, err = run("compare", "--a-runs", str(good), str(failed), "--b-values", "0.5,0.6",
                           "--metric", "val_acc", "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 1)
        self.assertIn("failed or timed-out run", err)

    def test_timed_out_run_file_is_refused(self) -> None:
        good = write_run(self.tmp / "seed-1" / "run.json", "val_acc", 0.9)
        timed = write_run(self.tmp / "seed-2" / "run.json", "val_acc", 0.9, exit_code=0, timed_out=True)
        code, _, _ = run("compare", "--a-runs", str(good), str(timed), "--b-values", "0.5,0.6",
                         "--metric", "val_acc", "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 1)

    def test_run_file_without_the_metric_is_refused(self) -> None:
        path = write_run(self.tmp / "seed-1" / "run.json", "other", 1.0)
        code, _, err = run("runs", "--runs", str(path), "--metric", "val_acc")
        self.assertEqual(code, 1)
        self.assertIn("has no metric 'val_acc'", err)


class SmallestEffectOfInterest(StatsTestCase):
    def test_tight_interval_inside_sesoi_is_equivalent(self) -> None:
        a = ",".join(str(0.700 + 0.0001 * (i % 3)) for i in range(30))
        b = ",".join(str(0.700 + 0.0001 * ((i + 1) % 3)) for i in range(30))
        code, out, _ = run("compare", "--a-values", a, "--b-values", b, "--direction", "higher",
                           "--sesoi", "0.01", "--reps", REPS)
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "equivalent")
        self.assertFalse(data["meaningful"])

    def test_significant_but_tiny_difference_is_equivalent_not_better(self) -> None:
        a = ",".join(str(1.002 + 0.0001 * (i % 2)) for i in range(20))
        b = ",".join(str(1.000 + 0.0001 * (i % 2)) for i in range(20))
        code, out, _ = run("compare", "--a-values", a, "--b-values", b, "--direction", "higher",
                           "--sesoi", "0.05", "--reps", REPS)
        self.assertEqual(json.loads(out)["verdict"], "equivalent")

    def test_large_effect_is_better_and_meaningful(self) -> None:
        code, out, _ = run("compare", "--a-values", Compare.HIGH, "--b-values", Compare.LOW,
                           "--direction", "higher", "--sesoi", "1", "--reps", REPS)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "better")
        self.assertTrue(data["meaningful"])

    def test_meaningful_respects_lower_direction(self) -> None:
        code, out, _ = run("compare", "--a-values", Compare.LOW, "--b-values", Compare.HIGH,
                           "--direction", "lower", "--sesoi", "1", "--reps", REPS)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "better")
        self.assertTrue(data["meaningful"])

    def test_wide_interval_gets_a_runs_hint(self) -> None:
        code, out, _ = run("compare", "--a-values", "0.68,0.72,0.70", "--b-values", "0.71,0.69,0.70",
                           "--direction", "higher", "--sesoi", "0.001", "--reps", REPS)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "no_detectable_difference")
        self.assertIn("runs per arm", data["runs_hint"])

    def test_non_positive_sesoi_is_refused(self) -> None:
        code, _, err = run("compare", "--a-values", Compare.HIGH, "--b-values", Compare.LOW,
                           "--direction", "higher", "--sesoi", "0", "--reps", REPS)
        self.assertEqual(code, 1)
        self.assertIn("positive", err)


class ReviewRegressions(StatsTestCase):
    """Defects found by the adversarial review."""

    def write_run(self, folder: str, seed, value) -> str:
        d = self.tmp / folder
        d.mkdir(parents=True, exist_ok=True)
        (d / "run.json").write_text(json.dumps({"seed": seed, "exit_code": 0, "timed_out": False,
                                                 "metrics": {"m": value}}))
        return str(d / "run.json")

    def test_paired_runs_are_matched_by_seed_not_order(self) -> None:
        a = [self.write_run(f"a{s}", s, 10.0 + s) for s in (3, 1, 2)]
        b = [self.write_run(f"b{s}", s, 9.0 + s) for s in (1, 2, 3)]
        code, out, err = run("compare", "--a-runs", *a, "--b-runs", *b, "--metric", "m", "--paired",
                             "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 0, err)
        self.assertAlmostEqual(json.loads(out)["difference_a_minus_b"], 1.0)

    def test_paired_runs_with_different_seeds_are_refused(self) -> None:
        a = [self.write_run(f"a{s}", s, 1.0) for s in (1, 2, 10)]
        b = [self.write_run(f"b{s}", s, 1.0) for s in (1, 2, 3)]
        code, _, err = run("compare", "--a-runs", *a, "--b-runs", *b, "--metric", "m", "--paired",
                           "--direction", "higher", "--reps", REPS)
        self.assertEqual(code, 1)
        self.assertIn("same seeds", err)

    def test_repeated_seed_is_refused(self) -> None:
        runs = [self.write_run("r1", 1, 1.0), self.write_run("r2", 1, 1.1)]
        code, _, err = run("runs", "--runs", *runs, "--metric", "m")
        self.assertEqual(code, 1)
        self.assertIn("repeats seed", err)

    def test_non_numeric_csv_rows_are_refused_not_dropped(self) -> None:
        f = self.tmp / "data.csv"
        f.write_text("acc\n0.5\nNA\n0.7\nfailed\n0.6\n")
        code, _, err = run("summary", "--file", str(f))
        self.assertEqual(code, 1)
        self.assertIn("2 of 5", err)

    def test_nan_null_and_missing_files_are_refusals_not_tracebacks(self) -> None:
        j = self.tmp / "vals.json"
        j.write_text("[1, null]")
        for args in (("summary", "--values", "0.5,nan,0.7"), ("summary", "--file", str(j)),
                     ("runs", "--runs", str(self.tmp / "missing.json"), "--metric", "m")):
            with self.subTest(args=args):
                code, _, err = run(*args)
                self.assertEqual(code, 1)
                self.assertTrue(err.startswith("error:"), err)

    def test_equivalent_still_reports_whether_the_ci_excludes_zero(self) -> None:
        a = ",".join(str(1.002 + 0.0001 * (i % 2)) for i in range(20))
        b = ",".join(str(1.000 + 0.0001 * (i % 2)) for i in range(20))
        code, out, _ = run("compare", "--a-values", a, "--b-values", b, "--direction", "higher",
                           "--sesoi", "0.05", "--reps", REPS)
        data = json.loads(out)
        self.assertEqual(data["verdict"], "equivalent")
        self.assertTrue(data["ci_excludes_zero"])


class RunsCommand(StatsTestCase):
    def test_runs_collects_one_metric_in_file_order(self) -> None:
        paths = [write_run(self.tmp / f"seed-{i}" / "run.json", "loss", v)
                 for i, v in ((1, 0.5), (2, 0.25), (3, 0.75))]
        code, out, _ = run("runs", "--runs", *map(str, paths), "--metric", "loss")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["values"], [0.5, 0.25, 0.75])
        self.assertAlmostEqual(data["mean"], 0.5)
        self.assertAlmostEqual(data["median"], 0.5)


class Adjust(StatsTestCase):
    P = "0.01,0.04,0.03,0.2"

    def test_holm_matches_hand_computed_values(self) -> None:
        # sorted: 0.01*4=0.04, 0.03*3=0.09, 0.04*2=0.08 -> running max 0.09, 0.2*1=0.2
        code, out, _ = run("adjust", "--p", self.P, "--method", "holm")
        self.assertEqual(code, 0)
        results = json.loads(out)["results"]
        adjusted = [r["adjusted"] for r in results]
        for got, want in zip(adjusted, [0.04, 0.09, 0.09, 0.2]):
            self.assertAlmostEqual(got, want, places=9)
        self.assertEqual([r["reject"] for r in results], [True, False, False, False])

    def test_bh_matches_hand_computed_values(self) -> None:
        # sorted p: 0.01, 0.03, 0.04, 0.2 with m=4. p*m/rank from the top: 0.2, 0.04*4/3=0.053333,
        # 0.03*4/2=0.06 (cut by the running minimum to 0.053333), 0.01*4/1=0.04.
        code, out, _ = run("adjust", "--p", self.P, "--method", "bh")
        self.assertEqual(code, 0)
        results = json.loads(out)["results"]
        adjusted = [r["adjusted"] for r in results]
        for got, want in zip(adjusted, [0.04, 0.16 / 3, 0.16 / 3, 0.2]):
            self.assertAlmostEqual(got, want, places=9)
        self.assertEqual(adjusted[1], adjusted[2], "0.03 and 0.04 share the running minimum")
        self.assertEqual([r["reject"] for r in results], [True, False, False, False])

    def test_bonferroni_is_available(self) -> None:
        code, out, _ = run("adjust", "--p", self.P, "--method", "bonferroni")
        self.assertEqual(code, 0)
        self.assertEqual([r["adjusted"] for r in json.loads(out)["results"]], [0.04, 0.16, 0.12, 0.8])

    def test_p_value_outside_unit_interval_is_refused(self) -> None:
        code, _, err = run("adjust", "--p", "0.5,1.5")
        self.assertEqual(code, 1)
        self.assertIn("between 0 and 1", err)


if __name__ == "__main__":
    unittest.main()
