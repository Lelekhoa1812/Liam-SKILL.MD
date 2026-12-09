"""Hygiene checks for skills/mcp-server-builder: frontmatter, length, links, attribution,
brand neutrality, stdlib-only script, and trigger fixtures.

Run from the repository root:
    python3 -m unittest discover -s evals/mcp-server-builder -t evals/mcp-server-builder
"""
from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "mcp-server-builder"
EVALS = ROOT / "evals" / "mcp-server-builder"
SKILL_MD = SKILL / "SKILL.md"
REFERENCES = sorted((SKILL / "references").glob("*.md"))
SCRIPTS = sorted((SKILL / "scripts").glob("*.py"))
STDLIB_ALLOW = {
    "__future__", "argparse", "collections", "json", "queue", "re", "subprocess",
    "sys", "threading", "time", "typing", "os", "unittest", "io", "tempfile", "shutil",
    "pathlib",
}
# Names of other projects whose ideas were studied. Agent tools named as examples are allowed.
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


def without_attribution(text: str) -> str:
    return text[: text.index(ATTRIBUTION_HEADING)] if ATTRIBUTION_HEADING in text else text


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

    def test_description_says_when_to_use_and_names_nearest_neighbours(self) -> None:
        self.assertIn("Use whenever", self.description)
        self.assertIn("api-audit", self.description)
        self.assertIn("skill-authoring", self.description)
        self.assertIn("INSTEAD OF", self.description)

    def test_skill_md_under_500_lines(self) -> None:
        self.assertLess(len(self.text.splitlines()), 500)

    def test_attribution_is_last_heading_and_matches_template(self) -> None:
        headings = [line for line in self.text.splitlines() if line.startswith("## ")]
        self.assertEqual(headings[-1], ATTRIBUTION_HEADING)
        self.assertEqual(self.text[self.text.index(ATTRIBUTION_HEADING):].strip(), template_attribution())

    def test_has_when_to_use_and_when_not_to_use(self) -> None:
        self.assertIn("## When to use", self.text)
        self.assertIn("## When not to use", self.text)

    def test_has_worked_example(self) -> None:
        self.assertIn("## Worked example", self.text)

    def test_every_reference_is_linked_with_a_when_line(self) -> None:
        self.assertTrue(REFERENCES)
        for ref in REFERENCES:
            self.assertIn(f"references/{ref.name}", self.text, ref.name)
        for line in self.text.splitlines():
            if "references/" in line and line.lstrip().startswith("- ["):
                self.assertRegex(line, r"read (when|this)", line)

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
                self.assertTrue(
                    any(line.strip().lower() == "## contents" for line in lines),
                    f"{ref.name} is {len(lines)} lines and has no Contents section",
                )

    def test_no_absolute_paths_or_emails_or_key_shapes(self) -> None:
        patterns = [
            re.compile(r"/Users/[A-Za-z0-9._-]+/"),
            re.compile(r"/home/[A-Za-z0-9._-]+/"),
            re.compile(r"[A-Za-z]:\\Users\\"),
            re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
            re.compile(r"AKIA[0-9A-Z]{16}"),
            re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
        ]
        for path in [SKILL_MD, *REFERENCES, *SCRIPTS]:
            body = path.read_text(encoding="utf-8")
            for pattern in patterns:
                self.assertIsNone(pattern.search(body), f"{path.name} matches {pattern.pattern}")

    def test_brand_neutral_outside_attribution(self) -> None:
        bodies = [without_attribution(self.text)]
        bodies += [without_attribution(ref.read_text(encoding="utf-8")) for ref in REFERENCES]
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

    def test_script_has_help_and_exit_code_contract(self) -> None:
        body = (SKILL / "scripts" / "mcp_smoke.py").read_text(encoding="utf-8")
        self.assertIn("argparse", body)
        self.assertIn("EXIT_OK, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2", body)

    def test_sources_file_covers_every_protocol_version_named(self) -> None:
        sources = (SKILL / "references" / "sources.md").read_text(encoding="utf-8")
        for version in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25", "2026-07-28"):
            self.assertIn(version, sources)


class TriggerFixtures(unittest.TestCase):
    def test_trigger_queries_have_three_positive_and_two_near_misses(self) -> None:
        data = json.loads((EVALS / "trigger-queries.json").read_text(encoding="utf-8"))
        self.assertEqual(data["skill"], "mcp-server-builder")
        self.assertEqual(len(data["should_trigger"]), 3)
        self.assertEqual(len(data["should_not_trigger"]), 2)
        for item in data["should_trigger"] + data["should_not_trigger"]:
            self.assertTrue(item["prompt"].strip())
            self.assertTrue(item["expected"].strip())
        for item in data["should_not_trigger"]:
            self.assertTrue(
                any(name in item["expected"] for name in ("api-audit", "skill-authoring", "security-review")),
                "a near miss must name the skill that should take it",
            )


if __name__ == "__main__":
    unittest.main()
