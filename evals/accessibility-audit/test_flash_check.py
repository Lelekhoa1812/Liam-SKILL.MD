"""Tests for skills/accessibility-audit/scripts/flash_check.py.

The analysis is tested on plain lists of luminance values, so no ffmpeg is
needed. One integration test decodes a generated clip and is skipped when
ffmpeg is not installed.

Run from the repository root:
    python3 -m unittest discover -s evals/accessibility-audit -t evals/accessibility-audit
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "accessibility-audit" / "scripts" / "flash_check.py"

_spec = importlib.util.spec_from_file_location("flash_check", SCRIPT)
flash_check = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = flash_check
assert _spec.loader is not None
_spec.loader.exec_module(flash_check)


def square_wave(low: float, high: float, frames_per_half: int, halves: int, lead: int = 0) -> list[float]:
    """`lead` frames at `low`, then `halves` alternating blocks of high and low."""
    values = [low] * lead
    for half in range(halves):
        values += [high if half % 2 == 0 else low] * frames_per_half
    return values


def run_main(*args: object) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = flash_check.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class Luminance(unittest.TestCase):
    def test_black_and_white_frames(self) -> None:
        self.assertAlmostEqual(flash_check.frame_luminance(bytes([0, 0, 0] * 4)), 0.0)
        self.assertAlmostEqual(flash_check.frame_luminance(bytes([255, 255, 255] * 4)), 1.0)

    def test_srgb_linearisation_and_weights(self) -> None:
        # Pure green carries the 0.7152 weight; mid grey 128 is about 0.2158 linear.
        self.assertAlmostEqual(flash_check.frame_luminance(bytes([0, 255, 0])), 0.7152, places=4)
        self.assertAlmostEqual(flash_check.frame_luminance(bytes([128, 128, 128])), 0.2158, places=3)

    def test_empty_frame(self) -> None:
        self.assertEqual(flash_check.frame_luminance(b""), 0.0)


class Transitions(unittest.TestCase):
    def test_square_wave_gives_one_transition_per_edge(self) -> None:
        values = square_wave(0.05, 0.9, 3, 6, lead=3)
        found = flash_check.transitions(values)
        self.assertEqual([t["direction"] for t in found], ["up", "down"] * 3)

    def test_change_below_ten_percent_is_ignored(self) -> None:
        values = square_wave(0.30, 0.39, 2, 40, lead=2)
        self.assertEqual(flash_check.transitions(values), [])

    def test_exactly_ten_percent_counts(self) -> None:
        values = square_wave(0.30, 0.40, 2, 4, lead=2)
        self.assertEqual(len(flash_check.transitions(values)), 4)

    def test_darker_frame_at_or_above_point_eight_is_not_a_flash(self) -> None:
        values = square_wave(0.80, 1.0, 2, 40, lead=2)
        self.assertEqual(flash_check.transitions(values), [])
        values = square_wave(0.79, 1.0, 2, 4, lead=2)
        self.assertEqual(len(flash_check.transitions(values)), 4)

    def test_slow_ramp_is_one_transition(self) -> None:
        ramp = [i / 100 for i in range(101)]
        found = flash_check.transitions(ramp)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["frame"], 100)

    def test_small_noise_on_a_plateau_does_not_add_transitions(self) -> None:
        values = [0.1, 0.12, 0.09, 0.11] * 5 + [0.9, 0.88, 0.91, 0.89] * 5
        self.assertEqual(len(flash_check.transitions(values)), 1)


class Analyse(unittest.TestCase):
    def test_four_flashes_in_one_second_fails(self) -> None:
        # 30 fps; a full light-dark cycle every 6 frames = 5 flashes per second.
        values = square_wave(0.02, 0.95, 3, 20, lead=3)
        result = flash_check.analyse(values, 30)
        self.assertTrue(result["exceeds_general_flash_threshold"])
        self.assertGreater(result["max_flashes_in_one_second"], 3)
        self.assertTrue(result["failing_window_starts_seconds"])

    def test_three_flashes_in_one_second_passes(self) -> None:
        # One cycle every 10 frames at 30 fps = 3 flashes per second.
        values = square_wave(0.02, 0.95, 5, 40, lead=5)
        result = flash_check.analyse(values, 30)
        self.assertEqual(result["max_flashes_in_one_second"], 3)
        self.assertFalse(result["exceeds_general_flash_threshold"])

    def test_burst_of_four_flashes_inside_otherwise_calm_clip_fails(self) -> None:
        calm = [0.2] * 60
        burst = square_wave(0.2, 0.9, 2, 8)  # 4 flashes in 16 frames
        result = flash_check.analyse(calm + burst + calm, 30)
        self.assertEqual(result["max_flashes_in_one_second"], 4)
        self.assertTrue(result["exceeds_general_flash_threshold"])
        self.assertAlmostEqual(result["worst_window_start_seconds"], 2.0, places=2)

    def test_same_flashes_spread_over_more_than_a_second_pass(self) -> None:
        # Four flashes, but each cycle takes 16 frames at 30 fps: at most 2 in any second.
        values = square_wave(0.2, 0.9, 8, 8, lead=8)
        result = flash_check.analyse(values, 30)
        self.assertLessEqual(result["max_flashes_in_one_second"], 2)
        self.assertFalse(result["exceeds_general_flash_threshold"])

    def test_bright_flicker_above_point_eight_passes(self) -> None:
        values = square_wave(0.85, 1.0, 1, 120, lead=1)
        result = flash_check.analyse(values, 30)
        self.assertEqual(result["max_flashes_in_one_second"], 0)

    def test_window_scales_with_fps(self) -> None:
        values = square_wave(0.02, 0.95, 3, 8, lead=3)  # 4 flashes over 24 frames
        self.assertTrue(flash_check.analyse(values, 30)["exceeds_general_flash_threshold"])
        self.assertFalse(flash_check.analyse(values, 10)["exceeds_general_flash_threshold"])

    def test_result_states_what_is_not_checked(self) -> None:
        result = flash_check.analyse([0.1, 0.1], 30)
        self.assertIs(result["red_flash_checked"], False)
        self.assertIn("whole-frame", result["method"])

    def test_count_flashes_pairs_opposites_only(self) -> None:
        window = [{"direction": d} for d in ["up", "up", "down", "down", "up"]]
        self.assertEqual(flash_check.count_flashes(window), 2)

    def test_bad_fps(self) -> None:
        with self.assertRaises(ValueError):
            flash_check.analyse([0.1], 0)


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="flash-check-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_values(self, values: object) -> Path:
        path = self.tmp / "lum.json"
        path.write_text(json.dumps(values), encoding="utf-8")
        return path

    def test_luminance_file_fail_exits_one(self) -> None:
        path = self.write_values(square_wave(0.02, 0.95, 3, 20, lead=3))
        code, out, _ = run_main("--luminance", path, "--fps", "30")
        self.assertEqual(code, 1)
        self.assertIn("FAIL", out)
        self.assertIn("red flash", out)

    def test_luminance_file_pass_exits_zero_with_json(self) -> None:
        path = self.write_values({"luminance": [0.3] * 90})
        code, out, _ = run_main("--luminance", path, "--fps", "30", "--json")
        self.assertEqual(code, 0)
        self.assertFalse(json.loads(out)["exceeds_general_flash_threshold"])

    def test_bad_luminance_values_exit_two(self) -> None:
        for bad in (["a", "b"], [0.1, 1.7], {"values": [0.1]}):
            with self.subTest(bad=bad):
                code, _, err = run_main("--luminance", self.write_values(bad))
                self.assertEqual(code, 2)
                self.assertIn("flash_check:", err)

    def test_needs_exactly_one_input(self) -> None:
        self.assertEqual(run_main()[0], 2)
        path = self.write_values([0.1])
        self.assertEqual(run_main(self.tmp / "clip.mp4", "--luminance", path)[0], 2)

    def test_non_positive_fps_exits_two(self) -> None:
        self.assertEqual(run_main("--luminance", self.write_values([0.1, 0.2]), "--fps", "0")[0], 2)

    def test_missing_video_exits_two(self) -> None:
        code, _, err = run_main(self.tmp / "absent.mp4")
        self.assertEqual(code, 2)
        self.assertIn("no such file", err)

    def test_missing_ffmpeg_exits_two_with_manual_fallback(self) -> None:
        video = self.tmp / "clip.mp4"
        video.write_bytes(b"not really a video")
        with mock.patch.object(flash_check.shutil, "which", return_value=None):
            code, _, err = run_main(video)
        self.assertEqual(code, 2)
        self.assertIn("ffmpeg is not installed", err)
        self.assertIn("Manual fallback", err)
        self.assertIn("red flash", err)

    def test_help_exits_zero(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--luminance", result.stdout)


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg not installed")
class WithFfmpeg(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="flash-check-video-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_clip(self, name: str, luma_expr: str) -> Path:
        path = self.tmp / name
        subprocess.run(
            ["ffmpeg", "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=c=black:s=64x36:r=30:d=2",
             "-vf", f"format=yuv444p,geq=lum='{luma_expr}':cb=128:cr=128", "-pix_fmt", "yuv444p",
             "-c:v", "ffv1", str(path)],
            check=True, capture_output=True)
        return path

    def test_strobing_clip_fails(self) -> None:
        clip = self.make_clip("strobe.mkv", "if(lt(mod(N,6),3),235,16)")
        code, out, _ = run_main(clip, "--fps", "30", "--json")
        self.assertEqual(code, 1, out)
        self.assertGreaterEqual(json.loads(out)["max_flashes_in_one_second"], 4)

    def test_steady_clip_passes(self) -> None:
        clip = self.make_clip("steady.mkv", "120")
        code, out, _ = run_main(clip, "--fps", "30")
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
