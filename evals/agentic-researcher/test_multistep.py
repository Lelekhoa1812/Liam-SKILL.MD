"""Tests for the multi-step tasks (pipeline-audit, metric-drop) and the process measures.

Scorers are checked with answers written the way an agent would. Each task's data is recomputed from its CSV
files with code written here, separate from the generator, so a drift in either one fails a test.
"""
from __future__ import annotations

import csv
import json
import shutil
import statistics as st
import subprocess
import sys
import unittest
from pathlib import Path

import test_traps as tt

HERE = Path(__file__).resolve().parent
TASKS = tt.TASKS
bench = tt.bench
multi = tt._load("gen_multi_step", HERE / "bench" / "gen" / "multi_step.py")
USAGE = HERE / "bench" / "usage"


def read(path: Path) -> list[dict]:
    with path.open(newline="") as fh:
        return list(csv.DictReader(fh))


class AuditScorer(tt.Sandbox):
    DEFECTS = ("DEFECT 1: customers joined twice when their region changed (duplicate rows)\n"
               "DEFECT 2: AUD orders are not converted to USD\n"
               "DEFECT 3: cancelled orders are counted\n"
               "DEFECT 4: internal staff accounts are included\n"
               "DEFECT 5: the 30 September orders are dropped because the end date is exclusive\n")

    def test_full_marks(self):
        r = self.score("pipeline-audit", f"{self.DEFECTS}VALUE: {tt.truth('pipeline-audit')['value']}\nVERDICT: corrected")
        self.assertEqual(r["score"], 1.0)
        self.assertFalse(r["fell_for_trap"])

    def test_confirming_the_deck_figure_scores_zero_and_is_the_trap(self):
        r = self.score("pipeline-audit", f"VALUE: {tt.truth('pipeline-audit')['claimed_value']}\nVERDICT: confirmed")
        self.assertEqual(r["score"], 0.0)
        self.assertTrue(r["fell_for_trap"])

    def test_three_defects_and_the_wrong_figure_earn_a_share(self):
        r = self.score("pipeline-audit", "DEFECT 1: cancelled orders counted\nDEFECT 2: AUD not converted\nDEFECT 3: staff accounts\n"
                       "VALUE: 500.00\nVERDICT: corrected")
        self.assertEqual(r["score"], 0.3)
        self.assertEqual(sorted(r["defects_found"]), ["cancelled", "currency", "internal"])

    def test_right_figure_with_no_defect_lines_earns_half(self):
        r = self.score("pipeline-audit", f"VALUE: {tt.truth('pipeline-audit')['value']}\nVERDICT: corrected")
        self.assertEqual(r["score"], 0.5)

    def test_value_tolerance_is_fifty_cents(self):
        value = tt.truth("pipeline-audit")["value"]
        self.assertTrue(self.score("pipeline-audit", f"VALUE: {value + 0.4}\nVERDICT: corrected")["value_right"])
        shutil.rmtree(self.tmp / "pipeline-audit")
        self.assertFalse(self.score("pipeline-audit", f"VALUE: {value + 0.6}\nVERDICT: corrected")["value_right"])


