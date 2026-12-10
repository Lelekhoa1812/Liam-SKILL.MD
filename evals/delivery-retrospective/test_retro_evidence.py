"""Tests for skills/delivery-retrospective/scripts/retro_evidence.py (measure and check-actions).

Run from the repository root:
    python3 -m unittest discover -s evals/delivery-retrospective -t evals/delivery-retrospective
"""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "delivery-retrospective" / "scripts" / "retro_evidence.py"
FORMATS = ROOT / "skills" / "delivery-retrospective" / "references" / "input-formats.md"

spec = importlib.util.spec_from_file_location("retro_evidence", SCRIPT)
retro = importlib.util.module_from_spec(spec)
sys.modules["retro_evidence"] = retro
assert spec.loader is not None
spec.loader.exec_module(retro)

TODAY = dt.date(2026, 12, 11)


def doc_blocks() -> list[tuple[str, str]]:
    return re.findall(r"```(\w+)\n(.*?)```", FORMATS.read_text(encoding="utf-8"), re.S)


def sha(n: int) -> str:
    return hashlib.sha1(f"commit-{n}".encode()).hexdigest()


def c(n: int, parents: list[int], day: int, subject: str, body: str = "", files=None) -> dict:
    return {"sha": sha(n), "parents": [sha(p) for p in parents], "date": f"2026-11-{day:02d}T10:00:00+00:00",
            "subject": subject, "body": body,
            "files": [{"path": p, "added": a, "deleted": d} for p, a, d in (files or [])]}


def parsed(raw: list[dict]) -> list[dict]:
    return retro.parse_log_json(raw)


def story(sid: str, status: str = "done", verify: str = "run it", verified: str = "CI run 1", **extra) -> dict:
    s = retro.new_story(sid, f"title {sid}")
    s.update({"status": status, "verify": verify, "verified": verified})
    s.update(extra)
    return s


def to_git_log(raw: list[dict]) -> str:
    out = []
    for item in raw:
        stats = "\n".join(f"{'-' if f['added'] is None else f['added']}\t"
                          f"{'-' if f['deleted'] is None else f['deleted']}\t{f['path']}" for f in item["files"])
        out.append(f"\x1e{item['sha']}\x1f{' '.join(item['parents'])}\x1f{item['date']}\x1f{item['subject']}"
                   f"\x1f{item['body']}\x1f\n\n{stats}\n")
    return "".join(out)


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def gaps_for(report: dict, sid: str) -> list[str]:
    return [g["gap"] for g in report["gaps"] if g["story"] == sid]


