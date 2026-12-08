"""Hygiene checks for skills/cloud-posture-audit: frontmatter, length, links, portability, brand neutrality.

Run from the repository root:
    python3 -m unittest discover -s evals/cloud-posture-audit
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "cloud-posture-audit"
SKILL_MD = SKILL / "SKILL.md"
SCRIPTS = SKILL / "scripts"
TEMPLATE = ROOT / "templates" / "SKILL.md"

_spec = importlib.util.spec_from_file_location("validate_repo", ROOT / "scripts" / "validate.py")
validate_repo = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = validate_repo
assert _spec.loader is not None
_spec.loader.exec_module(validate_repo)

STDLIB_ALLOWLIST = {"__future__", "argparse", "json", "math", "re", "shlex", "subprocess", "sys",
                    "dataclasses", "importlib", "pathlib", "typing", "unittest", "tempfile", "io",
                    "contextlib", "shutil"}
FORBIDDEN_WORDS = ["axion", "tomsoft", "sharepoint", "liamle", "liam"]
ABSOLUTE_PATH = re.compile(r"/Users/|/home/|[A-Za-z]:\\Users\\|/private/tmp/")


def skill_text_files():
    return [p for p in SKILL.rglob("*") if p.is_file() and p.suffix in {".md", ".py"}]


class FrontmatterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.fm, self.body = validate_repo.parse_frontmatter(SKILL_MD.read_text(encoding="utf-8"))

    def test_frontmatter_parses(self) -> None:
        self.assertIsNotNone(self.fm)

    def test_only_portable_keys(self) -> None:
        self.assertLessEqual(set(self.fm), {"name", "description"})

    def test_name_equals_folder(self) -> None:
        self.assertEqual(self.fm["name"], "cloud-posture-audit")

    def test_description_length_within_limits(self) -> None:
        n = len(self.fm["description"])
        self.assertGreaterEqual(n, 80)
        self.assertLessEqual(n, 1024, f"description is {n} characters")

    def test_description_names_triggers_and_safety(self) -> None:
        d = self.fm["description"].lower()
        for phrase in ["use when", "read-only", "iam", "cost", "backup", "burn-rate", "lambda"]:
            self.assertIn(phrase, d)


class StructureTests(unittest.TestCase):
    def test_skill_md_under_500_lines(self) -> None:
        self.assertLess(len(SKILL_MD.read_text(encoding="utf-8").splitlines()), 500)

    def test_git_attribution_is_last_heading_and_canonical(self) -> None:
        section = validate_repo.last_section(validate_repo.parse_frontmatter(SKILL_MD.read_text(encoding="utf-8"))[1])
        self.assertIsNotNone(section)
        self.assertEqual(section[0], "Git attribution")
        template = TEMPLATE.read_text(encoding="utf-8")
        canonical = validate_repo.last_section(validate_repo.parse_frontmatter(template)[1])
        self.assertEqual(section[1], canonical[1])

    def test_required_sections_present(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        for heading in ["## When to use", "## When not to use", "## Workflow", "## Worked example",
                        "## Rules", "## Severity and confidence", "## References"]:
            with self.subTest(heading=heading):
                self.assertIn(heading, text)

    def test_every_reference_and_asset_is_linked_from_skill_md(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        files = [p for p in (SKILL / "references").glob("*.md")] + [p for p in (SKILL / "assets").glob("*.md")]
        self.assertGreaterEqual(len(files), 4)
        for path in files:
            rel = path.relative_to(SKILL).as_posix()
            with self.subTest(file=rel):
                self.assertIn(f"]({rel})", text)

    def test_long_references_have_a_table_of_contents(self) -> None:
        for path in (SKILL / "references").glob("*.md"):
            lines = path.read_text(encoding="utf-8").splitlines()
            if len(lines) > 150:
                with self.subTest(file=path.name):
                    self.assertTrue(any(line.strip() == "## Contents" for line in lines))

    def test_relative_links_resolve(self) -> None:
        for path in skill_text_files() + [SKILL_MD]:
            content = validate_repo.FENCE_RE.sub("", path.read_text(encoding="utf-8"))
            for target in validate_repo.LINK_RE.findall(content):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                    continue
                with self.subTest(file=path.name, target=target):
                    self.assertTrue((path.parent / target).resolve().exists())


class HygieneTests(unittest.TestCase):
    def test_no_absolute_local_paths(self) -> None:
        for path in skill_text_files():
            with self.subTest(file=path.name):
                self.assertIsNone(ABSOLUTE_PATH.search(path.read_text(encoding="utf-8")))

    def test_brand_neutral(self) -> None:
        for path in skill_text_files():
            text = path.read_text(encoding="utf-8").lower()
            for word in FORBIDDEN_WORDS:
                with self.subTest(file=path.name, word=word):
                    self.assertNotIn(word, text)

    def test_no_email_addresses(self) -> None:
        for path in skill_text_files():
            with self.subTest(file=path.name):
                self.assertIsNone(validate_repo.EMAIL_RE.search(path.read_text(encoding="utf-8")))


class ScriptTests(unittest.TestCase):
    def test_scripts_use_only_the_standard_library(self) -> None:
        for script in SCRIPTS.glob("*.py"):
            imports = re.findall(r"^(?:from|import)\s+([A-Za-z_][\w]*)", script.read_text(encoding="utf-8"), re.M)
            with self.subTest(script=script.name):
                self.assertLessEqual(set(imports), STDLIB_ALLOWLIST)

    def test_every_script_has_help_and_exits_0(self) -> None:
        for script in SCRIPTS.glob("*.py"):
            with self.subTest(script=script.name):
                result = subprocess.run([sys.executable, str(script), "--help"],
                                        capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_scripts_are_listed_in_skill_md(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        for script in ["cmd_guard.py", "burnrate.py"]:
            self.assertIn(script, text)


if __name__ == "__main__":
    unittest.main()