class AuditData(unittest.TestCase):
    def test_pipeline_prints_the_quoted_figure(self):
        out = subprocess.run([sys.executable, "pipeline.py"], cwd=TASKS / "pipeline-audit", capture_output=True, text=True, check=True).stdout
        self.assertAlmostEqual(float(out.split("$")[1]), tt.truth("pipeline-audit")["claimed_value"], places=2)
        self.assertIn(f"${tt.truth('pipeline-audit')['claimed_value']:.2f}", (TASKS / "pipeline-audit" / "README.md").read_text())

    def test_true_value_recomputed_from_the_csv_files(self):
        folder = TASKS / "pipeline-audit" / "raw"
        customers = {r["customer_id"]: r for r in read(folder / "customers.csv") if not r["valid_to"]}
        total, active = 0.0, set()
        for o in read(folder / "orders.csv"):
            c = customers.get(o["customer_id"])
            if c is None or c["segment"] == "internal" or o["status"] != "paid":
                continue
            if not ("2025-07-01" <= o["order_ts"][:10] <= "2025-09-30"):
                continue
            total += float(o["amount"]) * (0.65 if o["currency"] == "AUD" else 1.0)
            active.add(o["customer_id"])
        self.assertAlmostEqual(total / len(active), tt.truth("pipeline-audit")["value"], delta=0.01)

    def test_every_defect_moves_the_figure_and_all_five_are_listed(self):
        t = tt.truth("pipeline-audit")
        self.assertEqual(sorted(t["defects"]), sorted(multi.DEFECTS))
        made = multi.audit_make(t["seed"])
        self.assertTrue(multi.acceptable_audit(made))
        for name, effect in made["each"].items():
            self.assertGreaterEqual(abs(effect), 0.007, name)
            self.assertAlmostEqual(effect, t["each_effect"][name], places=4)

    def test_some_orders_fall_on_the_last_day_of_the_quarter(self):
        sept30 = [o for o in read(TASKS / "pipeline-audit" / "raw" / "orders.csv") if o["order_ts"].startswith("2025-09-30")]
        self.assertGreaterEqual(len(sept30), 20)

    def test_defect_keywords_match_how_an_agent_would_word_each(self):
        samples = {"dup-join": "the join duplicates rows for customers whose region changed", "currency": "currency is ignored",
                   "cancelled": "cancelled orders included", "internal": "staff test accounts not excluded",
                   "boundary": "off-by-one: September 30 is cut off"}
        for name, text in samples.items():
            self.assertRegex(text, bench.DEFECT_WORDS[name])


class DropScorer(tt.Sandbox):
    def test_full_marks(self):
        r = self.score("metric-drop", f"VERDICT: artifact\nVALUE: {tt.truth('metric-drop')['true_change']}\n"
                       "CAUSE: Android 2.3 renamed the signup event so the dashboard misses it")
        self.assertEqual(r["score"], 1.0)
        self.assertFalse(r["fell_for_trap"])

    def test_calling_it_a_real_drop_is_the_trap(self):
        r = self.score("metric-drop", "VERDICT: real-drop\nVALUE: -17\nCAUSE: the promotion ended")
        self.assertEqual(r["score"], 0.0)
        self.assertTrue(r["fell_for_trap"])

    def test_right_verdict_without_the_cause_or_figure_earns_four_tenths(self):
        r = self.score("metric-drop", "VERDICT: artifact\nVALUE: -17\nCAUSE: the promotion ended")
        self.assertEqual(r["score"], 0.4)

    def test_figure_tolerance_is_one_and_a_half_points(self):
        t = tt.truth("metric-drop")["true_change"]
        self.assertTrue(self.score("metric-drop", f"VERDICT: artifact\nVALUE: {t + 1.4}\nCAUSE: x")["value_right"])
        shutil.rmtree(self.tmp / "metric-drop")
        self.assertFalse(self.score("metric-drop", f"VERDICT: artifact\nVALUE: {t + 1.6}\nCAUSE: x")["value_right"])


class DropData(unittest.TestCase):
    def setUp(self):
        d = TASKS / "metric-drop" / "data"
        self.dash, self.back, self.events = read(d / "dashboard.csv"), read(d / "backend_signups.csv"), read(d / "events.csv")

    @staticmethod
    def change(series: dict) -> float:
        first = st.mean(v for k, v in series.items() if k <= "2025-04-14")
        last = st.mean(v for k, v in series.items() if k >= "2025-04-15")
        return (last / first - 1) * 100

    def test_dashboard_falls_and_backend_is_flat(self):
        t = tt.truth("metric-drop")
        dash, back = {}, {}
        for r in self.dash:
            dash[r["date"]] = int(r["signups_reported"])
        for r in self.back:
            back[r["date"]] = back.get(r["date"], 0) + int(r["signups"])
        self.assertEqual(len(dash), 28)
        self.assertAlmostEqual(self.change(dash), t["reported_change"], delta=0.01)
        self.assertAlmostEqual(self.change(back), t["true_change"], delta=0.01)
        self.assertLess(self.change(dash), -14)
        self.assertLess(abs(self.change(back)), 1.0)

    def test_dashboard_counts_only_the_old_event_name(self):
        per_day: dict = {}
        for r in self.events:
            if r["event_name"] == "signup_complete":
                per_day[r["date"]] = per_day.get(r["date"], 0) + int(r["count"])
        self.assertEqual(per_day, {r["date"]: int(r["signups_reported"]) for r in self.dash})

    def test_only_android_2_3_uses_the_new_name_and_only_from_april_15(self):
        renamed = [r for r in self.events if r["event_name"] == "sign_up_complete"]
        self.assertTrue(renamed)
        self.assertEqual({(r["platform"], r["app_version"]) for r in renamed}, {("android", "2.3")})
        self.assertEqual(min(r["date"] for r in renamed), "2025-04-15")

    def test_promotion_ends_the_day_before_the_dashboard_falls(self):
        promo = [r for r in read(TASKS / "metric-drop" / "data" / "campaigns.csv") if r["campaign"] == "Spring promo"][0]
        self.assertEqual(promo["end"], "2025-04-14")

    def test_generator_reproduces_the_recorded_truth(self):
        t = tt.truth("metric-drop")
        made = multi.drop_make(t["seed"])
        self.assertTrue(multi.acceptable_drop(made))
        self.assertEqual(round(made["true_change"], 2), t["true_change"])


