"""Hygiene checks for the skill-authoring skill folder itself.

Checks the portable frontmatter, the length limits, the trigger cue, the reference links, the
canonical attribution ending (copied from templates/SKILL.md), brand neutrality, and that the
bundled scripts run and that the trigger-query file has the agreed shape.

Run from the repository root:
    python3 -m unittest discover -s evals/skill-authoring -v
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "skill-authoring"
SCRIPTS = SKILL / "scripts"
EVALS = ROOT / "evals" / "skill-authoring"

spec = importlib.util.spec_from_file_location("skill_lint", SCRIPTS / "skill_lint.py")
lint = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = lint
spec.loader.exec_module(lint)

# Names of organisations and products that must not appear in the skill folder.
BRAND_WORDS = ["anthropic", "bmad", "trailofbits", "superpowers", "mattpocock", "vercel", "openai", "kollab"]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def canonical_attribution() -> str:
    template = read(ROOT / "templates" / "SKILL.md")
    return template.split("## Git attribution", 1)[1].strip()


class Frontmatter(unittest.TestCase):
    def setUp(self) -> None:
        self.text = read(SKILL / "SKILL.md")
        self.fields, self.body = lint.read_frontmatter(self.text)

    def test_only_portable_keys(self) -> None:
        self.assertIsNotNone(self.fields)
        self.assertEqual(set(self.fields) - lint.ALLOWED_KEYS, set())

    def test_name_equals_folder_and_is_valid(self) -> None:
        self.assertEqual(self.fields["name"], SKILL.name)
        self.assertRegex(self.fields["name"], lint.NAME_RE)

    def test_description_within_limit_and_has_use_when_cue(self) -> None:
        description = self.fields["description"]
        self.assertLessEqual(len(description), 1024)
        self.assertRegex(description, lint.USE_WHEN_RE)

    def test_description_names_neighbouring_skills(self) -> None:
        description = self.fields["description"]
        for neighbour in ("find-skill", "docs/authoring.md", "project-planner"):
            with self.subTest(neighbour=neighbour):
                self.assertIn(neighbour, description)


class Structure(unittest.TestCase):
    def test_skill_md_under_500_lines(self) -> None:
        self.assertLess(len(read(SKILL / "SKILL.md").splitlines()), 500)

    def test_attribution_is_the_last_heading_and_matches_template(self) -> None:
        text = read(SKILL / "SKILL.md")
        headings = re.findall(r"^## (.+)$", text, re.MULTILINE)
        self.assertEqual(headings[-1], "Git attribution")
        section = text.split("## Git attribution", 1)[1].strip()
        self.assertEqual(section, canonical_attribution())

    def test_every_reference_is_linked_from_skill_md(self) -> None:
        linked = {
            (SKILL / t).resolve()
            for t in lint.local_link_targets(read(SKILL / "SKILL.md"))
        }
        for ref in sorted((SKILL / "references").glob("*.md")):
            with self.subTest(reference=ref.name):
                self.assertIn(ref.resolve(), linked)

    def test_reference_files_are_not_too_long_without_contents(self) -> None:
        for ref in sorted((SKILL / "references").glob("*.md")):
            text = read(ref)
            if len(text.splitlines()) > 150:
                self.assertTrue(lint.TOC_RE.search(text), f"{ref.name} needs a Contents heading")

    def test_skill_folder_lints_clean_in_strict_mode(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "skill_lint.py"), "--strict", str(SKILL)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class Brand(unittest.TestCase):
    def test_no_company_or_product_names_in_the_folder(self) -> None:
        for path in SKILL.rglob("*"):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            text = read(path).lower()
            for word in BRAND_WORDS:
                with self.subTest(file=str(path.relative_to(SKILL)), word=word):
                    self.assertNotIn(word, text)


class Scripts(unittest.TestCase):
    def test_each_script_has_help_and_exits_zero(self) -> None:
        for script in sorted(SCRIPTS.glob("*.py")):
            with self.subTest(script=script.name):
                result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("usage", result.stdout.lower())

    def test_scripts_use_only_the_standard_library(self) -> None:
        import ast
        allowed = set(sys.stdlib_module_names) if hasattr(sys, "stdlib_module_names") else None
        for script in sorted(SCRIPTS.glob("*.py")):
            tree = ast.parse(read(script))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    names = [node.module.split(".")[0]]
                siblings = {s.stem for s in SCRIPTS.glob("*.py")}
                for name in names:
                    if name in siblings:
                        continue  # a sibling script in the same folder, not a third-party import
                    with self.subTest(script=script.name, module=name):
                        if allowed is not None:
                            self.assertIn(name, allowed)
                        else:
                            self.assertIn(name, {"argparse", "ast", "json", "re", "sys", "typing", "pathlib",
                                                 "__future__", "importlib", "os", "io"})


class TriggerQueries(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(read(EVALS / "trigger-queries.json"))

    def test_three_should_trigger_and_two_near_misses(self) -> None:
        self.assertEqual(len(self.data["should_trigger"]), 3)
        self.assertEqual(len(self.data["should_not"]), 2)

    def test_queries_are_non_empty_strings(self) -> None:
        for key in ("should_trigger", "should_not"):
            for query in self.data[key]:
                self.assertIsInstance(query, str)
                self.assertTrue(query.strip())

    def test_proxy_runs_on_the_query_file(self) -> None:
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / "trigger_eval.py"), str(SKILL), str(EVALS / "trigger-queries.json")],
            capture_output=True, text=True,
        )
        self.assertIn(result.returncode, (0, 1), result.stderr)
        self.assertIn("PROXY", result.stdout)


if __name__ == "__main__":
    unittest.main()
