"""Tests for skills/plain-technical-writing/scripts/prose_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/plain-technical-writing -t evals/plain-technical-writing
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
SCRIPT = ROOT / "skills" / "plain-technical-writing" / "scripts" / "prose_check.py"

_spec = importlib.util.spec_from_file_location("prose_check", SCRIPT)
prose_check = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = prose_check
assert _spec.loader is not None
_spec.loader.exec_module(prose_check)

WORDY = """---
title: It's important to note that front matter is skipped
---
# Release update

Hi team! Just wanted to give a quick update. It's important to note that the build is really fast now.
The migration was applied by the on-call engineer in order to unblock the release.

> It's important to note that this quote is left as written.

```sh
# it's important to note that code is skipped
make migrate
```

    indented code: it's important to note that this is skipped

- We leverage a robust, seamless pipeline.
- See `in order to` and https://example.com/in-order-to for details.

<!-- it's important to note that comments are skipped -->
Let me know if you have any questions!
"""


def lint(text: str, **kwargs) -> list:
    options = {"max_words": 30, "passive": True, "include_quotes": False}
    options.update(kwargs)
    return prose_check.lint("t.md", text, **options)


def categories(findings: list) -> list[tuple[int, str]]:
    return [(f.line, f.category) for f in findings]


def run_cli(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True,
                          input=stdin, timeout=60)


class Lint(unittest.TestCase):
    def setUp(self) -> None:
        self.findings = lint(WORDY)
        self.found = categories(self.findings)

    def test_flags_filler_openers_closers_and_intensifiers(self) -> None:
        for expected in [(6, "opener"), (6, "filler"), (6, "intensifier"), (22, "closer")]:
            self.assertIn(expected, self.found)

    def test_flags_wordy_and_marketing_words(self) -> None:
        self.assertIn((7, "wordy"), self.found)
        marketing = [f.text.lower() for f in self.findings if f.category == "marketing"]
        self.assertEqual(sorted(marketing), ["leverage", "robust", "seamless"])

    def test_flags_passive_voice(self) -> None:
        passive = [f for f in self.findings if f.category == "passive"]
        self.assertEqual([(f.line, f.text) for f in passive], [(7, "was applied")])

    def test_skips_front_matter_quotes_code_comments_and_urls(self) -> None:
        lines = {line for line, _ in self.found}
        for skipped in (2, 9, 12, 16, 21):
            self.assertNotIn(skipped, lines, f"line {skipped} should be skipped")
        self.assertNotIn((19, "wordy"), self.found)  # inline code and URL on line 19

    def test_include_quotes_checks_block_quotes(self) -> None:
        self.assertIn((9, "filler"), categories(lint(WORDY, include_quotes=True)))

    def test_no_passive_option(self) -> None:
        self.assertNotIn("passive", [c for _, c in categories(lint(WORDY, passive=False))])

    def test_long_sentence_reported_on_its_first_line(self) -> None:
        text = "Intro line.\n\n" + "This sentence " + " ".join(["word"] * 20) + "\ncontinues " + \
            " ".join(["more"] * 15) + " and ends here. Short one."
        long = [f for f in lint(text) if f.category == "long-sentence"]
        self.assertEqual(len(long), 1)
        self.assertEqual(long[0].line, 3)
        self.assertIn("words", long[0].suggestion)

    def test_abbreviations_and_decimals_do_not_split_sentences(self) -> None:
        text = "Use a short value, e.g. 2.5 seconds, for the timeout. " + " ".join(["word"] * 26) + "."
        long = [f for f in lint(text, max_words=30) if f.category == "long-sentence"]
        self.assertEqual(len(long), 0)
        long = [f for f in lint(text, max_words=12) if f.category == "long-sentence"]
        self.assertEqual(len(long), 1)

    def test_list_items_are_separate_sentences(self) -> None:
        text = "\n".join("- " + " ".join(["word"] * 10) for _ in range(5))
        self.assertEqual([f for f in lint(text, max_words=20) if f.category == "long-sentence"], [])

    def test_clean_text_has_no_findings(self) -> None:
        self.assertEqual(lint("The job deletes rows older than 30 days. Run `make prune` to start it.\n"), [])

    def test_words_inside_other_words_are_not_flagged(self) -> None:
        self.assertEqual(lint("Everything ran. The delivery team reviewed it.\n", passive=False), [])


class Compare(unittest.TestCase):
    BEFORE = """Checkout p95 went from 820 ms to 310 ms across 1,200 requests.
