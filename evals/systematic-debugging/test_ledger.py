"""Tests for skills/systematic-debugging/scripts/ledger.py.

Run from the repository root:
    python3 -m unittest discover -s evals/systematic-debugging

Each test builds its own ledger inside a temporary folder. Positive cases
expect exit code 0; refusals expect 1 (a rule blocked the command); usage and
ledger errors expect 2.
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
SCRIPT = ROOT / "skills" / "systematic-debugging" / "scripts" / "ledger.py"

_spec = importlib.util.spec_from_file_location("ledger", SCRIPT)
ledger = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ledger
assert _spec.loader is not None
_spec.loader.exec_module(ledger)


def run(ledger_path: Path, *args: str):
    """Run the CLI in-process and return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    argv = ["--ledger", str(ledger_path), *args]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = ledger.main(argv)
        except SystemExit as exc:  # argparse exits with 2 on bad usage
            code = int(exc.code or 0)
    return code, out.getvalue(), err.getvalue()


def add(path: Path, hid: str = "H1") -> tuple:
    return run(
        path, "add", "--id", hid,
        "--claim", "The cache key ignores the locale",
        "--prediction", "Two requests in different locales return the same body",
        "--falsifier", "Bodies differ between locales",
        "--experiment", "Request the same URL under two Accept-Language values",
    )


class LedgerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="sysdebug-"))
        self.path = self.tmp / "ledger.jsonl"

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def entries(self):
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines()]


class PositiveFlow(LedgerTestCase):
    def test_full_cycle_confirms_and_records_fix(self) -> None:
        self.assertEqual(add(self.path)[0], 0)
        code, _, _ = run(self.path, "test", "--id", "H1",
                         "--experiment", "Two locales, one URL",
                         "--observed", "Both responses were identical bytes")
        self.assertEqual(code, 0)
        code, _, _ = run(self.path, "set", "--id", "H1", "--status", "confirmed",
                         "--evidence", "Identical bytes for both Accept-Language values")
        self.assertEqual(code, 0)
        code, _, _ = run(self.path, "fix", "--id", "H1", "--change", "Add locale to the cache key")
        self.assertEqual(code, 0)
        code, out, _ = run(self.path, "list")
        self.assertEqual(code, 0)
        self.assertIn("H1\tconfirmed\ttests=1", out)
        self.assertIn("fixes since last reassessment: 1", out)

    def test_entries_are_appended_with_sequence_numbers(self) -> None:
        add(self.path, "H1")
        add(self.path, "H2")
        seqs = [e["seq"] for e in self.entries()]
        self.assertEqual(seqs, [1, 2])
        self.assertEqual(self.entries()[0]["type"], "hypothesis")

    def test_fourth_fix_allowed_after_reassessment(self) -> None:
        add(self.path)
        run(self.path, "test", "--id", "H1", "--experiment", "e", "--observed", "o")
        run(self.path, "set", "--id", "H1", "--status", "confirmed", "--evidence", "bytes match")
        for n in range(1, 4):
            self.assertEqual(run(self.path, "fix", "--id", "H1", "--change", f"try {n}")[0], 0)
        self.assertEqual(run(self.path, "reassess", "--note", "Cache layer is the wrong place")[0], 0)
        self.assertEqual(run(self.path, "fix", "--id", "H1", "--change", "fix 4 after reassess")[0], 0)


class NegativeRules(LedgerTestCase):
    def test_hypothesis_without_falsifier_is_rejected_by_parser(self) -> None:
        code, _, err = run(self.path, "add", "--id", "H1", "--claim", "c",
                           "--prediction", "p", "--experiment", "e")
        self.assertEqual(code, 2)
        self.assertIn("--falsifier", err)
        self.assertFalse(self.path.exists())

    def test_blank_prediction_is_a_ledger_error(self) -> None:
        code, _, err = run(self.path, "add", "--id", "H1", "--claim", "c", "--prediction", "   ",
                           "--falsifier", "f", "--experiment", "e")
        self.assertEqual(code, 2)
        self.assertIn("--prediction must not be empty", err)

    def test_duplicate_hypothesis_id_is_rejected(self) -> None:
        add(self.path)
        code, _, err = add(self.path)
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)

    def test_confirming_without_a_test_is_refused(self) -> None:
        add(self.path)
        code, _, err = run(self.path, "set", "--id", "H1", "--status", "confirmed", "--evidence", "I think so")
        self.assertEqual(code, 1)
        self.assertIn("no test is recorded", err)
        self.assertEqual(ledger.current_status(self.entries(), "H1"), "open")

    def test_rejecting_without_a_test_is_refused(self) -> None:
        add(self.path)
        self.assertEqual(run(self.path, "set", "--id", "H1", "--status", "rejected", "--evidence", "x")[0], 1)

    def test_status_needs_evidence_text(self) -> None:
        add(self.path)
        run(self.path, "test", "--id", "H1", "--experiment", "e", "--observed", "o")
        code, _, err = run(self.path, "set", "--id", "H1", "--status", "confirmed", "--evidence", "  ")
        self.assertEqual(code, 2)
        self.assertIn("--evidence must not be empty", err)

    def test_unknown_status_is_a_usage_error(self) -> None:
        add(self.path)
        self.assertEqual(run(self.path, "set", "--id", "H1", "--status", "probably", "--evidence", "x")[0], 2)

    def test_fix_on_unconfirmed_hypothesis_is_refused(self) -> None:
        add(self.path)
        code, _, err = run(self.path, "fix", "--id", "H1", "--change", "guess")
        self.assertEqual(code, 1)
        self.assertIn("Fix only a confirmed cause", err)

    def test_fourth_fix_without_reassessment_is_refused(self) -> None:
        add(self.path)
        run(self.path, "test", "--id", "H1", "--experiment", "e", "--observed", "o")
        run(self.path, "set", "--id", "H1", "--status", "confirmed", "--evidence", "bytes match")
        for n in range(1, 4):
            self.assertEqual(run(self.path, "fix", "--id", "H1", "--change", f"try {n}")[0], 0)
        before = self.path.read_text(encoding="utf-8")
        code, _, err = run(self.path, "fix", "--id", "H1", "--change", "try 4")
        self.assertEqual(code, 1)
        self.assertIn("refusing fix attempt 4", err)
        self.assertEqual(self.path.read_text(encoding="utf-8"), before, "a refused command must not write")

    def test_reassessment_needs_a_note(self) -> None:
        self.assertEqual(run(self.path, "reassess", "--note", " ")[0], 2)

    def test_unknown_hypothesis_id_is_a_ledger_error(self) -> None:
        add(self.path)
        self.assertEqual(run(self.path, "test", "--id", "H9", "--experiment", "e", "--observed", "o")[0], 2)

    def test_corrupt_ledger_line_is_reported(self) -> None:
        self.path.write_text("{not json}\n", encoding="utf-8")
        code, _, err = run(self.path, "list")
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

    def test_ledger_path_that_is_a_directory_is_refused(self) -> None:
        self.path.mkdir()
        self.assertEqual(run(self.path, "list")[0], 2)

    def test_missing_parent_folder_is_a_ledger_error(self) -> None:
        nested = self.tmp / "missing" / "ledger.jsonl"
        self.assertEqual(add(nested)[0], 2)
        self.assertFalse(nested.exists())


class CommandLine(unittest.TestCase):
    def test_help_exits_zero(self) -> None:
        proc = subprocess.run([sys.executable, str(SCRIPT), "--help"],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--ledger", proc.stdout)

    def test_missing_ledger_argument_is_usage_error(self) -> None:
        proc = subprocess.run([sys.executable, str(SCRIPT), "list"],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