class PlanParsing(unittest.TestCase):
    def test_documented_markdown_plan(self) -> None:
        stories = retro.parse_plan_markdown(doc_blocks()[0][1])
        self.assertEqual([s["id"] for s in stories], ["S-checkin-1", "S-checkin-2", "S-checkin-3", "S-checkin-4"])
        self.assertEqual([s["status"] for s in stories], ["done", "done", "built", "dropped"])
        self.assertEqual(stories[0]["estimate"], 3.0)
        self.assertTrue(stories[0]["verified"].startswith("CI run 4812"))
        self.assertEqual(stories[1]["verified"], "")
        self.assertEqual(stories[2]["origin"], "added")

    def test_documented_json_plan(self) -> None:
        stories = retro.parse_plan_json(json.loads(doc_blocks()[1][1]))
        self.assertEqual(stories[2]["split_from"], "PAY-102")
        self.assertEqual(stories[2]["origin"], "added")
        self.assertEqual(stories[2]["status"], "open")

    def test_status_synonyms(self) -> None:
        for raw, want in [("Closed", "done"), ("cancelled", "dropped"), ("In progress", "open"),
                          ("built", "built"), ("**Done**", "done"), ("", "open"), (None, "open")]:
            self.assertEqual(retro.norm_status(raw), want, raw)

    def test_bold_field_lines_and_list_items(self) -> None:
        text = "- [x] PROJ-7: Export CSV\n  **Status:** done\n  - Verify: download and open it\n- [ ] PROJ-8: Import\n"
        stories = retro.parse_plan_markdown(text)
        self.assertEqual(stories[0]["status"], "done")
        self.assertEqual(stories[0]["verify"], "download and open it")
        self.assertEqual(stories[1]["status"], "open")

    def test_fields_after_unrelated_heading_are_ignored(self) -> None:
        stories = retro.parse_plan_markdown("## Story S-a-1: one\nStatus: done\n## Notes\nStatus: dropped\n")
        self.assertEqual(stories[0]["status"], "done")

    def test_duplicate_id_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "plan.md")
            path.write_text("## Story S-a-1: one\n## Story s-a-1: again\n", encoding="utf-8")
            with self.assertRaises(retro.InputError):
                retro.load_plan(path)

    def test_plan_without_ids_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "plan.md")
            path.write_text("# Sprint\n\nSome prose and no stories.\n", encoding="utf-8")
            with self.assertRaises(retro.InputError):
                retro.load_plan(path)

    def test_json_story_without_id_rejected(self) -> None:
        with self.assertRaises(retro.InputError):
            retro.parse_plan_json({"stories": [{"title": "no id"}]})

    def test_whole_id_matching(self) -> None:
        pattern = retro.id_pattern("S-ui-1")
        self.assertTrue(pattern.search("feat: S-ui-1 add button"))
        self.assertTrue(pattern.search("s-ui-1: lower case"))
        self.assertTrue(pattern.search("(S-ui-1)."))
        self.assertFalse(pattern.search("S-ui-10 other story"))
        self.assertFalse(pattern.search("XS-ui-1 other"))
        self.assertFalse(pattern.search("S-ui-1.2 sub-id"))


class LogParsing(unittest.TestCase):
    def test_git_format_round_trip_with_binary(self) -> None:
        raw = [c(1, [], 1, "S-a-1: first", "body line", [("a.py", 3, 1), ("logo.png", None, None)])]
        commits = retro.parse_log_text(to_git_log(raw))
        self.assertEqual(commits[0]["subject"], "S-a-1: first")
        self.assertEqual(commits[0]["body"], "body line")
        self.assertEqual(commits[0]["files"][1], {"path": "logo.png", "added": None, "deleted": None})

    def test_documented_json_log(self) -> None:
        commits = retro.parse_log_json(json.loads(doc_blocks()[3][1]))
        self.assertEqual(commits[0]["files"][0]["path"], "api/checkin.py")

    def test_malformed_numstat_rejected(self) -> None:
        text = f"\x1e{sha(1)}\x1f\x1f2026-11-01T00:00:00Z\x1fsubj\x1f\x1f\nnot numstat\n"
        with self.assertRaises(retro.InputError):
            retro.parse_log_text(text)

    def test_bad_sha_rejected(self) -> None:
        with self.assertRaises(retro.InputError):
            retro.parse_log_json([{"sha": "not-a-sha", "date": "2026-11-01"}])

    def test_bad_date_rejected(self) -> None:
        with self.assertRaises(retro.InputError):
            retro.parse_log_json([{"sha": sha(1), "date": "yesterday"}])

    def test_too_few_fields_rejected(self) -> None:
        with self.assertRaises(retro.InputError):
            retro.parse_log_text(f"\x1e{sha(1)}\x1fonly two")


