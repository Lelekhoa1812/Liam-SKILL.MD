"""Tests for skills/course-correction/scripts/impact.py.

Fixtures are built in temporary folders that follow the project-planner layout
(see skills/project-planner/references/templates.md). The last tests run the
script against the project-planner example plan.

Run from the repository root:
    python3 -m unittest discover -s evals/course-correction
"""
from __future__ import annotations

import ast
import hashlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "course-correction" / "scripts" / "impact.py"
EXAMPLE_PLAN = ROOT / "skills" / "project-planner" / "assets" / "example-plan"

_spec = importlib.util.spec_from_file_location("impact", SCRIPT)
impact = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = impact
assert _spec.loader is not None
_spec.loader.exec_module(impact)

FILES = {
    "brief.md": "# Brief: Approved scope\n\n## Problem\nScope lives in chat.\n",
    "requirements.md": (
        "# Requirements\n\n"
        "### CAP-01: Record approved scope\n"
        "The system shall store each approved scope item with an approver and a date.\n\n"
        "### CAP-02: Show scope changes\n"
        "The system shall list every change to approved scope, oldest first.\n\n"
        "### CAP-010: Export scope\n"
        "The system shall export approved scope as CSV.\n\n"
        "### CAP-03: Audit trail\n"
        "The system shall keep an audit trail of approvals.\n"
    ),
    "design.md": "# Design\n\n## Approver identity\nServes CAP-01.\n\n## Export format\nServes CAP-010.\n",
    "decisions.md": "# Decisions\n\n- 2026-01-10: The approver is a user ID, not a name (CAP-01).\n",
    "questions.md": "# Questions\n\n- [answered] Who approves? The project lead, recorded 2026-01-11.\n",
    "epics/alpha.md": (
        "# Epic: Record scope\n\n"
        "Covers: CAP-01, CAP-02\n\n"
        "## Story S-alpha-1: Save an approved item\n"
        "Status: built\n"
        "Verify: approve an item, reload, and see the approver and date.\n\n"
        "## Story S-alpha-2: Refuse a second approval\n"
        "Status: ready\n"
        "Verify: approve twice and see a message. Export is covered by CAP-010 later.\n\n"
        "## Story S-alpha-10: List changes\n"
        "Status: draft\n"
        "Verify: change an item twice and see both changes oldest first.\n"
    ),
    "epics/beta.md": (
        "# Epic: Export scope\n\n"
        "Covers: CAP-010\n\n"
        "## Story S-beta-1: Export as CSV\n"
        "Status: done\n"
        "Verify: export and open the CSV. Builds on S-alpha-10 for the ordering.\n"
    ),
    "changes/CR-2026-12-10-1-order.md": "# Change record\n\nThe approver rule in CAP-01 is under review.\n",
}


def build_plan(root: Path, files: dict = FILES) -> Path:
    for name, text in files.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    return root


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


class PlanFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="impact-test-"))
        self.plan = build_plan(self.tmp / "plan")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def analyse(self, target: str) -> dict:
        kind = impact._valid_id(target)
        assert kind is not None, target
        return impact.analyse(self.plan, target, kind)


class CapImpactTests(PlanFixture):
    def test_cap_lists_every_story_in_its_covering_epic(self) -> None:
        result = self.analyse("CAP-01")
        self.assertEqual([e["file"] for e in result["covering_epics"]], ["epics/alpha.md"])
        ids = {s["id"] for s in result["impacted_stories"]}
        self.assertEqual(ids, {"S-alpha-1", "S-alpha-2", "S-alpha-10"})
        self.assertTrue(all(s["via"].startswith("covering epic") for s in result["impacted_stories"]))

    def test_built_story_is_flagged_for_reopening(self) -> None:
        result = self.analyse("CAP-01")
        self.assertEqual(result["built_or_done"], ["S-alpha-1"])

    def test_cap01_does_not_match_cap010(self) -> None:
        pattern = impact._pattern("CAP-01")
        self.assertIsNone(pattern.search("The system shall export as CAP-010 and CAP-0100."))
        self.assertIsNotNone(pattern.search("Serves CAP-01, CAP-02."))
        self.assertIsNotNone(pattern.search("(CAP-01)"))
        self.assertIsNotNone(pattern.search("CAP-01."))
        result = self.analyse("CAP-01")
        for hit in result["hits"]:
            line = (self.plan / hit["file"]).read_text(encoding="utf-8").splitlines()[hit["line"] - 1]
            self.assertTrue(pattern.search(line), f"{hit['file']}:{hit['line']} matched without naming CAP-01: {line}")

    def test_cap010_matches_its_own_epic_and_the_story_that_names_it(self) -> None:
        result = self.analyse("CAP-010")
        self.assertEqual([e["file"] for e in result["covering_epics"]], ["epics/beta.md"])
        ids = {s["id"] for s in result["impacted_stories"]}
        self.assertIn("S-beta-1", ids)
        self.assertIn("S-alpha-2", ids)
        via = {s["id"]: s["via"] for s in result["impacted_stories"]}
        self.assertEqual(via["S-alpha-2"], "names CAP-010")

    def test_decision_and_change_record_appear_as_other_references(self) -> None:
        result = self.analyse("CAP-01")
        files = {h["file"] for h in result["other_references"]}
        self.assertIn("decisions.md", files)
        self.assertIn("design.md", files)
        self.assertIn("changes/CR-2026-12-10-1-order.md", files)

    def test_definition_line_matches_requirements_file(self) -> None:
        result = self.analyse("CAP-02")
        lines = (self.plan / "requirements.md").read_text(encoding="utf-8").splitlines()
        expected = lines.index("### CAP-02: Show scope changes") + 1
        self.assertEqual(result["defined"]["line"], expected)
        self.assertEqual(result["defined"]["file"], "requirements.md")

    def test_uncovered_requirement_reports_no_epic_and_no_stories(self) -> None:
        result = self.analyse("CAP-03")
        self.assertIsNotNone(result["defined"])
        self.assertEqual(result["covering_epics"], [])
        self.assertEqual(result["impacted_stories"], [])


