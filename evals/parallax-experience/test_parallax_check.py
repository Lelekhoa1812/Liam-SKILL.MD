"""Tests for skills/parallax-experience/scripts/parallax_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/parallax-experience -t evals/parallax-experience
"""
from __future__ import annotations

import importlib.util
import json
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import png_tools as pt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "parallax-experience" / "scripts"
SCRIPT = SCRIPTS / "parallax_check.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("parallax_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["parallax_check"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


pc = load()

REDUCED = "@media (prefers-reduced-motion: reduce) { * { animation: none !important; } }\n"


class Pages(unittest.TestCase):
    def scan(self, files: dict[str, str | bytes], **kw) -> list[dict]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, content in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                if isinstance(content, bytes):
                    path.write_bytes(content)
                else:
                    path.write_text(content, encoding="utf-8")
            result = pc.scan_paths([str(root)], **kw)
        return result["findings"]

    def rules(self, files, severity: str | None = None, **kw) -> set[str]:
        return {f["rule"] for f in self.scan(files, **kw) if severity is None or f["severity"] == severity}

    def messages(self, files, rule: str) -> list[str]:
        return [f["message"] for f in self.scan(files) if f["rule"] == rule]


class Fixtures(Pages):
    def test_clean_fixture_has_no_findings(self) -> None:
        result = pc.scan_paths([str(FIXTURES / "clean")])
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["files"], 3)

    def test_flawed_fixture_trips_the_expected_rules(self) -> None:
        found = {f["rule"] for f in pc.scan_paths([str(FIXTURES / "flawed")])["findings"]}
        expected = {"PX001", "PX002", "PX003", "PX004", "PX005", "PX006", "PX007", "PX008", "PX009", "PX010",
                    "PX011", "PX012", "PX013", "PX014", "PX015"}
        self.assertEqual(expected - found, set())

    def test_every_finding_has_a_basis_and_a_location(self) -> None:
        for f in pc.scan_paths([str(FIXTURES / "flawed")])["findings"]:
            self.assertIn(f["basis"], {"S", "P", "J"})
            self.assertGreaterEqual(f["line"], 1)


class Motion(Pages):
    def test_keyframes_animating_layout_properties(self) -> None:
        css = "@keyframes a { from { top: 0; } to { top: 9px; } }\n.x { animation: a 1s; }\n" + REDUCED
        self.assertIn("PX001", self.rules({"a.css": css}, "warning"))
        scroll = css.replace(".x { animation: a 1s; }", ".x { animation: a linear both; animation-timeline: scroll(); }")
        self.assertIn("PX001", self.rules({"a.css": scroll}, "error"))

    def test_transform_and_opacity_are_fine(self) -> None:
        css = "@keyframes a { from { transform: translateY(0); opacity: 0; } to { transform: translateY(9px); opacity: 1; } }\n" + REDUCED
        self.assertNotIn("PX001", self.rules({"a.css": css}))

    def test_filter_in_keyframes_is_a_soft_warning(self) -> None:
        css = "@keyframes a { from { filter: blur(0); } to { filter: blur(8px); } }\n" + REDUCED
        self.assertIn("PX001", self.rules({"a.css": css}, "warning"))

    def test_motion_without_any_reduced_motion_handling(self) -> None:
        css = "@keyframes a { from { opacity: 0; } to { opacity: 1; } }\n"
        self.assertIn("PX002", self.rules({"a.css": css}, "error"))
        self.assertNotIn("PX002", self.rules({"a.css": css + REDUCED}))

    def test_no_motion_means_no_reduced_motion_requirement(self) -> None:
        self.assertNotIn("PX002", self.rules({"a.css": "body { margin: 0; }"}))

    def test_script_motion_must_check_matchmedia(self) -> None:
        css = REDUCED
        js = "window.addEventListener('scroll', () => requestAnimationFrame(() => { el.style.transform = 'x'; }));"
        self.assertIn("PX002", self.rules({"a.css": css, "a.js": js}, "warning"))
        checked = "const q = window.matchMedia('(prefers-reduced-motion: reduce)');\n" + js
        self.assertNotIn("PX002", self.rules({"a.css": css, "a.js": checked}))

    def test_timeline_rules_outside_no_preference_need_a_reduce_override(self) -> None:
        gated = "@supports ((animation-timeline: view()) and (animation-range: cover)) { .a { animation: k linear both; animation-timeline: view(); animation-range: cover; } }\n"
        css = gated + "@keyframes k { from { opacity: 0; } to { opacity: 1; } }\n/* prefers-reduced-motion mentioned */\n"
        found = self.messages({"a.css": css}, "PX002")
        self.assertTrue(any("no-preference" in m for m in found))
        self.assertEqual(self.messages({"a.css": css + "@media (prefers-reduced-motion: reduce) { .a { animation: none; } }"}, "PX002"), [])