class Measure(unittest.TestCase):
    def test_newest_first_log_is_reversed(self) -> None:
        raw = [c(2, [1], 5, "S-a-1: second"), c(1, [], 1, "S-a-1: first")]
        report = retro.measure(parsed(raw), [story("S-a-1")])
        self.assertIn("log was newest first; reversed to oldest first", report["notes"])
        self.assertEqual(report["range"]["first"], sha(1)[:12])

    def test_finished_story_without_commit_is_a_gap(self) -> None:
        report = retro.measure(parsed([c(1, [], 1, "S-a-1: work")]), [story("S-a-1"), story("S-a-2")])
        self.assertTrue(any("no commit names it" in g for g in gaps_for(report, "S-a-2")))
        self.assertEqual(gaps_for(report, "S-a-1"), [])

    def test_unverified_and_uncheckable_stories(self) -> None:
        stories = [story("S-a-1", verified=""), story("S-a-2", verify="", verified="")]
        raw = [c(1, [], 1, "S-a-1: x"), c(2, [1], 2, "S-a-2: y")]
        report = retro.measure(parsed(raw), stories)
        self.assertIn("finished but no evidence that its acceptance check was run", gaps_for(report, "S-a-1"))
        self.assertIn("finished with no acceptance check written", gaps_for(report, "S-a-2"))

    def test_open_and_dropped_stories_with_commits(self) -> None:
        stories = [story("S-a-1", status="open"), story("S-a-2", status="dropped")]
        raw = [c(1, [], 1, "S-a-1: x"), c(2, [1], 2, "S-a-2: y")]
        report = retro.measure(parsed(raw), stories)
        self.assertIn("commits landed but the story is still open in the plan", gaps_for(report, "S-a-1"))
        self.assertIn("marked dropped but commits name it", gaps_for(report, "S-a-2"))

    def test_unplanned_commits_and_share(self) -> None:
        raw = [c(1, [], 1, "S-a-1: x"), c(2, [1], 2, "bump deps"), c(3, [2], 3, "chore: lint")]
        report = retro.measure(parsed(raw), [story("S-a-1")])
        self.assertEqual(report["summary"]["unplanned_commits"], 2)
        self.assertAlmostEqual(report["summary"]["unplanned_share"], 0.667)

    def test_ids_not_in_plan_are_reported(self) -> None:
        raw = [c(1, [], 1, "S-a-1: x"), c(2, [1], 2, "S-a-9: late addition"), c(3, [2], 3, "S-a-10 more")]
        report = retro.measure(parsed(raw), [story("S-a-1"), story("S-a-2", status="open")])
        self.assertEqual(sorted(report["ids_not_in_plan"]), ["S-A-10", "S-A-9"])

    def test_revert_naming_story_is_rework_after_merge(self) -> None:
        raw = [c(1, [], 1, "S-a-1: feature"), c(2, [1], 3, 'Revert "S-a-1: feature"', f"This reverts commit {sha(1)}.")]
        report = retro.measure(parsed(raw), [story("S-a-1")])
        row = report["stories"][0]
        self.assertTrue(row["reverted"])
        self.assertEqual(row["rework_after_merge"], 1)
        self.assertEqual(report["rework_after_merge"][0]["kind"], "revert")

    def test_revert_without_id_inherits_story(self) -> None:
        raw = [c(1, [], 1, "S-a-1: feature"), c(2, [1], 3, "revert: back out the timer", f"This reverts commit {sha(1)[:10]}.")]
        report = retro.measure(parsed(raw), [story("S-a-1")])
        self.assertTrue(report["stories"][0]["reverted"])
        self.assertEqual(report["summary"]["unplanned_commits"], 0)

    def test_fix_after_landing_on_linear_history(self) -> None:
        raw = [c(1, [], 1, "S-a-1: feature"), c(2, [1], 2, "fix(S-a-1): null check"), c(3, [2], 2, "fixup! S-a-1: feature")]
        report = retro.measure(parsed(raw), [story("S-a-1")])
        self.assertEqual(report["stories"][0]["rework_after_merge"], 2)

    def merge_history(self) -> list[dict]:
        # main: 1 -> 5 (merge of branch 2,3,4 for S-a-1) -> 6 -> 8 (merge of 7, a later fix for S-a-1)
        return [
            c(1, [], 1, "initial"),
            c(2, [1], 2, "S-a-1: add booking state", files=[("api/booking.py", 30, 0)]),
            c(3, [2], 2, "fix typo in review", files=[("api/booking.py", 1, 1)]),
            c(4, [3], 3, "tidy tests", files=[("tests/test_booking.py", 10, 0)]),
            c(5, [1, 4], 3, "Merge pull request #12 from org/s-a-1-booking", "S-a-1: booking state"),
            c(6, [5], 4, "docs: readme"),
            c(7, [5], 5, "fix: S-a-1 double booking", files=[("api/booking.py", 4, 2)]),
            c(8, [6, 7], 5, "Merge pull request #15 from org/fix-double-booking"),
        ]

    def test_branch_commits_attributed_through_merge(self) -> None:
        report = retro.measure(parsed(self.merge_history()), [story("S-a-1")])
        row = report["stories"][0]
        self.assertEqual(row["commits"], 4)  # 2, 3, 4 via the merge, and 7
        self.assertEqual(row["fixes_before_merge"], 1)
        self.assertEqual(row["rework_after_merge"], 1)
        unplanned = {u["subject"] for u in report["unplanned_commits"]}
        self.assertEqual(unplanned, {"initial", "docs: readme"})

    def test_revert_of_merge_attributes_to_its_stories(self) -> None:
        raw = [
            c(1, [], 1, "initial"),
            c(2, [1], 2, "S-b-1: thing"),
            c(3, [1, 2], 2, "Merge branch 'feature'"),
            c(4, [3], 4, 'Revert "Merge branch \'feature\'"', f"This reverts commit {sha(3)}, reversing changes."),
        ]
        report = retro.measure(parsed(raw), [story("S-b-1")])
        self.assertTrue(report["stories"][0]["reverted"])
        self.assertEqual(report["stories"][0]["rework_after_merge"], 1)

    def test_possible_followup_fix_without_id(self) -> None:
        raw = [c(1, [], 1, "S-a-1: feature", files=[("api/a.py", 10, 0)]),
               c(2, [1], 3, "fix: crash on empty list", files=[("api/a.py", 2, 1)]),
               c(3, [2], 4, "fix: unrelated", files=[("web/b.ts", 2, 1)])]
        report = retro.measure(parsed(raw), [story("S-a-1")])
        self.assertEqual(len(report["possible_followups"]), 1)
        self.assertEqual(report["possible_followups"][0]["stories"], ["S-a-1"])
        self.assertEqual(report["possible_followups"][0]["shared_files"], ["api/a.py"])

    def test_fix_before_story_landed_is_not_a_followup(self) -> None:
        raw = [c(1, [], 1, "fix: prep", files=[("api/a.py", 2, 1)]),
               c(2, [1], 3, "S-a-1: feature", files=[("api/a.py", 10, 0)])]
        report = retro.measure(parsed(raw), [story("S-a-1")])
        self.assertEqual(report["possible_followups"], [])

    def test_churn_counts_binary_and_limit(self) -> None:
        raw = [c(1, [], 1, "S-a-1: a", files=[("x.py", 5, 1), ("img.png", None, None)]),
               c(2, [1], 2, "S-a-2: b", files=[("x.py", 3, 3), ("img.png", None, None)]),
               c(3, [2], 3, "misc", files=[("y.py", 1, 0)])]
        report = retro.measure(parsed(raw), [story("S-a-1"), story("S-a-2")], top=2)
        self.assertEqual(len(report["churn"]), 2)
        top = report["churn"][0]
        self.assertEqual((top["path"], top["commits"], top["added"], top["deleted"]), ("x.py", 2, 8, 4))
        self.assertEqual(top["stories"], ["S-a-1", "S-a-2"])
        self.assertEqual(report["churn"][1]["binary_revisions"], 2)

    def test_estimate_and_span(self) -> None:
        raw = [c(1, [], 1, "S-a-1: start"), c(2, [1], 6, "S-a-1: finish")]
        report = retro.measure(parsed(raw), [story("S-a-1", estimate=2.0)])
        row = report["stories"][0]
        self.assertEqual((row["estimate"], row["active_days"], row["first_commit"]), (2.0, 6, "2026-11-01"))

    def test_plan_counts(self) -> None:
        stories = [story("S-a-1"), story("S-a-2", origin="added"), story("S-a-3", status="dropped"),
                   story("S-a-4", status="built", split_from="S-a-1"), story("S-a-5", status="open")]
        summary = retro.measure(parsed([c(1, [], 1, "S-a-1: x")]), stories)["summary"]
        self.assertEqual((summary["stories_planned"], summary["stories_added"], summary["stories_dropped"],
                          summary["stories_split"], summary["stories_built_not_done"], summary["stories_open"]),
                         (4, 1, 1, 1, 1, 1))

    def test_numeric_ids_warn(self) -> None:
        report = retro.measure(parsed([c(1, [], 1, "3.4 work")]), [story("3.4")])
        self.assertTrue(any("no letters" in n for n in report["notes"]))

    def test_no_plan_leaves_unplanned_unmeasured(self) -> None:
        report = retro.measure(parsed([c(1, [], 1, "anything")]), [])
        self.assertIsNone(report["summary"]["unplanned_commits"])
        self.assertIn("not measured without a plan", retro.render_measure(report))

    def test_empty_log_is_noted(self) -> None:
        report = retro.measure([], [story("S-a-1")])
        self.assertTrue(any("no commits" in n for n in report["notes"]))

    def test_export_format_has_no_author_fields(self) -> None:
        self.assertNotRegex(retro.LOG_FORMAT, r"%a[nNeElL]|%c[nNeE]")
        report = retro.measure(parsed([c(1, [], 1, "S-a-1: x")]), [story("S-a-1")])
        self.assertNotIn("author", json.dumps(report).lower())