class StoryImpactTests(PlanFixture):
    def test_story_reports_owning_epic_and_the_requirements_it_covers(self) -> None:
        result = self.analyse("S-alpha-1")
        self.assertEqual(result["defined"]["file"], "epics/alpha.md")
        self.assertEqual(result["covering_epics"][0]["covers"], ["CAP-01", "CAP-02"])

    def test_story_lists_stories_that_name_it(self) -> None:
        result = self.analyse("S-alpha-10")
        self.assertEqual({s["id"] for s in result["impacted_stories"]}, {"S-beta-1"})
        self.assertEqual(result["impacted_stories"][0]["via"], "names S-alpha-10")

    def test_story_id_does_not_match_a_longer_id(self) -> None:
        result = self.analyse("S-alpha-1")
        self.assertEqual(result["impacted_stories"], [])
        self.assertFalse(any("S-alpha-10" in h["text"] for h in result["other_references"]))

    def test_status_is_reported_for_each_story(self) -> None:
        result = self.analyse("CAP-02")
        statuses = {s["id"]: s["status"] for s in result["impacted_stories"]}
        self.assertEqual(statuses, {"S-alpha-1": "built", "S-alpha-2": "ready", "S-alpha-10": "draft"})


class CommandLineTests(PlanFixture):
    def test_text_report_names_built_stories_and_totals(self) -> None:
        proc = run_cli(str(self.plan), "CAP-01")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Built or done", proc.stdout)
        self.assertIn("S-alpha-1", proc.stdout)
        self.assertIn("Totals: 1 epic(s), 3 story(ies)", proc.stdout)

    def test_json_report_has_the_documented_keys(self) -> None:
        proc = run_cli(str(self.plan), "CAP-02", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        for key in ("target", "kind", "defined", "covering_epics", "impacted_stories", "built_or_done", "other_references", "hits"):
            self.assertIn(key, data)
        self.assertEqual(data["kind"], "cap")

    def test_unknown_id_exits_1_with_a_spelling_hint(self) -> None:
        proc = run_cli(str(self.plan), "CAP-99")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("not found", proc.stdout)

    def test_bad_id_format_exits_2(self) -> None:
        proc = run_cli(str(self.plan), "bogus")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("not a CAP-nn or S-<epic>-<n> ID", proc.stderr)

    def test_lowercase_cap_is_rejected_not_guessed(self) -> None:
        proc = run_cli(str(self.plan), "cap-01")
        self.assertEqual(proc.returncode, 2)

    def test_folder_without_requirements_exits_3(self) -> None:
        empty = self.tmp / "empty"
        empty.mkdir()
        proc = run_cli(str(empty), "CAP-01")
        self.assertEqual(proc.returncode, 3)
        self.assertIn("not a planning folder", proc.stderr)

    def test_missing_folder_exits_3(self) -> None:
        proc = run_cli(str(self.tmp / "absent"), "CAP-01")
        self.assertEqual(proc.returncode, 3)

    def test_help_exits_0(self) -> None:
        proc = run_cli("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("CAP-nn", proc.stdout)

    def test_script_writes_no_files(self) -> None:
        def snapshot(folder: Path) -> dict:
            return {
                str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(folder.rglob("*")) if p.is_file()
            }

        before = snapshot(self.plan)
        run_cli(str(self.plan), "CAP-01")
        run_cli(str(self.plan), "S-alpha-1", "--json")
        self.assertEqual(snapshot(self.plan), before)


class ExamplePlanTests(unittest.TestCase):
    def test_example_plan_cap01_lists_its_three_stories(self) -> None:
        proc = run_cli(str(EXAMPLE_PLAN), "CAP-01", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual({s["id"] for s in data["impacted_stories"]}, {"S-scope-1", "S-scope-2", "S-scope-3"})
        self.assertEqual(data["built_or_done"], [])

    def test_example_plan_story_resolves_to_its_epic(self) -> None:
        proc = run_cli(str(EXAMPLE_PLAN), "S-scope-2", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["defined"]["file"], "epics/approved-scope-register.md")


class RobustnessTests(PlanFixture):
    def test_story_without_status_is_reported_not_crashed(self) -> None:
        text = FILES["epics/alpha.md"].replace("Status: ready\n", "")
        build_plan(self.plan, {"epics/alpha.md": text})
        proc = run_cli(str(self.plan), "CAP-02")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("status=?", proc.stdout)

    def test_epic_without_covers_line_is_still_scanned_for_story_ids(self) -> None:
        text = FILES["epics/beta.md"].replace("Covers: CAP-010\n\n", "")
        build_plan(self.plan, {"epics/beta.md": text})
        result = self.analyse("S-alpha-10")
        self.assertEqual({s["id"] for s in result["impacted_stories"]}, {"S-beta-1"})


class StdlibOnlyTests(unittest.TestCase):
    ALLOWED = {"__future__", "argparse", "json", "re", "sys", "dataclasses", "pathlib", "typing", "hashlib"}

    def test_script_imports_only_the_standard_library(self) -> None:
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        modules = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                modules.add(node.module.split(".")[0])
        self.assertTrue(modules <= self.ALLOWED, f"non-stdlib imports: {sorted(modules - self.ALLOWED)}")

    def test_main_returns_an_int_for_direct_calls(self) -> None:
        buffer = io.StringIO()
        with redirect_stdout(buffer):
            code = impact.main([str(EXAMPLE_PLAN), "CAP-02"])
        self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