It hasn't been tested in the EU region, and migration `0042_drop_legacy` is irreversible unless restored
from the snapshot in db/backups/latest.sql. Details: https://status.example/inc/4411.

```sh
make restore SNAPSHOT=latest
```

1. First step.
"""

    def test_identical_text_loses_nothing(self) -> None:
        report = prose_check.compare(self.BEFORE, self.BEFORE)
        self.assertEqual(report["findings"], 0)
        self.assertEqual(report["lost"], {})

    def test_reports_each_kind_of_loss(self) -> None:
        after = "Checkout p95 went from 820 ms to 310 ms. Details: https://status.example/inc/4411."
        lost = prose_check.compare(self.BEFORE, after)["lost"]
        self.assertEqual(lost["numbers"], ["0042", "1200"])
        self.assertEqual(lost["code"], ["0042_drop_legacy", "make restore SNAPSHOT=latest"])
        self.assertEqual(lost["files"], ["db/backups/latest.sql"])
        self.assertIn("negation", lost["caveats"])
        self.assertIn("condition", lost["caveats"])
        self.assertIn("risk", lost["caveats"])
        self.assertNotIn("links", lost)

    def test_numbered_list_markers_are_not_facts(self) -> None:
        report = prose_check.compare("1. Run it.\n2. Check it.\n", "Run it, then check it.\n")
        self.assertNotIn("numbers", report["lost"])

    def test_thousands_separator_is_ignored(self) -> None:
        report = prose_check.compare("We served 1,200 requests.", "We served 1200 requests.")
        self.assertEqual(report["findings"], 0)

    def test_rephrased_negation_still_counts(self) -> None:
        report = prose_check.compare("This hasn't been tested on Windows.", "Not tested on Windows.")
        self.assertEqual(report["findings"], 0)

    def test_lost_link(self) -> None:
        report = prose_check.compare("See https://example.com/a.", "See the docs.")
        self.assertEqual(report["lost"]["links"], ["https://example.com/a"])


class Cli(unittest.TestCase):
    def test_lint_exit_codes_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wordy = Path(tmp, "wordy.md")
            wordy.write_text(WORDY, encoding="utf-8")
            clean = Path(tmp, "clean.md")
            clean.write_text("The job deletes old rows.\n", encoding="utf-8")
            result = run_cli(str(wordy), "--json")
            self.assertEqual(result.returncode, 1)
            self.assertGreater(json.loads(result.stdout)["count"], 5)
            result = run_cli(str(clean))
            self.assertEqual(result.returncode, 0, result.stdout)
            self.assertIn("Result: 0 finding(s)", result.stdout)

    def test_stdin(self) -> None:
        result = run_cli("-", stdin="In order to start, run it.\n")
        self.assertEqual(result.returncode, 1)
        self.assertIn("-:1: wordy", result.stdout)

    def test_compare_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            before = Path(tmp, "before.md")
            before.write_text("p95 is 310 ms; not tested on Windows.\n", encoding="utf-8")
            after = Path(tmp, "after.md")
            after.write_text("p95 is 310 ms.\n", encoding="utf-8")
            result = run_cli("--before", str(before), "--after", str(after))
            self.assertEqual(result.returncode, 1)
            self.assertIn("Fewer negation words", result.stdout)
            self.assertEqual(run_cli("--before", str(before), "--after", str(before)).returncode, 0)

    def test_bad_input_exits_two(self) -> None:
        self.assertEqual(run_cli().returncode, 2)
        self.assertEqual(run_cli("/nonexistent/file.md").returncode, 2)
        self.assertEqual(run_cli("--before", "x.md").returncode, 2)
        self.assertEqual(run_cli("x.md", "--max-words", "2").returncode, 2)

    def test_help_works(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
