"""Tests for skills/skill-authoring/scripts/skill_lint.py: positive and negative fixtures.

Fixtures are built in temporary folders, so the repository holds no broken skills on purpose.
Absolute-path, e-mail and secret-shaped strings are assembled at run time so this file itself
passes the repository's hygiene checks.

Run from the repository root:
    python3 -m unittest discover -s evals/skill-authoring -v
"""
from __future__ import annotations

import importlib.util
import io
import contextlib
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "skill-authoring" / "scripts" / "skill_lint.py"

spec = importlib.util.spec_from_file_location("skill_lint", SCRIPT)
lint = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = lint
spec.loader.exec_module(lint)

GOOD_DESC = (
    "Writes release notes from merged pull requests. Use when the user asks for release notes, "
    "a changelog entry or a version summary, even if they never use those words."
)
ABS_PATH = "/" + "Users" + "/alex/notes.md"
PERSONAL_EMAIL = "alex" + "@" + "acme-corp" + ".io"
SECRET_SHAPE = "AKIA" + "ABCDEFGHIJKLMNOP"


def skill_md(name: str = "demo-skill", description: str = GOOD_DESC, extra: str = "", body: str = "") -> str:
    return (
        "---\n"
        f"name: {name}\n"
        f"description: {description}\n"
        f"{extra}"
        "---\n\n"
        "# Demo\n\n"
        "Body text explains the reason for each rule.\n"
        f"{body}"
    )


def make_skill(root: Path, files: dict, folder: str = "demo-skill") -> Path:
    base = root / folder
    for rel, content in files.items():
        target = base / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    return base


def levels(findings) -> list:
    return [(level, msg) for level, _path, msg in findings.items]


def has(findings, level: str, fragment: str) -> bool:
    return any(lvl == level and fragment in msg for lvl, msg in levels(findings))


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def lint(self, files: dict, folder: str = "demo-skill"):
        return lint.lint_skill(make_skill(self.root, files, folder))

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


class PositiveFixtures(Base):
    def test_clean_skill_has_no_findings(self) -> None:
        f = self.lint({"SKILL.md": skill_md()})
        self.assertEqual(levels(f), [])

    def test_reference_over_150_lines_with_contents_heading_passes(self) -> None:
        long_ref = "# Long\n\n## Contents\n\n- one\n\n" + "line\n" * 200
        f = self.lint({
            "SKILL.md": skill_md(body="\nRead [references/long.md](references/long.md) when needed.\n"),
            "references/long.md": long_ref,
        })
        self.assertEqual([m for lvl, m in levels(f) if lvl == "ERROR"], [])
        self.assertFalse(has(f, "WARN", "not linked"))

    def test_folded_description_is_read_as_one_line(self) -> None:
        text = (
            "---\n"
            "name: demo-skill\n"
            "description: >\n"
            "  Writes release notes from merged pull requests.\n"
            "  Use when the user asks for release notes, a changelog entry or a version summary.\n"
            "---\n\nBody.\n"
        )
        fields, _ = lint.read_frontmatter(text)
        self.assertIn("Use when the user asks", fields["description"])
        self.assertNotIn("\n", fields["description"])

    def test_example_domain_and_noreply_addresses_are_allowed(self) -> None:
        f = self.lint({"SKILL.md": skill_md(body="Contact user@example.com or 1+1@users.noreply.github.com.\n")})
        self.assertFalse(has(f, "ERROR", "e-mail"))


class NegativeErrors(Base):
    def test_missing_skill_md_is_an_error(self) -> None:
        f = self.lint({"notes.md": "x"})
        self.assertTrue(has(f, "ERROR", "missing SKILL.md"))

    def test_not_a_directory_is_an_error(self) -> None:
        f = lint.lint_skill(self.root / "nowhere")
        self.assertTrue(has(f, "ERROR", "not a directory"))

    def test_no_frontmatter_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": "# Just a heading\n"})
        self.assertTrue(has(f, "ERROR", "frontmatter"))

    def test_unterminated_frontmatter_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": "---\nname: demo-skill\ndescription: x\n"})
        self.assertTrue(has(f, "ERROR", "unterminated"))

    def test_unknown_frontmatter_key_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(extra="owner: someone\n")})
        self.assertTrue(has(f, "ERROR", "unsupported frontmatter keys: owner"))

    def test_name_must_match_folder(self) -> None:
        f = self.lint({"SKILL.md": skill_md(name="other-name")})
        self.assertTrue(has(f, "ERROR", "must equal the folder name"))

    def test_bad_name_shapes_are_errors(self) -> None:
        for bad in ("Demo-Skill", "-demo", "demo-", "demo--skill", "a" * 65):
            with self.subTest(name=bad):
                root = self.root / bad[:8]
                root.mkdir(exist_ok=True)
                f = lint.lint_skill(make_skill(root, {"SKILL.md": skill_md(name=bad)}, folder=bad))
                self.assertTrue(has(f, "ERROR", "must be 1-64 lowercase"))

    def test_missing_description_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": "---\nname: demo-skill\n---\n\nBody.\n"})
        self.assertTrue(has(f, "ERROR", "description` is missing"))

    def test_description_over_1024_characters_is_an_error(self) -> None:
        long_desc = GOOD_DESC + " " + ("word " * 230)
        f = self.lint({"SKILL.md": skill_md(description=long_desc)})
        self.assertTrue(has(f, "ERROR", "limit is 1024"))

    def test_compatibility_over_500_characters_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(extra="compatibility: " + "x" * 501 + "\n")})
        self.assertTrue(has(f, "ERROR", "compatibility must be 1-500"))

    def test_skill_md_500_lines_or_more_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(body="filler line\n" * 495)})
        self.assertTrue(has(f, "ERROR", "must stay under 500"))

    def test_broken_relative_link_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(body="See [the guide](references/missing.md).\n")})
        self.assertTrue(has(f, "ERROR", "broken link to 'references/missing.md'"))

    def test_link_leaving_the_folder_is_an_error(self) -> None:
        (self.root / "outside.md").write_text("outside\n", encoding="utf-8")
        f = self.lint({"SKILL.md": skill_md(body="See [outside](../outside.md).\n")})
        self.assertTrue(has(f, "ERROR", "leaves the skill folder"))

    def test_long_reference_without_contents_is_an_error(self) -> None:
        f = self.lint({
            "SKILL.md": skill_md(body="Read [references/long.md](references/long.md) when needed.\n"),
            "references/long.md": "# Long\n\n" + "line\n" * 200,
        })
        self.assertTrue(has(f, "ERROR", "no table of contents"))

    def test_absolute_home_path_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(body=f"Copy from {ABS_PATH} first.\n")})
        self.assertTrue(has(f, "ERROR", "absolute macOS home path"))

    def test_personal_email_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(body=f"Send results to {PERSONAL_EMAIL}.\n")})
        self.assertTrue(has(f, "ERROR", "personal e-mail"))

    def test_secret_shaped_string_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(body=f"Key: {SECRET_SHAPE}\n")})
        self.assertTrue(has(f, "ERROR", "AWS access key id"))

    def test_python_script_that_does_not_parse_is_an_error(self) -> None:
        f = self.lint({"SKILL.md": skill_md(), "scripts/broken.py": "def f(:\n    pass\n"})
        self.assertTrue(has(f, "ERROR", "does not parse as Python"))


