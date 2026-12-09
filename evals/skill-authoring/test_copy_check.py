"""Tests for skills/skill-authoring/scripts/copy_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/skill-authoring -t evals/skill-authoring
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

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "skill-authoring" / "scripts" / "copy_check.py"

_spec = importlib.util.spec_from_file_location("copy_check", SCRIPT)
copy_check = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = copy_check
assert _spec.loader is not None
_spec.loader.exec_module(copy_check)

SOURCE_TEXT = (
    "Before the first release, every maintainer reads the changelog aloud to the team, "
    "checks that each entry names the ticket it closes, and removes any line that only "
    "says a bug was fixed without saying which behaviour changed for the people who use it. "
    "The release is tagged only after the smoke tests pass on a clean machine."
)

ORIGINAL_TEXT = (
    "Our garden club meets on Thursday evenings in the library annex. Members bring seedlings "
    "to swap, and the treasurer keeps a jar of coins for compost. Newcomers are welcome; "
    "please bring gloves, a trowel and patience, because the tomato debate can run late."
)


def tokens(prefix: str, count: int) -> list[str]:
    return [f"{prefix}{n}" for n in range(count)]


class Folder:
    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp(prefix="copy-check-test-"))

    def put(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def cleanup(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)


def run_main(*args: object) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = copy_check.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class Tokeniser(unittest.TestCase):
    def test_case_punctuation_and_markup_are_ignored(self) -> None:
        plain = copy_check.words_of("the quick brown fox")
        dressed = copy_check.words_of("**The** _quick_, <em>brown</em> `fox`!")
        self.assertEqual(plain, dressed)

    def test_apostrophes_straight_and_curly_compare_equal(self) -> None:
        self.assertEqual(copy_check.words_of("don't"), copy_check.words_of("don’t"))
        self.assertEqual(copy_check.words_of("don't"), ["dont"])

    def test_markdown_link_target_is_dropped(self) -> None:
        self.assertEqual(copy_check.words_of("see [the guide](https://docs.example/a/b) now"),
                         ["see", "the", "guide", "now"])

    def test_less_than_comparisons_are_not_treated_as_tags(self) -> None:
        self.assertEqual(copy_check.words_of("if a < b and c > d"), ["if", "a", "b", "and", "c", "d"])

    def test_longest_shared_run(self) -> None:
        a = "x y one two three four z".split()
        b = "q one two three four r one two".split()
        self.assertEqual(copy_check.longest_shared_run(a, b), 4)
        self.assertEqual(copy_check.longest_shared_run([], b), 0)


class CheckFunction(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Folder()
        self.source = self.folder.put("src/source.md", SOURCE_TEXT)

    def tearDown(self) -> None:
        self.folder.cleanup()

    def check(self, text: str, **limits: float) -> dict:
        candidate = self.folder.put("cand/candidate.md", text)
        rows = copy_check.check([candidate], [self.source],
                                limits.get("max_overlap", 0.10), int(limits.get("max_run", 12)))
        return rows[0]

    def test_identical_text_fails(self) -> None:
        row = self.check(SOURCE_TEXT)
        self.assertFalse(row["pass"])
        self.assertEqual(row["overlap"], 1.0)
        self.assertEqual(row["longest_run"], len(copy_check.words_of(SOURCE_TEXT)))

    def test_original_text_passes(self) -> None:
        row = self.check(ORIGINAL_TEXT)
        self.assertTrue(row["pass"], row)
        self.assertEqual(row["overlap"], 0.0)
        self.assertLess(row["longest_run"], 4)

    def test_reformatted_copy_is_still_detected(self) -> None:
        reformatted = (
            "## Before the first release\n\n"
            "- Every **maintainer** reads the *changelog* ALOUD to the team;\n"
            "- checks that each entry names the [ticket](https://tracker.example/1) it closes —\n"
            "  and removes any line that <strong>only</strong> says a bug was fixed\n"
            "```\nwithout saying which behaviour changed for the people who use it\n```\n"
            "> The release is tagged only after the smoke-tests pass on a clean machine.\n"
        )
        row = self.check(reformatted)
        self.assertFalse(row["pass"], row)
        self.assertGreater(row["overlap"], 0.5)
        self.assertGreaterEqual(row["longest_run"], 12)

    def test_run_threshold_boundary(self) -> None:
        source_words = tokens("s", 40)
        self.source.write_text(" ".join(source_words), encoding="utf-8")
        eleven = " ".join(tokens("c", 30) + source_words[5:16] + tokens("d", 30))
        twelve = " ".join(tokens("c", 30) + source_words[5:17] + tokens("d", 30))
        # The shared runs also create a few shingles; lift the overlap limit to isolate the run rule.
        self.assertTrue(self.check(eleven, max_overlap=1.0)["pass"])
        self.assertFalse(self.check(twelve, max_overlap=1.0)["pass"])
        self.assertTrue(self.check(twelve, max_overlap=1.0, max_run=13)["pass"])

    def test_overlap_threshold_boundary(self) -> None:
        source_words = tokens("s", 40)
        self.source.write_text(" ".join(source_words), encoding="utf-8")
        # 100 words, 15 copied in one run: 93 shingles, 8 shared, overlap about 8.6 %.
        text = " ".join(source_words[:15] + tokens("c", 85))
        row = self.check(text, max_run=100)
        self.assertAlmostEqual(row["overlap"], round(8 / 93, 4))
        self.assertTrue(row["pass"])
        self.assertFalse(self.check(text, max_run=100, max_overlap=0.08)["pass"])

    def test_run_is_measured_against_one_source_at_a_time(self) -> None:
        a_words, b_words = tokens("a", 20), tokens("b", 20)
        self.source.write_text(" ".join(a_words), encoding="utf-8")
        other = self.folder.put("src/other.md", " ".join(b_words))
        candidate = self.folder.put("cand/split.md", " ".join(a_words[:8] + b_words[:8]))
        row = copy_check.check([candidate], [self.source, other], 1.0, 12)[0]
        self.assertEqual(row["longest_run"], 8)
        self.assertTrue(row["pass"])

    def test_short_and_empty_candidates(self) -> None:
        self.assertTrue(self.check("")["pass"])
        self.assertTrue(self.check("before the first release")["pass"])


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Folder()
        self.source = self.folder.put("upstream/guide.md", SOURCE_TEXT)

    def tearDown(self) -> None:
        self.folder.cleanup()

    def test_exit_zero_when_everything_passes(self) -> None:
        cand = self.folder.put("mine/notes.md", ORIGINAL_TEXT)
        code, out, _ = run_main("--source", self.source, "--candidate", cand)
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("PASS "), out)

    def test_exit_one_when_any_candidate_fails(self) -> None:
        good = self.folder.put("mine/good.md", ORIGINAL_TEXT)
        bad = self.folder.put("mine/bad.md", SOURCE_TEXT)
        code, out, _ = run_main("--source", self.source, "--candidate", good, "--candidate", bad)
        self.assertEqual(code, 1)
        self.assertIn("PASS", out)
        self.assertIn("FAIL", out)

    def test_exit_two_for_missing_path(self) -> None:
        code, _, err = run_main("--source", self.folder.root / "absent", "--candidate", self.source)
        self.assertEqual(code, 2)
        self.assertIn("no such file or folder", err)

    def test_exit_two_when_no_text_files(self) -> None:
        empty = self.folder.root / "binaries"
        empty.mkdir()
        (empty / "image.png").write_bytes(b"\x89PNG")
        code, _, err = run_main("--source", self.source, "--candidate", empty)
        self.assertEqual(code, 2)
        self.assertIn("no readable text files", err)

    def test_exit_two_for_missing_required_option(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            copy_check.main(["--candidate", str(self.source)])
        self.assertEqual(caught.exception.code, 2)

    def test_folder_recursion_and_suffix_filter(self) -> None:
        self.folder.put("mine/SKILL.md", ORIGINAL_TEXT)
        self.folder.put("mine/references/deep/topic.md", SOURCE_TEXT)
        self.folder.put("mine/scripts/tool.py", "# " + ORIGINAL_TEXT)
        self.folder.put("mine/assets/logo.svg", SOURCE_TEXT)  # not a text suffix: skipped
        code, out, _ = run_main("--source", self.folder.root / "upstream",
                                "--candidate", self.folder.root / "mine", "--json")
        self.assertEqual(code, 1)
        rows = {Path(row["candidate"]).name: row for row in json.loads(out)}
        self.assertEqual(set(rows), {"SKILL.md", "topic.md", "tool.py"})
        self.assertFalse(rows["topic.md"]["pass"])
        self.assertTrue(rows["SKILL.md"]["pass"])

    def test_json_output_shape(self) -> None:
        cand = self.folder.put("mine/copy.md", SOURCE_TEXT)
        code, out, _ = run_main("--source", self.folder.root / "upstream", "--candidate", cand, "--json")
        self.assertEqual(code, 1)
        rows = json.loads(out)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(set(row), {"candidate", "words", "overlap", "longest_run", "longest_run_source", "pass"})
        self.assertEqual(Path(row["longest_run_source"]).name, "guide.md")
        self.assertIs(row["pass"], False)

    def test_threshold_flags_change_the_verdict(self) -> None:
        source_words = tokens("s", 40)
        self.source.write_text(" ".join(source_words), encoding="utf-8")
        cand = self.folder.put("mine/partial.md", " ".join(source_words[:12] + tokens("c", 88)))
        code, _, _ = run_main("--source", self.source, "--candidate", cand)
        self.assertEqual(code, 1)
        code, _, _ = run_main("--source", self.source, "--candidate", cand, "--max-run", "13")
        self.assertEqual(code, 0)

    def test_repeatable_sources_are_combined(self) -> None:
        extra = self.folder.put("upstream2/more.md", ORIGINAL_TEXT)
        cand = self.folder.put("mine/garden.md", ORIGINAL_TEXT)
        code, _, _ = run_main("--source", self.source, "--candidate", cand)
        self.assertEqual(code, 0)
        code, _, _ = run_main("--source", self.source, "--source", extra, "--candidate", cand)
        self.assertEqual(code, 1)

    def test_help_exits_zero(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--max-overlap", result.stdout)


if __name__ == "__main__":
    unittest.main()
