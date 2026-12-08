"""Tests for skills/project-planner/scripts/plan_check.py and the skill's hygiene.

Run from the repository root:
    python3 -m unittest discover -s evals/project-planner -t evals/project-planner
"""
from __future__ import annotations

import contextlib
import importlib.util
import sys
import io
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "project-planner"
SCRIPT = SKILL / "scripts" / "plan_check.py"

_spec = importlib.util.spec_from_file_location("plan_check", SCRIPT)
plan_check = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = plan_check
assert _spec.loader is not None
_spec.loader.exec_module(plan_check)

GOOD = {
    "brief.md": "# Brief\n\n## Problem\nTeams lose track of approved scope.\n\n## Goals\n- Keep scope visible.\n\n## Non-goals\n- Billing.\n",
    "requirements.md": (
        "# Requirements\n\n"
        "### CAP-01: Record approved scope\n"
        "The system shall store each approved scope item with an approver and a date.\n\n"
        "### CAP-02: Show scope changes\n"
        "The system shall list every change to approved scope in order.\n"
    ),
    "design.md": "# Design\n\n## Shared decisions\n- One store for scope items.\n",
    "decisions.md": "# Decisions\n\n- 2026-01-10: Scope items are append-only.\n",
    "questions.md": "# Questions\n\n- [answered] Who approves? The project lead.\n",
    "epics/scope-record.md": (
        "# Epic: Record approved scope\n\n"
        "Covers: CAP-01\n\n"
        "## Story S-scope-1: Save an approved item\n"
        "Status: ready\n"
        "Verify: approve an item in the UI, reload, and see it with its approver and date.\n\n"
        "## Story S-scope-2: Reject an item without an approver\n"
        "Status: draft\n"
        "Verify: submit an item with no approver and see a validation message.\n"
    ),
    "epics/scope-changes.md": (
        "# Epic: Show scope changes\n\n"
        "Covers: CAP-02\n\n"
        "## Story S-changes-1: List changes in order\n"
        "Status: draft\n"
        "Verify: change an item twice and see both changes listed oldest first.\n"
    ),
}


def write_plan(root: Path, files: dict) -> None:
    for name, text in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


class PlanFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="plan-check-"))
        self.root = self.tmp / "plan"
        self.root.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def plan(self, overrides: dict | None = None, drop: tuple = ()) -> plan_check.Report:
        files = {**GOOD, **(overrides or {})}
        for name in drop:
            files.pop(name, None)
        write_plan(self.root, files)
        return plan_check.check_plan(self.root)


class VerdictTests(PlanFixture):
    def test_complete_plan_passes_with_no_findings(self) -> None:
        rep = self.plan()
        self.assertEqual(rep.errors, [])
        self.assertEqual(rep.warnings, [])
        self.assertEqual(rep.verdict, "PASS")
        self.assertEqual(rep.summary, {"requirements": 2, "epics": 2, "stories": 3, "covered_requirements": 2})

    def test_missing_required_file_fails(self) -> None:
        for name in plan_check.REQUIRED_FILES:
            with self.subTest(missing=name):
                shutil.rmtree(self.root)
                self.root.mkdir()
                rep = self.plan(drop=(name,))
                self.assertEqual(rep.verdict, "FAIL")
                self.assertTrue(any(name in error and "missing" in error for error in rep.errors))

    def test_missing_folder_fails(self) -> None:
        rep = plan_check.check_plan(self.tmp / "does-not-exist")
        self.assertEqual(rep.verdict, "FAIL")

    def test_no_epics_fails(self) -> None:
        rep = self.plan(drop=("epics/scope-record.md", "epics/scope-changes.md"))
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("no epic files" in error for error in rep.errors))

    def test_no_requirements_fails(self) -> None:
        rep = self.plan({"requirements.md": "# Requirements\n\nNothing numbered yet.\n"})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("no '### CAP-nn" in error for error in rep.errors))