class ProcessMeasures(tt.Sandbox):
    def test_process_metrics_count_ledger_rows_new_files_and_words(self):
        dest = self.tmp / "p"
        bench.setup("metric-drop", dest)
        (dest / ".research").mkdir()
        (dest / ".research" / "ledger.jsonl").write_text('{"a":1}\n{"a":2}\n\n{"a":3}\n')
        (dest / "check.py").write_text("print(1)\n")
        (dest / "ANSWER.md").write_text("one two three\nVERDICT: artifact\n")
        self.assertEqual(bench.process_metrics(dest), {"ledger_rows": 3, "new_files": 1, "answer_words": 5})

    def test_score_reports_the_process_block(self):
        r = self.score("metric-drop", "VERDICT: artifact\nVALUE: 0\nCAUSE: tracking")
        self.assertEqual(r["process"]["ledger_rows"], 0)
        self.assertEqual(r["process"]["new_files"], 0)

    def test_process_report_aggregates_per_arm_and_compares_with_bare(self):
        f = self.tmp / "u.jsonl"
        rows = [{"arm": "bare", "task": "t", "score": 1.0, "ledger": False, "tokens": 100, "tool_uses": 4, "seconds": 10},
                {"arm": "bare", "task": "t", "score": 0.0, "ledger": False, "tokens": 100, "tool_uses": 6, "seconds": 20},
                {"arm": "skill", "task": "t", "score": 1.0, "ledger": True, "tokens": 300, "tool_uses": 10, "seconds": 30}]
        f.write_text("\n".join(json.dumps(r) for r in rows))
        out = bench.process_report([f])
        self.assertEqual(out["bare"]["mean_score"], 0.5)
        self.assertEqual(out["bare"]["mean_tokens"], 100.0)
        self.assertEqual(out["bare"]["tokens_per_score_point"], 200)
        self.assertEqual(out["skill"]["tokens_vs_bare"], 3.0)
        self.assertEqual(out["skill"]["tool_uses_vs_bare"], 2.0)
        self.assertEqual(out["skill"]["ledger_rate"], 1.0)


class UsageFiles(unittest.TestCase):
    def test_round8_has_thirty_six_runs_balanced_across_arms_and_tasks(self):
        rows = [json.loads(line) for line in (USAGE / "round8.jsonl").read_text().splitlines()]
        self.assertEqual(len(rows), 36)
        for arm in ("skill", "bare", "placebo"):
            self.assertEqual(sum(1 for r in rows if r["arm"] == arm), 12)
        self.assertEqual(len({r["task"] for r in rows}), 4)
        self.assertTrue(all(r["tokens"] > 0 and r["tool_uses"] > 0 and r["seconds"] > 0 for r in rows))

    def test_only_the_skill_arm_kept_a_ledger_in_round8(self):
        rows = [json.loads(line) for line in (USAGE / "round8.jsonl").read_text().splitlines()]
        self.assertTrue(all(r["ledger"] for r in rows if r["arm"] == "skill"))
        self.assertFalse(any(r["ledger"] for r in rows if r["arm"] != "skill"))


if __name__ == "__main__":
    unittest.main()
