"""Tests for skills/project-planner/scripts/tree_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/project-planner -t evals/project-planner
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "project-planner" / "scripts" / "tree_check.py"
EXAMPLE = ROOT / "skills" / "project-planner" / "assets" / "example-plan"
_spec = importlib.util.spec_from_file_location("tree_check", SCRIPT)
tree = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = tree
_spec.loader.exec_module(tree)


def story(sid: str, status: str = "ready", depends: str | None = None) -> str:
    lines = [f"## Story {sid}: do {sid}", f"Status: {status}", f"Verify: check {sid} end to end."]
    if depends is not None:
        lines.append(f"Depends on: {depends}")
    return "\n".join(lines) + "\n"


class TreeCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "epics").mkdir()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def epic(self, name: str, *stories: str, covers: str = "CAP-01", initiative: str | None = None) -> None:
        head = [f"# Epic: {name}", f"Covers: {covers}"]
        if initiative:
            head.append(f"Initiative: {initiative}")
        (self.root / "epics" / f"{name}.md").write_text("\n".join(head) + "\n\n" + "\n".join(stories), encoding="utf-8")

    def initiatives(self, text: str) -> None:
        (self.root / "initiatives.md").write_text(textwrap.dedent(text), encoding="utf-8")

    def check(self):
        return tree.check_tree(self.root)

    def verdict(self) -> str:
        return self.check()["report"].verdict()

    def messages(self) -> str:
        rep = self.check()["report"]
        return "\n".join(rep.errors + rep.warnings)


class Dependencies(TreeCase):
    def test_no_dependencies_passes(self):
        self.epic("a", story("S-a-1"), story("S-a-2"))
        self.assertEqual(self.verdict(), "PASS")

    def test_valid_dependency_passes(self):
        self.epic("a", story("S-a-1", "built"), story("S-a-2", "ready", "S-a-1"))
        self.assertEqual(self.verdict(), "PASS")

    def test_unknown_dependency_is_an_error(self):
        self.epic("a", story("S-a-1", "ready", "S-z-9"))
        self.assertEqual(self.verdict(), "FAIL")
        self.assertIn("S-z-9", self.messages())

    def test_self_dependency_is_an_error(self):
        self.epic("a", story("S-a-1", "ready", "S-a-1"))
        self.assertIn("cannot depend on itself", self.messages())

    def test_malformed_dependency_is_an_error(self):
        self.epic("a", story("S-a-1"), story("S-a-2", "ready", "the login story"))
        self.assertIn("is not a story id", self.messages())

    def test_none_word_means_no_dependency(self):
        for word in ("none", "None", "-", "n/a", ""):
            self.epic("a", story("S-a-1", "ready", word))
            self.assertEqual(self.verdict(), "PASS", word)

    def test_cross_epic_dependency_resolves(self):
        self.epic("a", story("S-a-1", "done"))
        self.epic("b", story("S-b-1", "ready", "S-a-1"))
        self.assertEqual(self.verdict(), "PASS")

    def test_two_story_cycle_is_an_error(self):
        self.epic("a", story("S-a-1", "draft", "S-a-2"), story("S-a-2", "draft", "S-a-1"))
        rep = self.check()["report"]
        self.assertEqual(rep.verdict(), "FAIL")
        self.assertTrue(any("cycle" in e for e in rep.errors))

    def test_three_story_cycle_across_epics_is_found(self):
        self.epic("a", story("S-a-1", "draft", "S-b-1"))
        self.epic("b", story("S-b-1", "draft", "S-c-1"))
        self.epic("c", story("S-c-1", "draft", "S-a-1"))
        cycle = self.check()["cycle"]
        self.assertIsNotNone(cycle)
        self.assertEqual(cycle[0], cycle[-1])
        self.assertEqual(set(cycle), {"S-a-1", "S-b-1", "S-c-1"})

    def test_diamond_is_not_a_cycle(self):
        self.epic("a", story("S-a-1", "built"), story("S-a-2", "ready", "S-a-1"),
                  story("S-a-3", "ready", "S-a-1"), story("S-a-4", "draft", "S-a-2, S-a-3"))
        self.assertIsNone(self.check()["cycle"])

    def test_duplicate_dependency_listed_once(self):
        self.epic("a", story("S-a-1", "built"), story("S-a-2", "ready", "S-a-1, S-a-1"))
        self.assertEqual(self.check()["stories"]["S-a-2"]["depends"], ["S-a-1"])

    def test_duplicate_story_id_is_an_error(self):
        self.epic("a", story("S-x-1"))
        self.epic("b", story("S-x-1"))
        self.assertIn("also defined", self.messages())

    def test_missing_epics_folder_is_an_error(self):
        (self.root / "epics").rmdir()
        self.assertEqual(self.verdict(), "FAIL")


class StatusConsistency(TreeCase):
    def test_done_story_on_ready_dependency_is_an_error(self):
        self.epic("a", story("S-a-1", "ready"), story("S-a-2", "done", "S-a-1"))
        self.assertEqual(self.verdict(), "FAIL")
        self.assertIn("is done but depends on S-a-1", self.messages())

    def test_built_story_on_draft_dependency_is_an_error(self):
        self.epic("a", story("S-a-1", "draft"), story("S-a-2", "built", "S-a-1"))
        self.assertEqual(self.verdict(), "FAIL")

    def test_built_on_built_is_fine(self):
        self.epic("a", story("S-a-1", "built"), story("S-a-2", "built", "S-a-1"))
        self.assertEqual(self.verdict(), "PASS")

    def test_ready_on_draft_is_a_concern(self):
        self.epic("a", story("S-a-1", "draft"), story("S-a-2", "ready", "S-a-1"))
        self.assertEqual(self.verdict(), "CONCERNS")
        self.assertIn("still draft", self.messages())

    def test_ready_on_draft_in_other_epic_also_flags_cross_epic(self):
        self.epic("a", story("S-a-1", "draft"))
        self.epic("b", story("S-b-1", "ready", "S-a-1"))
        self.assertIn("another epic", self.messages())

    def test_draft_on_draft_is_fine(self):
        self.epic("a", story("S-a-1", "draft"), story("S-a-2", "draft", "S-a-1"))
        self.assertEqual(self.verdict(), "PASS")

    def test_unknown_status_is_left_to_plan_check(self):
        self.epic("a", story("S-a-1", "blocked"), story("S-a-2", "done", "S-a-1"))
        self.assertEqual(self.verdict(), "PASS")


class Initiatives(TreeCase):
    INIT = textwrap.dedent("""\
        # Initiatives

        ## Initiative I-1: Fewer failed checkouts
        Goal: customers finish paying on the first try.
        Measure: checkout failure rate below 2% for four weeks.
        """)

    def test_epic_rolls_up_to_defined_initiative(self):
        self.initiatives(self.INIT)
        self.epic("a", story("S-a-1"), initiative="I-1")
        self.assertEqual(self.verdict(), "PASS")

    def test_unknown_initiative_is_an_error(self):
        self.initiatives(self.INIT)
        self.epic("a", story("S-a-1"), initiative="I-9")
        self.assertIn("I-9", self.messages())
        self.assertEqual(self.verdict(), "FAIL")

    def test_orphan_epic_is_a_concern(self):
        self.initiatives(self.INIT)
        self.epic("a", story("S-a-1"), initiative="I-1")
        self.epic("b", story("S-b-1"))
        self.assertIn("names no 'Initiative", self.messages())

    def test_initiative_without_measure_is_an_error(self):
        self.initiatives("## Initiative I-1: Faster search\nGoal: results feel instant.\n")
        self.epic("a", story("S-a-1"), initiative="I-1")
        self.assertIn("Measure", self.messages())
        self.assertEqual(self.verdict(), "FAIL")

    def test_initiative_without_epics_is_a_concern(self):
        self.initiatives(self.INIT + "\n## Initiative I-2: Later\nGoal: g\nMeasure: m\n")
        self.epic("a", story("S-a-1"), initiative="I-1")
        self.assertIn("no epic rolls up", self.messages())

    def test_duplicate_initiative_is_an_error(self):
        self.initiatives(self.INIT + "\n## Initiative I-1: Again\nGoal: g\nMeasure: m\n")
        self.epic("a", story("S-a-1"), initiative="I-1")
        self.assertIn("defined twice", self.messages())

    def test_empty_initiatives_file_is_an_error(self):
        self.initiatives("# Initiatives\n\nnothing yet\n")
        self.epic("a", story("S-a-1"))
        self.assertIn("no '## Initiative", self.messages())

    def test_initiative_line_without_file_is_an_error(self):
        self.epic("a", story("S-a-1"), initiative="I-1")
        self.assertIn("initiatives.md does not exist", self.messages())

    def test_no_initiatives_file_and_no_lines_is_fine(self):
        self.epic("a", story("S-a-1"))
        self.assertEqual(self.verdict(), "PASS")


class OrderAndImpact(TreeCase):
    def build(self):
        self.epic("a", story("S-a-1", "done"), story("S-a-2", "built", "S-a-1"), story("S-a-3", "ready", "S-a-2"),
                  covers="CAP-01")
        self.epic("b", story("S-b-1", "ready", "S-a-3"), story("S-b-2", "ready"), covers="CAP-02")
        return self.check()

    def test_order_puts_dependencies_first(self):
        result = self.build()
        order = tree.build_order(result["stories"])
        self.assertLess(order.index("S-a-1"), order.index("S-a-2"))
        self.assertLess(order.index("S-a-2"), order.index("S-a-3"))
        self.assertLess(order.index("S-a-3"), order.index("S-b-1"))
        self.assertEqual(len(order), 5)

    def test_startable_needs_ready_and_finished_dependencies(self):
        result = self.build()
        self.assertEqual(tree.startable(result["stories"]), ["S-a-3", "S-b-2"])

    def test_impact_of_requirement_follows_dependants(self):
        result = self.build()
        imp = tree.impact("CAP-01", result["epics"], result["stories"])
        self.assertEqual(imp["stories"], ["S-a-1", "S-a-2", "S-a-3"])
        self.assertEqual(imp["dependent_stories"], ["S-b-1"])
        self.assertEqual(imp["epics"], ["a.md", "b.md"])
        self.assertEqual(imp["built_or_done_to_recheck"], ["S-a-1", "S-a-2"])

    def test_impact_of_story_is_transitive(self):
        result = self.build()
        imp = tree.impact("S-a-2", result["epics"], result["stories"])
        self.assertEqual(imp["dependent_stories"], ["S-a-3", "S-b-1"])

    def test_impact_of_epic_by_name(self):
        result = self.build()
        imp = tree.impact("b", result["epics"], result["stories"])
        self.assertEqual(imp["stories"], ["S-b-1", "S-b-2"])
        self.assertEqual(imp["dependent_stories"], [])

    def test_impact_of_unknown_id_is_none(self):
        result = self.build()
        self.assertIsNone(tree.impact("nothing", result["epics"], result["stories"]))

    def test_impact_of_uncovered_requirement_is_empty(self):
        result = self.build()
        imp = tree.impact("CAP-07", result["epics"], result["stories"])
        self.assertEqual(imp["stories"], [])


class Cli(TreeCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_help(self):
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_exit_codes_follow_verdict(self):
        self.epic("a", story("S-a-1"))
        self.assertEqual(self.run_cli(str(self.root)).returncode, 0)
        self.epic("a", story("S-a-1", "draft"), story("S-a-2", "ready", "S-a-1"))
        self.assertEqual(self.run_cli(str(self.root)).returncode, 1)
        self.epic("a", story("S-a-1", "ready", "S-q-1"))
        self.assertEqual(self.run_cli(str(self.root)).returncode, 3)

    def test_missing_folder_is_usage_error(self):
        self.assertEqual(self.run_cli(str(self.root / "nope")).returncode, 2)

    def test_unknown_impact_target_is_usage_error(self):
        self.epic("a", story("S-a-1"))
        self.assertEqual(self.run_cli(str(self.root), "--impact", "S-q-9").returncode, 2)

    def test_json_with_order_and_impact(self):
        self.epic("a", story("S-a-1", "built"), story("S-a-2", "ready", "S-a-1"))
        result = self.run_cli(str(self.root), "--order", "--impact", "S-a-1", "--json")
        data = json.loads(result.stdout)
        self.assertEqual(data["order"], ["S-a-1", "S-a-2"])
        self.assertEqual(data["can_start_now"], ["S-a-2"])
        self.assertEqual(data["impact"]["dependent_stories"], ["S-a-2"])

    def test_order_skipped_when_cycle(self):
        self.epic("a", story("S-a-1", "draft", "S-a-2"), story("S-a-2", "draft", "S-a-1"))
        data = json.loads(self.run_cli(str(self.root), "--order", "--json").stdout)
        self.assertNotIn("order", data)
        self.assertEqual(data["verdict"], "FAIL")

    def test_shipped_example_plan_passes(self):
        result = self.run_cli(str(EXAMPLE))
        self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
