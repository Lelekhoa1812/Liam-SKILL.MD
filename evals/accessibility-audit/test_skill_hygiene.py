"""Hygiene checks for skills/accessibility-audit: frontmatter, length, links, attribution,
brand neutrality, stdlib-only scripts, trigger fixtures and the scan's first-pass wording.

Run from the repository root:
    python3 -m unittest discover -s evals/accessibility-audit -t evals/accessibility-audit
"""
from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "accessibility-audit"
EVALS = ROOT / "evals" / "accessibility-audit"
SKILL_MD = SKILL / "SKILL.md"
REFERENCES = sorted((SKILL / "references").glob("*.md"))
SCRIPTS = sorted((SKILL / "scripts").glob("*.py"))
STDLIB_ALLOW = {
    "__future__", "argparse", "dataclasses", "html", "json", "os", "pathlib", "re",
    "sys", "typing", "unittest", "io", "contextlib", "tempfile", "shutil", "subprocess",
    "importlib", "collections", "itertools", "functools", "textwrap", "ast",
}
# Names of other projects whose ideas were studied. Agent tools named as examples
# are allowed.
BRAND_WORDS = [
    "bmad", "trailofbits", "trail of bits", "superpowers", "mattpocock", "addyosmani",
    "composio", "voltagent",
]
ATTRIBUTION_HEADING = "## Git attribution"


def frontmatter(text: str) -> dict:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not match:
        raise AssertionError("SKILL.md has no frontmatter block")
    fields = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields


def template_attribution() -> str:
    template = (ROOT / "templates" / "SKILL.md").read_text(encoding="utf-8")
    return template[template.index(ATTRIBUTION_HEADING):].strip()


class SkillHygiene(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SKILL_MD.read_text(encoding="utf-8")
        cls.fields = frontmatter(cls.text)
        cls.description = cls.fields.get("description", "")

    def test_frontmatter_has_only_name_and_description(self) -> None:
        self.assertEqual(set(self.fields), {"name", "description"})

    def test_name_matches_folder(self) -> None:
        self.assertEqual(self.fields["name"], SKILL.name)

    def test_description_within_limit(self) -> None:
        self.assertLessEqual(len(self.description), 1024)

    def test_description_says_when_to_use_and_names_neighbours(self) -> None:
        self.assertIn("Use when", self.description)
        self.assertIn("frontend-skill", self.description)
        self.assertIn("qa-tester", self.description)

    def test_skill_md_under_500_lines(self) -> None:
        self.assertLess(len(self.text.splitlines()), 500)

    def test_attribution_is_last_heading_and_matches_template(self) -> None:
        headings = [line for line in self.text.splitlines() if line.startswith("## ")]
        self.assertEqual(headings[-1], ATTRIBUTION_HEADING)
        self.assertEqual(self.text[self.text.index(ATTRIBUTION_HEADING):].strip(), template_attribution())

    def test_has_when_to_use_and_when_not_to_use(self) -> None:
        self.assertIn("## When to use", self.text)
        self.assertIn("## When not to use", self.text)

    def test_states_scan_is_first_pass_only(self) -> None:
        self.assertIn("first pass", self.text.lower())
        self.assertIn("Do not claim conformance from automation alone", self.text)

    def test_every_reference_is_linked_from_skill_md(self) -> None:
        self.assertTrue(REFERENCES)
        for ref in REFERENCES:
            self.assertIn(f"references/{ref.name}", self.text, ref.name)

    def test_relative_markdown_links_resolve(self) -> None:
        pattern = re.compile(r"\]\((?!https?://|#)([^)\s]+)\)")
        for doc in [SKILL_MD, *REFERENCES]:
            for target in pattern.findall(doc.read_text(encoding="utf-8")):
                path = target.split("#", 1)[0]
                if not path:
                    continue
                self.assertTrue((doc.parent / path).exists(), f"{doc.name} links to missing {target}")

    def test_long_references_have_contents_section(self) -> None:
        for ref in REFERENCES:
            lines = ref.read_text(encoding="utf-8").splitlines()
            if len(lines) > 150:
                self.assertTrue(
                    any(line.strip().lower() == "## contents" for line in lines),
                    f"{ref.name} is {len(lines)} lines and has no Contents section",
                )

    def test_no_absolute_paths_or_emails(self) -> None:
        patterns = [
            re.compile(r"/Users/[A-Za-z0-9._-]+/"),
            re.compile(r"/home/[A-Za-z0-9._-]+/"),
            re.compile(r"[A-Za-z]:\\Users\\"),
            re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
        ]
        for path in [SKILL_MD, *REFERENCES, *SCRIPTS]:
            body = path.read_text(encoding="utf-8")
            for pattern in patterns:
                self.assertIsNone(pattern.search(body), f"{path.name} matches {pattern.pattern}")

    def test_brand_neutral(self) -> None:
        bodies = [self.text[: self.text.index(ATTRIBUTION_HEADING)]]
        bodies += [ref.read_text(encoding="utf-8") for ref in REFERENCES]
        bodies += [path.read_text(encoding="utf-8") for path in SCRIPTS]
        for body in bodies:
            lowered = body.lower()
            for word in BRAND_WORDS:
                self.assertNotIn(word, lowered, f"brand or product name found: {word}")

    def test_scripts_use_only_standard_library(self) -> None:
        for script in SCRIPTS:
            tree = ast.parse(script.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module.split(".")[0]]
                else:
                    continue
                for name in names:
                    self.assertIn(name, STDLIB_ALLOW, f"{script.name} imports {name}")

    def test_scanner_has_no_network_imports(self) -> None:
        for script in SCRIPTS:
            body = script.read_text(encoding="utf-8")
            for banned in ("socket", "urllib", "http.client", "requests"):
                self.assertNotIn(f"import {banned}", body, script.name)


class TriggerFixtures(unittest.TestCase):
    def test_trigger_queries_have_three_positive_and_two_near_misses(self) -> None:
        data = json.loads((EVALS / "trigger-queries.json").read_text(encoding="utf-8"))
        self.assertEqual(data["skill"], "accessibility-audit")
        self.assertEqual(len(data["should_trigger"]), 3)
        self.assertEqual(len(data["should_not_trigger"]), 2)
        for item in data["should_trigger"] + data["should_not_trigger"]:
            self.assertTrue(item["prompt"].strip())
            self.assertTrue(item["expected"].strip())


if __name__ == "__main__":
    unittest.main()