class Forge(unittest.TestCase):
    def test_documented_forge_file(self) -> None:
        forge = json.loads(doc_blocks()[4][1])
        stories = retro.parse_plan_markdown(doc_blocks()[0][1])
        out = retro.analyse_forge(forge, stories, "main")
        self.assertEqual(out["review_rounds_per_story"]["S-checkin-2"], {"pull_requests": 1, "review_rounds": 4})
        self.assertEqual(out["pull_requests_with_3plus_rounds"][0]["number"], 34)
        self.assertEqual(out["ci_failure_rate"], 0.5)
        self.assertEqual(out["ci_failure_rate_main"], 0.0)

    def test_timed_out_counts_as_failure_and_cancelled_is_excluded(self) -> None:
        forge = {"ci_runs": [{"conclusion": "timed_out"}, {"conclusion": "success"}, {"conclusion": "cancelled"}]}
        out = retro.analyse_forge(forge, [], "main")
        self.assertEqual(out["ci_failure_rate"], 0.5)
        self.assertIsNone(out["ci_failure_rate_main"])

    def test_unlinked_pull_requests_listed(self) -> None:
        out = retro.analyse_forge({"pull_requests": [{"number": 9, "title": "bump", "review_rounds": 0}]},
                                  [story("S-a-1")], "main")
        self.assertEqual(out["pull_requests_naming_no_story"], [9])

    def test_malformed_forge_rejected(self) -> None:
        for bad in ([], {"pull_requests": {}}, {"pull_requests": [{"review_rounds": -1}]},
                    {"ci_runs": ["x"]}):
            with self.assertRaises(retro.InputError, msg=str(bad)):
                retro.analyse_forge(bad, [], "main")


