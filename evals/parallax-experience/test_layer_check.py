"""Tests for skills/parallax-experience/scripts/layer_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/parallax-experience -t evals/parallax-experience
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import png_tools as pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "parallax-experience" / "scripts" / "layer_check.py"


def load():
    spec = importlib.util.spec_from_file_location("layer_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["layer_check"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


lc = load()


def good_foreground(x: int, y: int):
    inside = 10 <= x < 50 and 10 <= y < 50
    return (190, 60, 40, 255) if inside else (0, 0, 0, 0)


def opaque(x: int, y: int):
    return (20, 40, 120, 255)


class Args:
    max_mp = 4.0
    max_kb = 200.0
    max_total_kb = 1000.0
    max_total_mib = 96.0
    alpha_min = 16
    max_analyse_mp = 12.0
    aspect = None
    plate_registers = False
    opaque: list = []


class Cli(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def put(self, name: str, data: bytes) -> Path:
        path = self.dir / name
        path.write_bytes(data)
        return path

    def run_check(self, *extra: str, target=None) -> tuple[int, dict]:
        result = subprocess.run([sys.executable, str(SCRIPT), str(target or self.dir), "--json", *extra],
                                capture_output=True, text=True)
        if result.returncode == 2:
            return 2, {}
        return result.returncode, json.loads(result.stdout)

    def rules(self, report: dict, severity: str | None = None) -> set[str]:
        return {f["rule"] for f in report["findings"] if severity is None or f["severity"] == severity}


class LayerChecks(Cli):
    def test_clean_set_passes(self) -> None:
        self.put("bg-sky.png", pt.make_png(64, 64, opaque))
        self.put("boat.png", pt.make_png(64, 64, good_foreground))
        code, report = self.run_check()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["findings"], [])

    def test_every_row_filter_decodes_the_same_alpha(self) -> None:
        for kind in (0, 1, 2, 3, 4, 5):
            data = pt.make_png(64, 64, good_foreground, filter_type=kind)
            info = lc.image_info(data)
            stats = lc.analyse_png(data, info, 16)
            self.assertEqual(stats["bbox"], [10, 10, 49, 49], kind)
            self.assertAlmostEqual(stats["opaque_fraction"], 40 * 40 / 4096, places=3)

    def test_opaque_rgb_has_no_alpha_channel(self) -> None:
        self.put("boat.png", pt.make_png(32, 32, lambda x, y: (200, 10, 10), colour_type=2))
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("LC010", self.rules(report, "error"))

    def test_jpeg_cannot_be_see_through(self) -> None:
        self.put("boat.jpg", pt.make_jpeg(640, 360))
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("LC010", self.rules(report, "error"))

    def test_alpha_channel_that_is_all_opaque(self) -> None:
        self.put("boat.png", pt.make_png(32, 32, opaque))
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("LC011", self.rules(report, "error"))

    def test_empty_layer(self) -> None:
        self.put("boat.png", pt.make_png(32, 32, lambda x, y: (0, 0, 0, 0)))
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("LC012", self.rules(report, "error"))

    def test_layer_that_fills_the_canvas(self) -> None:
        def mostly_opaque(x, y):
            return (10, 10, 10, 200) if (x + y) % 2 else (10, 10, 10, 255)
        self.put("boat.png", pt.make_png(32, 32, mostly_opaque))
        _code, report = self.run_check()
        self.assertIn("LC017", self.rules(report, "warning"))

    def test_trace_alpha(self) -> None:
        def traced(x, y):
            if 10 <= x < 50 and 10 <= y < 50:
                return (190, 60, 40, 255)
            return (0, 0, 0, 3) if (x + y) % 5 == 0 else (0, 0, 0, 0)
        self.put("boat.png", pt.make_png(64, 64, traced))
        _code, report = self.run_check()
        self.assertIn("LC013", self.rules(report, "warning"))

    def test_checkerboard_painted_under_transparency(self) -> None:
        def pattern(x, y):
            if 20 <= x < 44 and 20 <= y < 44:
                return (190, 60, 40, 255)
            light = ((x // 4) + (y // 4)) % 2 == 0
            return (255, 255, 255, 0) if light else (204, 204, 204, 0)
        self.put("boat.png", pt.make_png(64, 64, pattern))
        _code, report = self.run_check()
        self.assertIn("LC014", self.rules(report, "warning"))

    def test_clean_transparent_black_is_not_a_checkerboard(self) -> None:
        self.put("boat.png", pt.make_png(64, 64, good_foreground))
        _code, report = self.run_check()
        self.assertNotIn("LC014", self.rules(report))

    def test_green_fringe(self) -> None:
        def fringe(x, y):
            if 20 <= x < 44 and 20 <= y < 44:
                edge = x in (20, 43) or y in (20, 43)
                return (0, 255, 0, 120) if edge else (190, 60, 40, 255)
            return (0, 0, 0, 0)
        self.put("boat.png", pt.make_png(64, 64, fringe))
        _code, report = self.run_check()
        self.assertIn("LC015", self.rules(report, "warning"))

    def test_white_fringe(self) -> None:
        def halo(x, y):
            if 20 <= x < 44 and 20 <= y < 44:
                edge = x in (20, 43) or y in (20, 43)
                return (255, 255, 255, 120) if edge else (30, 30, 30, 255)
            return (0, 0, 0, 0)
        self.put("boat.png", pt.make_png(64, 64, halo))
        _code, report = self.run_check()
        self.assertIn("LC016", self.rules(report, "warning"))

    def test_palette_png_with_transparency_is_analysed(self) -> None:
        palette = [(0, 0, 0), (200, 40, 40)]
        data = pt.make_png(32, 32, lambda x, y: (1,) if 8 <= x < 24 and 8 <= y < 24 else (0,), colour_type=3,
                           palette=palette, trns=bytes([0, 255]))
        self.put("boat.png", data)
        code, report = self.run_check()
        self.assertEqual(code, 0, report)
        self.assertEqual(report["layers"][0]["alpha"]["bbox"], [8, 8, 23, 23])

    def test_grey_alpha_and_16_bit(self) -> None:
        grey = pt.make_png(32, 32, lambda x, y: (128, 255) if 4 <= x < 20 else (0, 0), colour_type=4)
        deep = pt.make_png(32, 32, lambda x, y: (40000, 100, 100, 65535) if 4 <= x < 20 else (0, 0, 0, 0), depth=16)
        for data in (grey, deep):
            stats = lc.analyse_png(data, lc.image_info(data), 16)
            self.assertEqual(stats["bbox"][0], 4)
            self.assertEqual(stats["bbox"][2], 19)

    def test_interlaced_png_is_incomplete_not_pass(self) -> None:
        self.put("boat.png", pt.make_png(16, 16, good_foreground, interlace=1))
        code, report = self.run_check()
        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(self.run_check("--strict")[0], 1)

    def test_oversized_png_is_incomplete(self) -> None:
        self.put("boat.png", pt.make_png(64, 64, good_foreground))
        _code, report = self.run_check("--max-analyse-mp", "0.001")
        self.assertEqual(report["status"], "incomplete")

    def test_corrupt_and_foreign_files(self) -> None:
        good = pt.make_png(32, 32, good_foreground)
        self.put("cut.png", good[:60])
        self.put("text.png", b"this is not an image at all, just words")
        code, report = self.run_check()
        self.assertEqual(code, 1)
        self.assertEqual(sum(1 for f in report["findings"] if f["rule"] == "LC001"), 2)

    def test_layers_must_share_a_canvas(self) -> None:
        self.put("a.png", pt.make_png(64, 64, good_foreground))
        self.put("b.png", pt.make_png(32, 32, lambda x, y: (200, 0, 0, 255) if x < 16 else (0, 0, 0, 0)))
        _code, report = self.run_check()
        self.assertIn("LC020", self.rules(report, "error"))

    def test_plate_may_have_its_own_size(self) -> None:
        self.put("bg.png", pt.make_png(96, 64, opaque))
        self.put("boat.png", pt.make_png(64, 64, good_foreground))
        code, report = self.run_check()
        self.assertEqual(code, 0, report)
        self.assertIn("LC020", self.rules(self.run_check("--plate-registers")[1], "error"))

    def test_aspect_ratio(self) -> None:
        self.put("boat.png", pt.make_png(64, 64, good_foreground))
        _code, report = self.run_check("--aspect", "16:9")
        self.assertIn("LC021", self.rules(report, "warning"))
        self.assertNotIn("LC021", self.rules(self.run_check("--aspect", "1:1")[1]))

    def test_size_budgets(self) -> None:
        self.put("boat.png", pt.make_png(64, 64, good_foreground))
        _code, report = self.run_check("--max-mp", "0.001", "--max-kb", "0.01", "--max-total-kb", "0.01", "--max-total-mib", "0.001")
        self.assertEqual({"LC030", "LC031", "LC032", "LC033"} - self.rules(report, "warning"), set())

    def test_opaque_flag_marks_a_layer_as_a_plate(self) -> None:
        self.put("water.png", pt.make_png(32, 32, opaque))
        self.assertEqual(self.run_check()[0], 1)
        self.assertEqual(self.run_check("--opaque", "water")[0], 0)

    def test_other_formats(self) -> None:
        self.put("a.webp", pt.make_webp(640, 360, alpha=True))
        self.put("b.webp", pt.make_webp(640, 360, alpha=False))
        self.put("c.avif", pt.make_avif(640, 360))
        self.put("d.gif", pt.make_gif(640, 360))
        _code, report = self.run_check()
        by_name = {Path(layer["file"]).name: layer for layer in report["layers"]}
        self.assertEqual((by_name["a.webp"]["width"], by_name["a.webp"]["height"]), (640, 360))
        self.assertEqual(by_name["a.webp"]["status"], "incomplete")
        self.assertEqual(by_name["b.webp"]["status"], "fail")
        self.assertEqual(by_name["c.avif"]["status"], "incomplete")
        self.assertEqual(by_name["d.gif"]["format"], "gif")


class Manifest(Cli):
    def entry(self, **over) -> dict:
        base = {"file": "boat.png", "role": "foreground", "model": "image-model-x", "date": "2026-12-12",
                "prompt": "a fishing boat on a transparent background", "licence": "commercial use allowed",
                "terms_version": "2026-03", "provenance": "invisible watermark kept", "cost": "0.05"}
        base.update(over)
        return base

    def write_manifest(self, *entries: dict) -> Path:
        path = self.dir / "assets.json"
        path.write_text(json.dumps({"layers": list(entries)}), encoding="utf-8")
        return path

    def check(self, *entries: dict):
        manifest = self.write_manifest(*entries)
        layers = self.dir / "layers"
        layers.mkdir(exist_ok=True)
        (layers / "boat.png").write_bytes(pt.make_png(64, 64, good_foreground))
        return self.run_check("--manifest", str(manifest), target=layers)

    def test_complete_manifest_is_clean(self) -> None:
        code, report = self.check(self.entry())
        self.assertEqual(code, 0, report)
        self.assertEqual(report["findings"], [])

    def test_missing_fields(self) -> None:
        _code, report = self.check(self.entry(prompt="", cost=""))
        message = next(f["message"] for f in report["findings"] if f["rule"] == "LC042")
        self.assertIn("prompt", message)
        self.assertIn("cost", message)

    def test_layer_with_no_entry_and_entry_with_no_layer(self) -> None:
        _code, report = self.check(self.entry(file="ghost.png"))
        self.assertEqual({"LC041", "LC045"} - self.rules(report, "warning"), set())

    def test_non_commercial_licence(self) -> None:
        _code, report = self.check(self.entry(licence="CC BY-NC 4.0"))
        self.assertIn("LC043", self.rules(report, "warning"))

    def test_removed_watermark_is_an_error(self) -> None:
        code, report = self.check(self.entry(provenance="watermark removed with an eraser tool"))
        self.assertEqual(code, 1)
        self.assertIn("LC044", self.rules(report, "error"))

    def test_kept_watermark_wording_is_fine(self) -> None:
        _code, report = self.check(self.entry(provenance="watermark not removed; content credentials kept"))
        self.assertNotIn("LC044", self.rules(report))

    def test_manifest_as_a_bare_list_and_unreadable_manifest(self) -> None:
        path = self.dir / "list.json"
        path.write_text(json.dumps([self.entry()]), encoding="utf-8")
        self.assertEqual(lc.load_manifest(path)["boat.png"]["model"], "image-model-x")
        layers = self.dir / "layers"
        layers.mkdir()
        (layers / "boat.png").write_bytes(pt.make_png(64, 64, good_foreground))
        bad = self.dir / "bad.json"
        bad.write_text("{nope", encoding="utf-8")
        self.assertEqual(self.run_check("--manifest", str(bad), target=layers)[0], 2)


class Usage(Cli):
    def test_missing_path_and_empty_folder(self) -> None:
        self.assertEqual(self.run_check(target=self.dir / "nope")[0], 2)
        self.assertEqual(self.run_check()[0], 2)

    def test_bad_alpha_min(self) -> None:
        self.put("a.png", pt.make_png(64, 64, good_foreground))
        self.assertEqual(self.run_check("--alpha-min", "0")[0], 2)

    def test_text_output(self) -> None:
        self.put("a.png", pt.make_png(64, 64, good_foreground))
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.dir)], capture_output=True, text=True)
        self.assertIn("1 layer(s): pass", result.stdout)


if __name__ == "__main__":
    unittest.main()


class FrameRoles(Cli):
    """Opaque sequence frames are declared with role 'frame' and must not be flagged for lacking alpha (LC010)."""

    def opaque_png(self) -> bytes:
        return pt.make_png(32, 32, lambda x, y: (200, 100, 50), colour_type=2)

    def check_role(self, role: str):
        layers = self.dir / "layers"
        layers.mkdir(exist_ok=True)
        (layers / "frame-01.png").write_bytes(self.opaque_png())
        manifest = self.dir / "assets.json"
        manifest.write_text(json.dumps({"layers": [{"file": "frame-01.png", "role": role}]}), encoding="utf-8")
        return self.run_check("--manifest", str(manifest), target=layers)

    def test_opaque_frame_role_is_not_a_see_through_layer(self) -> None:
        code, report = self.check_role("frame")
        self.assertNotIn("LC010", self.rules(report, "error"))

    def test_foreground_role_still_needs_alpha(self) -> None:
        code, report = self.check_role("foreground")
        self.assertIn("LC010", self.rules(report, "error"))
