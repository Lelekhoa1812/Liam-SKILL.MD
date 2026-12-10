"""Tests for skills/pr-review-and-description/scripts/reading_order.py.

Run from the repository root:
    python3 -m unittest discover -s evals/pr-review-and-description -t evals/pr-review-and-description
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
SCRIPT = ROOT / "skills" / "pr-review-and-description" / "scripts" / "reading_order.py"
_spec = importlib.util.spec_from_file_location("reading_order", SCRIPT)
ro = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ro
_spec.loader.exec_module(ro)


class Classify(unittest.TestCase):
    CASES = {
        "db/migrations/0042_add_status.sql": "contract",
        "api/openapi.yaml": "contract",
        "src/types/order.ts": "contract",
        "proto/orders.proto": "contract",
        "src/orders/pricing.py": "core",
        "lib/billing/invoice.rb": "core",
        "src/routes/orders.ts": "wiring",
        "config/settings.toml": "wiring",
        "src/main.go": "wiring",
        ".github/workflows/ci.yml": "wiring",
        "src/components/Cart.tsx": "ui",
        "web/styles/site.scss": "ui",
        "tests/test_pricing.py": "tests",
        "src/orders/pricing_test.go": "tests",
        "src/cart.spec.ts": "tests",
        "src/OrderServiceTest.java": "tests",
        "docs/orders.md": "docs",
        "CHANGELOG.md": "docs",
        "package-lock.json": "skim",
        "go.sum": "skim",
        "vendor/lib/x.go": "skim",
        "src/__generated__/schema.ts": "skim",
        "src/__snapshots__/cart.test.tsx.snap": "skim",
        "proto/orders_pb2.py": "skim",
        "dist/app.min.js": "skim",
    }

    def test_each_path_lands_in_its_group(self):
        for path, group in self.CASES.items():
            self.assertEqual(ro.classify(path), group, path)

    def test_windows_separators(self):
        self.assertEqual(ro.classify("tests\\test_x.py"), "tests")

    def test_test_beats_ui_for_component_tests(self):
        self.assertEqual(ro.classify("src/components/Cart.test.tsx"), "tests")


class Numstat(unittest.TestCase):
    def test_parses_counts(self):
        files = ro.parse_numstat("10\t2\tsrc/a.py\n0\t5\tdocs/b.md\n")
        self.assertEqual(files[0], {"path": "src/a.py", "changed": 12, "binary": False})
        self.assertEqual(files[1]["changed"], 5)

    def test_binary(self):
        files = ro.parse_numstat("-\t-\tassets/logo.png\n")
        self.assertTrue(files[0]["binary"])
        self.assertEqual(files[0]["changed"], 0)

    def test_brace_rename(self):
        files = ro.parse_numstat("3\t1\tsrc/{old => new}/f.py\n")
        self.assertEqual(files[0]["path"], "src/new/f.py")

    def test_plain_rename(self):
        files = ro.parse_numstat("3\t1\told.py => new.py\n")
        self.assertEqual(files[0]["path"], "new.py")

    def test_rename_out_of_folder(self):
        files = ro.parse_numstat("1\t1\tsrc/{a => }/f.py\n")
        self.assertEqual(files[0]["path"], "src/f.py")

    def test_blank_lines_ignored(self):
        self.assertEqual(len(ro.parse_numstat("\n1\t1\ta.py\n\n")), 1)

    def test_malformed_line_raises(self):
        with self.assertRaises(ValueError):
            ro.parse_numstat("not numstat\n")

    def test_bad_count_raises(self):
        with self.assertRaises(ValueError):
            ro.parse_numstat("x\t1\ta.py\n")


class Ordering(unittest.TestCase):
    def test_groups_in_reading_order(self):
        files = [{"path": p, "changed": 1} for p in
                 ["tests/test_a.py", "src/a.py", "db/migrations/1.sql", "README.md", "yarn.lock", "src/routes/a.py", "src/ui/A.tsx"]]
        groups = [f["group"] for f in ro.order(files)]
        self.assertEqual(groups, ["contract", "core", "wiring", "ui", "tests", "docs", "skim"])

    def test_larger_first_within_group(self):
        files = [{"path": "src/small.py", "changed": 3}, {"path": "src/big.py", "changed": 300}]
        self.assertEqual([f["path"] for f in ro.order(files)], ["src/big.py", "src/small.py"])

    def test_ties_sorted_by_path(self):
        files = [{"path": "src/b.py", "changed": 5}, {"path": "src/a.py", "changed": 5}]
        self.assertEqual([f["path"] for f in ro.order(files)], ["src/a.py", "src/b.py"])

    def test_binary_is_skim(self):
        files = [{"path": "src/model.bin", "changed": 0, "binary": True}]
        self.assertEqual(ro.order(files)[0]["group"], "skim")


class Summary(unittest.TestCase):
    def test_flags_missing_tests(self):
        info = ro.summary(ro.order([{"path": "src/a.py", "changed": 10}]))
        self.assertTrue(info["no_tests"])

    def test_no_flag_when_tests_changed(self):
        info = ro.summary(ro.order([{"path": "src/a.py", "changed": 10}, {"path": "tests/test_a.py", "changed": 4}]))
        self.assertFalse(info["no_tests"])

    def test_docs_only_change_does_not_ask_for_tests(self):
        info = ro.summary(ro.order([{"path": "docs/a.md", "changed": 10}]))
        self.assertFalse(info["no_tests"])

    def test_skim_files_not_counted_as_reviewable(self):
        info = ro.summary(ro.order([{"path": "package-lock.json", "changed": 5000}, {"path": "src/a.py", "changed": 10}]))
        self.assertEqual(info["reviewable_lines"], 10)
        self.assertEqual(info["skim_files"], ["package-lock.json"])
        self.assertFalse(info["large"])

    def test_large_change_flagged(self):
        info = ro.summary(ro.order([{"path": "src/a.py", "changed": 401}]))
        self.assertTrue(info["large"])


class Cli(unittest.TestCase):
    def run_cli(self, *args, stdin=""):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin, capture_output=True, text=True)

    def test_help(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_stdin(self):
        result = self.run_cli("-", stdin="5\t1\tsrc/a.py\n2\t0\ttests/test_a.py\n")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(result.stdout.index("src/a.py"), result.stdout.index("tests/test_a.py"))

    def test_numstat_file_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "diff.txt"
            path.write_text("5\t1\tsrc/a.py\n", encoding="utf-8")
            data = json.loads(self.run_cli("--numstat", str(path), "--json").stdout)
        self.assertEqual(data["order"][0]["group"], "core")
        self.assertTrue(data["no_tests"])

    def test_paths(self):
        result = self.run_cli("--paths", "README.md", "src/a.py")
        self.assertLess(result.stdout.index("src/a.py"), result.stdout.index("README.md"))

    def test_empty_input_is_usage_error(self):
        self.assertEqual(self.run_cli("-", stdin="").returncode, 2)

    def test_bad_input_is_usage_error(self):
        result = self.run_cli("-", stdin="garbage\n")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not numstat", result.stderr)

    def test_missing_file_is_usage_error(self):
        self.assertEqual(self.run_cli("--numstat", "/nonexistent/diff.txt").returncode, 2)

    def test_notes_printed(self):
        result = self.run_cli("-", stdin="500\t0\tsrc/a.py\n")
        self.assertIn("no test file changed", result.stdout)
        self.assertIn("over 400", result.stdout)


if __name__ == "__main__":
    unittest.main()
