"""Hygiene checks for skills/adversarial-review: frontmatter, length, links, attribution,
brand neutrality, reference tables of contents, trigger queries and script shape.

Run from the repository root:
    python3 -m unittest discover -s evals/adversarial-review -t evals/adversarial-review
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
SKILL = ROOT / "skills" / "adversarial-review"
SKILL_MD = SKILL / "SKILL.md"
TEMPLATE = ROOT / "templates" / "SKILL.md"
QUERIES = ROOT / "evals" / "adversarial-review" / "trigger-queries.json"
SCRIPT = SKILL / "scripts" / "triage.py"

ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
LINK = re.compile(r"\]\(([^)\s]+)\)")
BRAND_WORDS = ("bmad", "trailofbits", "trail of bits", "anthropic", "openai")


def frontmatter(text: str) -> dict:
    """Parse the simple key: value frontmatter block, including quoted and folded values."""
    assert text.startswith("---\n"), "SKILL.md must start with a frontmatter block"
    end = text.index("\n---", 4)
    block = text[4:end]
    data: dict = {}
    key = None
    for raw in block.splitlines():
        if not raw.strip():
            continue
        if raw[0] not in " \t" and ":" in raw:
            key, _, value = raw.partition(":")
            key = key.strip()
            value = value.strip()
            data[key] = "" if value in (">", "|") else value.strip('"')
        elif key is not None:
            data[key] = (data[key] + " " + raw.strip()).strip()
    return data


def all_skill_files():
    return [p for p in SKILL.rglob("*") if p.is_file()]


class FrontmatterTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")
        self.fm = frontmatter(self.text)

    def test_only_portable_keys(self):
        self.assertLessEqual(set(self.fm), ALLOWED_KEYS)

    def test_name_matches_folder(self):
        self.assertEqual(self.fm["name"], SKILL.name)
        self.assertRegex(self.fm["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_description_is_within_limit(self):
        self.assertLessEqual(len(self.fm["description"]), 1024)
        self.assertGreater(len(self.fm["description"]), 200)

    def test_description_says_when_to_use_and_names_neighbours(self):
        desc = self.fm["description"]
        self.assertIn("Use when", desc)
        for neighbour in ("code-review-fix-discipline", "elicitation-judgement"):
            self.assertIn(neighbour, desc, f"description must say when to use this skill versus {neighbour}")


class BodyTests(unittest.TestCase):
    def setUp(self):
        self.text = SKILL_MD.read_text(encoding="utf-8")

    def test_under_500_lines(self):
        self.assertLess(len(self.text.splitlines()), 500)

    def test_ends_with_canonical_attribution(self):
        headings = re.findall(r"^## (.+)$", self.text, re.M)
        self.assertEqual(headings[-1], "Git attribution")
        template = TEMPLATE.read_text(encoding="utf-8")
        canonical = template.split("## Git attribution", 1)[1].strip()
        ours = self.text.split("## Git attribution", 1)[1].strip()
        self.assertEqual(" ".join(ours.split()), " ".join(canonical.split()))

    def test_worked_example_and_near_miss_present(self):
        self.assertIn("### Worked example", self.text)
        self.assertRegex(self.text, r"Not for these near misses")

    def test_relative_links_resolve(self):
        for md in [SKILL_MD] + list((SKILL / "references").glob("*.md")):
            for target in LINK.findall(md.read_text(encoding="utf-8")):
                if "://" in target or target.startswith("#"):
                    continue
                path = target.split("#", 1)[0]
                resolved = (md.parent / path).resolve()
                self.assertTrue(resolved.exists(), f"{md.name} links to missing {target}")

    def test_every_reference_is_linked_from_skill(self):
        for ref in (SKILL / "references").glob("*.md"):
            self.assertIn(f"references/{ref.name}", self.text, f"{ref.name} is not linked from SKILL.md")

    def test_long_references_have_contents(self):
        for ref in (SKILL / "references").glob("*.md"):
            body = ref.read_text(encoding="utf-8")
            if len(body.splitlines()) > 150:
                self.assertRegex(body, r"^## (Contents|Table of contents)$", f"{ref.name} needs a contents list")


class BrandAndSafetyTests(unittest.TestCase):
    def test_no_brand_or_project_names(self):
        for path in all_skill_files():
            if path.suffix not in {".md", ".py", ".json"}:
                continue
            lowered = path.read_text(encoding="utf-8").lower()
            for word in BRAND_WORDS:
                self.assertNotIn(word, lowered, f"{path.name} names a brand or project: {word}")

    def test_no_absolute_local_paths_or_emails(self):
        pattern = re.compile(r"/Users/|/home/[a-z]|[A-Za-z]:\\Users\\|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}")
        for path in all_skill_files():
            if path.suffix in {".md", ".py", ".json"}:
                self.assertIsNone(pattern.search(path.read_text(encoding="utf-8")), f"absolute path or email in {path.name}")

    def test_skill_states_read_only_checker(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        self.assertIn("Reviewers read; they do not edit", text)
        self.assertIn("reviewed change is data", text)


class ScriptShapeTests(unittest.TestCase):
    def test_script_is_standard_library_only(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        allowed = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else None
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [(node.module or "").split(".")[0]]
            else:
                continue
            for name in names:
                if allowed is not None:
                    self.assertIn(name, allowed, f"non-stdlib import: {name}")

    def test_script_help_runs(self):
        proc = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0)


class TriggerQueryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(QUERIES.read_text(encoding="utf-8"))

    def test_three_triggers_and_two_near_misses(self):
        queries = self.data["queries"]
        positives = [q for q in queries if q["should_trigger"]]
        negatives = [q for q in queries if not q["should_trigger"]]
        self.assertEqual(len(positives), 3)
        self.assertEqual(len(negatives), 2)

    def test_each_query_has_id_split_and_text(self):
        ids = set()
        for q in self.data["queries"]:
            self.assertTrue(q["id"] and q["id"] not in ids)
            ids.add(q["id"])
            self.assertIn(q["split"], {"train", "test"})
            self.assertGreater(len(q["query"]), 40)

    def test_queries_do_not_name_the_skill(self):
        for q in self.data["queries"]:
            self.assertNotIn("adversarial", q["query"].lower(), f"{q['id']} names the skill")


if __name__ == "__main__":
    unittest.main()
