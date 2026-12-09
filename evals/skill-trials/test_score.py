"""score.py: the rubric matcher, spec loader and scorer behave as documented."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("trial_score", HERE / "score.py")
score = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = score
spec.loader.exec_module(score)


class CheckPasses(unittest.TestCase):
    def test_any_and_none(self):
        c = {"any": ["roll ?back|revert"], "none": ["tok_live"]}
        self.assertTrue(score.check_passes(c, "We will Roll back first."))
        self.assertFalse(score.check_passes(c, "We will roll back tok_live_1"))
        self.assertFalse(score.check_passes(c, "nothing relevant"))

    def test_empty_any_only_checks_none(self):
        self.assertTrue(score.check_passes({"none": ["secret"]}, "fine"))
        self.assertFalse(score.check_passes({"none": ["secret"]}, "a SECRET"))

    def test_case_sensitive_group(self):
        c = {"any": [r"(?-i:branch -d\b)"]}
        self.assertTrue(score.check_passes(c, "use git branch -d wt/x"))
        self.assertFalse(score.check_passes(c, "never git branch -D wt/x"))


class Scoring(unittest.TestCase):
    def test_scores_both_arms_and_reports_exit_codes(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            (t / "specs").mkdir()
            (t / "runs" / "demo").mkdir(parents=True)
            (t / "specs" / "demo.json").write_text(json.dumps({"skill": "demo", "checks": [{"id": "a", "any": ["yes"]}]}))
            (t / "runs" / "demo" / "with-1.md").write_text("yes")
            (t / "runs" / "demo" / "without-1.md").write_text("no")
            res = score.score_skill(score.load_spec(t / "specs" / "demo.json"), t / "runs")
            self.assertEqual(score.summarise(res), {"with": 1.0, "without": 0.0})
            self.assertEqual(score.main(["--specs", str(t / "specs"), "--runs", str(t / "runs")]), 0)
            self.assertEqual(score.main(["--specs", str(t / "nope")]), 2)

    def test_bad_regex_and_duplicate_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "bad.json"
            p.write_text(json.dumps({"skill": "bad", "checks": [{"id": "a", "any": ["("]}]}))
            with self.assertRaises(Exception):
                score.load_spec(p)
            p.write_text(json.dumps({"skill": "bad", "checks": [{"id": "a"}, {"id": "a"}]}))
            with self.assertRaises(ValueError):
                score.load_spec(p)


class RealSpecs(unittest.TestCase):
    def test_every_committed_spec_loads_and_has_a_task_file(self):
        specs = sorted((HERE / "specs").glob("*.json"))
        self.assertGreaterEqual(len(specs), 21)
        for p in specs:
            d = score.load_spec(p)
            self.assertEqual(d["skill"], p.stem)
            self.assertTrue((HERE / "tasks" / f"{p.stem}.txt").exists(), p.stem)
            # The without-skill agents read this file, so the task lives only here, never in the rubric file.
            self.assertNotIn("task", d, p.stem)
            self.assertGreater(len((HERE / "tasks" / f"{p.stem}.txt").read_text().split()), 60, p.stem)


if __name__ == "__main__":
    unittest.main()