class Warnings(Base):
    def test_description_without_use_when_cue_warns(self) -> None:
        desc = "Writes release notes from merged pull requests and tags each version with a summary line for teams."
        f = self.lint({"SKILL.md": skill_md(description=desc)})
        self.assertFalse(has(f, "ERROR", "description"))
        self.assertTrue(has(f, "WARN", "no 'use when' cue"))

    def test_short_description_warns(self) -> None:
        short = "Use when writing release notes."
        f = self.lint({"SKILL.md": skill_md(description=short)})
        self.assertTrue(has(f, "WARN", f"only {len(short)} characters"))

    def test_skill_md_300_lines_warns(self) -> None:
        f = self.lint({"SKILL.md": skill_md(body="filler line\n" * 300)})
        self.assertTrue(has(f, "WARN", "move detail into references"))
        self.assertFalse(has(f, "ERROR", "500"))

    def test_orphan_reference_warns(self) -> None:
        f = self.lint({"SKILL.md": skill_md(), "references/orphan.md": "# Orphan\n\nText.\n"})
        self.assertTrue(has(f, "WARN", "not linked from SKILL.md"))

    def test_reference_linking_another_reference_warns(self) -> None:
        f = self.lint({
            "SKILL.md": skill_md(body="Read [references/a.md](references/a.md).\n"),
            "references/a.md": "# A\n\nSee [b](b.md).\n",
            "references/b.md": "# B\n\nText.\n",
        })
        self.assertTrue(has(f, "WARN", "links to another reference 'b.md'"))


class CommandLine(Base):
    def test_clean_skill_exits_zero(self) -> None:
        folder = make_skill(self.root, {"SKILL.md": skill_md()})
        result = self.run_cli(str(folder))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS", result.stdout)

    def test_error_exits_one(self) -> None:
        folder = make_skill(self.root, {"SKILL.md": skill_md(name="other")})
        result = self.run_cli(str(folder))
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL", result.stdout)

    def test_warning_exits_zero_but_strict_exits_one(self) -> None:
        folder = make_skill(self.root, {"SKILL.md": skill_md(description="Writes release notes for teams to read every week at review time today.")})
        self.assertEqual(self.run_cli(str(folder)).returncode, 0)
        self.assertEqual(self.run_cli("--strict", str(folder)).returncode, 1)

    def test_missing_folder_exits_one(self) -> None:
        result = self.run_cli(str(self.root / "absent"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("not a directory", result.stdout)

    def test_no_arguments_is_a_usage_error(self) -> None:
        self.assertEqual(self.run_cli().returncode, 2)

    def test_help_exits_zero(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("SKILL_DIR", result.stdout)

    def test_several_folders_are_each_reported(self) -> None:
        good = make_skill(self.root, {"SKILL.md": skill_md()}, folder="demo-skill")
        bad = make_skill(self.root, {"SKILL.md": skill_md(name="wrong")}, folder="bad-skill")
        result = self.run_cli(str(good), str(bad))
        self.assertEqual(result.returncode, 1)
        self.assertIn("PASS", result.stdout)
        self.assertIn("FAIL", result.stdout)

    def test_linter_never_writes(self) -> None:
        folder = make_skill(self.root, {"SKILL.md": skill_md(), "references/x.md": "# X\n"})
        before = sorted((p.relative_to(folder).as_posix(), p.read_bytes()) for p in folder.rglob("*") if p.is_file())
        with contextlib.redirect_stdout(io.StringIO()):
            lint.main([str(folder)])
        after = sorted((p.relative_to(folder).as_posix(), p.read_bytes()) for p in folder.rglob("*") if p.is_file())
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
