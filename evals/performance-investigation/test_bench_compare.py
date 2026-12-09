"""Tests for skills/performance-investigation/scripts/bench_compare.py.

Fixtures are written to temporary directories inside each test. Run from the repository root:
    python3 -m unittest discover -s evals/performance-investigation -t evals/performance-investigation
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "performance-investigation" / "scripts" / "bench_compare.py"

_spec = importlib.util.spec_from_file_location("bench_compare", SCRIPT)
bench = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bench
assert _spec.loader is not None
_spec.loader.exec_module(bench)

BASE = [100, 102, 98, 101, 99, 103, 100, 97]
SLOW = [110, 112, 108, 111, 109, 113, 110, 107]
FAST = [80, 82, 78, 81, 79, 83, 80, 77]
SAME = [101, 99, 100, 102, 98, 100, 101, 99]


def write(directory: Path, name: str, content: str) -> Path:
    path = directory / name
    path.write_text(content, encoding="utf-8")
    return path


def run_cli(*argv: str):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = bench.main(list(argv))
        except SystemExit as exc:  # argparse --help and usage errors
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class PercentileMethod(unittest.TestCase):
    def test_median_of_even_count_interpolates(self) -> None:
        self.assertEqual(bench.percentile([1, 2, 3, 4], 0.5), 2.5)

    def test_p95_matches_linear_interpolation(self) -> None:
        values = sorted([float(v) for v in range(1, 21)])
        # h = 19 * 0.95 = 18.05 -> 19 + 0.05 * (20 - 19)
        self.assertAlmostEqual(bench.percentile(values, 0.95), 19.05)

    def test_single_value_is_its_own_percentile(self) -> None:
        self.assertEqual(bench.percentile([7.0], 0.95), 7.0)


class Verdicts(unittest.TestCase):
    def verdict(self, base, cand, **kwargs):
        options = dict(min_effect=0.05, iterations=2000, seed=1, direction="lower")
        options.update(kwargs)
        return bench.compare(base, cand, **options)["verdict"]

    def test_clear_slowdown_is_slower(self) -> None:
        self.assertEqual(self.verdict(BASE, SLOW), "slower")

    def test_clear_speedup_is_faster(self) -> None:
        self.assertEqual(self.verdict(BASE, FAST), "faster")

    def test_identical_distributions_show_no_difference(self) -> None:
        self.assertEqual(self.verdict(BASE, SAME), "no detectable difference")

    def test_change_below_min_effect_is_not_reported(self) -> None:
        # About +2 percent, under the default 5 percent minimum effect.
        slight = [v * 1.02 for v in BASE]
        self.assertEqual(self.verdict(BASE, slight), "no detectable difference")

    def test_higher_is_better_flips_the_meaning(self) -> None:
        # Throughput that drops from about 100 to about 80 is a regression.
        self.assertEqual(self.verdict(BASE, FAST, direction="higher"), "slower")
        self.assertEqual(self.verdict(BASE, SLOW, direction="higher"), "faster")

    def test_noisy_overlap_is_not_called_a_regression(self) -> None:
        noisy = [60, 140, 90, 120, 70, 130, 100, 110]
        self.assertEqual(self.verdict([100, 95, 105, 98, 102, 99, 101, 96], noisy),
                         "no detectable difference")


class Determinism(unittest.TestCase):
    def test_same_seed_gives_same_interval(self) -> None:
        a = bench.compare(BASE, SLOW, min_effect=0.05, iterations=500, seed=7, direction="lower")
        b = bench.compare(BASE, SLOW, min_effect=0.05, iterations=500, seed=7, direction="lower")
        self.assertEqual(a["difference_ci95_absolute"], b["difference_ci95_absolute"])

    def test_relative_change_is_correct(self) -> None:
        result = bench.compare(BASE, SLOW, min_effect=0.05, iterations=500, seed=0, direction="lower")
        self.assertAlmostEqual(result["relative_change"], 0.10, places=6)
        self.assertEqual(result["exit_code"], 1)


class InputParsing(unittest.TestCase):
    def test_line_format_is_read(self) -> None:
        self.assertEqual(bench.parse_samples("1\n2.5\n\n3\n4\n5\n", "t"), [1.0, 2.5, 3.0, 4.0, 5.0])

    def test_json_array_is_read(self) -> None:
        self.assertEqual(bench.parse_samples("[1, 2, 3, 4, 5]", "t"), [1.0, 2.0, 3.0, 4.0, 5.0])

    def test_fewer_than_five_samples_is_refused(self) -> None:
        with self.assertRaises(bench.UsageError):
            bench.parse_samples("1\n2\n3\n4\n", "t")

    def test_non_numeric_line_is_refused(self) -> None:
        with self.assertRaises(bench.UsageError):
            bench.parse_samples("1\n2\n3\n4\n12 ms\n", "t")

    def test_non_finite_value_is_refused(self) -> None:
        for bad in ("nan", "inf"):
            with self.subTest(bad=bad), self.assertRaises(bench.UsageError):
                bench.parse_samples(f"1\n2\n3\n4\n{bad}\n", "t")

    def test_json_booleans_and_strings_are_refused(self) -> None:
        for bad in ("[1, 2, 3, 4, true]", '[1, 2, 3, 4, "5"]'):
            with self.subTest(bad=bad), self.assertRaises(bench.UsageError):
                bench.parse_samples(bad, "t")

    def test_empty_file_is_refused(self) -> None:
        with self.assertRaises(bench.UsageError):
            bench.parse_samples("  \n", "t")

    def test_zero_baseline_median_is_refused(self) -> None:
        with self.assertRaises(bench.UsageError):
            bench.compare([0, 0, 0, 0, 0], SLOW, min_effect=0.05, iterations=200, seed=0, direction="lower")


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.base = write(self.dir, "base.txt", "\n".join(map(str, BASE)) + "\n")
        self.slow = write(self.dir, "slow.txt", "\n".join(map(str, SLOW)) + "\n")
        self.fast = write(self.dir, "fast.txt", "\n".join(map(str, FAST)) + "\n")
        self.same = write(self.dir, "same.txt", "\n".join(map(str, SAME)) + "\n")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_slowdown_exits_one(self) -> None:
        code, out, _ = run_cli(str(self.base), str(self.slow), "--iterations", "500")
        self.assertEqual(code, 1)
        self.assertIn("verdict: slower", out)

    def test_speedup_exits_zero(self) -> None:
        code, out, _ = run_cli(str(self.base), str(self.fast), "--iterations", "500")
        self.assertEqual(code, 0)
        self.assertIn("verdict: faster", out)

    def test_no_difference_exits_zero(self) -> None:
        code, out, _ = run_cli(str(self.base), str(self.same), "--iterations", "500")
        self.assertEqual(code, 0)
        self.assertIn("no detectable difference", out)

    def test_json_output_is_parseable_and_carries_percentile_method(self) -> None:
        code, out, _ = run_cli(str(self.base), str(self.slow), "--json", "--iterations", "500")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(data["verdict"], "slower")
        self.assertIn("Hyndman and Fan type 7", data["percentile_method"])
        self.assertEqual(data["baseline"]["n"], 8)

    def test_too_few_samples_exits_two(self) -> None:
        short = write(self.dir, "short.txt", "1\n2\n3\n")
        code, _, err = run_cli(str(short), str(self.slow))
        self.assertEqual(code, 2)
        self.assertIn("at least 5", err)

    def test_non_numeric_input_exits_two(self) -> None:
        bad = write(self.dir, "bad.txt", "1\n2\nfast\n4\n5\n6\n")
        code, _, _ = run_cli(str(self.base), str(bad))
        self.assertEqual(code, 2)

    def test_missing_file_exits_two(self) -> None:
        code, _, err = run_cli(str(self.dir / "nope.txt"), str(self.slow))
        self.assertEqual(code, 2)
        self.assertIn("not found", err)

    def test_too_few_iterations_exits_two(self) -> None:
        code, _, _ = run_cli(str(self.base), str(self.slow), "--iterations", "10")
        self.assertEqual(code, 2)

    def test_negative_min_effect_exits_two(self) -> None:
        code, _, _ = run_cli(str(self.base), str(self.slow), "--min-effect", "-0.1")
        self.assertEqual(code, 2)

    def test_both_direction_flags_exit_two(self) -> None:
        code, _, _ = run_cli(str(self.base), str(self.slow), "--lower-is-better", "--higher-is-better")
        self.assertEqual(code, 2)

    def test_help_exits_zero(self) -> None:
        code, out, _ = run_cli("--help")
        self.assertEqual(code, 0)
        self.assertIn("--min-effect", out)

    def test_script_writes_nothing(self) -> None:
        before = sorted(p.name for p in self.dir.iterdir())
        run_cli(str(self.base), str(self.slow), "--iterations", "300")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before)


if __name__ == "__main__":
    unittest.main()
