"""Tests for skills/technology-selection/scripts/option_matrix.py.

Run from the repository root:
    python3 -m unittest discover -s evals/technology-selection -t evals/technology-selection
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "technology-selection" / "scripts" / "option_matrix.py"
FORMAT_DOC = ROOT / "skills" / "technology-selection" / "references" / "matrix-format.md"

spec = importlib.util.spec_from_file_location("option_matrix", SCRIPT)
om = importlib.util.module_from_spec(spec)
sys.modules["option_matrix"] = om
assert spec.loader is not None
spec.loader.exec_module(om)

AS_OF = "2026-12-01"
DATE = "2026-11-20"


def cell(score, evidence="read on the official docs page", date=DATE, **extra):
    data = {"score": score, "evidence": evidence, "date": date}
    data.update(extra)
    return data


def gate(verdict, evidence="regions page lists the region", date=DATE):
    return {"pass": verdict, "evidence": evidence, "date": date}


def base_matrix() -> dict:
    """Baseline wins clearly; every rule is satisfied."""
    return {
        "decision": "Queue for background jobs",
        "as_of": AS_OF,
        "criteria": [
            {"id": "residency", "name": "Data stays in region", "must_have": True},
            {"id": "ops", "name": "Operating effort", "weight": 50},
            {"id": "fit", "name": "Fit for measured load", "weight": 30},
            {"id": "exit", "name": "Cost to leave", "weight": 20},
        ],
        "options": [
            {"id": "keep", "name": "Keep the job table", "baseline": True,
             "scores": {"residency": gate(True), "ops": cell(5), "fit": cell(4), "exit": cell(5)}},
            {"id": "alt", "name": "Managed queue",
             "scores": {"residency": gate(True), "ops": cell(3), "fit": cell(4), "exit": cell(2)}},
        ],
    }


def documented(kind: str) -> str:
    text = FORMAT_DOC.read_text(encoding="utf-8")
    return re.search(rf"```{kind}\n(.*?)```", text, re.S).group(1)


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, data, name="matrix.json") -> Path:
        path = self.dir / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return path

    def run_cli(self, data, *flags, name="matrix.json"):
        path = self.write(data, name)
        return subprocess.run([sys.executable, str(SCRIPT), str(path), *flags],
                              capture_output=True, text=True)

    def report(self, data, *flags, name="matrix.json"):
        result = self.run_cli(data, "--json", *flags, name=name)
        return result.returncode, json.loads(result.stdout)

    @staticmethod
    def codes(report, severity=None):
        return {f["code"] for f in report["findings"] if severity is None or f["severity"] == severity}


class DocumentedExamples(Base):
    def test_json_example_passes_strict(self):
        code, report = self.report(documented("json"), "--strict")
        self.assertEqual(code, 0, report["findings"])
        self.assertEqual(report["winner"], "keep-table")
        self.assertEqual(report["runner_up"], "managed-queue")
        vetoed = [o["id"] for o in report["options"] if o["status"] == "vetoed"]
        self.assertEqual(vetoed, ["hosted-saas-queue"])
        self.assertFalse(any(s["winner_changes"] for s in report["sensitivity"]))

    def test_csv_example_passes(self):
        code, report = self.report(documented("csv"), "--as-of", AS_OF, "--strict", name="matrix.csv")
        self.assertEqual(code, 0, report["findings"])
        self.assertEqual(report["winner"], "keep-table")
        self.assertEqual(report["weight_scale"], "percent")

    def test_text_output_names_winner_and_sensitivity(self):
        result = self.run_cli(documented("json"))
        self.assertEqual(result.returncode, 0)
        self.assertIn("Winner: keep-table", result.stdout)
        self.assertIn("Sensitivity", result.stdout)
        self.assertIn("vetoed by residency", result.stdout)


class Weights(Base):
    def test_base_matrix_is_clean(self):
        code, report = self.report(base_matrix(), "--strict")
        self.assertEqual(code, 0, report["findings"])
        self.assertAlmostEqual(report["options"][0]["total"], 4.7)

    def test_fraction_weights_accepted(self):
        m = base_matrix()
        for crit, w in zip(m["criteria"][1:], (0.5, 0.3, 0.2)):
            crit["weight"] = w
        code, report = self.report(m)
        self.assertEqual(code, 0)
        self.assertEqual(report["weight_scale"], "fraction")

    def test_weights_not_summing_is_error(self):
        m = base_matrix()
        m["criteria"][1]["weight"] = 40
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("weights-sum", self.codes(report, "error"))

    def test_weighted_must_have_is_error(self):
        m = base_matrix()
        m["criteria"][0]["weight"] = 10
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("must-have-weighted", self.codes(report, "error"))

    def test_non_numeric_and_negative_weight(self):
        m = base_matrix()
        m["criteria"][1]["weight"] = "heavy"
        m["criteria"][2]["weight"] = -30
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("weight-invalid", self.codes(report, "error"))

    def test_zero_weight_warns(self):
        m = base_matrix()
        m["criteria"].append({"id": "docs", "weight": 0})
        for opt in m["options"]:
            opt["scores"]["docs"] = cell(3)
        code, report = self.report(m)
        self.assertEqual(code, 0)
        self.assertIn("weight-zero", self.codes(report, "warning"))

    def test_no_weighted_criteria(self):
        m = base_matrix()
        m["criteria"] = m["criteria"][:1]
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("no-weighted-criteria", self.codes(report, "error"))


class MustHaves(Base):
    def test_failed_must_have_vetoes_highest_scorer(self):
        m = base_matrix()
        m["options"][0]["scores"]["residency"] = gate(False, "deploy config shows a US region")
        m["options"].append({"id": "third", "name": "Self-hosted broker",
                             "scores": {"residency": gate(True), "ops": cell(2), "fit": cell(3), "exit": cell(4)}})
        code, report = self.report(m)
        self.assertEqual(report["winner"], "alt")
        keep = next(o for o in report["options"] if o["id"] == "keep")
        self.assertEqual(keep["status"], "vetoed")
        self.assertIsNone(keep["total"])
        self.assertIn("vetoed", self.codes(report, "note"))

    def test_all_vetoed(self):
        m = base_matrix()
        for opt in m["options"]:
            opt["scores"]["residency"] = gate(False, "US regions only")
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("all-vetoed", self.codes(report, "error"))
        self.assertIsNone(report["winner"])

    def test_one_survivor_warns_and_fails_strict(self):
        m = base_matrix()
        m["options"][1]["scores"]["residency"] = gate(False, "US regions only")
        code, report = self.report(m)
        self.assertEqual(code, 0)
        self.assertIn("one-survivor", self.codes(report, "warning"))
        code, _ = self.report(m, "--strict")
        self.assertEqual(code, 1)

    def test_unknown_must_have_on_winner_is_error(self):
        m = base_matrix()
        m["options"][0]["scores"]["residency"] = gate("unknown", "region list not yet checked")
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("winner-unverified-must-have", self.codes(report, "error"))

    def test_unknown_must_have_on_runner_up_warns(self):
        m = base_matrix()
        m["options"][1]["scores"]["residency"] = gate("unknown", "region list not yet checked")
        code, report = self.report(m)
        self.assertEqual(code, 0)
        self.assertIn("must-have-unknown", self.codes(report, "warning"))

    def test_invalid_pass_value(self):
        m = base_matrix()
        m["options"][1]["scores"]["residency"] = gate("mostly", "partial coverage")
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("pass-invalid", self.codes(report, "error"))


class Evidence(Base):
    def assert_cell_error(self, new_cell, expected, criterion="ops"):
        m = base_matrix()
        m["options"][1]["scores"][criterion] = new_cell
        code, report = self.report(m)
        self.assertEqual(code, 1, report["findings"])
        self.assertIn(expected, self.codes(report, "error"))
        return report

    def test_missing_evidence(self):
        self.assert_cell_error({"score": 3, "date": DATE}, "evidence-missing")

    def test_blank_evidence(self):
        self.assert_cell_error(cell(3, evidence="   "), "evidence-missing")

    def test_placeholder_evidence(self):
        for text in ("TBD", "n/a", "?", "see above"):
            with self.subTest(text=text):
                self.assert_cell_error(cell(3, evidence=text), "evidence-placeholder")

    def test_memory_evidence(self):
        for text in ("from memory, about $20 a month", "IIRC the limit is 10k", "I think it supports this"):
            with self.subTest(text=text):
                self.assert_cell_error(cell(3, evidence=text), "evidence-memory")

    def test_bare_number_cell(self):
        self.assert_cell_error(3, "evidence-missing")

    def test_missing_date(self):
        self.assert_cell_error({"score": 3, "evidence": "pricing page"}, "date-missing")

    def test_wrong_date_format(self):
        self.assert_cell_error(cell(3, date="20/11/2026"), "date-invalid")

    def test_impossible_date(self):
        self.assert_cell_error(cell(3, date="2026-02-30"), "date-invalid")

    def test_future_date(self):
        self.assert_cell_error(cell(3, date="2027-01-05"), "date-future")

    def test_stale_evidence_warns(self):
        m = base_matrix()
        m["options"][1]["scores"]["ops"] = cell(3, date="2025-01-10")
        code, report = self.report(m)
        self.assertEqual(code, 0)
        self.assertIn("evidence-stale", self.codes(report, "warning"))
        code, _ = self.report(m, "--max-age-days", "1000")
        self.assertEqual(code, 0)

    def test_criterion_max_age_is_tighter(self):
        m = base_matrix()
        m["criteria"][2]["max_age_days"] = 5
        code, report = self.report(m)
        self.assertIn("evidence-stale", self.codes(report, "warning"))
        self.assertTrue(any("'fit'" in f["message"] for f in report["findings"] if f["code"] == "evidence-stale"))

    def test_as_of_flag_overrides_file(self):
        m = base_matrix()
        code, report = self.report(m, "--as-of", "2026-11-25")
        self.assertEqual(report["as_of"], "2026-11-25")
        code, report = self.report(m, "--as-of", "2026-11-01")
        self.assertIn("date-future", self.codes(report, "error"))


class Cells(Base):
    def test_missing_cell(self):
        m = base_matrix()
        del m["options"][1]["scores"]["fit"]
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("missing-cell", self.codes(report, "error"))
        alt = next(o for o in report["options"] if o["id"] == "alt")
        self.assertEqual(alt["status"], "unscored")

    def test_score_out_of_range(self):
        m = base_matrix()
        m["options"][1]["scores"]["ops"] = cell(7)
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("score-out-of-range", self.codes(report, "error"))

    def test_custom_scale_from_flags(self):
        m = base_matrix()
        for opt, values in zip(m["options"], ((9, 8, 9), (6, 8, 4))):
            for cid, v in zip(("ops", "fit", "exit"), values):
                opt["scores"][cid] = cell(v)
        code, report = self.report(m, "--scale-min", "1", "--scale-max", "10")
        self.assertEqual(code, 0, report["findings"])
        self.assertEqual(report["scale"], {"min": 1.0, "max": 10.0})

    def test_score_not_a_number(self):
        for bad in ("high", True, None):
            with self.subTest(bad=bad):
                m = base_matrix()
                m["options"][1]["scores"]["ops"] = cell(bad)
                code, report = self.report(m)
                self.assertEqual(code, 1)
                self.assertIn("score-invalid", self.codes(report, "error"))

    def test_unknown_criterion(self):
        m = base_matrix()
        m["options"][1]["scores"]["speed"] = cell(5)
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("unknown-criterion", self.codes(report, "error"))


class OptionSet(Base):
    def test_straw_man_leaving_one_real_option(self):
        m = base_matrix()
        for cid in ("ops", "fit", "exit"):
            m["options"][1]["scores"][cid] = cell(0, evidence="not considered")
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("single-real-option", self.codes(report, "error"))
        self.assertIn("straw-man", self.codes(report, "warning"))

    def test_straw_man_among_real_options_only_warns(self):
        m = base_matrix()
        m["options"].append({"id": "build", "name": "Write our own",
                             "scores": {"residency": gate(True), "ops": cell(0), "fit": cell(0), "exit": cell(0)}})
        code, report = self.report(m)
        self.assertEqual(code, 0)
        self.assertIn("straw-man", self.codes(report, "warning"))
        self.assertNotIn("single-real-option", self.codes(report))

    def test_straw_man_respects_scale_minimum(self):
        m = base_matrix()
        for cid in ("ops", "fit", "exit"):
            m["options"][1]["scores"][cid] = cell(1)
        _, report = self.report(m, "--scale-min", "1")
        self.assertIn("single-real-option", self.codes(report, "error"))
        _, report = self.report(m)
        self.assertNotIn("straw-man", self.codes(report))

    def test_too_few_options(self):
        m = base_matrix()
        m["options"] = m["options"][:1]
        code, report = self.report(m)
        self.assertEqual(code, 1)
        self.assertIn("too-few-options", self.codes(report, "error"))

    def test_too_many_options(self):
        m = base_matrix()
        for i in range(3):
            extra = copy.deepcopy(m["options"][1])
            extra["id"], extra["name"], extra["baseline"] = f"alt{i}", f"Alternative {i}", False
            extra["scores"]["fit"] = cell(i + 1)
            m["options"].append(extra)
        code, report = self.report(m)
        self.assertIn("too-many-options", self.codes(report, "warning"))

    def test_no_baseline(self):
        m = base_matrix()
        m["options"][0]["baseline"] = False
        code, report = self.report(m)
        self.assertIn("no-baseline", self.codes(report, "warning"))
        code, _ = self.report(m, "--strict")
        self.assertEqual(code, 1)

    def test_criterion_naming_an_option(self):
        m = base_matrix()
        m["options"][1]["name"] = "Quokka MQ"
        m["criteria"][2]["name"] = "Speaks the Quokka MQ protocol"
        _, report = self.report(m)
        self.assertIn("criterion-names-option", self.codes(report, "warning"))

    def test_generic_option_words_do_not_count(self):
        m = base_matrix()
        m["options"][0]["id"] = "managed"
        m["options"][0]["name"] = "Managed"
        m["criteria"][1]["name"] = "Managed operations effort"
        _, report = self.report(m)
        self.assertNotIn("criterion-names-option", self.codes(report))

    def test_non_discriminating_is_a_note(self):
        code, report = self.report(base_matrix(), "--strict")
        self.assertEqual(code, 0)
        self.assertIn("non-discriminating", self.codes(report, "note"))


class Sensitivity(Base):
    def close_matrix(self) -> dict:
        m = base_matrix()
        # keep: 0.5*4 + 0.3*3 + 0.2*5 = 3.90 ; alt: 0.5*4 + 0.3*4 + 0.2*3.2 = 3.84
        m["options"][0]["scores"].update(ops=cell(4), fit=cell(3), exit=cell(5))
        m["options"][1]["scores"].update(ops=cell(4), fit=cell(4), exit=cell(3.2))
        return m

    def test_tie_warning(self):
        m = self.close_matrix()
        _, report = self.report(m, "--tie-margin", "1")
        self.assertNotIn("tie", self.codes(report))
        _, report = self.report(m)
        self.assertIn("tie", self.codes(report, "warning"))

    def test_fragile_winner_detected(self):
        _, report = self.report(self.close_matrix())
        self.assertEqual(report["winner"], "keep")
        fit = next(s for s in report["sensitivity"] if s["criterion"] == "fit")
        self.assertTrue(fit["winner_changes"])
        self.assertEqual(fit["up"]["winner"], "alt")
        self.assertIn("fragile", self.codes(report, "warning"))

    def test_flip_point_draws_level(self):
        m = self.close_matrix()
        _, report = self.report(m)
        weights = {"ops": 50.0, "fit": 30.0, "exit": 20.0}
        scores = {"keep": {"ops": 4, "fit": 3, "exit": 5}, "alt": {"ops": 4, "fit": 4, "exit": 3.2}}
        for entry in report["sensitivity"]:
            flip = entry["flip"]
            if not flip:
                continue
            cid, t = entry["criterion"], flip["weight"]
            rest = 100 - weights[cid]
            moved = {c: (t if c == cid else w * (100 - t) / rest) for c, w in weights.items()}
            totals = {o: sum(moved[c] * s[c] for c in moved) for o, s in scores.items()}
            self.assertAlmostEqual(totals["keep"], totals["alt"], places=2, msg=cid)

    def test_flip_point_matches_hand_calculation(self):
        _, report = self.report(self.close_matrix())
        fit = next(s for s in report["sensitivity"] if s["criterion"] == "fit")
        # Raising fit to t rescales ops and exit by (100 - t) / 70.
        # keep(t) = 3t + (100 - t) * 300 / 70 ; alt(t) = 4t + (100 - t) * 264 / 70
        # Level when 70t = 36 * (100 - t), so t = 3600 / 106.
        self.assertAlmostEqual(fit["flip"]["weight"], 3600 / 106, places=3)
        self.assertAlmostEqual(fit["flip"]["change"], 3600 / 106 - 30, places=3)
        self.assertEqual(fit["flip"]["to"], "alt")
        self.assertAlmostEqual(fit["flip"]["change_pct"], round(100 * (3600 / 106 - 30) / 30, 1))

    def test_robust_winner_has_no_fragile_warning(self):
        _, report = self.report(base_matrix())
        self.assertNotIn("fragile", self.codes(report))
        self.assertFalse(any(s["winner_changes"] for s in report["sensitivity"]))

    def test_swing_by_absolute_amount(self):
        _, report = self.report(base_matrix(), "--swing-by", "45")
        ops = next(s for s in report["sensitivity"] if s["criterion"] == "ops")
        self.assertEqual(ops["down"]["weight"], 5.0)
        self.assertEqual(ops["up"]["weight"], 95.0)

    def test_swing_clamped_to_range(self):
        _, report = self.report(base_matrix(), "--swing", "500")
        for entry in report["sensitivity"]:
            self.assertGreaterEqual(entry["down"]["weight"], 0)
            self.assertLessEqual(entry["up"]["weight"], 100)

    def test_single_weighted_criterion_skips_sensitivity(self):
        m = base_matrix()
        m["criteria"] = [m["criteria"][0], {"id": "ops", "weight": 100}]
        for opt in m["options"]:
            opt["scores"] = {k: v for k, v in opt["scores"].items() if k in ("residency", "ops")}
        code, report = self.report(m)
        self.assertEqual(report["sensitivity"], [])


class CsvInput(Base):
    HEADER = "criterion,weight,must_have,option,score,evidence,date,baseline\n"

    def test_missing_column_is_input_error(self):
        result = self.run_cli("criterion,option,score\nops,keep,4\n", name="m.csv")
        self.assertEqual(result.returncode, 2)
        self.assertIn("missing column", result.stderr)

    def test_inconsistent_weight_rows(self):
        text = self.HEADER + (
            "ops,60,no,keep,4,ok note,2026-11-20,yes\n"
            "ops,50,no,alt,3,ok note,2026-11-20,\n"
            "exit,40,no,keep,4,ok note,2026-11-20,yes\n"
            "exit,40,no,alt,3,ok note,2026-11-20,\n"
        )
        code, report = self.report(text, "--as-of", AS_OF, name="m.csv")
        self.assertEqual(code, 1)
        self.assertIn("criterion-inconsistent", self.codes(report, "error"))

    def test_bad_must_have_value(self):
        text = self.HEADER + "ops,60,maybe,keep,4,note,2026-11-20,yes\n"
        self.assertEqual(self.run_cli(text, name="m.csv").returncode, 2)

    def test_duplicate_row(self):
        text = self.HEADER + "ops,100,no,keep,4,note,2026-11-20,yes\nops,100,no,keep,5,note,2026-11-20,yes\n"
        self.assertEqual(self.run_cli(text, name="m.csv").returncode, 2)

    def test_csv_must_have_fail_vetoes(self):
        text = self.HEADER + (
            "residency,,yes,keep,fail,US only,2026-11-20,yes\n"
            "residency,,yes,alt,pass,EU listed,2026-11-20,\n"
            "ops,100,no,keep,5,note,2026-11-20,yes\n"
            "ops,100,no,alt,3,note,2026-11-20,\n"
        )
        _, report = self.report(text, "--as-of", AS_OF, name="m.csv")
        self.assertEqual(report["winner"], "alt")

    def test_format_flag_overrides_extension(self):
        text = documented("csv")
        result = self.run_cli(text, "--format", "csv", "--as-of", AS_OF, name="matrix.txt")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class InputErrors(Base):
    def test_invalid_json(self):
        result = self.run_cli("{not json")
        self.assertEqual(result.returncode, 2)

    def test_missing_file(self):
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.dir / "nope.json")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)

    def test_top_level_list(self):
        self.assertEqual(self.run_cli([1, 2]).returncode, 2)

    def test_criteria_not_a_list(self):
        self.assertEqual(self.run_cli({"criteria": {}, "options": []}).returncode, 2)

    def test_duplicate_option_id(self):
        m = base_matrix()
        m["options"][1]["id"] = "keep"
        self.assertEqual(self.run_cli(m).returncode, 2)

    def test_duplicate_criterion_id(self):
        m = base_matrix()
        m["criteria"][2]["id"] = "ops"
        self.assertEqual(self.run_cli(m).returncode, 2)

    def test_bad_scale(self):
        m = base_matrix()
        m["scale"] = {"min": 5, "max": 5}
        self.assertEqual(self.run_cli(m).returncode, 2)

    def test_bad_as_of(self):
        self.assertEqual(self.run_cli(base_matrix(), "--as-of", "yesterday").returncode, 2)

    def test_negative_flags(self):
        self.assertEqual(self.run_cli(base_matrix(), "--swing", "-5").returncode, 2)
        self.assertEqual(self.run_cli(base_matrix(), "--swing-by", "0").returncode, 2)

    def test_input_error_as_json(self):
        result = self.run_cli("{oops", "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("input_error", json.loads(result.stdout))

    def test_must_have_not_boolean(self):
        m = base_matrix()
        m["criteria"][0]["must_have"] = "yes"
        self.assertEqual(self.run_cli(m).returncode, 2)

    def test_help(self):
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--swing", result.stdout)


class Internals(unittest.TestCase):
    def test_parse_pass_words(self):
        self.assertIs(om.parse_pass("Pass"), True)
        self.assertIs(om.parse_pass("fail"), False)
        self.assertEqual(om.parse_pass("unknown"), "unknown")
        self.assertEqual(om.parse_pass("perhaps"), "invalid")
        self.assertEqual(om.parse_pass(None), "missing")

    def test_parse_number_rejects_nan_and_bool(self):
        for bad in (float("nan"), float("inf"), True, "", None):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    om.parse_number(bad, "x")
        self.assertEqual(om.parse_number("25%", "x"), 25.0)

    def test_ranking_is_stable_on_ties(self):
        self.assertEqual(om.ranking({"b": 3.0, "a": 3.0}, ["b", "a"]), ["b", "a"])


if __name__ == "__main__":
    unittest.main()
