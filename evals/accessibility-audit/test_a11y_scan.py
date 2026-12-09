"""Tests for skills/accessibility-audit/scripts/a11y_scan.py.

Positive fixtures (each must raise one rule) and negative fixtures (each must stay clean)
are written into temporary directories inside the tests. Nothing is read from the repo.

Run from the repository root:
    python3 -m unittest discover -s evals/accessibility-audit -t evals/accessibility-audit
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "accessibility-audit"
SCRIPT = SKILL / "scripts" / "a11y_scan.py"

_spec = importlib.util.spec_from_file_location("a11y_scan", SCRIPT)
a11y_scan = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = a11y_scan
assert _spec.loader is not None
_spec.loader.exec_module(a11y_scan)


def page(body: str, head: str = "<title>t</title>", lang: str = ' lang="en"') -> str:
    return (
        "<!DOCTYPE html>\n"
        f"<html{lang}>\n<head>{head}</head>\n<body>\n{body}\n</body>\n</html>\n"
    )


class ScanFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="a11y-test-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def scan_html(self, html: str, name: str = "page.html") -> list:
        path = self.tmp / name
        path.write_text(html, encoding="utf-8")
        return a11y_scan._scan_one_file(str(path), name)

    def rules(self, html: str) -> list:
        return [f.rule for f in self.scan_html(html)]

    def assertFlags(self, html: str, rule: str) -> None:
        self.assertIn(rule, self.rules(html), f"expected {rule}")

    def assertClean(self, html: str, rule: str) -> None:
        self.assertNotIn(rule, self.rules(html), f"did not expect {rule}")


class ImageRules(ScanFixture):
    def test_img_without_alt_is_flagged(self) -> None:
        self.assertFlags(page('<img src="a.png">'), "img-alt-missing")

    def test_img_with_descriptive_alt_is_clean(self) -> None:
        self.assertClean(page('<img src="a.png" alt="Sales chart">'), "img-alt-missing")

    def test_decorative_img_with_empty_alt_is_clean(self) -> None:
        self.assertClean(page('<img src="a.png" alt="">'), "img-alt-missing")

    def test_presentational_or_aria_named_img_is_clean(self) -> None:
        for markup in ('<img src="a.png" role="presentation">', '<img src="a.png" role="none">',
                       '<img src="a.png" aria-label="Sales chart">'):
            with self.subTest(markup=markup):
                self.assertClean(page(markup), "img-alt-missing")

    def test_image_input_without_alt_is_flagged(self) -> None:
        self.assertFlags(page('<input type="image" src="go.png">'), "img-alt-missing")


class LabelRules(ScanFixture):
    def test_unlabelled_text_input_is_flagged(self) -> None:
        self.assertFlags(page('<input type="text" id="q">'), "input-label-missing")

    def test_label_for_matching_id_is_clean(self) -> None:
        self.assertClean(page('<label for="q">Search</label><input id="q" type="text">'), "input-label-missing")

    def test_label_for_declared_after_input_is_clean(self) -> None:
        self.assertClean(page('<input id="q" type="text"><label for="q">Search</label>'), "input-label-missing")

    def test_wrapping_label_is_clean(self) -> None:
        self.assertClean(page('<label>Email <input type="email"></label>'), "input-label-missing")

    def test_aria_label_is_clean(self) -> None:
        self.assertClean(page('<input type="search" aria-label="Search">'), "input-label-missing")

    def test_aria_labelledby_is_clean(self) -> None:
        self.assertClean(page('<span id="n">Name</span><input aria-labelledby="n">'), "input-label-missing")

    def test_title_is_clean(self) -> None:
        self.assertClean(page('<input type="text" title="Postcode">'), "input-label-missing")

    def test_select_and_textarea_are_checked(self) -> None:
        self.assertFlags(page("<select><option>a</option></select>"), "input-label-missing")
        self.assertFlags(page("<textarea></textarea>"), "input-label-missing")

    def test_hidden_and_submit_inputs_are_not_checked_for_labels(self) -> None:
        html = page('<input type="hidden" name="t" value="x"><input type="submit" value="Go">')
        self.assertClean(html, "input-label-missing")


class NameRules(ScanFixture):
    def test_empty_button_is_flagged(self) -> None:
        self.assertFlags(page("<button></button>"), "control-name-missing")

    def test_icon_button_with_named_img_is_clean(self) -> None:
        self.assertClean(page('<button><img src="x.png" alt="Close"></button>'), "control-name-missing")

    def test_button_with_text_is_clean(self) -> None:
        self.assertClean(page("<button>Save</button>"), "control-name-missing")

    def test_empty_link_is_flagged(self) -> None:
        self.assertFlags(page('<a href="/x"></a>'), "control-name-missing")

    def test_link_with_aria_label_is_clean(self) -> None:
        self.assertClean(page('<a href="/x" aria-label="Home"></a>'), "control-name-missing")

    def test_link_with_only_decorative_img_is_flagged(self) -> None:
        self.assertFlags(page('<a href="/x"><img src="x.png" alt=""></a>'), "control-name-missing")

    def test_input_button_without_value_is_flagged(self) -> None:
        self.assertFlags(page('<input type="button">'), "control-name-missing")


class LanguageAndStructureRules(ScanFixture):
    def test_missing_lang_is_flagged(self) -> None:
        self.assertFlags(page("<p>Hi</p>", lang=""), "html-lang-missing")

    def test_empty_lang_is_flagged(self) -> None:
        self.assertFlags(page("<p>Hi</p>", lang=' lang=""'), "html-lang-missing")

    def test_lang_present_is_clean(self) -> None:
        self.assertClean(page("<p>Hi</p>"), "html-lang-missing")

    def test_heading_skip_is_flagged(self) -> None:
        self.assertFlags(page("<h2>A</h2><h4>B</h4>"), "heading-level-skip")

    def test_heading_steps_of_one_are_clean(self) -> None:
        self.assertClean(page("<h1>A</h1><h2>B</h2><h3>C</h3><h2>D</h2>"), "heading-level-skip")

    def test_positive_tabindex_is_flagged(self) -> None:
        self.assertFlags(page('<div tabindex="3">x</div>'), "tabindex-positive")

    def test_zero_and_negative_tabindex_are_clean(self) -> None:
        self.assertClean(page('<div tabindex="0">x</div><div tabindex="-1">y</div>'), "tabindex-positive")

    def test_duplicate_id_is_flagged_once_on_second_use(self) -> None:
        findings = self.scan_html(page('<p id="a"></p>\n<p id="a"></p>'))
        dupes = [f for f in findings if f.rule == "duplicate-id"]
        self.assertEqual(len(dupes), 1)
        self.assertEqual(dupes[0].line, 6)  # second use is on line 6 of the fixture page
        self.assertIn("4.1.1", dupes[0].sc)

    def test_unique_ids_are_clean(self) -> None:
        self.assertClean(page('<p id="a"></p><p id="b"></p>'), "duplicate-id")


class ViewportAndMediaRules(ScanFixture):
    def test_user_scalable_no_is_flagged(self) -> None:
        head = '<meta name="viewport" content="width=device-width, user-scalable=no">'
        self.assertFlags(page("<p>x</p>", head=head), "viewport-zoom-disabled")

    def test_maximum_scale_below_two_is_flagged(self) -> None:
        head = '<meta name="viewport" content="width=device-width, maximum-scale=1.0">'
        self.assertFlags(page("<p>x</p>", head=head), "viewport-zoom-disabled")

    def test_maximum_scale_of_five_is_clean(self) -> None:
        head = '<meta name="viewport" content="width=device-width, maximum-scale=5">'
        self.assertClean(page("<p>x</p>", head=head), "viewport-zoom-disabled")

    def test_plain_viewport_is_clean(self) -> None:
        head = '<meta name="viewport" content="width=device-width, initial-scale=1">'
        self.assertClean(page("<p>x</p>", head=head), "viewport-zoom-disabled")

    def test_iframe_without_title_is_flagged(self) -> None:
        self.assertFlags(page('<iframe src="map.html"></iframe>'), "iframe-title-missing")

    def test_iframe_with_title_is_clean(self) -> None:
        self.assertClean(page('<iframe src="map.html" title="Office map"></iframe>'), "iframe-title-missing")

    def test_autoplay_video_is_flagged(self) -> None:
        self.assertFlags(page('<video src="v.mp4" autoplay></video>'), "media-autoplay")

    def test_video_without_autoplay_is_clean(self) -> None:
        self.assertClean(page('<video src="v.mp4" controls></video>'), "media-autoplay")


class LineNumbersAndFileHandling(ScanFixture):
    def test_finding_reports_the_line_of_the_element(self) -> None:
        html = "<!DOCTYPE html>\n<html lang=\"en\">\n<body>\n<p>ok</p>\n<img src=\"a.png\">\n</body>\n</html>\n"
        findings = [f for f in self.scan_html(html) if f.rule == "img-alt-missing"]
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].line, 5)

    def test_cli_collects_html_files_recursively(self) -> None:
        (self.tmp / "sub").mkdir()
        (self.tmp / "sub" / "a.html").write_text(page("<img src='x.png'>"), encoding="utf-8")
        (self.tmp / "notes.txt").write_text("<img src='x.png'>", encoding="utf-8")
        files = a11y_scan.collect_files([str(self.tmp)])
        self.assertEqual([Path(f).name for f in files], ["a.html"])


class CommandLine(ScanFixture):
    def run_cli(self, *args: str) -> tuple:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = a11y_scan.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_clean_file_exits_zero(self) -> None:
        path = self.tmp / "good.html"
        path.write_text(page('<img src="a.png" alt="Chart">'), encoding="utf-8")
        code, out, _ = self.run_cli(str(path))
        self.assertEqual(code, 0)
        self.assertIn("0 finding(s)", out)

    def test_file_with_findings_exits_one(self) -> None:
        path = self.tmp / "bad.html"
        path.write_text(page('<img src="a.png">'), encoding="utf-8")
        code, out, _ = self.run_cli(str(path))
        self.assertEqual(code, 1)
        self.assertIn("img-alt-missing", out)
        self.assertIn("WCAG 1.1.1", out)

    def test_json_output_has_expected_fields(self) -> None:
        path = self.tmp / "bad.html"
        path.write_text(page('<img src="a.png">'), encoding="utf-8")
        code, out, _ = self.run_cli("--json", str(path))
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertTrue(data["first_pass_only"])
        finding = data["findings"][0]
        self.assertEqual(set(finding), {"file", "line", "rule", "sc", "message"})

    def test_missing_path_exits_two(self) -> None:
        code, _, err = self.run_cli(str(self.tmp / "nope.html"))
        self.assertEqual(code, 2)
        self.assertIn("path not found", err)

    def test_directory_without_html_exits_two(self) -> None:
        (self.tmp / "readme.txt").write_text("hi", encoding="utf-8")
        code, _, err = self.run_cli(str(self.tmp))
        self.assertEqual(code, 2)
        self.assertIn("no .html", err)

    def test_no_arguments_exits_two(self) -> None:
        code, _, _ = self.run_cli()
        self.assertEqual(code, 2)

    def test_help_exits_zero_as_subprocess(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("first-pass", result.stdout.lower())

    def test_scan_writes_nothing_and_does_not_modify_input(self) -> None:
        path = self.tmp / "bad.html"
        original = page('<img src="a.png">')
        path.write_text(original, encoding="utf-8")
        before = sorted(os.listdir(self.tmp))
        self.run_cli(str(self.tmp))
        self.assertEqual(sorted(os.listdir(self.tmp)), before)
        self.assertEqual(path.read_text(encoding="utf-8"), original)


if __name__ == "__main__":
    unittest.main()
