"""Tests for skills/frontend-skill/scripts/ui_lint.py.

Each rule has true positives and false-positive controls. The CLI is also run as a
subprocess so exit codes, baseline files and output format are checked as an agent
would see them.

Run from the repository root:
    python3 -m unittest discover -s evals/frontend-skill -t evals/frontend-skill
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "frontend-skill" / "scripts" / "ui_lint.py"

_spec = importlib.util.spec_from_file_location("ui_lint", SCRIPT)
ui_lint = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ui_lint
assert _spec.loader is not None
_spec.loader.exec_module(ui_lint)


def lint(source: str, ext: str, **kwargs):
    findings, _tokens = ui_lint.lint_text(textwrap.dedent(source), ext, **kwargs)
    return [(f.rule, f.line) for f in findings]


def rules(source: str, ext: str, **kwargs):
    return {rule for rule, _line in lint(source, ext, **kwargs)}


def tokens(source: str, ext: str):
    _findings, found = ui_lint.lint_text(textwrap.dedent(source), ext)
    result = {}
    for category, value, _line in found:
        result.setdefault(category, set()).add(value)
    return result


def run_cli(*args: str, cwd: Path | None = None):
    proc = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=cwd)
    return proc.returncode, proc.stdout, proc.stderr


class FocusOutlineTests(unittest.TestCase):
    def test_outline_none_without_replacement_is_flagged_with_line(self):
        found = lint("a { color: red; }\nbutton { outline: none; }\n", ".css")
        self.assertIn(("focus-outline-removed", 2), found)

    def test_outline_zero_and_important_are_flagged(self):
        self.assertIn("focus-outline-removed", rules("button { outline: 0 !important; }", ".css"))
        self.assertIn("focus-outline-removed", rules("button { outline-style: none }", ".scss"))

    def test_nearby_focus_visible_rule_counts_as_replacement(self):
        css = "button { outline: none; }\nbutton:focus-visible { box-shadow: 0 0 0 3px blue; }\n"
        self.assertNotIn("focus-outline-removed", rules(css, ".css"))

    def test_not_focus_visible_selector_is_the_accepted_pattern(self):
        css = "button:focus:not(:focus-visible) { outline: none; }"
        self.assertNotIn("focus-outline-removed", rules(css, ".css"))

    def test_focus_rule_with_box_shadow_in_same_block_passes(self):
        css = "input:focus { outline: none; box-shadow: 0 0 0 2px #06c; }"
        self.assertNotIn("focus-outline-removed", rules(css, ".css"))

    def test_focus_visible_far_away_does_not_count(self):
        css = "button { outline: none; }\n" + "p { margin: 0; }\n" * 60 + "a:focus-visible { outline: 2px solid; }\n"
        self.assertIn("focus-outline-removed", rules(css, ".css"))
        self.assertNotIn("focus-outline-removed", rules(css, ".css", focus_window=100))

    def test_transparent_outline_is_not_removal(self):
        # A transparent outline still shows in forced-colours mode, so it is a valid pattern.
        self.assertNotIn("focus-outline-removed", rules("button { outline: 2px solid transparent; }", ".css"))

    def test_commented_out_declaration_is_ignored(self):
        self.assertNotIn("focus-outline-removed", rules("button { /* outline: none; */ color: red; }", ".css"))

    def test_inline_style_attribute_in_html(self):
        self.assertIn(("focus-outline-removed", 2), lint("<p>x</p>\n<button style=\"outline: none\">Go</button>\n", ".html"))

    def test_jsx_style_object(self):
        tsx = "const b = <button style={{ outline: 'none', color: 'red' }}>Go</button>;\n"
        self.assertIn("focus-outline-removed", rules(tsx, ".tsx"))

    def test_utility_class_without_and_with_focus_partner(self):
        self.assertIn("focus-outline-removed", rules('<a className="outline-none p-2">x</a>', ".jsx"))
        self.assertNotIn("focus-outline-removed", rules('<a className="outline-none focus-visible:ring-2">x</a>', ".jsx"))


class ClickOnStaticElementTests(unittest.TestCase):
    def test_div_with_onclick_in_jsx(self):
        jsx = "<div>\n  <div className=\"row\" onClick={() => open(a > b)}>Row</div>\n</div>\n"
        self.assertIn(("click-on-static-element", 2), lint(jsx, ".jsx"))

    def test_span_with_lowercase_onclick_in_html(self):
        self.assertIn("click-on-static-element", rules('<span onclick="go()">x</span>', ".html"))

    def test_role_without_tabindex_is_still_flagged(self):
        self.assertIn("click-on-static-element", rules('<div role="button" onClick={go}>x</div>', ".tsx"))

    def test_role_and_tabindex_pass(self):
        self.assertNotIn("click-on-static-element", rules('<div role="button" tabIndex={0} onClick={go}>x</div>', ".tsx"))

    def test_button_and_component_pass(self):
        src = '<button onClick={go}>x</button>\n<Card onClick={go} />\n'
        self.assertNotIn("click-on-static-element", rules(src, ".tsx"))

    def test_spread_props_are_not_guessed(self):
        self.assertNotIn("click-on-static-element", rules("<div {...rest} onClick={go} />", ".tsx"))

    def test_attribute_name_inside_a_value_does_not_count(self):
        # "role" and "tabindex" appear only inside a string value, so they are not attributes.
        src = '<div data-note="role tabindex=0" onclick="go()">x</div>'
        self.assertIn("click-on-static-element", rules(src, ".html"))

    def test_multiline_tag_reports_its_opening_line(self):
        src = "<main>\n<div\n  className=\"x\"\n  onClick={() => go()}\n>y</div>\n</main>\n"
        self.assertIn(("click-on-static-element", 2), lint(src, ".jsx"))


class TabindexTests(unittest.TestCase):
    def test_positive_values_flagged_in_html_and_jsx(self):
        self.assertIn("tabindex-positive", rules('<a href="#" tabindex="3">x</a>', ".html"))
        self.assertIn("tabindex-positive", rules("<input tabIndex={1} />", ".tsx"))

    def test_zero_and_minus_one_pass(self):
        src = '<div tabindex="0">a</div><div tabindex="-1">b</div><div tabIndex={-1}>c</div>'
        self.assertNotIn("tabindex-positive", rules(src, ".html"))
        self.assertNotIn("tabindex-positive", rules(src, ".jsx"))


class TransitionAllTests(unittest.TestCase):
    def test_explicit_all_shorthand_and_property(self):
        self.assertIn("transition-all", rules(".a { transition: all 0.3s ease; }", ".css"))
        self.assertIn("transition-all", rules(".a { transition-property: all; }", ".css"))
        self.assertIn("transition-all", rules(".a { transition: opacity .2s, all .3s; }", ".css"))

    def test_shorthand_without_property_means_all(self):
        self.assertIn("transition-all", rules(".a { transition: 200ms ease-out; }", ".css"))

    def test_named_properties_pass(self):
        css = ".a { transition: opacity 200ms ease, transform 200ms cubic-bezier(.2,.8,.2,1); }"
        self.assertNotIn("transition-all", rules(css, ".css"))

    def test_none_and_variables_pass(self):
        self.assertNotIn("transition-all", rules(".a { transition: none; } .b { transition: var(--t); }", ".css"))

    def test_words_containing_all_do_not_match(self):
        self.assertNotIn("transition-all", rules(".a { transition: allow-discrete opacity 1s; }", ".css"))

    def test_jsx_style_object_and_class(self):
        self.assertIn("transition-all", rules("<p style={{ transition: 'all 0.2s' }} />", ".tsx"))
        self.assertIn("transition-all", rules('<p className="transition-all duration-200" />', ".tsx"))


class ReducedMotionTests(unittest.TestCase):
    def test_moving_transition_without_query_is_flagged_once(self):
        css = ".a { transition: transform 200ms; }\n.b { transition: transform 300ms; }\n"
        found = lint(css, ".css")
        self.assertEqual([f for f in found if f[0] == "motion-no-reduced-query"], [("motion-no-reduced-query", 1)])

    def test_query_anywhere_in_file_passes(self):
        css = ".a { animation: spin 1s infinite; }\n@media (prefers-reduced-motion: reduce) { .a { animation: none; } }\n"
        self.assertNotIn("motion-no-reduced-query", rules(css, ".css"))

    def test_colour_transitions_and_fades_are_not_motion(self):
        css = (
            ".a { transition: color 150ms, background-color 150ms; }\n"
            "@keyframes fade { from { opacity: 0 } to { opacity: 1 } }\n"
            ".b { animation: fade 200ms ease-out; }\n"
        )
        self.assertNotIn("motion-no-reduced-query", rules(css, ".css"))

    def test_moving_keyframes_and_unknown_animation_names_count(self):
        self.assertIn("motion-no-reduced-query", rules("@keyframes slide { to { transform: translateX(10px) } }", ".css"))
        self.assertIn("motion-no-reduced-query", rules(".a { animation: defined-elsewhere 1s; }", ".scss"))

    def test_html_style_block(self):
        html = "<style>\n.x { animation: spin 1s infinite; }\n</style>\n"
        self.assertIn(("motion-no-reduced-query", 2), lint(html, ".html"))

    def test_rule_does_not_apply_to_component_files(self):
        # Motion in JSX is usually driven by a library with its own reduced-motion hook.
        self.assertNotIn("motion-no-reduced-query", rules("<p style={{ transition: 'transform 1s' }} />", ".tsx"))

    def test_commented_query_does_not_count(self):
        css = "/* @media (prefers-reduced-motion: reduce) {} */\n.a { transition: transform 1s; }\n"
        self.assertIn("motion-no-reduced-query", rules(css, ".css"))


class ImageDimensionTests(unittest.TestCase):
    def test_missing_both_or_one_dimension(self):
        self.assertIn("img-missing-dimensions", rules('<img src="a.png" alt="">', ".html"))
        self.assertIn("img-missing-dimensions", rules('<img src="a.png" alt="" width="40">', ".html"))
        self.assertIn("img-missing-dimensions", rules('<img src={src} alt="" />', ".jsx"))

    def test_width_and_height_pass_in_html_and_jsx(self):
        self.assertNotIn("img-missing-dimensions", rules('<img src="a.png" alt="" width="40" height="40">', ".html"))
        self.assertNotIn("img-missing-dimensions", rules('<img src={s} alt="" width={40} height={40} />', ".tsx"))

    def test_uppercase_html_attributes_and_aspect_ratio(self):
        self.assertNotIn("img-missing-dimensions", rules('<IMG SRC="a.png" ALT="" WIDTH="4" HEIGHT="3">', ".html"))
        self.assertNotIn("img-missing-dimensions", rules('<img src="a.png" alt="" style="aspect-ratio: 4 / 3">', ".html"))

    def test_component_named_image_is_not_an_img_tag(self):
        self.assertNotIn("img-missing-dimensions", rules('<Image src="a.png" alt="" />', ".tsx"))

    def test_width_inside_alt_text_does_not_count(self):
        self.assertIn("img-missing-dimensions", rules('<img src="a.png" alt="width=1 height=1">', ".html"))


class SuppressionTests(unittest.TestCase):
    def test_same_line_and_previous_line_comments(self):
        css = "button { outline: none; } /* ui-lint: ignore focus-outline-removed */\n"
        self.assertNotIn("focus-outline-removed", rules(css, ".css"))
        css = "/* ui-lint: ignore */\n.a { transition: all 1s; }\n"
        self.assertNotIn("transition-all", rules(css, ".css"))

    def test_naming_another_rule_does_not_suppress(self):
        css = "/* ui-lint: ignore tabindex-positive */\n.a { transition: all 1s; }\n"
        self.assertIn("transition-all", rules(css, ".css"))

    def test_disabled_rule(self):
        self.assertNotIn("transition-all", rules(".a { transition: all 1s; }", ".css", disabled=["transition-all"]))


class TokenCollectionTests(unittest.TestCase):
    def test_font_families_split_and_normalised(self):
        found = tokens('body { font-family: "Brand  Sans", system-ui, sans-serif; }', ".css")
        self.assertEqual(found["font-families"], {"brand sans", "system-ui", "sans-serif"})

    def test_radii_numbers_normalised_and_js_numbers_become_px(self):
        found = tokens(".a { border-radius: .50rem; } .b { border-top-left-radius: 8.0px; }", ".css")
        self.assertEqual(found["border-radii"], {"0.5rem", "8px"})
        self.assertEqual(tokens("<p style={{ borderRadius: 6 }} />", ".tsx")["border-radii"], {"6px"})

    def test_durations_converted_to_milliseconds(self):
        found = tokens(".a { transition: opacity .2s ease 50ms; animation-duration: 1s; }", ".css")
        self.assertEqual(found["durations"], {"200ms", "50ms", "1000ms"})

    def test_token_references_and_keywords_are_not_raw_values(self):
        found = tokens(".a { border-radius: var(--radius-md); font-family: inherit; }", ".css")
        self.assertNotIn("border-radii", found)
        self.assertNotIn("font-families", found)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name: str, text: str) -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text), encoding="utf-8")
        return path

    def test_help_and_list_rules_exit_zero(self):
        self.assertEqual(run_cli("--help")[0], 0)
        code, out, _ = run_cli("--list-rules")
        self.assertEqual(code, 0)
        for rule in ui_lint.RULES:
            self.assertIn(rule, out)

    def test_clean_folder_exits_zero(self):
        self.write("ok.css", "a:focus-visible { outline: 2px solid; }\n.a { transition: color 1s; }\n")
        code, out, _ = run_cli(str(self.dir))
        self.assertEqual(code, 0, out)
        self.assertIn("0 finding(s) in 1 file(s)", out)

    def test_findings_exit_one_with_file_and_line(self):
        path = self.write("bad.css", "p { color: red; }\n.a { transition: all 1s; }\n")
        code, out, _ = run_cli(str(path))
        self.assertEqual(code, 1)
        self.assertIn(f"{path}:2: transition-all:", out)

    def test_usage_errors_exit_two(self):
        self.assertEqual(run_cli()[0], 2)
        self.assertEqual(run_cli(str(self.dir / "missing.css"))[0], 2)
        self.write("notes.txt", "nothing to scan")
        self.assertEqual(run_cli(str(self.dir))[0], 2)
        self.write("a.css", "p { color: red; }")
        self.assertEqual(run_cli("--disable", "no-such-rule", str(self.dir))[0], 2)
        self.assertEqual(run_cli("--baseline", "x.json", "--save-baseline", "y.json", str(self.dir))[0], 2)
        self.assertEqual(run_cli("--baseline", str(self.dir / "absent.json"), str(self.dir))[0], 2)
        bad = self.write("bad.json", "[1, 2]")
        self.assertEqual(run_cli("--baseline", str(bad), str(self.dir))[0], 2)

    def test_skips_dependency_folders(self):
        self.write("node_modules/lib/x.css", ".a { transition: all 1s; }")
        self.write("src/ok.css", "p { color: red; }")
        code, out, _ = run_cli(str(self.dir))
        self.assertEqual(code, 0, out)

    def test_json_output(self):
        self.write("a.html", '<img src="a.png" alt="">')
        code, out, _ = run_cli("--json", str(self.dir))
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data["files"], 1)
        self.assertEqual(data["findings"][0]["rule"], "img-missing-dimensions")
        self.assertEqual(data["findings"][0]["line"], 1)

    def test_save_baseline_then_report_only_new_values(self):
        self.write("src/base.css", 'body { font-family: "Brand Sans", sans-serif; }\n.c { border-radius: 8px; transition: opacity 200ms; }\n')
        baseline = self.dir / "tokens.json"
        code, _, err = run_cli("--save-baseline", str(baseline), str(self.dir / "src"))
        self.assertEqual(code, 0)
        self.assertIn("saved baseline", err)
        saved = json.loads(baseline.read_text(encoding="utf-8"))
        self.assertEqual(saved["font-families"], ["brand sans", "sans-serif"])
        self.assertEqual(saved["border-radii"], ["8px"])
        self.assertEqual(saved["durations"], ["200ms"])

        # Unchanged code: no drift.
        self.assertEqual(run_cli("--baseline", str(baseline), str(self.dir / "src"))[0], 0)

        # Equivalent spellings (0.2s, quotes) are not drift; new values are, each with its line.
        new = self.write("src/new.css", (
            ".d { transition: opacity 0.2s; font-family: 'Brand Sans'; }\n"
            ".e { border-radius: 7px; }\n"
            ".f { font-family: Comic Serif; transition: opacity 350ms; }\n"
        ))
        code, out, _ = run_cli("--baseline", str(baseline), str(self.dir / "src"))
        self.assertEqual(code, 1)
        self.assertIn(f"{new}:2: token-drift: new border radius '7px'", out)
        self.assertIn(f"{new}:3: token-drift: new font family 'comic serif'", out)
        self.assertIn(f"{new}:3: token-drift: new motion time '350ms'", out)
        self.assertNotIn(f"{new}:1:", out)

    def test_drift_can_be_disabled(self):
        self.write("a.css", ".a { border-radius: 3px; }")
        baseline = self.write("tokens.json", json.dumps({"font-families": [], "border-radii": [], "durations": []}))
        self.assertEqual(run_cli("--baseline", str(baseline), str(self.dir / "a.css"))[0], 1)
        self.assertEqual(run_cli("--baseline", str(baseline), "--disable", "token-drift", str(self.dir / "a.css"))[0], 0)


class ScriptHygieneTests(unittest.TestCase):
    def test_standard_library_only(self):
        source = SCRIPT.read_text(encoding="utf-8")
        imports = {m.split(".")[0] for m in __import__("re").findall(r"^(?:from|import)\s+([\w.]+)", source, __import__("re").M)}
        allowed = {"__future__", "argparse", "bisect", "json", "os", "re", "sys", "pathlib", "typing"}
        self.assertLessEqual(imports, allowed)


if __name__ == "__main__":
    unittest.main()