class Timelines(Pages):
    BODY = ".a { animation: k linear both; animation-timeline: view(); animation-range: cover; }"
    KF = "@keyframes k { from { opacity: 0; } to { opacity: 1; } }\n"
    NP = "@media (prefers-reduced-motion: no-preference) { %s }\n"

    def css(self, inner: str) -> str:
        return self.KF + self.NP % inner

    def test_unsupported_browsers_need_a_gate(self) -> None:
        self.assertIn("PX003", self.rules({"a.css": self.css(self.BODY)}, "warning"))

    def test_gate_must_test_the_pair(self) -> None:
        half = "@supports (animation-timeline: view()) { %s }" % self.BODY
        self.assertTrue(any("pair" in m for m in self.messages({"a.css": self.css(half)}, "PX003")))
        full = "@supports ((animation-timeline: view()) and (animation-range: cover)) { %s }" % self.BODY
        self.assertEqual(self.messages({"a.css": self.css(full)}, "PX003"), [])

    def test_timeline_before_the_shorthand_is_reset(self) -> None:
        wrong = "@supports ((animation-timeline: view()) and (animation-range: cover)) { .a { animation-timeline: view(); animation: k linear both; } }"
        self.assertIn("PX003", self.rules({"a.css": self.css(wrong)}, "error"))

    def test_timeline_inside_the_shorthand_is_unsupported(self) -> None:
        css = self.css("@supports ((animation-timeline: view()) and (animation-range: cover)) { .a { animation: k linear 1ms both view(); } }")
        self.assertTrue(any("shorthand" in m for m in self.messages({"a.css": css}, "PX003")))

    def test_timeline_scope_all(self) -> None:
        css = self.css("@supports ((animation-timeline: view()) and (animation-range: cover)) { .a { timeline-scope: all; } }")
        self.assertTrue(any("timeline-scope" in m for m in self.messages({"a.css": css}, "PX003")))


