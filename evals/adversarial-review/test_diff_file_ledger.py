"""Content checks for the references added to skills/adversarial-review.

Run from the repository root:
    python3 -m unittest discover -s evals/adversarial-review -t evals/adversarial-review
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "adversarial-review"
SKILL_MD = SKILL / "SKILL.md"
NEW_REFS = ['diff-file-ledger.md']
REQUIRED_PHRASES = {
    "diff-file-ledger.md": [
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        "--literal-pathspecs",
        "skipped: binary",
        "secret-bearing path",
        ".env.example",
        "user-excluded",
        "deleted",
        "too large",
        "read it in chunks",
        "Deleting a guard counts as a finding",
        "Behaviour changes",
        "Coverage",
        "memory safety",
        "concurrency",
        "compatibility",
        "cannot restate",
        "both paths"
    ],
    "SKILL.md": [
        "coverage line first",
        "behaviour-changes section",
        "never for memory safety"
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
