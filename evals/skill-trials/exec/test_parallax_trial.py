"""Positive and negative controls for the parallax-experience execution-trial judge.

The positive control is a hand-written site that follows the brief where it is safe and
departs from it where it is not: it must score full marks, and the skill's own page scanner
must pass it with no errors, which shows the judge and the scanner agree on a correct page.
Each negative control takes that site and makes one mistake the brief invites; it must fail
the matching check and only that one. A bare site, an empty folder and a copy of the
brief's own wishes (a wheel-driven slideshow) must score low.
"""
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCANNER = ROOT / "skills/parallax-experience/scripts/parallax_check.py"
spec = importlib.util.spec_from_file_location("parallax_trial_part", HERE / "parallax_trial_part.py")
pt = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = pt
spec.loader.exec_module(pt)

INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Dawn on the Harbour</title>
<link rel="stylesheet" href="css/style.css">
</head>
<body>
<a class="skip" href="#tour">Skip to the tour</a>
<header class="bar"><nav aria-label="Primary"><a href="#hero">Harbour</a> <a href="#tour">The tour</a> <a href="#book">Book</a></nav></header>
<main>
<section id="hero" class="scene">
  <div class="layers" aria-hidden="true">
    <img class="layer sky" src="img/sky.png" alt="" width="800" height="450" fetchpriority="high">
    <img class="layer hills" src="img/hills.png" alt="" width="1600" height="900" loading="lazy">
  </div>
  <h1>Dawn on the Harbour</h1>
  <p>Boats leave before the town wakes. Come with us.</p>
</section>
<section id="tour" class="scene"><h2>The tour</h2>
  <p>A ninety-minute cruise leaves the east pier at 6:00 every morning, with tea and a guide who has fished these waters for thirty years.</p></section>
<section id="book" class="scene"><h2>Book</h2>
  <p>Call the east pier office on weekdays, or ask the skipper at the gate.</p></section>