class TakingTheScroll(Pages):
    def test_wheel_listener_calling_preventdefault(self) -> None:
        js = "addEventListener('wheel', e => { e.preventDefault(); }, { passive: false });"
        self.assertIn("PX004", self.rules({"a.js": js}, "error"))

    def test_touchmove_and_named_handlers(self) -> None:
        js = "function lock(e) { e.preventDefault(); }\ndocument.addEventListener('touchmove', lock);"
        self.assertIn("PX004", self.rules({"a.js": js}, "error"))

    def test_passive_false_without_preventdefault_is_a_warning(self) -> None:
        js = "addEventListener('touchmove', () => {}, { passive: false });"
        found = self.scan({"a.js": js})
        self.assertEqual([f["severity"] for f in found if f["rule"] == "PX004"], ["warning"])

    def test_passive_listener_is_fine(self) -> None:
        js = "addEventListener('wheel', () => { count++; }, { passive: true });"
        self.assertNotIn("PX004", self.rules({"a.js": js}))

    def test_moving_the_scroll_position_from_a_handler(self) -> None:
        js = "addEventListener('scroll', () => { window.scrollTo(0, 0); });"
        self.assertIn("PX004", self.rules({"a.js": js}, "error"))

    def test_jquery_style_listener(self) -> None:
        js = "$(window).on('wheel', function (e) { e.preventDefault(); });"
        self.assertIn("PX004", self.rules({"a.js": js}, "error"))

    def test_virtual_scroll_library_and_lenis_note(self) -> None:
        self.assertIn("PX004", self.rules({"a.js": "import Scrollbar from 'smooth-scrollbar';"}, "warning"))
        self.assertIn("PX004", self.rules({"a.js": "const lenis = new Lenis();"}, "info"))

    def test_smooth_scroll_only_inside_no_preference(self) -> None:
        self.assertIn("PX004", self.rules({"a.css": "html { scroll-behavior: smooth; }"}, "warning"))
        safe = "@media (prefers-reduced-motion: no-preference) { html { scroll-behavior: smooth; } }"
        self.assertNotIn("PX004", self.rules({"a.css": safe}))

    def test_overflow_hidden_on_the_page(self) -> None:
        self.assertIn("PX004", self.rules({"a.css": "body { overflow: hidden; }"}, "warning"))
        self.assertNotIn("PX004", self.rules({"a.css": ".layers { overflow: hidden; }"}))

    def test_touch_action_none(self) -> None:
        self.assertIn("PX004", self.rules({"a.css": "body { touch-action: none; }"}, "error"))


class FragilePatterns(Pages):
    def test_background_attachment_fixed_in_css_and_inline(self) -> None:
        self.assertIn("PX005", self.rules({"a.css": ".h { background-attachment: fixed; }"}))
        self.assertIn("PX005", self.rules({"a.html": '<div style="background-attachment: fixed"></div>'}))

    def test_will_change(self) -> None:
        self.assertIn("PX006", self.rules({"a.css": "* { will-change: transform; }"}, "error"))
        many = "".join(f".l{i} {{ will-change: transform; }}\n" for i in range(8))
        self.assertIn("PX006", self.rules({"a.css": many}, "warning"))
        self.assertIn("PX006", self.rules({"a.css": ".x { will-change: top; }"}, "warning"))
        self.assertNotIn("PX006", self.rules({"a.css": ".x { will-change: transform; }"}))

    def test_perspective_parallax(self) -> None:
        css = ".scene { perspective: 1px; }\n.far { transform: translateZ(-2px) scale(3); }"
        self.assertIn("PX014", self.rules({"a.css": css}, "warning"))
        self.assertNotIn("PX014", self.rules({"a.css": ".scene { perspective: 800px; }"}))

    def test_scroll_handler_reads_and_writes(self) -> None:
        bad = "window.addEventListener('scroll', function () { const r = el.getBoundingClientRect(); el.style.transform = 'y' + r.top; });"
        self.assertIn("PX010", self.rules({"a.js": bad}, "warning"))
        good = "window.addEventListener('scroll', function () { requestAnimationFrame(function () { const r = el.getBoundingClientRect(); el.style.transform = 'y' + r.top; }); });"
        self.assertNotIn("PX010", self.rules({"a.js": good}, "warning"))

    def test_layout_write_in_a_named_scroll_handler(self) -> None:
        js = "function onScroll() { box.style.top = window.scrollY + 'px'; }\nwindow.addEventListener('scroll', onScroll);"
        self.assertIn("PX001", self.rules({"a.js": js}, "error"))
        arrow = "const onScroll = () => { box.style.marginTop = '4px'; };\nwindow.addEventListener('scroll', onScroll);"
        self.assertIn("PX001", self.rules({"a.js": arrow}, "error"))


