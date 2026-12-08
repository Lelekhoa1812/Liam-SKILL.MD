"""Hygiene checks for skills/course-correction: frontmatter, length, links, attribution,
brand neutrality, reference table of contents, and the trigger query set.

Run from the repository root:
    python3 -m unittest discover -s evals/course-correction
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "course-correction"
SKILL_MD = SKILL / "SKILL.md"
REFERENCES = sorted((SKILL / "references").glob("*.md"))
SCRIPTS = sorted((SKILL / "scripts").glob("*.py"))
TRIGGERS = ROOT / "evals" / "course-correction" / "trigger-queries.json"
TEMPLATE = ROOT / "templates" / "SKILL.md"

ALLOWED_FRONTMATTER = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"```.*?```", re.S)
# Brand, company and personal names must not appear in a brand-neutral skill folder.
FORBIDDEN = [
    r"bmad", r"\bbmm\b", r"trail\s?of\s?bits", r"trailofbits", r"axion", r"tomsoft",
    r"lelekhoa", r"\bliam\b", r"/Users/", r"/home/", r"[A-Za-z]:\\Users\\",
]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def frontmatter(text: str) -> dict:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise AssertionError("SKILL.md has no opening frontmatter fence")
    end = lines.index("---", 1)
    fields = {}
    for line in lines[1:end]:
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip().strip('"')
    return fields


def last_heading_section(text: str) -> tuple:
    headings = [(i, re.match(r"^## (.+)$", line)) for i, line in enumerate(text.splitlines())]
    found = [(i, m.group(1)) for i, m in headings if m]
    index, title = found[-1]
    body = "\n".join(text.splitlines()[index + 1:]).strip()
    return title, body


class FrontmatterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = SKILL_MD.read_text(encoding="utf-8")
        self.fm = frontmatter(self.text)

    def test_only_portable_keys_are_present(self) -> None:
        self.assertLessEqual(set(self.fm), ALLOWED_FRONTMATTER)
        self.assertIn("name", self.fm)
        self.assertIn("description", self.fm)

    def test_name_matches_folder_and_pattern(self) -> None:
        self.assertEqual(self.fm["name"], SKILL.name)
        self.assertRegex(self.fm["name"], NAME_RE)
        self.assertLessEqual(len(self.fm["name"]), 64)

    def test_description_is_within_limit_and_long_enough_to_trigger(self) -> None:
        desc = self.fm["description"]
        self.assertLessEqual(len(desc), 1024, f"description is {len(desc)} characters")
        self.assertGreaterEqual(len(desc), 80)

    def test_description_names_the_trigger_phrases_and_near_miss_skills(self) -> None:
        desc = self.fm["description"]
        for phrase in ("change the plan", "replan", "change proposal", "should we keep going"):
            self.assertIn(phrase, desc)
        for near_miss in ("bugfix-with-failing-test", "code-review-fix-discipline", "project-planner"):
            self.assertIn(near_miss, self.text, f"near-miss skill {near_miss} not named in SKILL.md")

    def test_skill_body_is_under_500_lines(self) -> None:
        self.assertLess(len(self.text.splitlines()), 500)


class AttributionTests(unittest.TestCase):
    def test_git_attribution_is_the_last_heading_with_canonical_wording(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8")
        title, body = last_heading_section(text)
        self.assertEqual(title, "Git attribution")
        template = TEMPLATE.read_text(encoding="utf-8")
        canonical_title, canonical_body = last_heading_section(template)
        self.assertEqual(canonical_title, "Git attribution")
        self.assertEqual(" ".join(body.split()), " ".join(canonical_body.split()))


class LinkTests(unittest.TestCase):
    def markdown_files(self) -> list:
        return [SKILL_MD, *REFERENCES]

    def test_every_relative_link_resolves(self) -> None:
        for md in self.markdown_files():
            content = FENCE_RE.sub("", md.read_text(encoding="utf-8"))
            for target in LINK_RE.findall(content):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                    continue
                path = target.split("#", 1)[0]
                with self.subTest(file=md.name, link=target):
                    self.assertTrue((md.parent / path).resolve().exists(), f"broken link {target} in {md.name}")

    def test_every_reference_is_linked_from_skill_md_with_a_when_to_read_line(self) -> None:
        self.assertTrue(REFERENCES, "no reference files found")
        text = SKILL_MD.read_text(encoding="utf-8")
        for ref in REFERENCES:
            with self.subTest(reference=ref.name):
                link_lines = [line for line in text.splitlines() if f"references/{ref.name}" in line]
                self.assertTrue(link_lines, f"{ref.name} is not linked from SKILL.md")
                self.assertTrue(any("Read this" in line for line in link_lines),
                                f"link to {ref.name} does not say when to read it")

    def test_long_references_have_a_table_of_contents(self) -> None:
        for ref in REFERENCES:
            lines = ref.read_text(encoding="utf-8").splitlines()
            if len(lines) > 150:
                with self.subTest(reference=ref.name):
                    self.assertIn("## Contents", lines)


class BrandNeutralityTests(unittest.TestCase):
    def files(self) -> list:
        return [p for p in SKILL.rglob("*") if p.is_file() and "__pycache__" not in p.parts]

    def test_no_brand_company_or_personal_names_or_home_paths(self) -> None:
        for path in self.files():
            text = path.read_text(encoding="utf-8")
            for pattern in FORBIDDEN:
                with self.subTest(file=path.name, pattern=pattern):
                    self.assertIsNone(re.search(pattern, text, re.I), f"{pattern} found in {path.name}")

    def test_no_email_addresses(self) -> None:
        for path in self.files():
            with self.subTest(file=path.name):
                self.assertIsNone(EMAIL_RE.search(path.read_text(encoding="utf-8")))


class PortabilityTests(unittest.TestCase):
    def test_decisions_use_a_structured_question_tool_with_chat_fallback(self) -> None:
        text = SKILL_MD.read_text(encoding="utf-8") + "".join(r.read_text(encoding="utf-8") for r in REFERENCES)
        self.assertIn("structured question tool", text)
        self.assertIn("AskUserQuestion", text)
        self.assertRegex(text, r"(?i)chat")

    def test_script_help_runs_and_exits_zero(self) -> None:
        for script in SCRIPTS:
            with self.subTest(script=script.name):
                proc = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("usage", proc.stdout.lower())

    def test_skill_md_names_only_own_scripts_that_exist(self) -> None:
        # Scripts from other skills are written with their own skill folder, not <skill-folder>.
        text = SKILL_MD.read_text(encoding="utf-8")
        for name in set(re.findall(r"<skill-folder>/scripts/([A-Za-z_]+\.py)", text)):
            self.assertTrue((SKILL / "scripts" / name).is_file(), f"SKILL.md names missing script {name}")


class TriggerQueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(TRIGGERS.read_text(encoding="utf-8"))

    def test_has_three_trigger_and_two_near_miss_queries(self) -> None:
        queries = self.data["queries"]
        positives = [q for q in queries if q["should_trigger"]]
        negatives = [q for q in queries if not q["should_trigger"]]
        self.assertGreaterEqual(len(positives), 3)
        self.assertGreaterEqual(len(negatives), 2)

    def test_queries_are_complete_and_do_not_name_the_skill(self) -> None:
        ids = set()
        for q in self.data["queries"]:
            with self.subTest(query=q.get("id")):
                self.assertTrue({"id", "should_trigger", "query", "split"} <= set(q))
                self.assertNotIn(q["id"], ids)
                ids.add(q["id"])
                self.assertNotIn("course-correction", q["query"])
                self.assertIn(q["split"], {"train", "test"})


if __name__ == "__main__":
    unittest.main()
