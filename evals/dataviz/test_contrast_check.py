"""Tests for skills/dataviz/scripts/contrast_check.py: ratio maths and the printed verdict.

Run from the repository root: python3 -m unittest discover -s evals/dataviz -v
"""

import contextlib
import importlib.util
import sys
import io
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("contrast_check", ROOT / "skills" / "dataviz" / "scripts" / "contrast_check.py")
cc = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = cc
spec.loader.exec_module(cc)

WHITE = (255, 255, 255)


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        code = cc.main(list(args))
    return code, out.getvalue()


class LargeText(unittest.TestCase):
    def test_large_text_uses_the_three_to_one_threshold(self):
        # #949494 on white is about 3.03:1: enough for large text, not for normal text.
        self.assertEqual(run("--large", "#949494")[0], 0)
        self.assertEqual(run("--text", "#949494")[0], 1)

    def test_large_text_still_fails_below_three(self):
        code, out = run("--large", "#AAAAAA")
        self.assertEqual(code, 1)
        self.assertIn("(large text)", out)

    def test_large_cannot_be_combined_with_text_or_min(self):
        for extra in ("--text", "--min=2"):
            with self.assertRaises(SystemExit):
                run("--large", extra, "#000000")


class DisplayRatio(unittest.TestCase):
    def test_below_threshold_is_truncated_not_rounded_up(self):
        self.assertEqual(cc.display_ratio(2.99984, 3.0), "2.99")

    def test_exact_threshold_shows_threshold(self):
        self.assertEqual(cc.display_ratio(3.0, 3.0), "3.00")

    def test_just_below_4_5_is_not_shown_as_4_5(self):
        self.assertEqual(cc.display_ratio(4.4999, 4.5), "4.49")

    def test_more_places_when_two_would_contradict_the_verdict(self):
        # 3.0051 passes 3.005, but two places would show 3.00, which is below it.
        self.assertEqual(cc.display_ratio(3.0051, 3.005), "3.005")

    def test_displayed_side_always_agrees_with_verdict(self):
        threshold = 3.0
        for i in range(29_900, 30_100):
            ratio = i / 10_000
            shown = float(cc.display_ratio(ratio, threshold))
            with self.subTest(ratio=ratio):
                self.assertEqual(shown >= threshold, ratio >= threshold)
                self.assertLessEqual(shown, ratio + 1e-12)


class Verdicts(unittest.TestCase):
    def test_52a390_prints_299_and_fails_three_to_one(self):
        code, out = run("#52A390")
        self.assertEqual(code, 1)
        self.assertIn("2.99:1  FAIL", out)
        self.assertNotIn("3.00", out)

    def test_767676_passes_text_threshold(self):
        code, out = run("--text", "#767676")
        self.assertEqual(code, 0)
        self.assertIn("PASS", out)

    def test_custom_minimum_is_compared_unrounded(self):
        code, out = run("--min", "3.0", "#52A390")
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)

    def test_bad_hex_exits_2(self):
        code, _ = run("#GGGGGG")
        self.assertEqual(code, 2)

    def test_self_test_passes(self):
        code, out = run("--self-test")
        self.assertEqual(code, 0)
        self.assertIn("self-test passed", out)


class Ratio(unittest.TestCase):
    def test_black_on_white_is_21(self):
        self.assertAlmostEqual(cc.contrast_ratio((0, 0, 0), WHITE), 21.0, places=6)


if __name__ == "__main__":
    unittest.main()