class OrderAndFocus(Pages):
    def test_visual_order_differs_from_source_order(self) -> None:
        self.assertIn("PX011", self.rules({"a.css": ".a { order: 3; }"}, "warning"))
        self.assertIn("PX011", self.rules({"a.css": ".a { flex-direction: column-reverse; }"}, "warning"))
        self.assertNotIn("PX011", self.rules({"a.css": ".a { order: 0; }"}))

    def test_positive_tabindex(self) -> None:
        self.assertIn("PX011", self.rules({"a.html": '<a href="#" tabindex="2">x</a>'}, "warning"))
        self.assertNotIn("PX011", self.rules({"a.html": '<a href="#" tabindex="0">x</a><div tabindex="-1"></div>'}))

    def test_sticky_header_needs_scroll_padding(self) -> None:
        self.assertIn("PX015", self.rules({"a.css": ".h { position: sticky; top: 0; }"}, "warning"))
        self.assertNotIn("PX015", self.rules({"a.css": ":root { scroll-padding-top: 4rem; }\n.h { position: sticky; top: 0; }"}))

    def test_autoplay_video(self) -> None:
        self.assertIn("PX013", self.rules({"a.html": "<video autoplay muted loop src=a.mp4></video>"}, "warning"))
        self.assertNotIn("PX013", self.rules({"a.html": "<video autoplay muted controls src=a.mp4></video>"}))


class Images(Pages):
    def test_alt_size_and_priority(self) -> None:
        html = '<img src="a.png"><img src="b.png" alt="" width="10" height="10" loading="lazy">'
        found = self.rules({"a.html": html})
        self.assertTrue({"PX007", "PX008"} <= found)

    def test_first_image_lazy(self) -> None:
        html = '<img src="a.png" alt="" width="1" height="1" loading="lazy">'
        self.assertIn("PX009", self.rules({"a.html": html}, "warning"))
        later = '<img src="a.png" alt="" width="1" height="1"><img src="b.png" alt="" width="1" height="1" loading="lazy">'
        self.assertNotIn("PX009", self.rules({"a.html": later}))

    def test_two_high_priority_images(self) -> None:
        html = '<img src="a.png" alt="" width="1" height="1" fetchpriority="high"><img src="b.png" alt="" width="1" height="1" fetchpriority="high">'
        self.assertIn("PX007", self.rules({"a.html": html}, "warning"))

    def test_aspect_ratio_replaces_width_and_height(self) -> None:
        html = '<img src="a.png" alt="" style="aspect-ratio: 16 / 9">'
        self.assertNotIn("PX008", self.rules({"a.html": html}))

    def test_text_image_filename(self) -> None:
        html = '<img src="art/hero-headline.png" alt="" width="1" height="1">'
        self.assertIn("PX012", self.rules({"a.html": html}, "warning"))

    def test_picture_sources_and_css_backgrounds_are_weighed(self) -> None:
        big = pt.make_png(8, 8, lambda x, y: (1, 2, 3, 255)) + b"\0" * 450_000
        files = {"a.html": '<picture><source srcset="x.png 1x"><img src="x.png" alt="" width="8" height="8"></picture>', "x.png": big}
        self.assertIn("PX020", self.rules(files, "warning"))
        css = {"a.css": ".h { background: url('x.png') center; }", "x.png": big}
        self.assertIn("PX020", self.rules(css, "warning"))

    def test_remote_and_missing_images_are_ignored(self) -> None:
        html = '<img src="https://cdn.example/a.png" alt="" width="1" height="1"><img src="gone.png" alt="" width="1" height="1">'
        self.assertEqual(self.rules({"a.html": html}), set())

    def test_total_image_weight(self) -> None:
        header = pt.make_png(8, 8, lambda x, y: (1, 2, 3, 255))
        two = {"a.html": '<img src="a.png" alt="" width="8" height="8"><img src="b.png" alt="" width="8" height="8">',
               "a.png": header + b"\0" * 900_000, "b.png": header + b"\0" * 900_000}
        self.assertIn("PX021", self.rules(two, "warning", max_image_kb=2000))
        huge = dict(two, **{"a.png": header + b"\0" * 5_200_000})
        self.assertIn("PX021", self.rules(huge, "error", max_image_kb=9000))

    def test_decoded_size(self) -> None:
        ihdr = pt.chunk(b"IHDR", struct.pack(">IIBBBBB", 3000, 2000, 8, 6, 0, 0, 0))
        data = b"\x89PNG\r\n\x1a\n" + ihdr + b"\0" * 100
        files = {"a.html": '<img src="a.png" alt="" width="3000" height="2000">', "a.png": data}
        self.assertIn("PX022", self.rules(files, "warning"))


