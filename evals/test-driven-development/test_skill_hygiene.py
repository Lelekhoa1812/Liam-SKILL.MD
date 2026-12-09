"""Hygiene checks for skills/test-driven-development.

Run from the repository root:
    python3 -m unittest discover -s evals/test-driven-development -t evals/test-driven-development
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "test-driven-development"
SKILL_MD = SKILL / "SKILL.md"
TEMPLATE = ROOT / "templates" / "SKILL.md"
TRIGGERS = ROOT / "evals" / "test-driven-development" / "trigger-queries.json"

sys.path.insert(0, str(ROOT / "scripts"))
from brand_terms import SKILL_HASHES, find_terms  # noqa: E402

LINK_RE = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
ABS_PATH_RE = re.compile(r"(/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|[A-Za-z]:\\Users\\)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def frontmatter(text: str) -> dict:
    assert text.startswith("---\n"), "SKILL.md must start with frontmatter"
    end = text.index("\n---\n", 4)
    block = text[4:end]
    fields = {}
    for line in block.splitlines():
        if not line.strip():
            continue
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


def canonical_attribution() -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    section = text.split("## Git attribution", 1)[1]
    return section.strip().splitlines()[0]


class SkillHygieneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.skill_text = SKILL_MD.read_text(encoding="utf-8")
        self.refs = sorted((SKILL / "references").glob("*.md"))

    def test_frontmatter_has_only_portable_keys_and_matching_name(self):
        fields = frontmatter(self.skill_text)
        self.assertLessEqual(set(fields), {"name", "description", "license", "compatibility", "metadata", "allowed-tools"})
        self.assertEqual(fields["name"], SKILL.name)
        self.assertRegex(fields["name"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

    def test_description_length_and_trigger_wording(self):
        desc = frontmatter(self.skill_text)["description"]
        self.assertGreater(len(desc), 200)
        self.assertLessEqual(len(desc), 1024)
        self.assertIn("Use when", desc)
        self.assertIn("Do not use", desc)

    def test_skill_under_500_lines(self):
        self.assertLess(len(self.skill_text.splitlines()), 500)

    def test_attribution_is_last_heading_and_canonical(self):
        headings = [line for line in self.skill_text.splitlines() if line.startswith("## ")]
        self.assertEqual(headings[-1], "## Git attribution")
        tail = self.skill_text.split("## Git attribution", 1)[1].strip()
        self.assertEqual(tail.splitlines()[0], canonical_attribution())

    def test_every_relative_link_resolves(self):
        files = [SKILL_MD, *self.refs]
        for path in files:
            for target in LINK_RE.findall(path.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                self.assertTrue((path.parent / target).resolve().exists(), f"{path.name} -> {target}")

    def test_every_reference_is_linked_from_skill(self):
        linked = set(LINK_RE.findall(self.skill_text))
        for ref in self.refs:
            self.assertIn(f"references/{ref.name}", linked, f"{ref.name} is not linked from SKILL.md")

    def test_long_references_have_table_of_contents(self):
        for ref in self.refs:
            text = ref.read_text(encoding="utf-8")
            if len(text.splitlines()) > 150:
                self.assertRegex(text, r"(?im)^## (Contents|Table of contents)\s*$", ref.name)

    def test_no_brand_or_person_names_in_skill_folder(self):
        for path in SKILL.rglob("*"):
            if not path.is_file() or path.suffix not in {".md", ".py", ".json"}:
                continue
            text = path.read_text(encoding="utf-8")
            hits = find_terms(text, SKILL_HASHES)
            self.assertEqual(hits, [], f"{path.name} contains a brand or person name on lines {[n for n, _ in hits]}")

    def test_no_absolute_local_paths_or_emails(self):
        for path in SKILL.rglob("*"):
            if not path.is_file() or path.suffix not in {".md", ".py", ".json"}:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(ABS_PATH_RE.search(text), f"absolute path in {path.name}")
            self.assertIsNone(EMAIL_RE.search(text), f"email address in {path.name}")

    def test_trigger_queries_have_three_positive_and_two_near_miss(self):
        data = json.loads(TRIGGERS.read_text(encoding="utf-8"))
        should = [q for q in data if q.get("should_trigger") is True]
        near = [q for q in data if q.get("should_trigger") is False]
        self.assertEqual(len(should), 3)
        self.assertEqual(len(near), 2)
        for item in data:
            self.assertTrue(item.get("prompt"), item)


if __name__ == "__main__":
    unittest.main()
