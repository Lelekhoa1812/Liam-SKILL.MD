"""Tests for scripts/brand_terms.py and its use in scripts/validate.py.

The real forbidden names are never written here: the tests add a throwaway term's
hash to a copy of the set, so the suite proves the matcher without publishing names.

Run from the repository root:
    python3 -m unittest discover -s evals/validate -t evals/validate
"""
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import brand_terms  # noqa: E402

spec = importlib.util.spec_from_file_location("validate_for_brand", ROOT / "scripts" / "validate.py")
validate = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = validate
spec.loader.exec_module(validate)

FAKE = frozenset({brand_terms.digest("Zyx Widget Labs"), brand_terms.digest("zyxwidgetlabs"), brand_terms.digest("quxcorp")})


class Normalise(unittest.TestCase):
    def test_case_and_punctuation_collapse(self):
        self.assertEqual(brand_terms.normalise("  Zyx-Widget_Labs! "), "zyx widget labs")

    def test_digest_is_stable_sha256_hex(self):
        value = brand_terms.digest("quxcorp")
        self.assertEqual(len(value), 64)
        self.assertEqual(value, brand_terms.digest("QuxCorp"))


class FindTerms(unittest.TestCase):
    def test_single_word_matches_case_insensitively(self):
        self.assertEqual(brand_terms.find_terms("Built at QuxCorp.", FAKE), [(1, "quxcorp")])

    def test_multi_word_term_matches_with_any_separator(self):
        for text in ("zyx widget labs", "Zyx-Widget-Labs", "zyx_widget/labs", "ZyxWidgetLabs"):
            self.assertTrue(brand_terms.find_terms(text, FAKE), text)

    def test_term_inside_url_is_caught(self):
        self.assertTrue(brand_terms.find_terms("see https://github.com/quxcorp/tool", FAKE))

    def test_substring_of_longer_word_is_not_caught(self):
        self.assertEqual(brand_terms.find_terms("quxcorporation and zyxwidgetlabsx", FAKE), [])

    def test_reports_line_numbers(self):
        hits = brand_terms.find_terms("clean\nclean\nquxcorp here", FAKE)
        self.assertEqual([n for n, _ in hits], [3])

    def test_clean_text_has_no_hits(self):
        self.assertEqual(brand_terms.find_terms("A neutral sentence about widgets.", FAKE), [])

    def test_skill_scope_is_a_superset_of_repo_scope(self):
        self.assertTrue(brand_terms.REPO_HASHES < brand_terms.SKILL_HASHES)

    def test_hash_list_contains_only_hex_digests(self):
        for value in brand_terms.SKILL_HASHES:
            self.assertRegex(value, r"^[0-9a-f]{64}$")


class CommandLine(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / "brand_terms.py"), *args],
                              capture_output=True, text=True)

    def test_hash_flag_prints_digest(self):
        result = self.run_cli("--hash", "Quxcorp")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.split(), [brand_terms.digest("quxcorp")])

    def test_hash_flag_prints_spaced_and_compact_forms(self):
        result = self.run_cli("--hash", "Zyx Widget")
        self.assertEqual(result.stdout.split(), [brand_terms.digest("zyx widget"), brand_terms.digest("zyxwidget")])

    def test_clean_file_exits_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.md"
            path.write_text("nothing to see\n", encoding="utf-8")
            self.assertEqual(self.run_cli(str(path)).returncode, 0)


class ValidatorIntegration(unittest.TestCase):
    def test_validator_flags_a_term_once_per_line(self):
        original = brand_terms.REPO_HASHES, brand_terms.SKILL_HASHES
        brand_terms.REPO_HASHES = FAKE
        brand_terms.SKILL_HASHES = FAKE
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "notes.md"
                path.write_text("quxcorp and QuxCorp again\nclean\n", encoding="utf-8")
                rep = validate.Report()
                validate.check_brand_terms([path], rep)
                self.assertEqual(len(rep.errors), 1)
                self.assertIn("line 1", rep.errors[0])
        finally:
            brand_terms.REPO_HASHES, brand_terms.SKILL_HASHES = original

    def test_repository_is_brand_clean_in_skills(self):
        rep = validate.Report()
        # Tracked files only, like validate.py: skills/*/local/ is gitignored by design
        # and holds one organisation's private overlay.
        out = subprocess.run(["git", "ls-files", "skills"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        files = [ROOT / line for line in out.splitlines() if (ROOT / line).is_file()]
        validate.check_brand_terms(files, rep)
        self.assertEqual(rep.errors, [])


if __name__ == "__main__":
    unittest.main()