class ParserAndLocations(Pages):
    def test_nested_contexts_and_comments(self) -> None:
        css = "/* c */ @media (min-width: 1px) { @supports (a: b) { .x { top: 1px; /* inline; */ left: 2px } } }"
        decls, frames = pc.parse_css(css)
        self.assertEqual([d["prop"] for d in decls], ["top", "left"])
        self.assertEqual(decls[0]["ctx"][0], "@media (min-width: 1px)")
        self.assertEqual(decls[0]["selector"], ".x")

    def test_semicolons_inside_urls_and_strings(self) -> None:
        css = '.x { background: url(data:image/png;base64,AAAA); content: "a;b"; top: 0 }'
        decls, _ = pc.parse_css(css)
        self.assertEqual([d["prop"] for d in decls], ["background", "content", "top"])

    def test_line_numbers_inside_html(self) -> None:
        html = "<!doctype html>\n<html>\n<head>\n<style>\nbody { margin: 0; }\n.a { background-attachment: fixed; }\n</style>\n</head>\n<body>\n<script>\naddEventListener('wheel', e => e.preventDefault());\n</script>\n</body></html>"
        found = {f["rule"]: f["line"] for f in self.scan({"a.html": html})}
        self.assertEqual(found["PX005"], 6)
        self.assertEqual(found["PX004"], 11)

    def test_json_script_blocks_are_not_scanned(self) -> None:
        html = '<script type="application/ld+json">{"a": "addEventListener(\'wheel\', e => e.preventDefault())"}</script>'
        self.assertNotIn("PX004", self.rules({"a.html": html}))

    def test_suppression_needs_a_reason(self) -> None:
        css = "/* parallax-check: ignore modal lock only, see dialog.js */\nbody { overflow: hidden; }"
        self.assertEqual(self.rules({"a.css": css}), set())
        silent = "/* parallax-check: ignore */\nbody { overflow: hidden; }"
        self.assertIn("PX000", self.rules({"a.css": silent}))

    def test_duplicates_are_reported_once(self) -> None:
        css = "@keyframes a { from { top: 0; left: 0 } to { top: 9px; left: 9px } }\n" + REDUCED
        found = [f for f in self.scan({"a.css": css}) if f["rule"] == "PX001"]
        self.assertEqual(len(found), len({(f["line"], f["message"]) for f in found}))


class SkippedFiles(Pages):
    def test_a_file_that_is_too_large_is_reported_not_ignored(self) -> None:
        big = "/* " + "x" * 2_100_000 + " */\nbody { margin: 0; }"
        found = self.scan({"big.css": big})
        self.assertEqual([f["rule"] for f in found], ["PX023"])
        self.assertEqual(found[0]["severity"], "warning")

    def test_unreadable_encoding_is_scanned_with_replacement(self) -> None:
        data = b"body { content: '\xe9'; }\nhtml { scroll-behavior: smooth; }"
        self.assertIn("PX004", self.rules({"latin.css": data}))

    def test_strict_fails_on_an_incomplete_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "big.css"
            path.write_text("/* " + "x" * 2_100_000 + " */", encoding="utf-8")
            plain = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
            strict = subprocess.run([sys.executable, str(SCRIPT), str(path), "--strict"], capture_output=True, text=True)
            self.assertEqual((plain.returncode, strict.returncode), (0, 1))


