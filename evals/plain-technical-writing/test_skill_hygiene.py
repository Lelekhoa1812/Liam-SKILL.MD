"""Hygiene checks for skills/plain-technical-writing: frontmatter, length, links, attribution,
brand neutrality, stdlib-only scripts, secret-free content and trigger fixtures.

Run from the repository root:
    python3 -m unittest discover -s evals/plain-technical-writing -t evals/plain-technical-writing
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "plain-technical-writing"
EVALS = ROOT / "evals" / "plain-technical-writing"
SKILL_MD = SKILL / "SKILL.md"
REFERENCES = sorted((SKILL / "references").glob("*.md"))
SCRIPTS = sorted((SKILL / "scripts").glob("*.py"))
TEXT_FILES = [SKILL_MD, *REFERENCES, *SCRIPTS]
ATTRIBUTION_HEADING = "## Git attribution"
NEIGHBOURS = ["comment-insight", "pr-review-and-description", "release-and-changelog"]

sys.path.insert(0, str(ROOT / "scripts"))
from brand_terms import SKILL_HASHES, find_terms  # noqa: E402

SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
]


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


def description_of(fields: dict) -> str:
    value = fields.get("description", "")
    if len(value) >= 2 and value[0] == value[-1] == '"':
        value = value[1:-1]
    return value


def template_attribution() -> str:
    template = (ROOT / "templates" / "SKILL.md").read_text(encoding="utf-8")
    return template[template.index(ATTRIBUTION_HEADING):].strip()


class SkillHygiene(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = SKILL_MD.read_text(encoding="utf-8")
        cls.fields = frontmatter(cls.text)

    def test_frontmatter_has_only_name_and_description(self) -> None:
        self.assertEqual(set(self.fields), {"name", "description"})

    def test_name_matches_folder(self) -> None:
        self.assertEqual(self.fields["name"], SKILL.name)

    def test_description_within_limit_and_says_when(self) -> None:
        description = description_of(self.fields)
        self.assertLessEqual(len(description), 1024)
        self.assertIn("Use when", description)
        for name in NEIGHBOURS:
            self.assertIn(name, description)

    def test_skill_md_under_500_lines(self) -> None:
        self.assertLess(len(self.text.splitlines()), 500)

    def test_attribution_is_last_heading_and_matches_template(self) -> None:
        headings = [line for line in self.text.splitlines() if line.startswith("## ")]
        self.assertEqual(headings[-1], ATTRIBUTION_HEADING)
        self.assertEqual(self.text[self.text.index(ATTRIBUTION_HEADING):].strip(), template_attribution())

    def test_has_when_to_use_and_when_not_to_use(self) -> None:
        self.assertIn("## When to use", self.text)
        self.assertIn("## When not to use", self.text)

    def test_every_reference_is_linked_from_skill_md(self) -> None:
        self.assertTrue(REFERENCES)
        for ref in REFERENCES:
            self.assertIn(f"](references/{ref.name})", self.text, ref.name)

    def test_relative_markdown_links_resolve(self) -> None:
        pattern = re.compile(r"\]\((?!https?://|#)([^)\s]+)\)")
        for doc in [SKILL_MD, *REFERENCES]:
            for target in pattern.findall(doc.read_text(encoding="utf-8")):
                path = target.split("#", 1)[0]
                if path:
                    self.assertTrue((doc.parent / path).exists(), f"{doc.name} links to missing {target}")

    def test_long_references_have_contents_section(self) -> None:
        for ref in REFERENCES:
            lines = ref.read_text(encoding="utf-8").splitlines()
            if len(lines) > 150:
                self.assertIn("## Contents", lines, f"{ref.name} is {len(lines)} lines and has no Contents section")

    def test_no_absolute_paths_or_emails(self) -> None:
        patterns = [
            re.compile(r"/Users/[A-Za-z0-9._-]+/"),
            re.compile(r"/home/[A-Za-z0-9._-]+/"),
            re.compile(r"[A-Za-z]:\\Users\\"),
            re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
        ]
        for path in TEXT_FILES:
            body = path.read_text(encoding="utf-8")
            for pattern in patterns:
                self.assertIsNone(pattern.search(body), f"{path.name} matches {pattern.pattern}")

    def test_no_secret_shaped_strings(self) -> None:
        for path in TEXT_FILES:
            body = path.read_text(encoding="utf-8")
            for pattern in SECRET_PATTERNS:
                self.assertIsNone(pattern.search(body), f"{path.name} contains a secret-shaped string")

    def test_brand_neutral(self) -> None:
        for path in sorted(p for p in SKILL.rglob("*") if p.is_file() and p.suffix in {".md", ".py", ".json", ".txt"}):
            self.assertEqual(find_terms(path.read_text(encoding="utf-8"), SKILL_HASHES), [], path.name)

    def test_scripts_use_only_standard_library(self) -> None:
        self.assertTrue(SCRIPTS)
        stdlib = set(sys.stdlib_module_names)
        for script in SCRIPTS:
            tree = ast.parse(script.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    names = [node.module.split(".")[0]]
                else:
                    continue
                for name in names:
                    self.assertIn(name, stdlib, f"{script.name} imports {name}")

    def test_scripts_have_help(self) -> None:
        for script in SCRIPTS:
            result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("usage:", result.stdout)
            self.assertIn("Exit codes", result.stdout)

    def test_no_code_comment_rules(self) -> None:
        """Code comments belong to comment-insight; this skill only names it as a near miss."""
        for path in [SKILL_MD, *REFERENCES]:
            for line in path.read_text(encoding="utf-8").splitlines():
                if re.search(r"\bcomments?\b", line, re.I) and "comment-insight" not in line:
                    self.assertNotRegex(line, r"(?i)code comments?|comment (?:every|each)|comments? per",
                                        f"{path.name} sets a code-comment rule: {line}")


class TriggerFixtures(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads((EVALS / "trigger-queries.json").read_text(encoding="utf-8"))

    def test_three_positive_and_two_near_misses(self) -> None:
        self.assertEqual(self.data["skill"], SKILL.name)
        self.assertEqual(len(self.data["should_trigger"]), 3)
        self.assertEqual(len(self.data["should_not_trigger"]), 2)
        for item in self.data["should_trigger"] + self.data["should_not_trigger"]:
            self.assertTrue(item["prompt"].strip())
            self.assertTrue(item["expected"].strip())

    def test_near_misses_name_an_existing_skill(self) -> None:
        for item in self.data["should_not_trigger"]:
            named = [n for n in NEIGHBOURS if n in item["expected"]]
            self.assertTrue(named, item["prompt"])
            self.assertTrue((ROOT / "skills" / named[0] / "SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
