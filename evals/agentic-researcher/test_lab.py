"""Tests for skills/agentic-researcher/scripts/lab.py.

Run from the repository root:
    python3 -m unittest discover -s evals/agentic-researcher

Each test builds a workspace in a temporary folder and drives the CLI in-process. Exit codes:
0 ok, 1 missing workspace, 2 argparse, 3 refused by the research rules.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "agentic-researcher" / "scripts" / "lab.py"
_spec = importlib.util.spec_from_file_location("lab", SCRIPT)
lab = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(lab)

STAGES = lab.STAGES


class LabCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.cwd = os.getcwd()
        os.chdir(self.tmp)
        self.root = self.tmp / ".research"

    def tearDown(self) -> None:
        os.chdir(self.cwd)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_lab(self, *args: str) -> tuple[int, dict | str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = lab.main(["--root", str(self.root), *args])
            except SystemExit as exc:
                code = int(exc.code or 0)
        text = out.getvalue()
        try:
            data: dict | str = json.loads(text) if text.strip() else {}
        except json.JSONDecodeError:
            data = text
        return code, data, err.getvalue()

    def ok(self, *args: str) -> dict:
        code, data, err = self.run_lab(*args)
        self.assertEqual(code, 0, f"{args} failed: {err}")
        return data  # type: ignore[return-value]

    def refused(self, *args: str, contains: str = "") -> str:
        code, _, err = self.run_lab(*args)
        self.assertEqual(code, 3, f"{args} should be refused, got {code}: {err}")
        self.assertIn(contains, err)
        return err

    # helpers --------------------------------------------------------------
    def init(self, *extra: str) -> None:
        self.ok("init", "--question", "Does X improve Y?", "--domain", "ml", "--success", "effect measured", *extra)

    def add_hyp(self, statement: str = "X improves Y") -> str:
        return self.ok("hyp", "add", "--statement", statement, "--prediction", "Y up by 1",
                       "--falsifier", "Y not up")["id"]

    def prereg(self, hyp: str, seeds: int = 2) -> str:
        return self.ok("prereg", "--hypothesis", hyp, "--metric", "acc", "--prediction", "acc >= 0.8",
                       "--analysis", "mean over seeds", "--seeds", str(seeds))["id"]

    def write_runs(self, exp: str, seeds, metric: float = 0.9, exit_code: int = 0, inputs: dict | None = None,
                   plan_sha: str | None = "auto") -> list[str]:
        plan = self.root / "experiments" / exp / "plan.md"
        sha = lab.sha256_file(plan) if plan_sha == "auto" else plan_sha
        paths = []
        for seed in seeds:
            folder = self.root / "experiments" / exp / "runs" / f"seed-{seed}"
            folder.mkdir(parents=True, exist_ok=True)
            run = {"seed": seed, "exit_code": exit_code, "timed_out": False, "plan_sha256": sha,
                   "inputs_resolved": inputs or {}, "metrics": {"acc": metric + seed * 0.001}}
            (folder / "run.json").write_text(json.dumps(run))
            paths.append(str(folder / "run.json"))
        return paths

    def confirmed_experiment(self, hyp: str, seeds=(1, 2)) -> str:
        exp = self.prereg(hyp, seeds=len(seeds))
        runs = self.write_runs(exp, seeds)
        self.ok("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold on all seeds",
                "--metric-key", "acc", "--run", *runs)
        return exp

    def full_cycle(self, progress: str = "yes", signature: str = "", experiment: bool = False) -> None:
        for stage in STAGES:
            if stage in ("Evaluate", "Audit"):
                self.ok("stage", stage, "done", "--summary", f"{stage} ran and found nothing", "--findings", "0")
            elif stage == "Revalidate":
                if progress == "yes":
                    self.ok("source", "add", "--title", "A checked paper", "--doi", "10.1000/x", "--status", "verified",
                            "--how", "scholar.py verify --doi: title match 0.98; read section 2")
                self.ok("stage", stage, "done", "--summary", "re-ran from a clean state", "--progress", progress,
                        "--signature", signature)
            elif stage in ("Repair", "Refine"):
                self.ok("stage", stage, "skipped", "--summary", "nothing needed this cycle")
            else:
                self.ok("stage", stage, "done", "--summary", f"{stage} ran with evidence recorded")


class InitAndBrief(LabCase):
    def test_init_creates_layout_and_charter(self):
        self.init()
        for sub in ("experiments", "sources", "digests", "notes"):
            self.assertTrue((self.root / sub).is_dir())
        charter = (self.root / "charter.md").read_text()
        self.assertIn("Does X improve Y?", charter)
        self.assertIn("K-1: effect measured", charter)
        self.assertIn("Autonomy contract", charter)

    def test_init_twice_is_refused_without_force(self):
        self.init()
        self.refused("init", "--question", "Again?", contains="already exists")
        self.ok("init", "--question", "Again?", "--force")

    def test_missing_workspace_is_a_file_error(self):
        code, _, err = self.run_lab("brief")
        self.assertEqual(code, 1)
        self.assertIn("no research workspace", err)

    def test_brief_reports_position_and_decision(self):
        self.init()
        brief = self.ok("brief")
        self.assertEqual(brief["cycle"], 1)
        self.assertEqual(brief["next_stage"], "Investigate")
        self.assertEqual(brief["decision"]["decision"], "continue")


class StageOrder(LabCase):
    def test_out_of_order_stage_is_refused(self):
        self.init()
        self.refused("stage", "Design", "done", "--summary", "designed something good", contains="expects Investigate")

    def test_short_summary_is_refused(self):
        self.init()
        self.refused("stage", "Investigate", "done", "--summary", "ok", contains="summary")

    def test_never_skip_stages(self):
        self.init()
        self.refused("stage", "Investigate", "skipped", "--summary", "skipping the scouting", contains="never skipped")

    def test_execute_cannot_be_skipped_after_prereg(self):
        self.init()
        hyp = self.add_hyp()
        self.ok("stage", "Investigate", "done", "--summary", "read the literature and data")
        self.prereg(hyp)
        self.ok("stage", "Design", "done", "--summary", "preregistered E-1 with two seeds")
        self.refused("stage", "Implement", "skipped", "--summary", "reused the old script", contains="preregistered")
        self.ok("stage", "Implement", "done", "--summary", "wrote the experiment script")
        self.refused("stage", "Execute", "skipped", "--summary", "no time to run it", contains="preregistered")

    def test_scouting_cycle_may_skip_experiment_stages(self):
        self.init()
        self.ok("stage", "Investigate", "done", "--summary", "scouted three indexes")
        self.ok("stage", "Design", "skipped", "--summary", "scouting cycle only")
        for stage in ("Implement", "Execute", "Test"):
            self.ok("stage", stage, "skipped", "--summary", "scouting cycle, no experiment")

    def test_evaluate_needs_findings(self):
        self.init()
        for stage in STAGES[:5]:
            self.ok("stage", stage, "done", "--summary", f"{stage} done with evidence")
        self.refused("stage", "Evaluate", "done", "--summary", "compared with the plan", contains="--findings")

    def test_repair_skip_needs_clean_evaluate_and_audit(self):
        self.init()
        for stage in STAGES[:5]:
            self.ok("stage", stage, "done", "--summary", f"{stage} done with evidence")
        self.ok("stage", "Evaluate", "done", "--summary", "one problem found", "--findings", "1")
        self.ok("stage", "Audit", "done", "--summary", "red team found nothing", "--findings", "0")
        self.refused("stage", "Repair", "skipped", "--summary", "skipping the repair", contains="0 findings")

    def test_revalidate_needs_progress_and_refuses_unrepaired_failure(self):
        self.init()
        self.ok("stage", "Investigate", "done", "--summary", "read the data files")
        self.ok("stage", "Design", "done", "--summary", "chose the approach")
        self.ok("stage", "Implement", "done", "--summary", "wrote the script")
        self.ok("stage", "Execute", "failed", "--summary", "script crashed with OOM")
        self.ok("stage", "Test", "done", "--summary", "controls checked ok")
        self.ok("stage", "Evaluate", "done", "--summary", "nothing to evaluate yet", "--findings", "1")
        self.ok("stage", "Audit", "done", "--summary", "audit found the OOM", "--findings", "1")
        self.ok("stage", "Repair", "failed", "--summary", "could not fix the OOM yet")
        self.ok("stage", "Refine", "skipped", "--summary", "nothing to refine yet")
        self.refused("stage", "Revalidate", "done", "--summary", "re-ran the checks", contains="--progress")
        self.refused("stage", "Revalidate", "done", "--summary", "re-ran the checks", "--progress", "no",
                     contains="no Repair")
        self.ok("stage", "Revalidate", "failed", "--summary", "still failing with OOM", "--progress", "no",
                "--signature", "OOM")
        self.assertEqual(self.ok("brief")["cycle"], 2)


class Hypotheses(LabCase):
    def test_hypothesis_needs_falsifier_and_valid_prior(self):
        self.init()
        self.refused("hyp", "add", "--statement", "X", "--prediction", "Y", "--falsifier", " ", contains="falsifier")
        self.refused("hyp", "add", "--statement", "X", "--prediction", "Y", "--falsifier", "Z", "--prior", "1",
                     contains="prior")

    def test_ranking_prefers_uncertain_valuable_untried(self):
        self.init()
        self.ok("hyp", "add", "--statement", "near certain", "--prediction", "p", "--falsifier", "f", "--prior", "0.95")
        self.ok("hyp", "add", "--statement", "uncertain high", "--prediction", "p", "--falsifier", "f",
                "--prior", "0.5", "--value", "high")
        ranked = self.ok("hyp", "list", "--open")["hypotheses"]
        self.assertEqual(ranked[0]["statement"], "uncertain high")

    def test_cannot_mark_supported_without_result(self):
        self.init()
        hyp = self.add_hyp()
        self.refused("hyp", "set", hyp, "--status", "supported", "--reason", "it feels right", contains="without a confirmed")
        self.ok("hyp", "set", hyp, "--status", "parked", "--reason", "lower value than H-2")


class Preregistration(LabCase):
    def test_prereg_locks_plan_and_result_refuses_edit(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        plan = self.root / "experiments" / exp / "plan.md"
        self.assertIn("Prediction: acc >= 0.8", plan.read_text())
        runs = self.write_runs(exp, (1, 2))
        plan.write_text(plan.read_text() + "\nChanged analysis after seeing data.\n")
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs,
                     contains="changed after it was locked")

    def test_amend_allows_result_but_caps_grade(self):
        self.init()
        hyp = self.add_hyp()
        exp = self.prereg(hyp)
        plan = self.root / "experiments" / exp / "plan.md"
        plan.write_text(plan.read_text() + "\nFixed a typo in the metric name.\n")
        self.ok("amend", exp, "--reason", "metric name typo")
        runs = self.write_runs(exp, (1, 2))
        self.ok("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs)
        self.refused("claim", "add", "--statement", "X improves Y", "--evidence", exp, "--grade", "supported",
                     contains="deviated")
        self.ok("claim", "add", "--statement", "X improves Y", "--evidence", exp, "--grade", "suggested")

    def test_prereg_refused_for_unknown_or_closed_hypothesis(self):
        self.init()
        self.refused("prereg", "--hypothesis", "H-9", "--metric", "m", "--prediction", "p", "--analysis", "a",
                     contains="unknown hypothesis")
        hyp = self.add_hyp()
        self.ok("hyp", "set", hyp, "--status", "parked", "--reason", "deprioritised")
        self.refused("prereg", "--hypothesis", hyp, "--metric", "m", "--prediction", "p", "--analysis", "a",
                     contains="parked")


class Results(LabCase):
    def test_confirmed_needs_runs(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", contains="needs --run")

    def test_failed_run_cannot_confirm(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        runs = self.write_runs(exp, (1, 2), exit_code=1)
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs,
                     contains="failed or timed out")
        self.ok("result", exp, "--outcome", "invalid", "--summary", "runs crashed, instrument broken", "--run", *runs)

    def test_one_result_per_experiment_unless_invalid(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        bad = self.write_runs(exp, (1, 2), exit_code=1)
        self.ok("result", exp, "--outcome", "invalid", "--summary", "instrument crashed on both seeds", "--run", *bad)
        runs = self.write_runs(exp, (3, 4))
        self.ok("result", exp, "--outcome", "refuted", "--summary", "acc below threshold after fix", "--run", *runs)
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold now", "--run", *runs,
                     contains="one result")

    def test_runs_under_other_plan_hash_are_refused(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        runs = self.write_runs(exp, (1, 2), plan_sha="0" * 64)
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs,
                     contains="locked plan")

    def test_value_must_match_logs(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        runs = self.write_runs(exp, (1, 2), metric=0.9)
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--metric-key", "acc",
                     "--value", "0.99", "--run", *runs, contains="does not match")
        res = self.ok("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--metric-key", "acc",
                      "--run", *runs)
        self.assertAlmostEqual(res["value"], 0.9015)

    def test_short_seeds_cap_grade(self):
        self.init()
        hyp = self.add_hyp()
        exp = self.prereg(hyp, seeds=3)
        runs = self.write_runs(exp, (1, 2))
        res = self.ok("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs)
        self.assertTrue(res["runs_short"])
        self.refused("claim", "add", "--statement", "X improves Y", "--evidence", exp, "--grade", "supported",
                     contains="fewer seeds")


    def test_unfrozen_run_inputs_are_recorded_not_refused(self):
        self.init()
        data = self.tmp / "data.csv"
        data.write_text("x\n1\n")
        exp = self.prereg(self.add_hyp())
        inputs = {str(data.resolve()): lab.sha256_file(data)}
        runs = self.write_runs(exp, (1, 2), inputs=inputs)
        res = self.ok("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs)
        self.assertEqual(res["unfrozen_inputs"], [str(data.resolve())])
        self.assertIn("not frozen", res["unfrozen_note"])

    def test_frozen_run_inputs_leave_no_unfrozen_note(self):
        self.init()
        data = self.tmp / "data.csv"
        data.write_text("x\n1\n")
        self.ok("freeze", "--file", str(data), "--reason", "the held-out data")
        exp = self.prereg(self.add_hyp())
        inputs = {str(data.resolve()): lab.sha256_file(data)}
        runs = self.write_runs(exp, (1, 2), inputs=inputs)
        res = self.ok("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs)
        self.assertEqual(res["unfrozen_inputs"], [])
        self.assertNotIn("unfrozen_note", res)

class Freezing(LabCase):
    def test_frozen_file_change_blocks_results_and_fails_audit(self):
        self.init()
        scorer = self.tmp / "score.py"
        scorer.write_text("def score(): return 1\n")
        self.ok("freeze", "--file", str(scorer), "--reason", "the scorer")
        hyp = self.add_hyp()
        exp = self.prereg(hyp)
        inputs = {str(scorer.resolve()): lab.sha256_file(scorer)}
        runs = self.write_runs(exp, (1, 2), inputs=inputs)
        scorer.write_text("def score(): return 100\n")
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs,
                     contains="frozen instrument changed")
        code, data, _ = self.run_lab("audit")
        self.assertEqual(code, 3)
        self.assertTrue(any("frozen instrument changed" in e for e in data["errors"]))

    def test_runs_must_fingerprint_frozen_files(self):
        self.init()
        scorer = self.tmp / "score.py"
        scorer.write_text("x = 1\n")
        self.ok("freeze", "--file", str(scorer), "--reason", "the scorer")
        exp = self.prereg(self.add_hyp())
        runs = self.write_runs(exp, (1, 2), inputs={})
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--run", *runs,
                     contains="did not fingerprint")

    def test_unfreeze_needs_answered_question(self):
        self.init()
        scorer = self.tmp / "score.py"
        scorer.write_text("x = 1\n")
        self.ok("freeze", "--file", str(scorer), "--reason", "the scorer")
        vague = self.ok("ask", "--question", "May I fix a bug?", "--options", "Yes, fix it|No")["id"]
        q = self.ok("ask", "--question", "May I fix the bug in score.py?", "--options", "Yes, fix it|No")["id"]
        self.refused("unfreeze", "--file", str(scorer), "--approved", q, contains="approval")
        self.refused("answer", q, "--choice", "Sure", "--verbatim", "Sure", contains="offered options")
        self.ok("answer", q, "--choice", "Yes, fix it", "--verbatim", "Yes, fix it")
        self.ok("answer", vague, "--choice", "Yes, fix it", "--verbatim", "Yes, fix it")
        self.refused("unfreeze", "--file", str(scorer), "--approved", vague, contains="does not name score.py")
        self.ok("unfreeze", "--file", str(scorer), "--approved", q)
        scorer.write_text("x = 2\n")
        self.assertEqual(self.run_lab("audit")[0], 0)


class Claims(LabCase):
    def test_speculative_needs_nothing_and_unknown_evidence_refused(self):
        self.init()
        self.ok("claim", "add", "--statement", "maybe X", "--grade", "speculative")
        self.refused("claim", "add", "--statement", "X", "--evidence", "E-7", "--grade", "suggested",
                     contains="unknown evidence")

    def test_sources_grade_suggested_then_supported_with_two_verified(self):
        self.init()
        s1 = self.ok("source", "add", "--title", "Paper one", "--doi", "10.1/a")["id"]
        self.ok("claim", "add", "--statement", "X", "--evidence", s1, "--grade", "suggested")
        self.refused("claim", "add", "--statement", "X", "--evidence", s1, "--grade", "supported", contains="supported needs")
        self.refused("source", "add", "--title", "Paper two", "--doi", "10.1/b", "--status", "verified", contains="--how")
        s2 = self.ok("source", "add", "--title", "Paper two", "--doi", "10.1/b", "--status", "verified",
                     "--how", "scholar.py verify title match; read section 2")["id"]
        self.ok("source", "set", s1, "--status", "verified", "--how", "scholar.py verify; read results")
        self.ok("claim", "add", "--statement", "X", "--evidence", f"{s1},{s2}", "--grade", "supported")

    def test_retracted_source_downgrades_in_audit(self):
        self.init()
        s1 = self.ok("source", "add", "--title", "P1", "--doi", "10.1/a", "--status", "verified", "--how", "checked")["id"]
        s2 = self.ok("source", "add", "--title", "P2", "--doi", "10.1/b", "--status", "verified", "--how", "checked")["id"]
        self.ok("claim", "add", "--statement", "X", "--evidence", f"{s1},{s2}", "--grade", "supported")
        self.assertEqual(self.run_lab("audit")[0], 0)
        self.ok("source", "set", s2, "--status", "retracted")
        code, data, _ = self.run_lab("audit")
        self.assertEqual(code, 3)
        self.assertTrue(any(e.startswith("C-1") for e in data["errors"]))

    def test_grade_ladder_to_established(self):
        self.init()
        hyp = self.add_hyp()
        e1 = self.confirmed_experiment(hyp)
        self.ok("claim", "add", "--statement", "X improves Y", "--evidence", e1, "--grade", "supported")
        self.refused("claim", "set", "C-1", "--grade", "replicated", contains="independent")
        e2 = self.confirmed_experiment(hyp, seeds=(3, 4))
        self.ok("claim", "set", "C-1", "--grade", "replicated", "--evidence", e2)
        self.refused("claim", "set", "C-1", "--grade", "established", contains="adversarial audit")
        self.refused("claim", "audit", "C-1", "--verdict", "pass", "--notes", "ok", contains="notes")
        self.ok("claim", "audit", "C-1", "--verdict", "pass", "--notes", "self-check of leakage and seeds; held")
        self.refused("claim", "set", "C-1", "--grade", "established", contains="independent")
        self.ok("claim", "audit", "C-1", "--verdict", "pass", "--independent", "--by", "red-team subagent",
                "--notes", "tried leakage and seed swap; held")
        self.ok("claim", "set", "C-1", "--grade", "established")

    def test_refuting_result_blocks_established(self):
        self.init()
        hyp = self.add_hyp()
        e1 = self.confirmed_experiment(hyp)
        e2 = self.confirmed_experiment(hyp, seeds=(3, 4))
        self.ok("claim", "add", "--statement", "X improves Y", "--evidence", f"{e1},{e2}", "--grade", "replicated")
        self.refused("claim", "audit", "C-1", "--verdict", "pass", "--independent", "--notes", "tried leakage and seed swap; held",
                     contains="self-review")
        self.ok("claim", "audit", "C-1", "--verdict", "pass", "--independent", "--by", "fresh-context subagent R-1",
                "--notes", "tried leakage and seed swap; held")
        e3 = self.prereg(hyp)
        runs = self.write_runs(e3, (5, 6), metric=0.1)
        self.ok("result", e3, "--outcome", "refuted", "--summary", "acc far below threshold", "--run", *runs)
        self.refused("claim", "set", "C-1", "--grade", "established", contains="refuting")

    def test_criterion_needs_supported_claim(self):
        self.init()
        self.ok("claim", "add", "--statement", "maybe", "--grade", "speculative")
        self.refused("criterion", "met", "K-1", "--evidence", "C-1", contains="supported or higher")

    def test_criterion_drop_needs_human_approval_naming_it(self):
        self.init("--success", "second criterion")
        self.refused("criterion", "drop", "K-2", "--reason", "dup", "--duplicate-of", "K-1", "--approved", "Q-9",
                     contains="human's approval")
        self.refused("criterion", "drop", "K-2", "--reason", "dup", "--duplicate-of", "K-2", "--approved", "Q-9",
                     contains="another live")
        q = self.ok("ask", "--question", "Drop K-2, which duplicates K-1?", "--options", "Yes|No")["id"]
        self.refused("criterion", "drop", "K-2", "--reason", "agreed", "--approved", q, contains="human's approval")
        self.ok("answer", q, "--choice", "Yes", "--verbatim", "Yes, drop it")
        self.refused("criterion", "drop", "K-1", "--reason", "wrong one", "--approved", q, contains="about K-2 first")
        self.ok("criterion", "drop", "K-2", "--reason", "duplicates K-1", "--duplicate-of", "K-1", "--approved", q)
        self.refused("criterion", "drop", "K-2", "--reason", "again", "--approved", q, contains="already dropped")
        q2 = self.ok("ask", "--question", "Drop K-1 too?", "--options", "Yes|No")["id"]
        self.ok("answer", q2, "--choice", "Yes", "--verbatim", "Yes")
        self.refused("criterion", "drop", "K-1", "--reason", "last one", "--approved", q2, contains="last live")


class Questions(LabCase):
    def test_blocking_question_blocks_only_its_branch(self):
        self.init()
        h1 = self.add_hyp("first")
        h2 = self.add_hyp("second")
        q = self.ok("ask", "--question", "Use the private dataset?", "--options", "Yes|No", "--blocking",
                    "--branch", h1)["id"]
        self.refused("prereg", "--hypothesis", h1, "--metric", "m", "--prediction", "p", "--analysis", "a",
                     contains="blocking human question")
        self.prereg(h2)
        self.ok("answer", q, "--choice", "No", "--verbatim", "No, keep it public-only")
        self.prereg(h1)
        self.refused("answer", q, "--choice", "Yes", "--verbatim", "Yes", contains="already answered")

    def test_question_needs_two_options(self):
        self.init()
        self.refused("ask", "--question", "Continue?", "--options", "Yes", contains="2 to 4")


class Decide(LabCase):
    def test_mid_cycle_says_continue_with_stage(self):
        self.init()
        self.ok("stage", "Investigate", "done", "--summary", "scouted the field")
        decision = self.ok("decide")
        self.assertEqual(decision["decision"], "continue")
        self.assertEqual(decision["next_stage"], "Design")

    def test_checkpoint_after_digest_every_cycles(self):
        self.init("--digest-every", "1")
        self.full_cycle()
        self.assertEqual(self.ok("decide")["decision"], "checkpoint")
        self.ok("digest", "--write")
        self.assertNotEqual(self.ok("decide")["decision"], "checkpoint")
        self.assertTrue((self.root / "digests" / "D-1.md").is_file())

    def test_pivot_after_stalled_cycles_never_budget_stop(self):
        self.init("--digest-every", "100", "--stall-after", "2")
        decisions = []
        for _ in range(6):
            self.full_cycle(progress="no")
            decisions.append(self.ok("decide")["decision"])
        self.assertEqual(decisions[0], "continue")
        self.assertTrue(all(d == "pivot" for d in decisions[1:]))
        self.assertNotIn("stop", " ".join(decisions))

    def test_repeated_signature_pivots(self):
        self.init("--digest-every", "100", "--stall-after", "2")
        self.full_cycle(progress="yes", signature="OOM")
        self.full_cycle(progress="yes", signature="OOM")
        self.assertEqual(self.ok("decide")["decision"], "pivot")

    def test_many_cycles_never_stop_without_human(self):
        self.init("--digest-every", "1000")
        hyp = self.add_hyp()
        for _ in range(30):
            self.full_cycle(progress="yes")
        decision = self.ok("decide")
        self.assertEqual(decision["decision"], "continue")
        self.assertEqual(decision["focus"], hyp)

    def test_milestone_when_all_criteria_met(self):
        self.init()
        hyp = self.add_hyp()
        exp = self.confirmed_experiment(hyp)
        self.ok("claim", "add", "--statement", "X improves Y", "--evidence", exp, "--grade", "supported")
        self.ok("criterion", "met", "K-1", "--evidence", "C-1")
        self.assertEqual(self.ok("decide")["decision"], "milestone")

    def test_await_human_when_everything_blocked(self):
        self.init()
        h1 = self.add_hyp()
        self.ok("ask", "--question", "Approve paid compute?", "--options", "Yes|No", "--blocking", "--branch", h1)
        self.assertEqual(self.ok("decide")["decision"], "await_human")

    def test_stop_and_resume_are_human_controlled(self):
        self.init()
        self.ok("stop", "--reason", "pause over the weekend")
        self.assertEqual(self.ok("decide")["decision"], "stopped")
        self.refused("stage", "Investigate", "done", "--summary", "trying to keep going", contains="paused")
        self.refused("resume", contains="human's approval")
        q = self.ok("ask", "--question", "May I resume the programme?", "--options", "Yes|No")["id"]
        self.ok("answer", q, "--choice", "Yes", "--verbatim", "Yes, carry on")
        self.ok("resume", "--approved", q)
        self.assertEqual(self.ok("decide")["decision"], "continue")
        self.refused("resume", contains="not paused")


class ReviewRegressions(LabCase):
    """Defects found by the adversarial review; each must stay refused."""

    def test_runs_without_a_plan_hash_cannot_confirm(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        runs = self.write_runs(exp, (1, 2), plan_sha=None)
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--metric-key", "acc",
                     "--run", *runs, contains="locked plan")

    def test_typed_value_needs_metric_key(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        runs = self.write_runs(exp, (1, 2))
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--value", "0.123",
                     "--run", *runs, contains="--metric-key")

    def test_supported_needs_a_confirmed_result_and_no_refutation(self):
        self.init()
        hyp = self.add_hyp()
        exp = self.prereg(hyp)
        runs = self.write_runs(exp, (1, 2), metric=0.1)
        self.ok("result", exp, "--outcome", "refuted", "--summary", "acc far below threshold", "--run", *runs)
        self.refused("hyp", "set", hyp, "--status", "supported", "--reason", "x", contains="without a confirmed")
        self.confirmed_experiment(hyp, seeds=(3, 4))
        self.refused("hyp", "set", hyp, "--status", "supported", "--reason", "x", contains="also has a refuted")
        self.ok("hyp", "set", hyp, "--status", "refuted", "--reason", "E-1 met the falsifier")

    def test_init_force_archives_instead_of_erasing(self):
        self.init()
        self.prereg(self.add_hyp())
        out = self.ok("init", "--question", "A new question?", "--force")
        archive = Path(out["archived_previous"])
        self.assertTrue((archive / "ledger.jsonl").is_file())
        self.assertTrue((archive / "experiments" / "E-1" / "plan.md").is_file())
        self.assertGreater(len((archive / "ledger.jsonl").read_text().splitlines()), 2)

    def test_progress_yes_needs_a_knowledge_record(self):
        self.init()
        self.full_cycle(progress="no")
        for stage in STAGES[:-1]:
            if stage in ("Evaluate", "Audit"):
                self.ok("stage", stage, "done", "--summary", f"{stage} ran and found nothing", "--findings", "0")
            elif stage in ("Repair", "Refine"):
                self.ok("stage", stage, "skipped", "--summary", "nothing needed this cycle")
            else:
                self.ok("stage", stage, "done", "--summary", f"{stage} ran with evidence recorded")
        self.refused("stage", "Revalidate", "done", "--summary", "re-ran from a clean state", "--progress", "yes",
                     contains="knowledge record")

    def test_parallel_appends_get_unique_ids(self):
        import subprocess
        import sys
        self.init()
        procs = [subprocess.Popen([sys.executable, str(SCRIPT), "--root", str(self.root), "hyp", "add",
                                   "--statement", f"idea {i}", "--prediction", "p", "--falsifier", "f"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for i in range(8)]
        for proc in procs:
            self.assertEqual(proc.wait(), 0)
        ids = [json.loads(line)["id"] for line in (self.root / "ledger.jsonl").read_text().splitlines()[1:]]
        self.assertEqual(len(ids), 8)
        self.assertEqual(len(set(ids)), 8, ids)

    def test_metrics_that_are_not_an_object_are_refused(self):
        self.init()
        exp = self.prereg(self.add_hyp())
        runs = self.write_runs(exp, (1, 2))
        data = json.loads(Path(runs[0]).read_text())
        data["metrics"] = [0.9]
        Path(runs[0]).write_text(json.dumps(data))
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--metric-key", "acc",
                     "--run", *runs, contains="JSON object")

    def test_evaluate_needs_the_cycles_results_recorded(self):
        self.init()
        hyp = self.add_hyp()
        for stage in ("Investigate", "Design"):
            self.ok("stage", stage, "done", "--summary", f"{stage} ran with evidence recorded")
        exp = self.prereg(hyp)
        for stage in ("Implement", "Execute", "Test"):
            self.ok("stage", stage, "done", "--summary", f"{stage} ran with evidence recorded")
        self.refused("stage", "Evaluate", "done", "--summary", "compared against prereg", "--findings", "0",
                     contains="no recorded result")
        runs = self.write_runs(exp, (1, 2))
        self.ok("result", exp, "--outcome", "confirmed", "--summary", "acc above threshold", "--metric-key", "acc",
                "--run", *runs)
        self.ok("stage", "Evaluate", "done", "--summary", "compared against prereg", "--findings", "0")

    def test_result_points_to_pooling_with_earlier_experiments(self):
        self.init()
        hyp = self.add_hyp()
        first = self.prereg(hyp)
        runs = self.write_runs(first, (1, 2), metric=0.5)
        self.ok("result", first, "--outcome", "inconclusive", "--summary", "CI spans zero at 2 seeds", "--run", *runs)
        second = self.confirmed_experiment(hyp, seeds=(3, 4))
        event = [json.loads(l) for l in (self.root / "ledger.jsonl").read_text().splitlines()][-1]
        self.assertEqual(event["id"], second)
        self.assertEqual(event["pool_with"], [first])

    def test_hand_edited_ledger_reports_instead_of_crashing(self):
        self.init()
        with (self.root / "ledger.jsonl").open("a") as handle:
            handle.write(json.dumps({"seq": 2, "type": "hypothesis_update", "id": "H-9", "status": "refused"}) + "\n")
        code, _, err = self.run_lab("brief")
        self.assertEqual(code, 1)
        self.assertIn("edited by hand", err)


class Robustness(LabCase):
    def test_corrupt_ledger_is_reported(self):
        self.init()
        with (self.root / "ledger.jsonl").open("a") as handle:
            handle.write("{not json\n")
        code, _, err = self.run_lab("brief")
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", err)

    def test_sequence_numbers_increase(self):
        self.init()
        self.add_hyp()
        self.add_hyp("another")
        seqs = [json.loads(line)["seq"] for line in (self.root / "ledger.jsonl").read_text().splitlines()]
        self.assertEqual(seqs, sorted(seqs))
        self.assertEqual(len(seqs), len(set(seqs)))

    def test_digest_text_lists_pending_questions(self):
        self.init()
        self.ok("ask", "--question", "Which dataset?", "--options", "Public|Private")
        code, text, _ = self.run_lab("digest", "--text")
        self.assertEqual(code, 0)
        self.assertIn("Which dataset?", text)
        self.assertIn("## Waiting on the human", text)


class ContrastAndRefreeze(LabCase):
    def baseline_runs(self, exp: str, seeds, metric: float) -> list[str]:
        """Default-arm runs for an experiment, written beside the variant's runs under the same locked plan."""
        sha = lab.sha256_file(self.root / "experiments" / exp / "plan.md")
        paths = []
        for seed in seeds:
            folder = self.root / "experiments" / exp / "baseline" / f"seed-{seed}"
            folder.mkdir(parents=True, exist_ok=True)
            run = {"seed": seed, "exit_code": 0, "timed_out": False, "plan_sha256": sha,
                   "inputs_resolved": {}, "metrics": {"acc": metric + seed * 0.001}}
            (folder / "run.json").write_text(json.dumps(run))
            paths.append(str(folder / "run.json"))
        return paths

    def test_contrast_is_paired_difference_not_pooled_mean(self):
        self.init()
        hyp = self.add_hyp()
        exp = self.prereg(hyp, seeds=2)
        variant = self.write_runs(exp, (1, 2), metric=0.9)
        default = self.baseline_runs(exp, (1, 2), metric=0.5)
        data = self.ok("result", exp, "--outcome", "confirmed", "--summary", "variant beats default on both seeds",
                       "--metric-key", "acc", "--run", *variant, "--baseline-run", *default)
        self.assertAlmostEqual(data["value"], 0.4, places=9)  # 0.9 - 0.5 per seed, not the mean of both arms
        self.assertEqual(data["contrast"], "variant minus baseline, paired by seed")
        self.assertEqual(len(data["baseline_runs"]), 2)

    def test_contrast_needs_same_seeds_and_a_metric(self):
        self.init()
        hyp = self.add_hyp()
        exp = self.prereg(hyp, seeds=2)
        variant = self.write_runs(exp, (1, 2), metric=0.9)
        default = self.baseline_runs(exp, (1, 3), metric=0.5)
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "variant beats default on both seeds",
                     "--metric-key", "acc", "--run", *variant, "--baseline-run", *default, contains="same seeds")
        self.refused("result", exp, "--outcome", "confirmed", "--summary", "variant beats default on both seeds",
                     "--run", *variant, "--baseline-run", *default, contains="--metric-key")

    def test_refreezing_a_changed_instrument_needs_approval(self):
        self.init()
        scorer = self.tmp / "score.py"
        scorer.write_text("x = 1\n")
        self.ok("freeze", "--file", str(scorer), "--reason", "the scorer")
        self.ok("freeze", "--file", str(scorer), "--reason", "unchanged file, same hash")  # no approval needed
        scorer.write_text("x = 2\n")
        self.refused("freeze", "--file", str(scorer), "--reason", "the team's new version", contains="needs the human")
        q = self.ok("ask", "--question", "May I re-freeze score.py at the new version?", "--options", "Yes, re-freeze|No")["id"]
        self.ok("answer", q, "--choice", "Yes, re-freeze", "--verbatim", "Yes, re-freeze")
        self.ok("freeze", "--file", str(scorer), "--reason", "the team's new version", "--approved", q)
        self.assertEqual(self.run_lab("audit")[0], 0)


if __name__ == "__main__":
    unittest.main()
