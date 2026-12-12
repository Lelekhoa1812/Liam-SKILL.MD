"""Hygiene checks for skills/parallax-experience: frontmatter, length, links, attribution,
brand neutrality, stdlib-only scripts, secret-free content and trigger fixtures.

Run from the repository root:
    python3 -m unittest discover -s evals/parallax-experience -t evals/parallax-experience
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
SKILL_NAME = "parallax-experience"
SKILL = ROOT / "skills" / SKILL_NAME
EVALS = ROOT / "evals" / SKILL_NAME
SKILL_MD = SKILL / "SKILL.md"
REFERENCES = sorted((SKILL / "references").glob("*.md"))
SCRIPTS = sorted((SKILL / "scripts").glob("*.py"))
NEIGHBOURS = ["frontend-skill", "accessibility-audit", "performance-investigation"]
ATTRIBUTION_HEADING = "## Git attribution"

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


def stdlib_names() -> set[str]:
    names = set(getattr(sys, "stdlib_module_names", ()))
    return names or {
        "__future__", "argparse", "collections", "json", "pathlib", "re", "sys", "typing",
        "fnmatch", "xml", "os", "dataclasses",
    }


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

    def test_description_names_neighbours(self) -> None:
        description = description_of(self.fields)
        for name in NEIGHBOURS:
            self.assertIn(name, description)
            self.assertTrue((ROOT / "skills" / name / "SKILL.md").exists(), name)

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
            self.assertIn(f"references/{ref.name}", self.text, ref.name)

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
        for path in sorted(SKILL.rglob("*")):
            if path.is_file() and path.suffix in {".md", ".py", ".json", ".txt"}:
                text = path.read_text(encoding="utf-8")
                self.assertEqual(find_terms(text, SKILL_HASHES), [], path.name)

    def test_no_secret_shaped_strings(self) -> None:
        for path in [SKILL_MD, *REFERENCES, *SCRIPTS]:
            body = path.read_text(encoding="utf-8")
            for pattern in SECRET_PATTERNS:
                self.assertIsNone(pattern.search(body), f"{path.name} contains a secret-shaped string")

    def test_scripts_use_only_standard_library(self) -> None:
        allowed = stdlib_names()
        self.assertTrue(SCRIPTS)
        for script in SCRIPTS:
            tree = ast.parse(script.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name.split(".")[0] for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module.split(".")[0]]
                else:
                    continue
                siblings = {p.stem for p in SCRIPTS}
                for name in names:
                    self.assertTrue(name in allowed or name in siblings, f"{script.name} imports {name}")

    def test_scripts_have_help(self) -> None:
        for script in SCRIPTS:
            result = subprocess.run([sys.executable, str(script), "--help"], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("usage:", result.stdout)


class RuleDocs(unittest.TestCase):
    """Every rule id a script can emit is documented, and every documented id exists."""

    def test_rule_ids_are_documented_and_real(self) -> None:
        docs = "\n".join(p.read_text(encoding="utf-8") for p in [SKILL_MD, *REFERENCES])
        for script, prefix in (("scene_plan_check.py", "PL"), ("parallax_check.py", "PX"), ("layer_check.py", "LC")):
            code = (SKILL / "scripts" / script).read_text(encoding="utf-8")
            emitted = set(re.findall(r'"(%s\d{3})"' % prefix, code))
            self.assertTrue(emitted, script)
            documented = set(re.findall(r"\b(%s\d{3})\b" % prefix, docs))
            missing = {r for r in emitted if r not in documented and r != prefix + "000"}
            ranges_ok = {r for r in missing if self._covered_by_range(r, docs, prefix)}
            self.assertEqual(missing - ranges_ok, set(), f"{script}: rules not described in the docs")
            self.assertEqual(documented - emitted, set(), f"docs mention rules that {script} never emits")

    @staticmethod
    def _covered_by_range(rule: str, docs: str, prefix: str) -> bool:
        number = int(rule[2:])
        for low, high in re.findall(r"(%s\d{3}) to (%s\d{3})" % (prefix, prefix), docs):
            if int(low[2:]) <= number <= int(high[2:]):
                return True
        return False


class TriggerFixtures(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads((EVALS / "trigger-queries.json").read_text(encoding="utf-8"))

    def test_shape(self) -> None:
        self.assertEqual(self.data["skill"], SKILL_NAME)
        self.assertEqual(len(self.data["should_trigger"]), 3)
        self.assertEqual(len(self.data["should_not_trigger"]), 2)
        for item in self.data["should_trigger"] + self.data["should_not_trigger"]:
            self.assertTrue(item["prompt"].strip())
            self.assertTrue(item["expected"].strip())

    def test_near_misses_name_the_skill_that_should_take_them(self) -> None:
        for item in self.data["should_not_trigger"]:
            self.assertTrue(any(name in item["expected"] for name in NEIGHBOURS), item["prompt"])


if __name__ == "__main__":
    unittest.main()