class Round3Rules(Pages):
    """Rules added after the round-3 cinematic judging (PX027 flat story, PX036 fixed control, PX037 dead call to action)."""

    STAGE = ".stage { position: sticky; top: 0; }\n"

    def test_pinned_stage_with_only_translate_keyframes_is_flat(self) -> None:
        css = self.STAGE + "@keyframes a { from { transform: translateY(0); } to { transform: translateY(4px); } }\n" + REDUCED
        self.assertIn("PX027", self.rules({"a.css": css}, "warning"))

    def test_pinned_stage_with_a_crossfade_is_not_flat(self) -> None:
        css = self.STAGE + "@keyframes b { from { opacity: 0; } to { opacity: 1; } }\n" + REDUCED
        self.assertNotIn("PX027", self.rules({"a.css": css}))

    def test_a_page_with_no_pinned_stage_is_not_judged_flat(self) -> None:
        self.assertNotIn("PX027", self.rules({"a.css": ".x { color: #000; }\n" + REDUCED}))

    def test_fixed_control_can_cover_copy(self) -> None:
        css = ".motion-switch { position: fixed; top: 1rem; right: 1rem; }\n" + REDUCED
        self.assertIn("PX036", self.rules({"a.css": css}, "warning"))

    def test_fixed_site_header_is_not_flagged(self) -> None:
        css = ".site-header { position: fixed; top: 0; }\n" + REDUCED
        self.assertNotIn("PX036", self.rules({"a.css": css}))

    def test_call_to_action_pointing_at_its_own_section_is_flagged(self) -> None:
        html = '<section id="book"><a href="#book">Book a call</a></section>'
        self.assertIn("PX037", self.rules({"index.html": html}, "warning"))

    def test_call_to_action_pointing_at_another_section_is_fine(self) -> None:
        html = '<header><a href="#book">Book a call</a></header><section id="book"><p>x</p></section>'
        self.assertNotIn("PX037", self.rules({"index.html": html}))


class CommandLine(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_exit_codes(self) -> None:
        self.assertEqual(self.run_cli(str(FIXTURES / "clean")).returncode, 0)
        self.assertEqual(self.run_cli(str(FIXTURES / "flawed")).returncode, 1)
        self.assertEqual(self.run_cli("no-such-folder").returncode, 2)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_cli(tmp).returncode, 2)

    def test_strict_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.css"
            path.write_text("html { scroll-behavior: smooth; }", encoding="utf-8")
            self.assertEqual(self.run_cli(str(path)).returncode, 0)
            self.assertEqual(self.run_cli(str(path), "--strict").returncode, 1)
            data = json.loads(self.run_cli(str(path), "--json").stdout)
            self.assertEqual(data["findings"][0]["rule"], "PX004")

    def test_single_file_and_skipped_folders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "node_modules").mkdir()
            (root / "node_modules" / "lib.js").write_text("addEventListener('wheel', e => e.preventDefault());", encoding="utf-8")
            (root / "ok.css").write_text("body { margin: 0; }", encoding="utf-8")
            self.assertEqual(self.run_cli(str(root)).returncode, 0)

    def test_text_output_shape(self) -> None:
        result = self.run_cli(str(FIXTURES / "flawed"))
        self.assertRegex(result.stdout, r"style\.css:\d+: ERROR PX\d+ \(S\) ")
        self.assertIn("file(s) scanned", result.stdout)


class Collection(unittest.TestCase):
    """A named build folder is scanned; build and dependency folders below it are still skipped."""

    def test_named_dist_folder_is_scanned_and_nested_node_modules_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / "dist"
            (dist / "about").mkdir(parents=True)
            (dist / "index.html").write_text("<p>a</p>", encoding="utf-8")
            (dist / "about" / "index.html").write_text("<p>b</p>", encoding="utf-8")
            (dist / "node_modules" / "x").mkdir(parents=True)
            (dist / "node_modules" / "x" / "y.js").write_text("", encoding="utf-8")
            found = {p.relative_to(dist).as_posix() for p in pc.collect([str(dist)])}
        self.assertEqual(found, {"index.html", "about/index.html"})