class EpicRuleTests(PlanFixture):
    def test_covers_an_unknown_requirement_fails(self) -> None:
        rep = self.plan({"epics/scope-record.md": GOOD["epics/scope-record.md"].replace("Covers: CAP-01", "Covers: CAP-01, CAP-09")})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("CAP-09" in error for error in rep.errors))

    def test_covers_with_stray_text_fails(self) -> None:
        rep = self.plan({"epics/scope-record.md": GOOD["epics/scope-record.md"].replace("Covers: CAP-01", "Covers: CAP-01 and the audit log")})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("text other than CAP-nn" in error for error in rep.errors))

    def test_missing_covers_line_fails(self) -> None:
        text = GOOD["epics/scope-record.md"].replace("Covers: CAP-01\n\n", "")
        rep = self.plan({"epics/scope-record.md": text})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("missing 'Covers:" in error for error in rep.errors))

    def test_uncovered_requirement_is_a_concern(self) -> None:
        rep = self.plan({"epics/scope-changes.md": GOOD["epics/scope-changes.md"].replace("Covers: CAP-02", "Covers: CAP-01")})
        self.assertEqual(rep.verdict, "CONCERNS")
        self.assertTrue(any("CAP-02 is not covered" in warning for warning in rep.warnings))

    def test_epic_title_with_and_is_a_concern(self) -> None:
        text = GOOD["epics/scope-record.md"].replace("# Epic: Record approved scope", "# Epic: Record scope and show changes")
        rep = self.plan({"epics/scope-record.md": text})
        self.assertEqual(rep.verdict, "CONCERNS")
        self.assertTrue(any("joins two things with 'and'" in warning for warning in rep.warnings))

    def test_too_many_stories_is_a_concern(self) -> None:
        stories = "".join(
            f"## Story S-big-{n}: Step {n}\nStatus: draft\nVerify: step {n} is visible.\n\n" for n in range(1, 10)
        )
        rep = self.plan({"epics/scope-record.md": "# Epic: Big\n\nCovers: CAP-01\n\n" + stories})
        self.assertEqual(rep.verdict, "CONCERNS")
        self.assertTrue(any("9 stories" in warning for warning in rep.warnings))

    def test_epic_without_stories_is_a_concern(self) -> None:
        rep = self.plan({"epics/scope-changes.md": "# Epic: Show scope changes\n\nCovers: CAP-02\n"})
        self.assertEqual(rep.verdict, "CONCERNS")
        self.assertTrue(any("no '## Story" in warning for warning in rep.warnings))


class StoryRuleTests(PlanFixture):
    def test_story_without_verify_fails(self) -> None:
        text = GOOD["epics/scope-record.md"].replace("Verify: submit an item with no approver and see a validation message.\n", "")
        rep = self.plan({"epics/scope-record.md": text})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("S-scope-2" in error and "Verify" in error for error in rep.errors))

    def test_story_with_empty_verify_fails(self) -> None:
        text = GOOD["epics/scope-record.md"].replace(
            "Verify: submit an item with no approver and see a validation message.", "Verify:"
        )
        rep = self.plan({"epics/scope-record.md": text})
        self.assertEqual(rep.verdict, "FAIL")

    def test_story_without_status_fails(self) -> None:
        text = GOOD["epics/scope-changes.md"].replace("Status: draft\n", "")
        rep = self.plan({"epics/scope-changes.md": text})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("missing 'Status:'" in error for error in rep.errors))

    def test_unknown_status_fails(self) -> None:
        text = GOOD["epics/scope-changes.md"].replace("Status: draft", "Status: finished")
        rep = self.plan({"epics/scope-changes.md": text})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("'finished' is not one of" in error for error in rep.errors))

    def test_built_and_done_are_valid_statuses(self) -> None:
        for status in ("built", "done"):
            with self.subTest(status=status):
                shutil.rmtree(self.root)
                self.root.mkdir()
                text = GOOD["epics/scope-changes.md"].replace("Status: draft", f"Status: {status}")
                rep = self.plan({"epics/scope-changes.md": text})
                self.assertEqual(rep.errors, [])

    def test_story_id_repeated_across_epics_fails(self) -> None:
        text = GOOD["epics/scope-changes.md"].replace("S-changes-1", "S-scope-1")
        rep = self.plan({"epics/scope-changes.md": text})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("S-scope-1 is also defined" in error for error in rep.errors))


class RequirementRuleTests(PlanFixture):
    def test_duplicate_requirement_id_fails(self) -> None:
        text = GOOD["requirements.md"] + "\n### CAP-01: Again\nThe system shall repeat.\n"
        rep = self.plan({"requirements.md": text})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("CAP-01 is defined more than once" in error for error in rep.errors))

    def test_requirement_without_shall_is_a_concern(self) -> None:
        text = GOOD["requirements.md"].replace("The system shall list every change", "Changes are listed")
        rep = self.plan({"requirements.md": text})
        self.assertEqual(rep.verdict, "CONCERNS")
        self.assertTrue(any("CAP-02 has no line with 'shall'" in warning for warning in rep.warnings))


class QuestionAndDecisionTests(PlanFixture):
    def test_open_blocking_question_is_a_concern(self) -> None:
        rep = self.plan({"questions.md": "# Questions\n\n- [open, blocking] Which region hosts the data?\n"})
        self.assertEqual(rep.verdict, "CONCERNS")
        self.assertTrue(any("open blocking question" in warning for warning in rep.warnings))

    def test_open_non_blocking_question_passes(self) -> None:
        rep = self.plan({"questions.md": "# Questions\n\n- [open] Should export be in scope?\n"})
        self.assertEqual(rep.verdict, "PASS")

    def test_unrecognised_question_line_is_a_concern(self) -> None:
        rep = self.plan({"questions.md": "# Questions\n\n- Maybe the cache matters?\n"})
        self.assertEqual(rep.verdict, "CONCERNS")

    def test_undated_decision_is_a_concern(self) -> None:
        rep = self.plan({"decisions.md": "# Decisions\n\n- Scope items are append-only.\n"})
        self.assertEqual(rep.verdict, "CONCERNS")
        self.assertTrue(any("start with a date" in warning for warning in rep.warnings))


