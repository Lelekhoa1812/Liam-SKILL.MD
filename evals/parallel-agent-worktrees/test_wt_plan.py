"""Tests for skills/parallel-agent-worktrees/scripts/wt_plan.py.

Every fixture is built in a temporary directory inside the test. Nothing is
written to the repository.

Run from the repository root:
    python3 -m unittest discover -s evals/parallel-agent-worktrees -t evals/parallel-agent-worktrees
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "parallel-agent-worktrees"
SCRIPT = SKILL / "scripts" / "wt_plan.py"

_spec = importlib.util.spec_from_file_location("wt_plan", SCRIPT)
wt_plan = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = wt_plan
assert _spec.loader is not None
_spec.loader.exec_module(wt_plan)


def run_cli(args: list, cwd: Path) -> tuple:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=str(cwd), capture_output=True, text=True, timeout=60,
    )
    return proc.returncode, proc.stdout, proc.stderr


class PlanCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="wt-plan-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def write(self, data, name: str = "tasks.json") -> Path:
        path = self.tmp / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def rules(self, tasks) -> list:
        code, out, _ = run_cli([str(self.write(tasks)), "--json"], self.tmp)
        self.assertIn(code, (0, 1))
        return [f["rule"] for f in json.loads(out)["findings"]]

    def exit_code(self, tasks, *extra: str) -> int:
        code, _, _ = run_cli([str(self.write(tasks)), *extra], self.tmp)
        return code


class PositiveFixtures(PlanCase):
    def test_disjoint_independent_tasks_pass(self) -> None:
        tasks = [
            {"id": "api", "files": ["services/api/**"]},
            {"id": "web", "files": ["web/src/**"]},
        ]
        self.assertEqual(self.exit_code(tasks), 0)

    def test_dependent_overlap_is_allowed_when_ordered(self) -> None:
        tasks = [
            {"id": "schema", "files": ["src/db/**"], "depends_on": []},
            {"id": "api", "files": ["src/db/queries.py"], "depends_on": ["schema"]},
        ]
        self.assertEqual(self.exit_code(tasks), 0)

    def test_transitive_ordering_clears_overlap(self) -> None:
        tasks = [
            {"id": "a", "files": ["shared/**"]},
            {"id": "b", "files": ["mid/**"], "depends_on": ["a"]},
            {"id": "c", "files": ["shared/x.py"], "depends_on": ["b"]},
        ]
        self.assertEqual(self.rules(tasks), [])

    def test_waves_follow_dependency_depth(self) -> None:
        tasks = [
            {"id": "schema", "files": ["db/**"]},
            {"id": "ui", "files": ["web/**"]},
            {"id": "api", "files": ["src/api/**"], "depends_on": ["schema"]},
            {"id": "e2e", "files": ["tests/e2e/**"], "depends_on": ["api", "ui"]},
        ]
        _, out, _ = run_cli([str(self.write(tasks)), "--json"], self.tmp)
        plan = json.loads(out)
        self.assertEqual(plan["waves"], [["schema", "ui"], ["api"], ["e2e"]])
        self.assertEqual(plan["merge_order"], ["schema", "ui", "api", "e2e"])

    def test_default_branch_is_wt_id(self) -> None:
        tasks = [{"id": "api", "files": ["api/**"]}]
        _, out, _ = run_cli([str(self.write(tasks)), "--json"], self.tmp)
        self.assertEqual(json.loads(out)["tasks"][0]["branch"], "wt/api")

    def test_lockfile_named_by_one_task_only_passes(self) -> None:
        tasks = [
            {"id": "deps", "files": ["package-lock.json", "package.json"]},
            {"id": "web", "files": ["web/**"]},
        ]
        self.assertEqual(self.rules(tasks), [])

    def test_wildcard_basename_does_not_claim_lockfile(self) -> None:
        tasks = [
            {"id": "web", "files": ["web/**"]},
            {"id": "api", "files": ["api/**"]},
        ]
        self.assertEqual(self.rules(tasks), [])


class NegativeFixtures(PlanCase):
    def test_overlap_between_unordered_tasks_fails(self) -> None:
        tasks = [
            {"id": "api", "files": ["src/api/**"]},
            {"id": "ui", "files": ["web/**", "src/api/client.py"]},
        ]
        self.assertIn("OVERLAP", self.rules(tasks))
        self.assertEqual(self.exit_code(tasks), 1)

    def test_case_insensitive_prefix_overlap_is_caught(self) -> None:
        tasks = [
            {"id": "a", "files": ["Src/API/**"]},
            {"id": "b", "files": ["src/api/x.py"]},
        ]
        self.assertIn("OVERLAP", self.rules(tasks))

    def test_leading_dot_slash_is_normalised(self) -> None:
        tasks = [
            {"id": "a", "files": ["./docs/**"]},
            {"id": "b", "files": ["docs/guide.md"]},
        ]
        self.assertIn("OVERLAP", self.rules(tasks))

    def test_match_everything_glob_overlaps_all(self) -> None:
        tasks = [
            {"id": "a", "files": ["**"]},
            {"id": "b", "files": ["web/**"]},
        ]
        self.assertIn("OVERLAP", self.rules(tasks))

    def test_duplicate_id(self) -> None:
        tasks = [{"id": "a", "files": ["x/**"]}, {"id": "a", "files": ["y/**"]}]
        self.assertIn("DUPLICATE_ID", self.rules(tasks))

    def test_unknown_dependency(self) -> None:
        tasks = [{"id": "a", "files": ["x/**"], "depends_on": ["ghost"]}]
        self.assertIn("UNKNOWN_DEP", self.rules(tasks))

    def test_cycle_is_reported_with_its_loop(self) -> None:
        tasks = [
            {"id": "a", "files": ["a/**"], "depends_on": ["b"]},
            {"id": "b", "files": ["b/**"], "depends_on": ["c"]},
            {"id": "c", "files": ["c/**"], "depends_on": ["a"]},
        ]
        code, out, _ = run_cli([str(self.write(tasks))], self.tmp)
        self.assertEqual(code, 1)
        self.assertIn("CYCLE", out)
        self.assertIn("a -> b -> c -> a", out)
        self.assertIn("waves: not computed", out)

    def test_self_dependency_is_a_cycle(self) -> None:
        tasks = [{"id": "a", "files": ["a/**"], "depends_on": ["a"]}]
        self.assertIn("CYCLE", self.rules(tasks))

    def test_duplicate_branch(self) -> None:
        tasks = [
            {"id": "a", "files": ["a/**"], "branch": "same"},
            {"id": "b", "files": ["b/**"], "branch": "same"},
        ]
        self.assertIn("DUPLICATE_BRANCH", self.rules(tasks))

    def test_two_tasks_claim_the_same_lockfile(self) -> None:
        tasks = [
            {"id": "a", "files": ["package-lock.json"]},
            {"id": "b", "files": ["web/**", "package-lock.json"]},
        ]
        self.assertIn("SHARED_GENERATED", self.rules(tasks))

    def test_wildcard_lock_pattern_claims_lockfile(self) -> None:
        tasks = [
            {"id": "a", "files": ["*.lock"]},
            {"id": "b", "files": ["poetry.lock"]},
        ]
        self.assertIn("SHARED_GENERATED", self.rules(tasks))

    def test_two_tasks_claim_the_same_migrations_directory(self) -> None:
        tasks = [
            {"id": "a", "files": ["db/migrations/**"]},
            {"id": "b", "files": ["db/migrations/0042_add_index.sql"]},
        ]
        self.assertIn("SHARED_GENERATED", self.rules(tasks))

    def test_shared_lockfile_still_flagged_when_ordered(self) -> None:
        tasks = [
            {"id": "a", "files": ["yarn.lock"]},
            {"id": "b", "files": ["yarn.lock"], "depends_on": ["a"]},
        ]
        self.assertIn("SHARED_GENERATED", self.rules(tasks))


class UsageErrors(PlanCase):
    def assert_usage(self, args: list, content: str = "") -> None:
        code, _, err = run_cli(args, self.tmp)
        self.assertEqual(code, 2, err)
        self.assertTrue(err.strip())

    def test_invalid_json(self) -> None:
        self.assert_usage([str(self.write("{not json"))])

    def test_missing_file(self) -> None:
        self.assert_usage([str(self.tmp / "absent.json")])

    def test_top_level_not_a_list(self) -> None:
        self.assert_usage([str(self.write({"tasks": []}))])

    def test_bad_id(self) -> None:
        self.assert_usage([str(self.write([{"id": "has space", "files": ["x/**"]}]))])

    def test_empty_files(self) -> None:
        self.assert_usage([str(self.write([{"id": "a", "files": []}]))])

    def test_absolute_pattern(self) -> None:
        self.assert_usage([str(self.write([{"id": "a", "files": ["/etc/**"]}]))])

    def test_parent_traversal_pattern(self) -> None:
        self.assert_usage([str(self.write([{"id": "a", "files": ["../outside/**"]}]))])

    def test_branch_name_with_space_is_rejected(self) -> None:
        self.assert_usage([str(self.write([{"id": "a", "files": ["x/**"], "branch": "feat/a b"}]))])

    def test_unusable_branch_name(self) -> None:
        self.assert_usage([str(self.write([{"id": "a", "files": ["x/**"], "branch": "bad..name"}]))])

    def test_commands_without_base_or_root(self) -> None:
        self.assert_usage([str(self.write([{"id": "a", "files": ["x/**"]}])), "--commands"])

    def test_base_without_commands(self) -> None:
        self.assert_usage([str(self.write([{"id": "a", "files": ["x/**"]}])), "--base", "main"])


class CommandOutput(PlanCase):
    def test_commands_for_a_passing_plan(self) -> None:
        tasks = [
            {"id": "schema", "files": ["db/**"]},
            {"id": "ui", "files": ["web/**"]},
            {"id": "api", "files": ["src/api/**"], "depends_on": ["schema"]},
        ]
        code, out, _ = run_cli(
            [str(self.write(tasks)), "--commands", "--base", "main", "--root", "../wt"], self.tmp)
        self.assertEqual(code, 0)
        self.assertIn("git worktree add -b wt/schema ../wt/schema main", out)
        self.assertIn("git worktree add -b wt/ui ../wt/ui main", out)
        self.assertIn("git worktree add -b wt/api ../wt/api main", out)
        self.assertLess(out.index("git merge --no-ff wt/schema"), out.index("git merge --no-ff wt/api"))
        self.assertIn("-D", out)  # named only to say never use it without checking

    def test_no_commands_when_plan_fails(self) -> None:
        tasks = [{"id": "a", "files": ["x/**"]}, {"id": "b", "files": ["x/**"]}]
        code, out, _ = run_cli(
            [str(self.write(tasks)), "--commands", "--base", "main", "--root", "../wt"], self.tmp)
        self.assertEqual(code, 1)
        self.assertNotIn("git worktree add", out)
        self.assertIn("not printed", out)

    def test_branch_names_are_shell_quoted(self) -> None:
        tasks = [{"id": "a", "files": ["x/**"], "branch": "feat/a;rm"}]
        _, out, _ = run_cli(
            [str(self.write(tasks)), "--commands", "--base", "main", "--root", "../wt"], self.tmp)
        self.assertIn("'feat/a;rm'", out)

    def test_json_contains_commands_when_requested(self) -> None:
        tasks = [{"id": "a", "files": ["x/**"]}]
        _, out, _ = run_cli(
            [str(self.write(tasks)), "--json", "--commands", "--base", "main", "--root", "../wt"], self.tmp)
        self.assertIn("git worktree add", " ".join(json.loads(out)["commands"]))

    def test_script_never_runs_git_or_writes(self) -> None:
        tasks = [{"id": "a", "files": ["x/**"]}, {"id": "b", "files": ["y/**"]}]
        before = sorted(p.name for p in self.tmp.iterdir())
        run_cli([str(self.write(tasks)), "--commands", "--base", "main", "--root", "../wt"], self.tmp)
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), sorted(before + ["tasks.json"]))
        source = SCRIPT.read_text(encoding="utf-8")
        self.assertNotIn("subprocess", source)
        self.assertNotIn("os.system", source)

    def test_help_exits_zero(self) -> None:
        code, out, _ = run_cli(["--help"], self.tmp)
        self.assertEqual(code, 0)
        self.assertIn("--commands", out)


class OverlapHelpers(unittest.TestCase):
    def test_literal_prefix_stops_at_first_wildcard(self) -> None:
        self.assertEqual(wt_plan.literal_prefix("Src/API/**/x"), "src/api/")
        self.assertEqual(wt_plan.literal_prefix("docs/guide.md"), "docs/guide.md")
        self.assertEqual(wt_plan.literal_prefix("**"), "")

    def test_prefix_overlap_is_symmetric_and_conservative(self) -> None:
        self.assertTrue(wt_plan.prefixes_may_overlap("src/a*", "src/ab/x.py"))
        self.assertTrue(wt_plan.prefixes_may_overlap("src/ab/x.py", "src/a*"))
        self.assertFalse(wt_plan.prefixes_may_overlap("web/**", "api/**"))


if __name__ == "__main__":
    unittest.main()
