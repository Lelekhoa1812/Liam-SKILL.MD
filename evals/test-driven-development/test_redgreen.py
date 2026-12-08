"""Tests for skills/test-driven-development/scripts/redgreen.py.

Run from the repository root:
    python3 -m unittest discover -s evals/test-driven-development -t evals/test-driven-development

Each test command is a small Python one-liner, so the tests need no test runner
installed. Positive and negative cases are both covered.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "test-driven-development" / "scripts" / "redgreen.py"

_spec = importlib.util.spec_from_file_location("redgreen", SCRIPT)
redgreen = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = redgreen
assert _spec.loader is not None
_spec.loader.exec_module(redgreen)

PY = sys.executable

PASS_CMD = [PY, "-c", "print('Ran 1 test'); print('OK')"]
ASSERT_FAIL_CMD = [PY, "-c", "import sys; sys.stderr.write('AssertionError: 0 != 1\\n'); sys.exit(1)"]
IMPORT_FAIL_CMD = [PY, "-c", "import no_such_module_for_redgreen_tests"]
NAME_FAIL_CMD = [PY, "-c", "raise NameError(\"name 'total' is not defined\")"]
NO_TESTS_PASS_CMD = [PY, "-c", "print('Ran 0 tests in 0.000s'); print('OK')"]
NO_TESTS_FAIL_CMD = [PY, "-c", "import sys; sys.stderr.write('Ran 0 tests in 0.000s\\n'); sys.exit(1)"]
SLEEP_CMD = [PY, "-c", "import time; time.sleep(10)"]


def flag_cmd(flag: Path) -> list:
    """Fails until the flag file exists, which stands in for the production change."""
    code = (
        "import os, sys\n"
        f"flag = {str(flag)!r}\n"
        "print('Ran 1 test')\n"
        "sys.exit(0 if os.path.exists(flag) else 1)\n"
    )
    return [PY, "-c", code]


def run_main(args: list) -> tuple:
    """Call the script's main() and capture stdout and stderr."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = redgreen.main(args)
        except SystemExit as exc:  # argparse exits on --help and usage errors
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class RedgreenTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.out = self.tmp / "evidence"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def red(self, cmd: list) -> tuple:
        return run_main(["red", "--out", str(self.out), "--", *cmd])

    def green(self, cmd: list) -> tuple:
        return run_main(["green", "--out", str(self.out), "--", *cmd])

    # Positive cases

    def test_red_accepts_assertion_failure(self):
        code, out, _ = self.red(ASSERT_FAIL_CMD)
        self.assertEqual(code, 0)
        self.assertIn("RED OK", out)
        self.assertTrue((self.out / "red.log").exists())
        self.assertIn("AssertionError", (self.out / "red.log").read_text(encoding="utf-8"))

    def test_full_red_then_green_after_change(self):
        flag = self.tmp / "change.flag"
        cmd = flag_cmd(flag)
        code, _, _ = self.red(cmd)
        self.assertEqual(code, 0, "red must be accepted for a failing run")

        flag.write_text("the production change\n", encoding="utf-8")  # the change under test
        code, out, _ = self.green(cmd)
        self.assertEqual(code, 0)
        self.assertIn("GREEN OK", out)
        self.assertTrue((self.out / "green.log").exists())

    def test_state_file_records_argv_and_red_exit_code(self):
        self.red(ASSERT_FAIL_CMD)
        import json

        state = json.loads((self.out / redgreen.STATE_NAME).read_text(encoding="utf-8"))
        self.assertEqual(state["argv"], ASSERT_FAIL_CMD)
        self.assertEqual(state["red_exit_code"], 1)

    # Negative cases: red

    def test_red_refuses_a_pass(self):
        code, out, _ = self.red(PASS_CMD)
        self.assertEqual(code, 1)
        self.assertIn("RED REFUSED", out)
        self.assertIn("passed before any change", out)
        self.assertFalse((self.out / redgreen.STATE_NAME).exists())

    def test_red_refuses_import_error(self):
        code, out, _ = self.red(IMPORT_FAIL_CMD)
        self.assertEqual(code, 1)
        self.assertIn("RED REFUSED", out)
        self.assertIn("ModuleNotFoundError", out)

    def test_red_refuses_name_error(self):
        code, out, _ = self.red(NAME_FAIL_CMD)
        self.assertEqual(code, 1)
        self.assertIn("NameError", out)

    def test_red_refuses_run_with_no_tests(self):
        code, out, _ = self.red(NO_TESTS_FAIL_CMD)
        self.assertEqual(code, 1)
        self.assertIn("no tests", out)

    # Negative cases: green

    def test_green_refuses_without_red_record(self):
        code, out, _ = self.green(PASS_CMD)
        self.assertEqual(code, 1)
        self.assertIn("no red record", out)

    def test_green_refuses_when_argv_differs_from_red(self):
        flag = self.tmp / "change.flag"
        self.red(flag_cmd(flag))
        flag.write_text("x", encoding="utf-8")
        code, out, _ = self.green(flag_cmd(self.tmp / "other.flag"))
        self.assertEqual(code, 1)
        self.assertIn("differs from the red run", out)

    def test_green_refuses_when_still_failing(self):
        flag = self.tmp / "change.flag"
        cmd = flag_cmd(flag)
        self.red(cmd)
        code, out, _ = self.green(cmd)  # no change made
        self.assertEqual(code, 1)
        self.assertIn("must exit 0", out)

    def test_green_refuses_pass_with_no_tests(self):
        flag = self.tmp / "change.flag"
        code_text = (
            "import os, sys\n"
            f"flag = {str(flag)!r}\n"
            "if os.path.exists(flag):\n"
            "    print('Ran 0 tests in 0.000s'); print('OK'); sys.exit(0)\n"
            "sys.stderr.write('AssertionError: 0 != 1\\n'); sys.exit(1)\n"
        )
        cmd = [PY, "-c", code_text]
        self.red(cmd)
        flag.write_text("change", encoding="utf-8")  # same argv, now exits 0 with no tests
        code, out, _ = self.green(cmd)
        self.assertEqual(code, 1)
        self.assertIn("ran no tests", out)

    def test_green_refuses_unreadable_state(self):
        self.out.mkdir(parents=True)
        (self.out / redgreen.STATE_NAME).write_text("{not json", encoding="utf-8")
        code, out, _ = self.green(PASS_CMD)
        self.assertEqual(code, 1)
        self.assertIn("unreadable", out)

    # Usage, timeout and argument handling

    def test_missing_command_after_separator_is_usage_error(self):
        code, _, err = run_main(["red", "--out", str(self.out)])
        self.assertEqual(code, 2)
        self.assertIn("give the test command", err)

    def test_missing_separator_is_usage_error(self):
        code, _, _ = run_main(["red", "--out", str(self.out)])
        self.assertEqual(code, 2)

    def test_unknown_command_is_usage_error(self):
        code, _, err = self.red(["definitely-not-a-real-command-for-redgreen"])
        self.assertEqual(code, 2)
        self.assertIn("could not start", err)

    def test_timeout_exits_3(self):
        code, _, err = run_main(
            ["red", "--out", str(self.out), "--timeout", "0.5", "--", *SLEEP_CMD]
        )
        self.assertEqual(code, 3)
        self.assertIn("TIMEOUT", err)

    def test_non_positive_timeout_is_usage_error(self):
        code, _, _ = run_main(["red", "--out", str(self.out), "--timeout", "0", "--", *PASS_CMD])
        self.assertEqual(code, 2)

    def test_help_exits_zero(self):
        code, out, _ = run_main(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("red", out)

    def test_output_stays_inside_out_directory(self):
        self.red(ASSERT_FAIL_CMD)
        written = {p.name for p in self.tmp.rglob("*") if p.is_file()}
        self.assertEqual(written, {"red.log", redgreen.STATE_NAME})


class ClassifierTests(unittest.TestCase):
    """Unit checks on the gate functions, independent of subprocess."""

    def test_wrong_reason_patterns(self):
        for text in ("SyntaxError: invalid syntax", "IndentationError: x", "ImportError: y", "NameError: z"):
            self.assertIsNotNone(redgreen.gate_red(1, text), text)

    def test_assertion_and_missing_method_are_behaviour_reds(self):
        self.assertIsNone(redgreen.gate_red(1, "AssertionError: 1 != 2"))
        self.assertIsNone(redgreen.gate_red(1, "AttributeError: 'Cart' object has no attribute 'total'"))

    def test_no_tests_detected_in_unittest_and_pytest_wording(self):
        self.assertIsNotNone(redgreen.gate_red(1, "Ran 0 tests in 0.001s"))
        self.assertIsNotNone(redgreen.gate_red(1, "collected 0 items"))
        self.assertIsNone(redgreen.gate_red(1, "Ran 3 tests in 0.001s\nFAILED (failures=1)"))


if __name__ == "__main__":
    unittest.main()