class MeasureCli(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.log = self.dir / "retro.log"
        self.log.write_text(to_git_log([c(1, [], 1, "S-a-1: x", files=[("a.py", 1, 0)])]), encoding="utf-8")
        self.plan = self.dir / "plan.md"
        self.plan.write_text("## Story S-a-1: one\nStatus: done\nVerify: run it\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_help(self) -> None:
        for args in (["--help"], ["measure", "--help"], ["check-actions", "--help"]):
            result = run_cli(*args)
            self.assertEqual(result.returncode, 0)
            self.assertIn("usage:", result.stdout)

    def test_no_mode_is_usage_error(self) -> None:
        self.assertEqual(run_cli().returncode, 2)

    def test_json_output_and_exit_zero(self) -> None:
        result = run_cli("measure", "--log", str(self.log), "--plan", str(self.plan), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["summary"]["evidence_gaps"], 1)

    def test_strict_exits_one_on_gaps(self) -> None:
        result = run_cli("measure", "--log", str(self.log), "--plan", str(self.plan), "--strict")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no evidence that its acceptance check was run", result.stdout)

    def test_range_with_log_is_usage_error(self) -> None:
        result = run_cli("measure", "--log", str(self.log), "--range", "a..b")
        self.assertEqual(result.returncode, 2)

    def test_missing_files_are_input_errors(self) -> None:
        self.assertEqual(run_cli("measure", "--log", str(self.dir / "nope.log")).returncode, 2)
        self.assertEqual(run_cli("measure", "--log", str(self.log), "--plan", str(self.dir / "x.md")).returncode, 2)
        self.assertEqual(run_cli("measure", "--repo", str(self.dir / "norepo")).returncode, 2)

    def test_log_without_separators_rejected(self) -> None:
        self.log.write_text("commit abc\nAuthor: someone\n", encoding="utf-8")
        result = run_cli("measure", "--log", str(self.log))
        self.assertEqual(result.returncode, 2)
        self.assertIn("record separators", result.stderr)

    def test_bad_forge_json_rejected(self) -> None:
        forge = self.dir / "forge.json"
        forge.write_text("{not json", encoding="utf-8")
        self.assertEqual(run_cli("measure", "--log", str(self.log), "--forge", str(forge)).returncode, 2)

    def test_not_a_repository_is_input_error(self) -> None:
        if not shutil.which("git"):
            self.skipTest("git not installed")
        result = run_cli("measure", "--repo", str(self.dir), "--range", "HEAD~1..HEAD")
        self.assertEqual(result.returncode, 2)


@unittest.skipUnless(shutil.which("git"), "git not installed")
class RealRepository(unittest.TestCase):
    def git(self, *args: str) -> str:
        env_args = ["-c", "user.name=Retro Test", "-c", "user.email=retro@localhost",
                    "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main"]
        result = subprocess.run(["git", "-C", str(self.repo), *env_args, *args],
                                capture_output=True, text=True, check=True)
        return result.stdout.strip()

    def write(self, name: str, text: str) -> None:
        (self.repo / name).write_text(text, encoding="utf-8")
        self.git("add", name)

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.git("init", "-q")
        self.write("app.py", "v0\n")
        self.git("commit", "-q", "-m", "initial")
        self.base = self.git("rev-parse", "HEAD")
        self.git("checkout", "-q", "-b", "feature")
        self.write("app.py", "v1\n")
        self.git("commit", "-q", "-m", "S-x-1: first version")
        self.write("app.py", "v1 fixed\n")
        self.git("commit", "-q", "-m", "address review comments")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "feature", "-m", "Merge feature for S-x-1")
        self.write("app.py", "v1 fixed again\n")
        self.git("commit", "-q", "-m", "fix: S-x-1 crash on start")
        self.write("notes.md", "n\n")
        self.git("commit", "-q", "-m", "S-x-5: something the plan never had")
        self.plan = self.repo / "plan.md"
        self.plan.write_text("## Story S-x-1: one\nStatus: done\nVerify: run app\nVerified: CI run 7\n"
                             "## Story S-x-2: two\nStatus: done\nVerify: run app\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_measure_reads_real_history(self) -> None:
        result = run_cli("measure", "--repo", str(self.repo), "--range", f"{self.base}..HEAD",
                         "--plan", str(self.plan), "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        row = next(r for r in report["stories"] if r["id"] == "S-x-1")
        self.assertEqual(row["commits"], 3)
        self.assertEqual(row["rework_after_merge"], 1)
        self.assertEqual(report["summary"]["merges"], 1)
        self.assertIn("S-X-5", report["ids_not_in_plan"])
        self.assertTrue(any("no commit names it" in g for g in gaps_for(report, "S-x-2")))

    def test_exported_log_matches_direct_read(self) -> None:
        exported = subprocess.run(
            ["git", "-C", str(self.repo), "-c", "core.quotePath=false", "log", "--reverse", "--no-renames",
             "--numstat", retro.LOG_FORMAT, f"{self.base}..HEAD"], capture_output=True, text=True, check=True).stdout
        log = Path(self.tmp.name, "retro.log")
        log.write_text(exported, encoding="utf-8")
        direct = run_cli("measure", "--repo", str(self.repo), "--range", f"{self.base}..HEAD", "--plan", str(self.plan), "--json")
        from_file = run_cli("measure", "--log", str(log), "--plan", str(self.plan), "--json")
        self.assertEqual(json.loads(direct.stdout)["summary"], json.loads(from_file.stdout)["summary"])


class CheckActions(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def item(self, **extra) -> dict:
        base = retro.new_action("A1", "Add a CI job that runs the Verify commands")
        base.update({"owner": "platform lead", "due": "2027-01-15",
                     "check": "job `verify-stories` is a required check"})
        base.update(extra)
        return base

    def findings(self, items, **kw) -> list[str]:
        return retro.check_actions(items, kw.pop("today", TODAY), **kw)

    def assertFinding(self, items, fragment: str, **kw) -> None:
        found = self.findings(items, **kw)
        self.assertTrue(any(fragment in f for f in found), f"{fragment!r} not in {found}")

    def test_documented_list_passes(self) -> None:
        path = self.dir / "a.md"
        path.write_text(doc_blocks()[5][1], encoding="utf-8")
        items, date = retro.load_actions(path)
        self.assertEqual(date, "2026-12-11")
        self.assertEqual([i["status"] for i in items], ["open", "open", "done"])
        self.assertEqual(self.findings(items), [])

    def test_documented_table_passes(self) -> None:
        path = self.dir / "a.md"
        path.write_text(doc_blocks()[6][1], encoding="utf-8")
        items, _ = retro.load_actions(path)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["owner"], "platform lead")
        self.assertEqual(self.findings(items), [])

    def test_group_owners_rejected(self) -> None:
        for owner in ("the team", "Everyone", "we", "TBD", "Ana and Ben", "Ana, Ben", "dev/ops"):
            found = self.findings([self.item(owner=owner)])
            self.assertTrue(any("not one accountable" in f for f in found), (owner, found))

    def test_missing_owner(self) -> None:
        self.assertFinding([self.item(owner="")], "no owner")

    def test_due_not_a_date(self) -> None:
        self.assertFinding([self.item(due="next sprint")], "not a date in YYYY-MM-DD form")

    def test_due_impossible_date(self) -> None:
        self.assertFinding([self.item(due="2027-02-30")], "not a real date")

    def test_overdue(self) -> None:
        self.assertFinding([self.item(due="2026-12-01")], "overdue")

    def test_due_beyond_horizon(self) -> None:
        self.assertFinding([self.item(due="2027-06-30")], "more than 90 days away")
        self.assertEqual(self.findings([self.item(due="2027-06-30")], horizon_days=365), [])

    def test_vague_checks_rejected(self) -> None:
        for check in ("better", "Done.", "monitoring", "team agrees", "people feel heard"):
            self.assertTrue(any("cannot be run or observed" in f for f in self.findings([self.item(check=check)])), check)

    def test_missing_check(self) -> None:
        self.assertFinding([self.item(check="")], "no check")

    def test_concrete_checks_accepted(self) -> None:
        for check in ("`make verify` exits 0 on main", "docs/on-call.md exists and is linked",
                      "zero reverts in the next 2 sprints", "alert fires in the staging drill"):
            self.assertEqual(self.findings([self.item(check=check)]), [], check)

    def test_intention_action_rejected(self) -> None:
        self.assertFinding([self.item(action="Be more careful with migrations")], "is an intention")

    def test_done_without_evidence(self) -> None:
        self.assertFinding([self.item(status="done", owner="", check="")], "done with no evidence")
        self.assertEqual(self.findings([self.item(status="done", evidence="commit 4be21f0")]), [])

    def test_dropped_without_reason(self) -> None:
        self.assertFinding([self.item(status="dropped")], "dropped with no reason")

    def test_carried_over_twice(self) -> None:
        self.assertFinding([self.item(carried_over=2)], "carried over 2 times")
        self.assertEqual(self.findings([self.item(carried_over=1)]), [])

    def test_too_many_open_items(self) -> None:
        items = [self.item(id=f"A{n}") for n in range(1, 5)]
        self.assertFinding(items, "4 open action items; keep at most 3")
        self.assertEqual(self.findings(items, max_open=4), [])

    def test_duplicate_and_missing_ids(self) -> None:
        self.assertFinding([self.item(), self.item()], "id used more than once")
        self.assertFinding([self.item(id="")], "no id")

    def test_previous_items_must_be_followed_up(self) -> None:
        previous = [self.item(id="P1"), self.item(id="P2", status="done", evidence="x")]
        self.assertFinding([self.item()], "P1: open in the previous retrospective", previous=previous)
        current = [self.item(), self.item(id="P1", status="done", evidence="commit abc1234")]
        self.assertEqual(self.findings(current, previous=previous), [])

    def test_no_evidence_found_counts_as_open(self) -> None:
        path = self.dir / "a.md"
        path.write_text("- P1: write the guide\n  Status: no evidence found\n  Owner: support lead\n"
                        "  Due: 2027-01-08\n  Check: docs/on-call.md exists\n", encoding="utf-8")
        items, _ = retro.load_actions(path)
        self.assertEqual(items[0]["status"], "open")

    def test_json_actions(self) -> None:
        path = self.dir / "a.json"
        path.write_text(json.dumps({"date": "2026-12-11", "actions": [
            {"id": "A1", "action": "Add job", "owner": "the team", "due": "2027-01-15", "check": "job runs",
             "carried_over": 3}]}), encoding="utf-8")
        result = run_cli("check-actions", str(path), "--json")
        self.assertEqual(result.returncode, 1)
        out = json.loads(result.stdout)
        self.assertEqual(out["today"], "2026-12-11")
        self.assertEqual(len(out["findings"]), 2)

    def test_cli_pass_and_fail(self) -> None:
        good = self.dir / "good.md"
        good.write_text(doc_blocks()[5][1], encoding="utf-8")
        self.assertEqual(run_cli("check-actions", str(good)).returncode, 0)
        bad = self.dir / "bad.md"
        bad.write_text("date: 2026-12-11\n- [ ] A1: Communicate better\n  Owner: everyone\n", encoding="utf-8")
        result = run_cli("check-actions", str(bad))
        self.assertEqual(result.returncode, 1)
        self.assertIn("no due date", result.stdout)

    def test_previous_cli(self) -> None:
        prev = self.dir / "prev.md"
        prev.write_text("- [ ] P9: old item\n  Owner: lead\n  Due: 2026-11-01\n  Check: file x.md exists\n",
                        encoding="utf-8")
        cur = self.dir / "cur.md"
        cur.write_text(doc_blocks()[5][1], encoding="utf-8")
        result = run_cli("check-actions", str(cur), "--previous", str(prev))
        self.assertEqual(result.returncode, 1)
        self.assertIn("P9", result.stdout)

    def test_input_errors(self) -> None:
        empty = self.dir / "empty.md"
        empty.write_text("# Retro\n\nNo actions.\n", encoding="utf-8")
        self.assertEqual(run_cli("check-actions", str(empty)).returncode, 2)
        broken = self.dir / "broken.json"
        broken.write_text("[{", encoding="utf-8")
        self.assertEqual(run_cli("check-actions", str(broken)).returncode, 2)
        good = self.dir / "good.md"
        good.write_text(doc_blocks()[5][1], encoding="utf-8")
        self.assertEqual(run_cli("check-actions", str(good), "--today", "11/12/2026").returncode, 2)
        self.assertEqual(run_cli("check-actions", str(good), "--max-open", "0").returncode, 2)
        self.assertEqual(run_cli("check-actions", str(self.dir / "missing.md")).returncode, 2)

    def test_table_row_mismatch_rejected(self) -> None:
        path = self.dir / "t.md"
        path.write_text("| ID | Action | Owner |\n| --- | --- | --- |\n| A1 | do it |\n", encoding="utf-8")
        with self.assertRaises(retro.InputError):
            retro.load_actions(path)

    def test_today_flag_overrides_file_date(self) -> None:
        path = self.dir / "a.md"
        path.write_text(doc_blocks()[5][1], encoding="utf-8")
        result = run_cli("check-actions", str(path), "--today", "2027-01-10", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertTrue(any("overdue" in f for f in json.loads(result.stdout)["findings"]))


if __name__ == "__main__":
    unittest.main()
