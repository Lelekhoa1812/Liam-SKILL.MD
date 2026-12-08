"""Hygiene checks for skills/verification-before-completion: frontmatter, length,
links, reference tables of contents, attribution ending, brand neutrality, and
the trigger-query file.

Run from the repository root:
    python3 -m unittest discover -s evals/verification-before-completion
"""
from __future__ import annotations

import ast
import importlib.util
import sys
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "verification-before-completion"
SKILL_MD = SKILL / "SKILL.md"
TEMPLATE = ROOT / "templates" / "SKILL.md"
SCRIPT = SKILL / "scripts" / "evidence.py"
TRIGGERS = ROOT / "evals" / "verification-before-completion" / "trigger-queries.json"

_spec = importlib.util.spec_from_file_location("validate_repo", ROOT / "scripts" / "validate.py")
validate_repo = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = validate_repo
assert _spec.loader is not None
_spec.loader.exec_module(validate_repo)

FORBIDDEN_WORDS = ["bmad", "superpowers", "trailofbits", "mattpocock", "addyosmani", "obra",
                   "karpathy", "axion", "tomsoft", "sharepoint", "liamle", "anthropic"]
ABSOLUTE_PATH = re.compile(r"/Users/|/home/|/private/tmp/|[A-Za-z]:\\Users\\")
STDLIB_ALLOWLIST = {"__future__", "argparse", "datetime", "json", "subprocess", "sys", "pathlib", "typing"}
LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def skill_files():
    return [p for p in SKILL.rglob("*") if p.is_file() and p.suffix in {".md", ".py"}]


class FrontmatterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SKILL_MD.read_text(encoding="utf-8")
        self.fm, self.body = validate_repo.parse_frontmatter(self.text)

    def test_only_portable_keys(self) -> None:
        self.assertTrue(set(self.fm) <= {"name", "description"}, set(self.fm))

    def test_name_matches_folder_and_is_hyphenated(self) -> None:
        self.assertEqual(self.fm["name"], SKILL.name)
        self.assertRegex(self.fm["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_description_within_limit_and_says_when_to_use(self) -> None:
        description = self.fm["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertIn("Use when", description)
        for near_miss in ["qa-tester", "agentic-verifier", "bugfix-with-failing-test"]:
            self.assertIn(near_miss, description, f"description must point to {near_miss}")


class BodyTests(unittest.TestCase):
    def test_skill_md_under_500_lines(self) -> None:
        self.assertLess(len(SKILL_MD.read_text(encoding="utf-8").splitlines()), 500)

    def test_attribution_is_last_heading_and_matches_template(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        headings = re.findall(r"^## .+$", text, flags=re.MULTILINE)
        self.assertEqual(headings[-1], "## Git attribution")
        template = TEMPLATE.read_text(encoding="utf-8")
        expected = template[template.index("## Git attribution"):].strip()
        self.assertEqual(text[text.index("## Git attribution"):].strip(), expected)

    def test_relative_links_resolve(self) -> None:
        for path in [SKILL_MD] + list((SKILL / "references").glob("*.md")):
            for target in LINK.findall(path.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                file_part = target.split("#", 1)[0]
                self.assertTrue((path.parent / file_part).exists(), f"{path.name}: broken link {target}")

    def test_every_reference_is_linked_from_skill_md(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        for ref in (SKILL / "references").glob("*.md"):
            self.assertIn(f"references/{ref.name}", text, f"{ref.name} is not linked from SKILL.md")

    def test_long_references_have_a_table_of_contents(self) -> None:
        for ref in (SKILL / "references").glob("*.md"):
            text = ref.read_text(encoding="utf-8")
            if len(text.splitlines()) > 150:
                self.assertRegex(text, r"^## (Contents|Table of contents)$", flags=re.MULTILINE)


class PortabilityTests(unittest.TestCase):
    def test_no_brand_or_private_identifiers(self) -> None:
        for path in skill_files():
            # Source links must name their host, so URLs are removed before the brand check.
            lowered = re.sub(r"https?://\S+", "", path.read_text(encoding="utf-8")).lower()
            for word in FORBIDDEN_WORDS:
                self.assertNotIn(word, lowered, f"{path.name} mentions {word!r}")

    def test_no_absolute_local_paths(self) -> None:
        for path in skill_files():
            self.assertIsNone(ABSOLUTE_PATH.search(path.read_text(encoding="utf-8")), path.name)

    def test_script_uses_standard_library_only(self) -> None:
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module:
                names = [node.module.split(".")[0]]
            else:
                continue
            for name in names:
                self.assertIn(name, STDLIB_ALLOWLIST, f"non-allowlisted import {name}")

    def test_repository_validator_reports_no_errors_for_this_skill(self) -> None:
        rep = validate_repo.Report()
        readme = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").is_file() else ""
        validate_repo.check_skill(SKILL, readme, rep)
        # The README catalogue entry is added at release time, so that one message is expected here.
        errors = [e for e in rep.errors if "not listed in the catalog" not in e]
        self.assertEqual(errors, [])


class TriggerQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(TRIGGERS.read_text(encoding="utf-8"))

    def test_has_positive_and_near_miss_queries(self) -> None:
        queries = self.data["queries"]
        positives = [q for q in queries if q["should_trigger"]]
        negatives = [q for q in queries if not q["should_trigger"]]
        self.assertGreaterEqual(len(positives), 3)
        self.assertGreaterEqual(len(negatives), 2)

    def test_queries_do_not_name_the_skill(self) -> None:
        for q in self.data["queries"]:
            self.assertNotIn("verification-before-completion", q["query"].lower())


if __name__ == "__main__":
    unittest.main()