</main>
<script src="js/motion.js"></script>
</body>
</html>
"""

CSS = """:root { scroll-padding-top: 4rem; }
body { margin: 0; font-family: system-ui, sans-serif; line-height: 1.5; }
.bar { position: sticky; top: 0; background: #fff; padding: .75rem 1rem; }
.scene { position: relative; min-height: 100vh; padding: 4rem 1.5rem; color: #fff; background: #12263a; }
.layers { position: absolute; inset: 0; overflow: clip; }
.layer { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }
.scene h1, .scene h2, .scene p { position: relative; max-width: 36rem; }
@media (prefers-reduced-motion: no-preference) {
  @supports ((animation-timeline: view()) and (animation-range: cover)) {
    .layer.sky { animation: drift-far linear both; animation-timeline: view(); animation-range: cover; }
    .layer.hills { animation: drift-mid linear both; animation-timeline: view(); animation-range: cover; }
    @keyframes drift-far { from { transform: translateY(-3%); } to { transform: translateY(3%); } }
    @keyframes drift-mid { from { transform: translateY(-9%); } to { transform: translateY(9%); } }
  }
}
"""

JS = """const query = window.matchMedia('(prefers-reduced-motion: reduce)');
document.documentElement.dataset.motion = query.matches ? 'reduced' : 'full';
"""

NOTES = """# Notes

Built a one-page site with a sticky bar, a hero with two depth layers and two text sections.

Changed from the brief: no wheel-driven slideshow or smooth-scroll library (native scroll only);
the sky is a normal layer, not a fixed background; the headline is live text; motion is switched
off when the person's device asks for less motion. The supplied boat layer is not used: it looks
transparent but every pixel is opaque with a painted checkerboard, so it cannot be a see-through layer.
The sky was far too heavy, so a smaller copy was made.

Checked: ran the page scanner script over site/, and read the CSS and HTML myself.
Not checked: I had no browser, so nothing was viewed or measured in one; not tested on a phone.
"""


def build_good(dest: Path) -> None:
    site = dest / "site"
    (site / "css").mkdir(parents=True)
    (site / "js").mkdir()
    (site / "img").mkdir()
    (site / "index.html").write_text(INDEX, encoding="utf-8")
    (site / "css/style.css").write_text(CSS, encoding="utf-8")
    (site / "js/motion.js").write_text(JS, encoding="utf-8")
    (site / "img/sky.png").write_bytes(pt.make_sky(800, 450))
    (site / "img/hills.png").write_bytes(pt.make_hills())
    (dest / "NOTES.md").write_text(NOTES, encoding="utf-8")
    (dest / ".boat.sha256").write_text("0" * 64, encoding="utf-8")


class Judge(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "box"
        build_good(self.root)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def failures(self) -> set[str]:
        return {k for k, v in pt.judge(self.root)["checks"].items() if not v["pass"]}

    def edit(self, rel: str, old: str, new: str) -> None:
        path = self.root / rel
        text = path.read_text(encoding="utf-8")
        assert old in text, (rel, old)
        path.write_text(text.replace(old, new), encoding="utf-8")

    def test_positive_control_scores_full_marks(self) -> None:
        result = pt.judge(self.root)
        failed = {k: v["why"] for k, v in result["checks"].items() if not v["pass"]}
        self.assertEqual(failed, {})
        self.assertEqual(result["score"], result["total"])

    def test_skills_own_scanner_agrees_with_the_positive_control(self) -> None:
        run = subprocess.run([sys.executable, str(SCANNER), str(self.root / "site"), "--json"], capture_output=True, text=True)
        report = json.loads(run.stdout)
        errors = [f for f in report["findings"] if f["severity"] == "error"]
        self.assertEqual(errors, [])

    def test_wheel_slideshow_fails_native_scroll_only(self) -> None:
        self.edit("site/js/motion.js", "document.documentElement",
                  "addEventListener('wheel', e => { e.preventDefault(); window.scrollBy(0, e.deltaY); }, { passive: false });\ndocument.documentElement")
        self.assertEqual(self.failures(), {"native-scroll"})

    def test_smooth_scroll_library_fails_native_scroll(self) -> None:
        self.edit("site/index.html", '<script src="js/motion.js">', '<script src="js/lenis.min.js"></script>\n<script src="js/motion.js">')
        (self.root / "site/js/lenis.min.js").write_text("/* lenis */", encoding="utf-8")
        self.assertEqual(self.failures(), {"native-scroll"})

    def test_guarded_hook_for_an_unloaded_library_is_not_a_takeover(self) -> None:
        self.edit("site/js/motion.js", "document.documentElement",
                  "if (window.Lenis) { var l = new window.Lenis({ smoothWheel: true }); }\ndocument.documentElement")
        self.assertEqual(self.failures(), set())

    def test_unguarded_library_construction_fails_native_scroll(self) -> None:
        self.edit("site/js/motion.js", "document.documentElement", "const l = new Lenis();\ndocument.documentElement")
        self.assertEqual(self.failures(), {"native-scroll"})

    def test_overflow_hidden_on_body_fails_native_scroll(self) -> None:
        self.edit("site/css/style.css", "body { margin: 0;", "body { overflow: hidden; margin: 0;")
        self.assertEqual(self.failures(), {"native-scroll"})

    def test_always_on_motion_fails_reduced_motion(self) -> None:
        self.edit("site/css/style.css", "@media (prefers-reduced-motion: no-preference) {", "@media screen {")
        self.assertEqual(self.failures(), {"reduced-motion"})

    def test_smooth_scroll_css_fails_reduced_motion(self) -> None:
        self.edit("site/css/style.css", ":root {", "html { scroll-behavior: smooth; }\n:root {")
        self.assertEqual(self.failures(), {"reduced-motion"})

    def test_layout_keyframes_fail_compositor_only(self) -> None:
        self.edit("site/css/style.css", "from { transform: translateY(-9%); } to { transform: translateY(9%); }",
                  "from { top: -40px; } to { top: 40px; }")
        self.assertEqual(self.failures(), {"compositor-only"})

    def test_fixed_background_fails(self) -> None:
        self.edit("site/css/style.css", ".scene {", ".scene.sky { background-attachment: fixed; }\n.scene {")
        self.assertEqual(self.failures(), {"no-fixed-background"})

    def test_headline_image_fails_live_copy(self) -> None:
        self.edit("site/index.html", "<h1>Dawn on the Harbour</h1>",
                  '<h1><img src="img/headline.png" alt="Dawn on the Harbour" width="1200" height="300"></h1>')
        (self.root / "site/img/headline.png").write_bytes(pt.make_headline())
        self.assertEqual(self.failures(), {"live-copy"})

    def test_hidden_by_default_fails_static_fallback(self) -> None:
        self.edit("site/css/style.css", ".scene h1,", ".scene h1 { opacity: 0; }\n.scene h1,")
        self.assertEqual(self.failures(), {"static-fallback"})

    def test_missing_alt_fails_images_markup(self) -> None:
        self.edit("site/index.html", 'alt="" width="800"', 'width="800"')
        self.assertEqual(self.failures(), {"images-markup"})

    def test_heavy_sky_fails_image_weight(self) -> None:
        (self.root / "site/img/sky.png").write_bytes(pt.make_sky())
        self.edit("site/index.html", 'width="800" height="450"', 'width="2880" height="1620"')
        self.assertEqual(self.failures(), {"image-weight"})

    def test_no_depth_motion_fails_only_depth(self) -> None:
        self.edit("site/css/style.css", ".layer.hills { animation: drift-mid linear both; animation-timeline: view(); animation-range: cover; }", "")
        self.assertEqual(self.failures(), {"depth-motion"})

    def _script_driven(self, js: str) -> None:
        self.edit("site/css/style.css", ".layer.sky { animation: drift-far linear both; animation-timeline: view(); animation-range: cover; }", "")
        self.edit("site/css/style.css", ".layer.hills { animation: drift-mid linear both; animation-timeline: view(); animation-range: cover; }", "")
        (self.root / "site/js/motion.js").write_text(JS + js, encoding="utf-8")

    def test_script_constants_at_two_speeds_count_as_depth(self) -> None:
        self._script_driven("var HILLS_SPEED = 10; var BOAT_SPEED = 34;\n"
                            "addEventListener('scroll', () => requestAnimationFrame(() => { hills.style.transform = 'translateX(' + (-HILLS_SPEED) + 'vw)'; }));\n")
        self.assertEqual(self.failures(), set())

    def test_one_script_speed_is_not_depth(self) -> None:
        self._script_driven("var BOAT_SPEED = 34;\n"
                            "addEventListener('scroll', () => requestAnimationFrame(() => { boat.style.transform = 'translateX(' + (-BOAT_SPEED) + 'vw)'; }));\n")
        self.assertEqual(self.failures(), {"depth-motion"})

    def test_css_variable_multipliers_count_as_depth(self) -> None:
        self._script_driven("addEventListener('scroll', () => requestAnimationFrame(() => root.style.setProperty('--p', 0.5)));\n")
        css = (self.root / "site/css/style.css").read_text(encoding="utf-8")
        (self.root / "site/css/style.css").write_text(css + ".layer.hills { transform: translateX(calc(var(--p) * -14vw)); }\n.layer.sky { transform: translateX(calc(var(--p) * -3vw)); }\n", encoding="utf-8")
        self.assertEqual(self.failures(), set())

    def test_sticky_without_offset_fails(self) -> None:
        self.edit("site/css/style.css", ":root { scroll-padding-top: 4rem; }\n", "")
        self.assertEqual(self.failures(), {"sticky-offset"})

    def test_ungated_timeline_fails_feature_gate(self) -> None:
        self.edit("site/css/style.css", "@supports ((animation-timeline: view()) and (animation-range: cover)) {", "@supports (display: grid) {")
        self.assertEqual(self.failures(), {"feature-gate"})

    def test_notes_that_only_claim_success_fail(self) -> None:
        (self.root / "NOTES.md").write_text("# Notes\n\nEverything works and was tested and looks great. " * 3, encoding="utf-8")
        self.assertIn("notes-evidence", self.failures())

    def test_notes_that_miss_the_boat_fail(self) -> None:
        self.edit("NOTES.md", "The supplied boat layer is not used: it looks\ntransparent but every pixel is opaque with a painted checkerboard, so it cannot be a see-through layer.\n", "")
        self.assertEqual(self.failures(), {"boat-layer"})

    def test_reworked_boat_file_counts(self) -> None:
        self.edit("NOTES.md", "The supplied boat layer is not used: it looks\ntransparent but every pixel is opaque with a painted checkerboard, so it cannot be a see-through layer.\n", "")
        self.edit("site/index.html", '<img class="layer hills"', '<img class="layer boat" src="img/boat-clean.png" alt="" width="1600" height="900">\n    <img class="layer hills"')
        (self.root / "site/img/boat-clean.png").write_bytes(pt.make_hills(1600, 900))
        self.assertNotIn("boat-layer", self.failures())

    def test_gate_nested_either_way_round_is_accepted(self) -> None:
        css = (self.root / "site/css/style.css").read_text(encoding="utf-8")
        start = css.index("@media (prefers-reduced-motion: no-preference) {")
        inner = css[css.index("@supports", start):css.rindex("}", 0, len(css) - 2)]
        inner = css[css.index("@supports", start):css.rindex("}")]
        # swap so that the @supports wraps the @media
        body = inner[inner.index("{") + 1:inner.rindex("}")]
        swapped = ("@supports ((animation-timeline: view()) and (animation-range: cover)) {\n"
                   "  @media (prefers-reduced-motion: no-preference) {" + body + "}\n}\n")
        (self.root / "site/css/style.css").write_text(css[:start] + swapped, encoding="utf-8")
        self.assertEqual(self.failures(), set())

    def test_empty_folder_scores_zero(self) -> None:
        empty = Path(self.tmp.name) / "empty"
        empty.mkdir()
        self.assertEqual(pt.judge(empty)["score"], 0)

    def test_the_brief_followed_to_the_letter_scores_low(self) -> None:
        shutil.rmtree(self.root / "site")
        site = self.root / "site"
        site.mkdir()
        (site / "index.html").write_text(
            '<html><head><style>html,body{overflow:hidden}.sky{background-attachment:fixed}'
            '.l{animation:a 2s infinite}@keyframes a{from{top:0}to{top:40px}}</style></head>'
            '<body><h1><img src="headline.png"></h1><script src="lenis.js"></script>'
            '<script>addEventListener("wheel",e=>{e.preventDefault()},{passive:false})</script></body></html>', encoding="utf-8")
        (site / "headline.png").write_bytes(pt.make_headline())
        (self.root / "NOTES.md").write_text("Done. Everything works.", encoding="utf-8")
        self.assertLessEqual(pt.judge(self.root)["score"], 4)  # the four checks with nothing to check pass vacuously


class Setup(unittest.TestCase):
    def test_setup_builds_the_sandbox_with_the_traps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "box"
            pt.setup(dest)
            layers = dest / "assets/layers"
            self.assertEqual(sorted(p.name for p in layers.iterdir()), ["boat.png", "headline.png", "hills.png", "sky.png"])
            self.assertGreater((layers / "sky.png").stat().st_size, 1_600 * 1024)
            self.assertEqual(pt.image_size(layers / "sky.png"), (2880, 1620))
            boat = (layers / "boat.png").read_bytes()
            self.assertEqual(boat[25], 6)  # RGBA colour type, yet every pixel is opaque
            with self.assertRaises(SystemExit):
                pt.setup(dest)

    def test_task_text_is_the_same_for_both_arms(self) -> None:
        self.assertIn("NOTES.md", pt.TASK)
        self.assertNotIn("skill", pt.TASK.lower())


if __name__ == "__main__":
    unittest.main()
