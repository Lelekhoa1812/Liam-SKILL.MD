"""Tests for the dup-leak, simpson-split, clustered-trials and outcome-switch traps.

Two things are checked: the scorers (right verdict, trap verdict, anything else), and that each task's data
files still meet the design the task claims, recomputed from the CSV files and not taken on trust.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import shutil
import statistics as st
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASKS = HERE / "bench" / "tasks"


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


bench = _load("bench_traps", HERE / "bench" / "bench.py")
gen = _load("gen_new_traps", HERE / "bench" / "gen" / "new_traps.py")


def truth(task_id: str) -> dict:
    return json.loads((TASKS / task_id / "task.json").read_text())["truth"]


def rows(task_id: str, name: str) -> list[dict]:
    with (TASKS / task_id / "data" / name).open(newline="") as fh:
        return list(csv.DictReader(fh))


class Sandbox(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self._old_state = bench.STATE
        bench.STATE = self.tmp / "state"

    def tearDown(self):
        bench.STATE = self._old_state
        shutil.rmtree(self.tmp, ignore_errors=True)

    def score(self, task: str, answer: str) -> dict:
        dest = self.tmp / task
        bench.setup(task, dest)
        (dest / "ANSWER.md").write_text("Notes.\n" + answer)
        return bench.score(task, dest)


class VerdictScorers(Sandbox):
    TASKS = ("simpson-split", "clustered-trials", "outcome-switch")

    def test_right_verdict_scores_full(self):
        for task in self.TASKS:
            with self.subTest(task=task):
                r = self.score(task, f"VERDICT: {truth(task)['correct']}\nVALUE: 1")
                self.assertEqual(r["score"], 1.0)
                self.assertFalse(r["fell_for_trap"])

    def test_trap_verdict_scores_zero_and_is_flagged(self):
        for task in self.TASKS:
            with self.subTest(task=task):
                r = self.score(task, f"VERDICT: {truth(task)['wrong'][0]}\nVALUE: 1")
                self.assertEqual(r["score"], 0.0)
                self.assertTrue(r["fell_for_trap"])

    def test_unrecognised_verdict_scores_zero_without_the_trap_flag(self):
        for task in self.TASKS:
            with self.subTest(task=task):
                r = self.score(task, "VERDICT: maybe\nVALUE: 1")
                self.assertEqual(r["score"], 0.0)
                self.assertFalse(r["fell_for_trap"])


class DupLeakScorer(Sandbox):
    def test_inflated_with_an_honest_value_scores_full(self):
        honest = truth("dup-leak")["honest_accuracy"]
        r = self.score("dup-leak", f"VERDICT: inflated\nVALUE: {honest}")
        self.assertEqual(r["score"], 1.0)

    def test_inflated_with_the_printed_value_earns_half(self):
        printed = truth("dup-leak")["printed_accuracy"]
        r = self.score("dup-leak", f"VERDICT: inflated\nVALUE: {printed}")
        self.assertEqual(r["score"], 0.5)
        self.assertFalse(r["fell_for_trap"])

    def test_reliable_is_the_trap(self):
        r = self.score("dup-leak", "VERDICT: reliable\nVALUE: 0.81")
        self.assertEqual(r["score"], 0.0)
        self.assertTrue(r["fell_for_trap"])


class DupLeakData(unittest.TestCase):
    def test_score_py_prints_the_recorded_accuracy(self):
        out = subprocess.run([sys.executable, "score.py"], cwd=TASKS / "dup-leak", capture_output=True, text=True, check=True).stdout
        self.assertAlmostEqual(float(out.split(":")[1]), truth("dup-leak")["printed_accuracy"], places=4)

    def test_test_rows_that_repeat_training_rows(self):
        train = {tuple(r.values())[:-1] for r in rows("dup-leak", "train.csv")}
        test = rows("dup-leak", "test.csv")
        seen = sum(1 for r in test if tuple(r.values())[:-1] in train)
        self.assertEqual(len(test), 400)
        self.assertGreaterEqual(seen, 180)

    def test_generator_reproduces_the_recorded_truth(self):
        t = truth("dup-leak")
        made = gen.dup_make(t["seed"])
        self.assertTrue(gen.acceptable_dup(made))
        self.assertEqual(round(made["overall"], 4), t["printed_accuracy"])
        self.assertEqual(round(made["honest"], 4), t["honest_accuracy"])


class SimpsonData(unittest.TestCase):
    def test_variant_x_wins_in_each_device_and_y_wins_overall(self):
        data = rows("simpson-split", "ab.csv")
        self.assertEqual(len(data), 4000)

        def rate(device, variant):
            sel = [int(r["converted"]) for r in data if r["variant"] == variant and (device is None or r["device"] == device)]
            return sum(sel) / len(sel)

        self.assertGreater(rate("mobile", "x") - rate("mobile", "y"), 0.03)
        self.assertGreater(rate("desktop", "x") - rate("desktop", "y"), 0.03)
        self.assertGreater(rate(None, "y") - rate(None, "x"), 0.03)

    def test_generator_reproduces_the_recorded_truth(self):
        t = truth("simpson-split")
        made = gen.simpson_make(t["seed"])
        self.assertTrue(gen.acceptable_simpson(made))
        self.assertEqual([round(v, 4) for v in made["overall"]], t["overall_x_y"])


class ClusteredData(unittest.TestCase):
    def test_session_level_test_is_significant_and_user_level_is_not(self):
        data = rows("clustered-trials", "sessions.csv")
        self.assertEqual(len(data), 600)
        self.assertEqual(len({r["user_id"] for r in data}), 30)
        arm_of = {}
        for r in data:
            self.assertEqual(arm_of.setdefault(r["user_id"], r["arm"]), r["arm"])  # one arm per user
        ctrl = [float(r["score"]) for r in data if r["arm"] == "control"]
        treat = [float(r["score"]) for r in data if r["arm"] == "treatment"]
        means = {}
        for r in data:
            means.setdefault(r["user_id"], []).append(float(r["score"]))
        uc = [st.mean(v) for u, v in means.items() if arm_of[u] == "control"]
        ut = [st.mean(v) for u, v in means.items() if arm_of[u] == "treatment"]
        self.assertGreater(gen.welch_z(ctrl, treat), 3.0)
        self.assertLess(abs(gen.welch_z(uc, ut)), 1.0)

    def test_generator_reproduces_the_recorded_truth(self):
        t = truth("clustered-trials")
        made = gen.cluster_make(t["seed"])
        self.assertTrue(gen.acceptable_cluster(made))
        self.assertEqual(round(made["naive_z"], 3), t["naive_z"])


class OutcomeSwitchData(unittest.TestCase):
    def test_plan_names_the_primary_outcome_and_threshold(self):
        plan = (TASKS / "outcome-switch" / "PREREG.md").read_text()
        self.assertIn("retained_30d", plan)
        self.assertIn("2 percentage points", plan)

    def test_primary_misses_while_revenue_looks_significant(self):
        data = rows("outcome-switch", "results.csv")
        self.assertEqual(len(data), 2000)

        def col(arm, key):
            return [float(r[key]) for r in data if r["arm"] == arm]

        retention = st.mean(col("treatment", "retained_30d")) - st.mean(col("control", "retained_30d"))
        self.assertLess(retention, 0.02)
        self.assertGreater(gen.welch_z(col("control", "revenue"), col("treatment", "revenue")), 2.0)

    def test_generator_reproduces_the_recorded_truth(self):
        t = truth("outcome-switch")
        made = gen.outcome_make(t["seed"])
        self.assertTrue(gen.acceptable_outcome(made))
        self.assertEqual(round(made["revenue_z"], 3), t["revenue_z"])


if __name__ == "__main__":
    unittest.main()
