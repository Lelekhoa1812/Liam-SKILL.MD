"""Content checks for the references added to skills/test-driven-development.

Run from the repository root:
    python3 -m unittest discover -s evals/test-driven-development -t evals/test-driven-development
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "test-driven-development"
SKILL_MD = SKILL / "SKILL.md"
NEW_REFS = ['golden-cases.md', 'suite-audit.md', 'characterisation.md']
REQUIRED_PHRASES = {
    "golden-cases.md": [
        "want.stdout",
        "want.stderr",
        "want.exit",
        "Run every new case twice",
        "Never regenerate expected files",
        "never in the program"
    ],
    "suite-audit.md": [
        "Break the behaviour",
        "Change only the internals",
        "change nothing",
        "Tautological",
        "Empty setup",
        "Fake unlike the real thing",
        "Structure-sensitive",
        "Overly broad error assertion",
        "Keep by risk, not by count",
        "Record what you give up"
    ],
    "characterisation.md": [
        "Agree what \"equal\" means first",
        "in a sandbox",
        "Replay the original against its own recording",
        "one front door",
        "switch back"
    ],
    "SKILL.md": [
        "Judge each test by two edits",
        "empty implementation",
        "Name the kind of failure"
    ]
}

sys.path.insert(0, str(ROOT / "scripts"))
from brand_terms import SKILL_HASHES, find_terms  # noqa: E402

LINK_RE = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
ABS_PATH_RE = re.compile(r"(/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|[A-Za-z]:\\Users\\)")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def read(name: str) -> str:
    path = SKILL_MD if name == "SKILL.md" else SKILL / "references" / name
    return path.read_text(encoding="utf-8")


class NewReferenceTests(unittest.TestCase):
    def test_each_new_reference_is_linked_with_a_read_when_line(self):
        skill = read("SKILL.md")
        for ref in NEW_REFS:
            lines = [line for line in skill.splitlines() if line.startswith(f"- [references/{ref}]")]
            self.assertEqual(len(lines), 1, f"{ref} needs one entry in the References list")
            self.assertRegex(lines[0], r"[Rr]ead this when|[Rr]ead this to|[Rr]ead this before", ref)

    def test_required_rules_are_present(self):
        for name, phrases in REQUIRED_PHRASES.items():
            text = read(name)
            for phrase in phrases:
                self.assertIn(phrase, text, f"{name} lost the rule marked by: {phrase}")

    def test_relative_links_in_new_references_resolve(self):
        for ref in NEW_REFS:
            path = SKILL / "references" / ref
            for target in LINK_RE.findall(path.read_text(encoding="utf-8")):
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                self.assertTrue((path.parent / target).resolve().exists(), f"{ref} -> {target}")

    def test_long_new_references_have_contents(self):
        for ref in NEW_REFS:
            text = read(ref)
            if len(text.splitlines()) > 150:
                self.assertRegex(text, r"(?m)^## Contents\s*$", ref)

    def test_new_references_are_brand_neutral_and_private(self):
        for ref in NEW_REFS:
            text = read(ref)
            self.assertEqual(find_terms(text, SKILL_HASHES), [], ref)
            self.assertIsNone(ABS_PATH_RE.search(text), f"absolute path in {ref}")
            self.assertIsNone(EMAIL_RE.search(text), f"email address in {ref}")


if __name__ == "__main__":
    unittest.main()
