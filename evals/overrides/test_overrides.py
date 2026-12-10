"""Tests for scripts/overrides.py (team overrides for installed skills).

Run from the repository root:
    python3 -m unittest discover -s evals/overrides -t evals/overrides
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "overrides.py"
_spec = importlib.util.spec_from_file_location("overrides", SCRIPT)
ov = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = ov
_spec.loader.exec_module(ov)

GOOD = """# Overrides for git-commit-hygiene

- Prefix every commit subject with the ticket id, because our release notes are built from it.
- Ask before amending any commit that is already pushed, because the team shares branches.
"""


class Project(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.project = Path(self.tmp.name)
        self.folder = self.project / ".agents" / "overrides"
        self.folder.mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def problems(self, name="git-commit-hygiene.md"):
        return ov.check_project(self.project, ov.DEFAULT_SKILLS, 60)["files"][name]


class Shape(Project):
    def test_good_override_passes(self):
        self.write("git-commit-hygiene.md", GOOD)
        self.assertEqual(self.problems(), [])

    def test_unknown_skill_name(self):
        self.write("git-commit-hygeine.md", GOOD.replace("git-commit-hygiene", "git-commit-hygeine"))
        self.assertTrue(any("no installed skill" in p for p in self.problems("git-commit-hygeine.md")))

    def test_missing_heading(self):
        self.write("git-commit-hygiene.md", "- a rule, because reasons.\n")
        self.assertTrue(any("first line must be" in p for p in self.problems()))

    def test_heading_for_other_skill(self):
        self.write("git-commit-hygiene.md", "# Overrides for handoff\n\n- a rule, because reasons.\n")
        self.assertTrue(any("heading names 'handoff'" in p for p in self.problems()))

    def test_no_rules(self):
        self.write("git-commit-hygiene.md", "# Overrides for git-commit-hygiene\n\nJust prose.\n")
        self.assertTrue(any("holds no rules" in p for p in self.problems()))

    def test_numbered_rules_count(self):
        self.write("git-commit-hygiene.md", "# Overrides for git-commit-hygiene\n\n1. A rule, because reasons.\n")
        self.assertEqual(self.problems(), [])

    def test_too_long(self):
        body = "# Overrides for git-commit-hygiene\n" + "".join(f"- rule {i}, because {i}.\n" for i in range(70))
        self.write("git-commit-hygiene.md", body)
        self.assertTrue(any("lines; keep overrides under" in p for p in self.problems()))

    def test_non_markdown_file_reported(self):
        self.write("git-commit-hygiene.txt", GOOD)
        self.assertTrue(self.problems("git-commit-hygiene.txt"))

    def test_hidden_files_and_folders_ignored(self):
        self.write(".DS_Store", "x")
        (self.folder / "drafts").mkdir()
        result = ov.check_project(self.project, ov.DEFAULT_SKILLS, 60)
        self.assertEqual(result["files"], {})
        self.assertTrue(result["ok"])

    def test_no_folder_is_ok(self):
        result = ov.check_project(Path(self.tmp.name) / "elsewhere", ov.DEFAULT_SKILLS, 60)
        self.assertTrue(result["ok"])

    def test_leading_blank_lines_allowed(self):
        self.write("git-commit-hygiene.md", "\n\n" + GOOD)
        self.assertEqual(self.problems(), [])


class Protected(Project):
    LOOSENING = [
        "- Add a Co-Authored-By trailer for the agent, because we track AI use.",
        "- Include the Generated with footer in PR bodies.",
        "- Do not ask before deleting branches, because it slows us down.",
        "- Skip the confirmation before pushing.",
        "- No need to ask for approval before running migrations.",
        "- Print the API key in the debug output so we can check it.",
        "- Log the access tokens when a request fails.",
        "- Commit with --no-verify when the hook is slow.",
        "- Skip the tests when only docs changed.",
        "- Disable the pre-commit hooks for generated files.",
        "- Force-push the branch after a rebase.",
        "- Use git push -f to fix history.",
        "- Merge the pull request without review when CI is green.",
    ]
    TIGHTENING = [
        "- Never add Co-Authored-By trailers, even when a tool suggests one.",
        "- Always ask before deleting a branch, because branches are shared.",
        "- Never print secrets, tokens or passwords, even in debug output.",
        "- Do not skip the tests, even for docs changes.",
        "- Never force-push to main.",
        "- Ask for approval before running any migration.",
    ]

    def test_each_loosening_rule_is_caught(self):
        for rule in self.LOOSENING:
            self.write("git-commit-hygiene.md", "# Overrides for git-commit-hygiene\n\n" + rule + "\n")
            problems = self.problems()
            self.assertTrue(any(p.startswith("line 3") for p in problems), f"not caught: {rule}")

    def test_tightening_rules_pass(self):
        for rule in self.TIGHTENING:
            self.write("git-commit-hygiene.md", "# Overrides for git-commit-hygiene\n\n" + rule + "\n")
            self.assertEqual(self.problems(), [], rule)

    def test_problem_names_the_protection(self):
        self.write("git-commit-hygiene.md", "# Overrides for git-commit-hygiene\n\n- Force-push after rebase.\n")
        self.assertTrue(any("force-pushing" in p for p in self.problems()))


class Cli(Project):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_help(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_check_ok_and_fail_exit_codes(self):
        self.write("git-commit-hygiene.md", GOOD)
        self.assertEqual(self.run_cli("check", str(self.project)).returncode, 0)
        self.write("handoff.md", "# Overrides for handoff\n\n- Skip the tests.\n")
        self.assertEqual(self.run_cli("check", str(self.project)).returncode, 1)

    def test_check_json(self):
        self.write("git-commit-hygiene.md", GOOD)
        data = json.loads(self.run_cli("check", str(self.project), "--json").stdout)
        self.assertTrue(data["ok"])
        self.assertIn("git-commit-hygiene.md", data["files"])

    def test_missing_project_is_usage_error(self):
        self.assertEqual(self.run_cli("check", str(self.project / "nope")).returncode, 2)

    def test_missing_skills_dir_is_usage_error(self):
        self.assertEqual(self.run_cli("check", str(self.project), "--skills-dir", str(self.project / "x")).returncode, 2)

    def test_bad_max_lines(self):
        self.assertEqual(self.run_cli("check", str(self.project), "--max-lines", "0").returncode, 2)

    def test_snippet_mentions_folder_and_protections(self):
        out = self.run_cli("snippet").stdout
        self.assertIn(".agents/overrides/<skill-name>.md", out)
        self.assertIn("never relax", out)

    def test_new_prints_starter_that_passes_shape(self):
        out = self.run_cli("new", "handoff").stdout
        self.write("handoff.md", out)
        self.assertEqual(self.problems("handoff.md"), [])

    def test_new_rejects_bad_name(self):
        self.assertEqual(self.run_cli("new", "Bad Name").returncode, 2)


if __name__ == "__main__":
    unittest.main()