class HygieneTests(PlanFixture):
    def test_home_path_in_planning_document_fails(self) -> None:
        # Built at runtime so this test file does not itself contain a home path.
        home_path = "/" + "Users" + "/someone/work/spec.md"
        rep = self.plan({"design.md": f"# Design\n\nSee {home_path} for the contract.\n"})
        self.assertEqual(rep.verdict, "FAIL")
        self.assertTrue(any("home-directory path" in error for error in rep.errors))


class CommandLineTests(PlanFixture):
    def run_cli(self, *args: str) -> tuple:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = plan_check.main(list(args))
        return code, out.getvalue()

    def test_exit_codes_match_verdicts(self) -> None:
        self.plan()
        self.assertEqual(self.run_cli(str(self.root))[0], 0)

        write_plan(self.root, {"questions.md": "# Questions\n\n- [open, blocking] Which store?\n"})
        self.assertEqual(self.run_cli(str(self.root))[0], 1)

        write_plan(self.root, {"epics/scope-changes.md": "# Epic: Show scope changes\n\nCovers: CAP-02\n\n## Story S-changes-1: x\nStatus: draft\n"})
        self.assertEqual(self.run_cli(str(self.root))[0], 3)

    def test_json_report_has_verdict_summary_and_findings(self) -> None:
        self.plan({"epics/scope-changes.md": GOOD["epics/scope-changes.md"].replace("Status: draft", "Status: nope")})
        code, out = self.run_cli(str(self.root), "--json")
        report = json.loads(out)
        self.assertEqual(code, 3)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(report["summary"]["stories"], 3)
        self.assertTrue(any("nope" in error for error in report["errors"]))

    def test_text_report_ends_with_verdict_line(self) -> None:
        self.plan()
        _, out = self.run_cli(str(self.root))
        self.assertTrue(out.strip().splitlines()[-1].startswith("PASS:"))

    def test_bad_arguments_exit_with_usage_code(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            plan_check.main([])
        self.assertEqual(raised.exception.code, 2)

    def test_script_runs_as_a_program(self) -> None:
        import subprocess
        import sys

        self.plan()
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.root)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class WorkedExampleTests(unittest.TestCase):
    """The example plan shipped with the skill must pass the checker, so the documented format stays true."""

    def test_example_plan_passes_with_no_findings(self) -> None:
        rep = plan_check.check_plan(SKILL / "assets" / "example-plan")
        self.assertEqual(rep.errors, [])
        self.assertEqual(rep.warnings, [])
        self.assertEqual(rep.verdict, "PASS")
        self.assertEqual(rep.summary["stories"], 3)


class SkillHygieneTests(unittest.TestCase):
    """The skill is brand-neutral: no product, method or person names from outside sources."""

    FORBIDDEN = [
        r"\bbmad\b",
        r"\bbmm\b",
        r"\bmintlify\b",
        r"\btessl\b",
        r"\bjohn\b",
        r"\bsofia\b",
        r"\bmary\b",
        r"\bwinston\b",
        r"\bamelia\b",
        r"\bsally\b",
    ]

    def skill_files(self) -> list:
        return [path for path in SKILL.rglob("*") if path.is_file() and "__pycache__" not in path.parts]

    def test_no_branded_or_person_names_in_skill_folder(self) -> None:
        for path in self.skill_files():
            text = path.read_text(encoding="utf-8").lower()
            for pattern in self.FORBIDDEN:
                with self.subTest(file=path.name, pattern=pattern):
                    self.assertIsNone(re.search(pattern, text), f"{path.name} matches {pattern}")

    def test_frontmatter_is_portable(self) -> None:
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\nname: project-planner\n"))
        description = re.search(r"^description:\s*(.+)$", text, re.MULTILINE)
        self.assertIsNotNone(description)
        self.assertLessEqual(len(description.group(1)), 1024)
        self.assertGreaterEqual(len(description.group(1)), 80)

    def test_skill_ends_with_the_canonical_attribution_section(self) -> None:
        body = (SKILL / "SKILL.md").read_text(encoding="utf-8").rstrip()
        self.assertIn("\n## Git attribution\n", body)
        self.assertEqual(body.split("\n## Git attribution\n")[-1].count("\n## "), 0)

    def test_references_resolve(self) -> None:
        for md in SKILL.rglob("*.md"):
            for target in re.findall(r"\]\(([^)\s#]+)(?:#[^)]*)?\)", md.read_text(encoding="utf-8")):
                if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                    continue
                with self.subTest(file=md.name, target=target):
                    self.assertTrue((md.parent / target).resolve().exists())


if __name__ == "__main__":
    unittest.main()