class Round2Rules(Pages):
    """Rules added after the round-2 example judging (PX025 infinite motion, PX026 paint, PX009 fold wording)."""

    def test_paint_property_in_keyframes_repaints(self) -> None:
        css = "@keyframes glow { from { background-color: #000; } to { background-color: #fff; } }\n.x { animation: glow 1s; }\n" + REDUCED
        self.assertIn("PX026", self.rules({"a.css": css}, "warning"))

    def test_transform_and_opacity_keyframes_are_not_paint(self) -> None:
        css = "@keyframes a { from { transform: translateY(0); opacity: 0; } to { transform: translateY(4px); opacity: 1; } }\n" + REDUCED
        self.assertNotIn("PX026", self.rules({"a.css": css}))

    def test_paint_transition_is_flagged(self) -> None:
        css = ".btn { transition: color .2s, transform .2s; }\n" + REDUCED
        self.assertIn("PX026", self.rules({"a.css": css}, "warning"))

    def test_infinite_animation_needs_a_pause_control(self) -> None:
        css = "@keyframes cue { from { opacity: .2; } to { opacity: 1; } }\n.cue { animation: cue 1.2s infinite alternate; }\n" + REDUCED
        self.assertIn("PX025", self.rules({"a.css": css}, "warning"))

    def test_infinite_animation_removed_under_reduced_motion_is_not_flagged(self) -> None:
        css = ("@keyframes cue { from { opacity: .2; } to { opacity: 1; } }\n"
               "@media (prefers-reduced-motion: reduce) { .cue { animation: cue 1.2s infinite alternate; } }\n"
               "@media (prefers-reduced-motion: no-preference) { .cue { animation: none; } }\n")
        self.assertNotIn("PX025", self.rules({"a.css": css}))

    def test_lazy_first_image_message_mentions_the_fold(self) -> None:
        html = '<img src="a.png" alt="" width="10" height="10" loading="lazy">'
        messages = self.messages({"index.html": html}, "PX009")
        self.assertTrue(messages and "fold" in messages[0])


class NamedTimelines(Pages):
    """PX038: a named scroll or view timeline that nothing declares never runs."""

    GATE = "@supports ((animation-timeline: view()) and (animation-range: entry)) {\n%s\n}\n"
    DECL = ".hero { view-timeline: --hero block; }\n"
    USE = ".far { animation: a linear 1ms both; animation-timeline: %s; animation-range: exit; }\n"

    def css(self, body: str) -> str:
        return (self.GATE % body) + "@media (prefers-reduced-motion: no-preference) { .x { opacity: 1; } }\n" + REDUCED

    def test_misspelled_timeline_name_is_an_error(self) -> None:
        css = self.css(self.DECL + self.USE % "--heroX")
        self.assertIn("PX038", self.rules({"a.css": css}, "error"))

    def test_declared_timeline_name_passes(self) -> None:
        css = self.css(self.DECL + self.USE % "--hero")
        self.assertNotIn("PX038", self.rules({"a.css": css}))

    def test_misspelling_through_a_custom_property_is_found(self) -> None:
        css = self.css(self.DECL + ".s1 { --tl: --beat9; }\n" + self.USE % "var(--tl)")
        self.assertIn("PX038", self.rules({"a.css": css}, "error"))

    def test_custom_property_pointing_at_a_declared_timeline_passes(self) -> None:
        css = self.css(".s1 { view-timeline: --beat1 block; }\n.s1x { --tl: --beat1; }\n" + self.USE % "var(--tl)")
        self.assertNotIn("PX038", self.rules({"a.css": css}))

    def test_timeline_scope_must_name_a_declared_timeline(self) -> None:
        css = self.css(".wrap { timeline-scope: --ghost; }\n" + self.USE % "view()")
        self.assertIn("PX038", self.rules({"a.css": css}, "error"))


if __name__ == "__main__":
    unittest.main()
