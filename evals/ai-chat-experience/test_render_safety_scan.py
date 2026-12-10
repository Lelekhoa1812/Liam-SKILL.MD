"""Tests for skills/ai-chat-experience/scripts/render_safety_scan.py.

Run from the repository root:
    python3 -m unittest discover -s evals/ai-chat-experience -t evals/ai-chat-experience
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "ai-chat-experience" / "scripts" / "render_safety_scan.py"


def load():
    spec = importlib.util.spec_from_file_location("render_safety_scan", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["render_safety_scan"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


scan = load()


def rules(text: str) -> list[str]:
    return [f["rule"] for f in scan.scan_text(text, "x.tsx")]


def severities(text: str) -> list[str]:
    return [f["severity"] for f in scan.scan_text(text, "x.tsx")]


class ScanText(unittest.TestCase):
    def test_react_dangerous_html(self) -> None:
        self.assertEqual(rules('<div dangerouslySetInnerHTML={{ __html: reply }} />'), ["react-dangerous-html"])

    def test_vue_v_html(self) -> None:
        self.assertEqual(rules('<div v-html="message.text"></div>'), ["vue-v-html"])

    def test_vue_v_html_lookalike_attribute_ignored(self) -> None:
        self.assertEqual(rules('<div data-v-html="x"></div>'), [])

    def test_svelte_html_tag(self) -> None:
        self.assertEqual(rules("<p>{@html reply}</p>"), ["svelte-html-tag"])

    def test_angular_binding_and_bypass(self) -> None:
        self.assertEqual(rules('<div [innerHTML]="reply"></div>'), ["angular-html-binding"])
        self.assertEqual(rules("this.safe = s.bypassSecurityTrustHtml(reply);"), ["angular-trust-bypass"])

    def test_inner_html_assignment(self) -> None:
        self.assertEqual(rules("bubble.innerHTML = chunk;"), ["dom-html-assignment"])

    def test_inner_html_append(self) -> None:
        self.assertEqual(rules("bubble.innerHTML += chunk;"), ["dom-html-assignment"])

    def test_outer_html_assignment(self) -> None:
        self.assertEqual(rules("node.outerHTML = html;"), ["dom-html-assignment"])

    def test_inner_html_read_and_compare_ignored(self) -> None:
        self.assertEqual(rules("const before = bubble.innerHTML;"), [])
        self.assertEqual(rules("if (bubble.innerHTML === last) return;"), [])
        self.assertEqual(rules("if (bubble.innerHTML == last) return;"), [])

    def test_clearing_inner_html_ignored(self) -> None:
        self.assertEqual(rules('list.innerHTML = "";'), [])
        self.assertEqual(rules("list.innerHTML = ''"), [])

    def test_insert_adjacent_html(self) -> None:
        self.assertEqual(rules('el.insertAdjacentHTML("beforeend", reply)'), ["dom-insert-html"])

    def test_document_write(self) -> None:
        self.assertEqual(rules("document.write(reply)"), ["document-write"])
        self.assertEqual(rules("document.writeln(reply)"), ["document-write"])

    def test_contextual_fragment(self) -> None:
        self.assertEqual(rules("range.createContextualFragment(reply)"), ["contextual-fragment"])

    def test_iframe_srcdoc(self) -> None:
        self.assertEqual(rules("<iframe srcdoc={preview} />"), ["iframe-srcdoc"])
        self.assertEqual(rules('<iframe :srcdoc="preview"></iframe>'), ["iframe-srcdoc"])
        self.assertEqual(rules("frame.srcdoc = preview;"), ["iframe-srcdoc"])

    def test_rehype_raw_plugin(self) -> None:
        self.assertEqual(rules('import rehypeRaw from "rehype-raw";'), ["markdown-raw-html-plugin"])
        self.assertEqual(rules("<Markdown rehypePlugins={[rehypeRaw]}>{text}</Markdown>"),
                         ["markdown-raw-html-plugin"])

    def test_allow_dangerous_html(self) -> None:
        self.assertEqual(rules("toHast(tree, { allowDangerousHtml: true })"), ["markdown-dangerous-html"])

    def test_allow_dangerous_html_false_ignored(self) -> None:
        self.assertEqual(rules("toHast(tree, { allowDangerousHtml: false })"), [])

    def test_html_true_in_markdown_file(self) -> None:
        text = 'import MarkdownIt from "markdown-it";\nconst md = new MarkdownIt({ html: true, linkify: true });'
        self.assertEqual(rules(text), ["markdown-html-enabled"])

    def test_html_true_outside_markdown_ignored(self) -> None:
        self.assertEqual(rules("const opts = { html: true, css: false };"), [])

    def test_escape_and_sanitize_false(self) -> None:
        self.assertEqual(rules("render(text, { escapeHtml: false })"), ["markdown-escape-off"])
        self.assertEqual(rules("marked(text, { sanitize: false })"), ["markdown-escape-off"])

    def test_code_from_string(self) -> None:
        self.assertEqual(rules("const fn = new Function(reply);"), ["code-from-string"])
        self.assertEqual(rules("eval(reply)"), ["code-from-string"])

    def test_method_named_eval_ignored(self) -> None:
        self.assertEqual(rules("model.eval(batch)"), [])
        self.assertEqual(rules("const retrieval = evaluate(x)"), [])

    def test_sanitiser_nearby_lowers_to_review(self) -> None:
        text = "const clean = DOMPurify.sanitize(reply);\n\nbubble.innerHTML = clean;"
        self.assertEqual(severities(text), ["review"])

    def test_sanitiser_far_away_stays_high(self) -> None:
        text = "const clean = sanitize(reply);\n\n\n\n\nbubble.innerHTML = clean;"
        self.assertEqual(severities(text), ["high"])

    def test_sanitize_html_call_on_same_line(self) -> None:
        self.assertEqual(severities("<div dangerouslySetInnerHTML={{ __html: sanitizeHtml(reply) }} />"), ["review"])

    def test_commented_out_lines_ignored(self) -> None:
        text = "// bubble.innerHTML = chunk;\n/* el.innerHTML = x */\n * el.innerHTML = y\n<!-- <div v-html=\"x\"> -->"
        self.assertEqual(rules(text), [])

    def test_ignore_marker_with_reason_suppresses(self) -> None:
        self.assertEqual(rules("el.innerHTML = TEMPLATE; // render-safety: ignore static template from our bundle"), [])

    def test_ignore_marker_on_comment_line_above(self) -> None:
        text = "// render-safety: ignore static icon markup we ship\nicon.innerHTML = ICON_SVG;"
        self.assertEqual(rules(text), [])

    def test_ignore_marker_without_reason_is_reported(self) -> None:
        found = rules("el.innerHTML = reply; // render-safety: ignore")
        self.assertIn("dom-html-assignment", found)
        self.assertIn("ignore-without-reason", found)

    def test_ignore_marker_in_jsx_comment_without_reason(self) -> None:
        found = rules("<div dangerouslySetInnerHTML={{ __html: x }} /> {/* render-safety: ignore */}")
        self.assertIn("ignore-without-reason", found)

    def test_marker_above_does_not_cover_code_line_with_its_own_sink(self) -> None:
        text = "a.innerHTML = T; // render-safety: ignore static template\nb.innerHTML = reply;"
        findings = scan.scan_text(text, "x.ts")
        self.assertEqual([(f["line"], f["rule"]) for f in findings], [(2, "dom-html-assignment")])

    def test_line_numbers_and_snippet(self) -> None:
        text = "a\nb\nel.innerHTML = reply;\n"
        finding = scan.scan_text(text, "x.ts")[0]
        self.assertEqual(finding["line"], 3)
        self.assertEqual(finding["snippet"], "el.innerHTML = reply;")

    def test_long_snippet_is_trimmed(self) -> None:
        finding = scan.scan_text("el.innerHTML = " + "x" * 300 + ";", "x.ts")[0]
        self.assertLessEqual(len(finding["snippet"]), 120)

    def test_safe_rendering_has_no_findings(self) -> None:
        text = ('import Markdown from "react-markdown";\n'
                "export const Reply = ({ text }) => <Markdown skipHtml>{text}</Markdown>;\n"
                "bubble.textContent = chunk;\n")
        self.assertEqual(rules(text), [])


class ScanPaths(unittest.TestCase):
    def test_walks_folders_and_skips_vendor_and_minified(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "src").mkdir()
            (root / "src" / "Chat.vue").write_text('<div v-html="reply"></div>\n', encoding="utf-8")
            (root / "node_modules" / "lib").mkdir(parents=True)
            (root / "node_modules" / "lib" / "a.js").write_text("el.innerHTML = x;\n", encoding="utf-8")
            (root / "dist").mkdir()
            (root / "dist" / "b.js").write_text("el.innerHTML = x;\n", encoding="utf-8")
            (root / "src" / "c.min.js").write_text("el.innerHTML = x;\n", encoding="utf-8")
            (root / "src" / "notes.txt").write_text("el.innerHTML = x;\n", encoding="utf-8")
            findings, scanned, skipped = scan.scan_paths([root])
        self.assertEqual([(f["path"], f["line"]) for f in findings], [("src/Chat.vue", 1)])
        self.assertEqual(scanned, 1)
        self.assertEqual(skipped, 0)

    def test_exclude_glob(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Chat.test.tsx").write_text("el.innerHTML = x;\n", encoding="utf-8")
            (root / "Chat.tsx").write_text("el.innerHTML = x;\n", encoding="utf-8")
            findings, _, _ = scan.scan_paths([root], ["*.test.tsx"])
        self.assertEqual([f["path"] for f in findings], ["Chat.tsx"])

    def test_large_file_is_skipped(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "bundle.js"
            big.write_text("el.innerHTML = x;\n" + "a" * (scan.MAX_BYTES + 10), encoding="utf-8")
            findings, scanned, skipped = scan.scan_paths([Path(tmp)])
        self.assertEqual((findings, scanned, skipped), ([], 0, 1))

    def test_non_utf8_file_does_not_crash(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy.js"
            path.write_bytes(b"\xff\xfeel.innerHTML = x;\n")
            findings, scanned, _ = scan.scan_paths([path])
        self.assertEqual(scanned, 1)
        self.assertEqual([f["rule"] for f in findings], ["dom-html-assignment"])


class CommandLine(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_exit_0_when_clean(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.ts").write_text("bubble.textContent = chunk;\n", encoding="utf-8")
            result = self.run_cli(tmp)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_exit_1_and_path_line_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.ts").write_text("x\nbubble.innerHTML = chunk;\n", encoding="utf-8")
            result = self.run_cli(tmp)
        self.assertEqual(result.returncode, 1)
        self.assertIn("a.ts:2: high: dom-html-assignment", result.stdout)

    def test_review_only_passes_unless_strict(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.ts").write_text("el.innerHTML = sanitize(reply);\n", encoding="utf-8")
            self.assertEqual(self.run_cli(tmp).returncode, 0)
            self.assertEqual(self.run_cli(tmp, "--strict").returncode, 1)

    def test_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "a.svelte").write_text("<p>{@html reply}</p>\n", encoding="utf-8")
            result = self.run_cli(tmp, "--json")
        data = json.loads(result.stdout)
        self.assertFalse(data["ok"])
        self.assertEqual(data["high"], 1)
        self.assertEqual(data["findings"][0]["rule"], "svelte-html-tag")

    def test_exit_2_on_missing_path(self) -> None:
        result = self.run_cli("/nonexistent/src")
        self.assertEqual(result.returncode, 2)
        self.assertIn("path not found", result.stderr)

    def test_help(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
