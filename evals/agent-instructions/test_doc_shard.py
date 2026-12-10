"""Tests for skills/agent-instructions/scripts/doc_shard.py.

Run from the repository root:
    python3 -m unittest discover -s evals/agent-instructions -t evals/agent-instructions
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "agent-instructions" / "scripts" / "doc_shard.py"

spec = importlib.util.spec_from_file_location("doc_shard", SCRIPT)
shard = importlib.util.module_from_spec(spec)
sys.modules["doc_shard"] = shard
assert spec.loader is not None
spec.loader.exec_module(shard)

DOC = """# Billing spec

Intro paragraph.

## Pricing

Plans and prices.

```markdown
## Not a heading inside a fence
```

### Discounts

Ten percent off.

## Invoicing

Invoices go out monthly.

~~~
# also not a heading
~~~

## Refunds

Refunds within 30 days.
"""


def run(*args: str) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = shard.main(list(args))
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write(self, name: str, text: str, newline: str = "\n") -> Path:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.replace("\n", newline).encode("utf-8"))
        return path

    def split(self, path: Path, *extra: str) -> tuple[int, Path]:
        out = self.dir / (path.stem + "-parts")
        code, _out, err = run("split", str(path), "--out", str(out), *extra)
        return code, out

    def manifest(self, out: Path) -> dict:
        return json.loads((out / ".doc_shard.json").read_text(encoding="utf-8"))


class Headings(Base):
    def test_fenced_headings_are_skipped(self) -> None:
        heads = shard.scan_headings(shard.split_lines(DOC))
        titles = [h.title for h in heads]
        self.assertEqual(titles, ["Billing spec", "Pricing", "Discounts", "Invoicing", "Refunds"])

    def test_setext_headings(self) -> None:
        text = "Title\n=====\n\nPara line one\nline two\n---\n\ntext\n\n- item\n---\n"
        heads = shard.scan_headings(shard.split_lines(text))
        self.assertEqual([(h.level, h.title) for h in heads], [(1, "Title"), (2, "Para line one line two")])
        self.assertEqual(heads[1].start, 3)

    def test_thematic_break_after_blank_is_not_a_heading(self) -> None:
        heads = shard.scan_headings(shard.split_lines("# A\n\ntext\n\n---\n\nmore\n"))
        self.assertEqual([h.title for h in heads], ["A"])

    def test_html_comment_hides_headings(self) -> None:
        heads = shard.scan_headings(shard.split_lines("# A\n<!--\n## hidden\n-->\n## B\n"))
        self.assertEqual([h.title for h in heads], ["A", "B"])

    def test_front_matter_is_not_scanned(self) -> None:
        heads = shard.scan_headings(shard.split_lines("---\ntitle: x\n---\n# Real\n"))
        self.assertEqual([h.title for h in heads], ["Real"])

    def test_hash_without_space_and_indented_code_are_not_headings(self) -> None:
        heads = shard.scan_headings(shard.split_lines("#hashtag\n\n    # indented code\n\n# Yes #\n"))
        self.assertEqual([h.title for h in heads], ["Yes"])

    def test_longer_fence_needs_matching_close(self) -> None:
        text = "````\n```\n# inside\n```\n# still inside\n````\n# outside\n"
        heads = shard.scan_headings(shard.split_lines(text))
        self.assertEqual([h.title for h in heads], ["outside"])

    def test_unclosed_fence_runs_to_end(self) -> None:
        heads = shard.scan_headings(shard.split_lines("# A\n```\n# B\n"))
        self.assertEqual([h.title for h in heads], ["A"])


class Helpers(unittest.TestCase):
    def test_split_lines_round_trips(self) -> None:
        for text in ["a\nb\n", "a\r\nb", "a\rb\r", "", "x", "form\x0cfeed\n", "line sep\n"]:
            self.assertEqual("".join(shard.split_lines(text)), text)
        self.assertEqual(len(shard.split_lines("form\x0cfeed\n")), 1)

    def test_slugify(self) -> None:
        self.assertEqual(shard.slugify("Pricing & Plans (v2)"), "pricing-plans")
        self.assertEqual(shard.slugify("Café `config`"), "cafe-config")
        self.assertEqual(shard.slugify("!!!"), "section")
        self.assertLessEqual(len(shard.slugify("x" * 200)), 60)

    def test_anchor_slug(self) -> None:
        self.assertEqual(shard.anchor_slug("Refunds & Credits"), "refunds--credits")
        self.assertEqual(shard.anchor_slug("Use `make test`"), "use-make-test")
        self.assertEqual(shard.anchor_slug("See [docs](x.md)"), "see-docs")

    def test_first_difference(self) -> None:
        self.assertEqual(shard.first_difference("abc", "abd"), 2)
        self.assertEqual(shard.first_difference("ab", "abc"), 2)


class Split(Base):
    def test_split_round_trips_and_names_parts(self) -> None:
        src = self.write("spec.md", DOC)
        code, out = self.split(src)
        self.assertEqual(code, 0)
        files = [p["file"] for p in self.manifest(out)["parts"]]
        self.assertEqual(files, ["billing-spec.md", "pricing.md", "invoicing.md", "refunds.md"])
        bodies = []
        for name in files:
            raw = (out / name).read_text(encoding="utf-8")
            self.assertTrue(raw.startswith("<!-- doc_shard: generated from spec.md lines "))
            bodies.append(raw.split("\n", 1)[1])
        self.assertEqual("".join(bodies), DOC)
        self.assertEqual(src.read_text(encoding="utf-8"), DOC, "the original must not change")

    def test_fenced_heading_stays_inside_its_part(self) -> None:
        src = self.write("spec.md", DOC)
        _code, out = self.split(src)
        self.assertIn("## Not a heading inside a fence", (out / "pricing.md").read_text(encoding="utf-8"))
        self.assertIn("# also not a heading", (out / "invoicing.md").read_text(encoding="utf-8"))

    def test_index_lists_parts_ranges_and_subheadings(self) -> None:
        src = self.write("spec.md", DOC)
        _code, out = self.split(src)
        index = (out / "index.md").read_text(encoding="utf-8")
        self.assertIn("[Pricing](pricing.md) (lines 5-16", index)
        self.assertIn("[Discounts](pricing.md#discounts)", index)
        self.assertIn("Source of truth: [spec.md](../spec.md)", index)
        self.assertLess(index.index("Pricing"), index.index("Refunds"))

    def test_level_one_cut(self) -> None:
        src = self.write("spec.md", DOC)
        code, out = self.split(src, "--level", "1")
        self.assertEqual(code, 0)
        self.assertEqual(len(self.manifest(out)["parts"]), 1)

    def test_level_three_cut(self) -> None:
        src = self.write("spec.md", DOC)
        _code, out = self.split(src, "--level", "3")
        self.assertIn("discounts.md", [p["file"] for p in self.manifest(out)["parts"]])

    def test_preamble_and_front_matter(self) -> None:
        src = self.write("spec.md", "---\ntitle: x\n---\nLoose intro.\n\n## A\n\na\n")
        _code, out = self.split(src)
        parts = self.manifest(out)["parts"]
        self.assertEqual(parts[0]["file"], "preamble.md")
        self.assertIn("title: x", (out / "preamble.md").read_text(encoding="utf-8"))

    def test_duplicate_titles_get_unique_names(self) -> None:
        src = self.write("spec.md", "## Notes\n\na\n\n## Notes\n\nb\n\n## Index\n\nc\n")
        _code, out = self.split(src)
        files = [p["file"] for p in self.manifest(out)["parts"]]
        self.assertEqual(files, ["notes.md", "notes-2.md", "index-2.md"])

    def test_crlf_is_preserved(self) -> None:
        src = self.write("spec.md", DOC, newline="\r\n")
        code, out = self.split(src)
        self.assertEqual(code, 0)
        raw = (out / "pricing.md").read_bytes()
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertEqual(run("check", str(out))[0], 0)

    def test_no_trailing_newline_round_trips(self) -> None:
        src = self.write("spec.md", "## A\n\na\n\n## B\n\nlast line")
        code, out = self.split(src)
        self.assertEqual(code, 0)
        self.assertEqual(run("check", str(out))[0], 0)

    def test_min_chars_merges_small_parts(self) -> None:
        src = self.write("spec.md", "## A\n\n" + "a" * 500 + "\n\n## Tiny\n\nx\n\n## C\n\n" + "c" * 500 + "\n")
        _code, out = self.split(src, "--min-chars", "100")
        parts = self.manifest(out)["parts"]
        self.assertEqual([p["title"] for p in parts], ["A", "C"])
        self.assertIn("## Tiny", (out / "a.md").read_text(encoding="utf-8"))
        self.assertEqual(run("check", str(out))[0], 0)

    def test_dry_run_writes_nothing(self) -> None:
        src = self.write("spec.md", DOC)
        out = self.dir / "dry"
        code, stdout, _ = run("split", str(src), "--out", str(out), "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("pricing.md", stdout)
        self.assertFalse(out.exists())

    def test_default_out_folder_is_beside_the_file(self) -> None:
        src = self.write("docs/spec.md", DOC)
        code, _o, _e = run("split", str(src))
        self.assertEqual(code, 0)
        self.assertTrue((self.dir / "docs" / "spec" / "index.md").is_file())

    def test_no_heading_at_level_is_input_error(self) -> None:
        src = self.write("spec.md", "plain text\n\n### deep only\n")
        code, _o, err = run("split", str(src), "--out", str(self.dir / "o"), "--level", "2")
        self.assertEqual(code, 2)
        self.assertIn("no headings", err)

    def test_bad_level_missing_file_and_non_utf8(self) -> None:
        src = self.write("spec.md", DOC)
        self.assertEqual(run("split", str(src), "--level", "7")[0], 2)
        self.assertEqual(run("split", str(self.dir / "missing.md"))[0], 2)
        bad = self.dir / "bad.md"
        bad.write_bytes(b"# A\n\xff\xfe\n")
        self.assertEqual(run("split", str(bad))[0], 2)

    def test_refuses_foreign_or_own_folder(self) -> None:
        src = self.write("spec.md", DOC)
        foreign = self.dir / "foreign"
        foreign.mkdir()
        (foreign / "notes.md").write_text("keep me", encoding="utf-8")
        self.assertEqual(run("split", str(src), "--out", str(foreign), "--force")[0], 2)
        self.assertEqual((foreign / "notes.md").read_text(encoding="utf-8"), "keep me")
        self.assertEqual(run("split", str(src), "--out", str(self.dir))[0], 2)

    def test_regenerate_needs_force_and_removes_old_parts(self) -> None:
        src = self.write("spec.md", DOC)
        _code, out = self.split(src)
        self.assertEqual(self.split(src)[0], 2)
        src.write_text(DOC.replace("## Refunds", "## Returns"), encoding="utf-8")
        code, out = self.split(src, "--force")
        self.assertEqual(code, 0)
        self.assertFalse((out / "refunds.md").exists())
        self.assertTrue((out / "returns.md").exists())


class Check(Base):
    def setUp(self) -> None:
        super().setUp()
        self.src = self.write("spec.md", DOC)
        _code, self.out = self.split(self.src)

    def test_clean_folder_passes(self) -> None:
        code, stdout, _ = run("check", str(self.out))
        self.assertEqual(code, 0)
        self.assertIn("ok", stdout)

    def test_changed_original_is_stale(self) -> None:
        self.src.write_text(DOC.replace("monthly", "weekly"), encoding="utf-8")
        code, stdout, _ = run("check", str(self.out), "--json")
        self.assertEqual(code, 1)
        problems = json.loads(stdout)["problems"]
        self.assertTrue(any("original changed" in p and "line 19" in p for p in problems), problems)

    def test_hand_edited_part(self) -> None:
        part = self.out / "pricing.md"
        part.write_text(part.read_text(encoding="utf-8") + "extra\n", encoding="utf-8")
        code, stdout, _ = run("check", str(self.out))
        self.assertEqual(code, 1)
        self.assertIn("edited by hand", stdout)

    def test_removed_header_line(self) -> None:
        part = self.out / "pricing.md"
        part.write_text(part.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
        self.assertEqual(run("check", str(self.out))[0], 1)

    def test_missing_part_index_and_stray_file(self) -> None:
        (self.out / "refunds.md").unlink()
        (self.out / "index.md").unlink()
        (self.out / "new-topic.md").write_text("# New\n", encoding="utf-8")
        code, stdout, _ = run("check", str(self.out), "--json")
        problems = " ".join(json.loads(stdout)["problems"])
        self.assertEqual(code, 1)
        self.assertIn("refunds.md", problems)
        self.assertIn("index.md is missing", problems)
        self.assertIn("new-topic.md", problems)

    def test_missing_original(self) -> None:
        self.src.unlink()
        code, stdout, _ = run("check", str(self.out))
        self.assertEqual(code, 1)
        self.assertIn("missing", stdout)

    def test_not_a_split_folder_is_input_error(self) -> None:
        other = self.dir / "other"
        other.mkdir()
        self.assertEqual(run("check", str(other))[0], 2)
        self.assertEqual(run("check", str(self.dir / "nope"))[0], 2)
        (other / ".doc_shard.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(run("check", str(other))[0], 2)


class Outline(Base):
    def test_outline_json(self) -> None:
        src = self.write("spec.md", DOC)
        code, stdout, _ = run("outline", str(src), "--json")
        data = json.loads(stdout)
        self.assertEqual(code, 0)
        self.assertEqual([h["title"] for h in data["headings"]][:2], ["Billing spec", "Pricing"])
        self.assertFalse(data["worth_splitting"])
        self.assertEqual([lv["level"] for lv in data["levels"]], [1, 2, 3])

    def test_outline_suggests_level_that_fits(self) -> None:
        big = "# Doc\n\n" + "".join(f"## Part {i}\n\n" + ("word " * 400) + "\n\n" for i in range(30))
        src = self.write("big.md", big)
        _code, stdout, _ = run("outline", str(src), "--json", "--target-chars", "3000")
        data = json.loads(stdout)
        self.assertEqual(data["suggested_level"], 2)
        self.assertTrue(data["worth_splitting"])

    def test_help_and_usage_errors(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("outline", result.stdout)
        result = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
