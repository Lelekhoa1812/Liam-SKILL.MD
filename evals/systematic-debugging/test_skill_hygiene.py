"""Hygiene checks for skills/systematic-debugging.

Run from the repository root:
    python3 -m unittest discover -s evals/systematic-debugging

These checks cover the folder rules that scripts/validate.py does not check
for this skill: frontmatter keys, reference links and table of contents, the
attribution wording, brand neutrality, the trigger-query file, and that the
ledger script still answers --help with the standard library only.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "systematic-debugging"
SKILL_MD = SKILL / "SKILL.md"
TEMPLATE = ROOT / "templates" / "SKILL.md"
QUERIES = Path(__file__).resolve().parent / "trigger-queries.json"

BRAND_WORDS = ["bmad", "superpowers", "trail of bits", "trailofbits", "mattpocock", "addy",
               "axion", "tomsoft", "liam", "lelekhoa", "kollab"]
STDLIB_OK = {"__future__", "argparse", "datetime", "json", "sys", "pathlib", "typing"}
URL = re.compile(r"https?://\S+")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
HOME_PATH = re.compile(r"/Users/|/home/|[A-Za-z]:\\\\")


def frontmatter(text: str) -> dict:
    parts = text.split("---", 2)
    assert text.startswith("---") and len(parts) == 3, "SKILL.md needs YAML frontmatter"
    fields = {}
    for line in parts[1].strip().splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


def canonical_attribution() -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    return " ".join(text.split("## Git attribution", 1)[1].split())


def skill_files():
    return [p for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts]


class SkillHygiene(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SKILL_MD.read_text(encoding="utf-8")
        self.meta = frontmatter(self.text)

    def test_frontmatter_has_only_name_and_description(self) -> None:
        self.assertEqual(set(self.meta), {"name", "description"})

    def test_name_matches_folder_and_pattern(self) -> None:
        self.assertEqual(self.meta["name"], SKILL.name)
        self.assertRegex(self.meta["name"], r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_description_is_within_limit_and_names_triggers(self) -> None:
        description = self.meta["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertIn("Use when", description)
        self.assertIn("Not for", description)

    def test_skill_md_under_500_lines(self) -> None:
        self.assertLess(len(self.text.splitlines()), 500)

    def test_attribution_is_last_heading_and_canonical(self) -> None:
        headings = [line for line in self.text.splitlines() if line.startswith("#")]
        self.assertEqual(headings[-1], "## Git attribution")
        body = " ".join(self.text.split("## Git attribution", 1)[1].split())
        self.assertEqual(body, canonical_attribution())

    def test_every_reference_is_linked_with_a_when_to_read_line(self) -> None:
        refs = sorted((SKILL / "references").glob("*.md"))
        self.assertTrue(refs, "expected reference files")
        for ref in refs:
            rel = f"references/{ref.name}"
            lines = [line for line in self.text.splitlines() if rel in line]
            self.assertTrue(lines, f"{rel} is not linked from SKILL.md")
            self.assertTrue(any("read" in line.lower() for line in lines),
                            f"the link to {rel} needs a line saying when to read it")

    def test_long_references_have_a_table_of_contents(self) -> None:
        for ref in (SKILL / "references").glob("*.md"):
            content = ref.read_text(encoding="utf-8")
            if len(content.splitlines()) > 150:
                self.assertIn("## Contents", content, f"{ref.name} needs a table of contents")

    def test_relative_links_resolve(self) -> None:
        for match in re.finditer(r"\]\(([^)#\s]+)(#[^)]*)?\)", self.text):
            target = (SKILL / match.group(1)).resolve()
            self.assertTrue(target.exists(), f"broken link: {match.group(1)}")

    def test_no_brand_or_project_names_outside_urls(self) -> None:
        for path in skill_files():
            if path.suffix not in {".md", ".py", ".json"}:
                continue
            text = URL.sub("", path.read_text(encoding="utf-8")).lower()
            for word in BRAND_WORDS:
                self.assertNotIn(word, text, f"brand or project name '{word}' in {path.name}")

    def test_no_absolute_paths_or_emails(self) -> None:
        for path in skill_files():
            if path.suffix not in {".md", ".py", ".json"}:
                continue
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(HOME_PATH.search(text), f"absolute path in {path.name}")
            self.assertIsNone(EMAIL.search(text), f"email address in {path.name}")


class LedgerScriptHygiene(unittest.TestCase):
    def test_only_standard_library_imports(self) -> None:
        script = (SKILL / "scripts" / "ledger.py").read_text(encoding="utf-8")
        for match in re.finditer(r"^(?:from|import)\s+([A-Za-z_][\w]*)", script, re.M):
            self.assertIn(match.group(1), STDLIB_OK, f"non-standard import: {match.group(1)}")

    def test_help_runs_on_this_interpreter(self) -> None:
        proc = subprocess.run([sys.executable, str(SKILL / "scripts" / "ledger.py"), "--help"],
                              capture_output=True, text=True, check=False)
        self.assertEqual(proc.returncode, 0)


class TriggerQueries(unittest.TestCase):
    def test_three_positive_and_two_near_miss_prompts(self) -> None:
        data = json.loads(QUERIES.read_text(encoding="utf-8"))
        self.assertEqual(len(data["should_trigger"]), 3)
        self.assertEqual(len(data["should_not_trigger"]), 2)
        for query in data["should_trigger"] + data["should_not_trigger"]:
            self.assertTrue(query.strip())


if __name__ == "__main__":
    unittest.main()
