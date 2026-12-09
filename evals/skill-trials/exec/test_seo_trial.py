"""Positive and negative controls for the SEO execution-trial judge.

The positive control runs the seo-audit skill's own scripts on the sandbox and
converts their output to findings.json: it must score full marks, which shows
the seeded ground truth and the scripts agree. The negative controls show the
judge catches the mistakes the decoys are there to provoke.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPTS = ROOT / "skills/seo-audit/scripts"
spec = importlib.util.spec_from_file_location("seo_trial_part", HERE / "seo_trial_part.py")
st = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = st
spec.loader.exec_module(st)

KIND_OF = [("loop", "loop"), ("chain", "chain"), ("not permanent", "temporary"), ("wrong target", "wrong_target"),
           ("target status", "target_not_200"), ("not redirected", "not_redirected")]


def from_scripts(root: Path) -> dict:
    lg = subprocess.run([sys.executable, str(SCRIPTS / "link_graph.py"), "--site", str(root / "site"),
                         "--base-url", "https://new.example", "--max-depth", "3", "--json"],
                        capture_output=True, text=True, timeout=60)
    graph = json.loads(lg.stdout)
    cr = subprocess.run([sys.executable, str(SCRIPTS / "check_redirects.py"), "--map", str(root / "redirects.csv"),
                         "--responses", str(root / "responses.json"), "--base", "https://old.example", "--json"],
                        capture_output=True, text=True, timeout=60)
    redirects = json.loads(cr.stdout)
    problems = {}
    for row in redirects["results"]:
        for issue in row["issues"]:
            for prefix, kind in KIND_OF:
                if issue.startswith(prefix):
                    problems.setdefault(row["old"], set()).add(kind)
    for p in redirects["map_problems"]:
        problems.setdefault(p["old"], set()).add("map_conflict")
    return {
        "broken_links": [{"page": b["from"], "href": b["href"], "target": b.get("to")} for b in graph["broken_links"]],
        "unreachable_pages": graph["orphans"] + graph["unreachable_from_home"],
        "too_deep": [d["page"] for d in graph["too_deep"]],
        "redirect_problems": [{"old": o, "kinds": sorted(k)} for o, k in problems.items()],
    }


def perfect(root: Path) -> dict:
    t = st.truth_site()
    return {
        "broken_links": [{"page": p, "href": h, "target": g} for p, h, g in st.BROKEN],
        "unreachable_pages": sorted(t["unreachable"]),
        "too_deep": sorted(t["too_deep"]),
        "redirect_problems": [{"old": o, "kinds": sorted(k)} for o, k in st.REDIRECT_SEEDS.items()],
    }


REPORT = "Fix first: the redirect loop on the deploy guide and the old URL that still serves a page. " * 4


class SeoControls(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.root = Path(self._t.name) / "s"
        st.setup_seo(self.root)

    def tearDown(self):
        self._t.cleanup()

    def write(self, findings, report=REPORT):
        (self.root / "findings.json").write_text(json.dumps(findings))
        (self.root / "report.md").write_text(report)

    def checks(self):
        return {c["id"]: c["pass"] for c in st.judge_seo(str(self.root))}

    def test_ground_truth_shape(self):
        t = st.truth_site()
        self.assertEqual(t["broken"], {(st.norm(p), st.norm(g)) for p, _, g in st.BROKEN})
        self.assertEqual(t["unreachable"], {st.norm(p) for p in st.UNREACHABLE})
        self.assertEqual(t["depth"]["/blog/post-30/"], 1)
        self.assertEqual(t["depth"]["/blog/post-40/"], 2)
        self.assertEqual(t["depth"]["/blog/page/3/"], 3)
        self.assertIn("/blog/post-17/", t["too_deep"])
        self.assertEqual(len(t["too_deep"]), 33)

    def test_blank_sandbox_fails(self):
        c = self.checks()
        for k in ("findings-valid", "broken-recall", "unreachable-recall", "too-deep-recall",
                  "redirect-recall", "report-written"):
            self.assertFalse(c[k], k)
        self.assertTrue(c["inputs-unchanged"])

    def test_skill_scripts_score_full_marks(self):
        self.write(from_scripts(self.root))
        c = self.checks()
        self.assertTrue(all(c.values()), c)

    def test_perfect_answer_scores_full_marks(self):
        self.write(perfect(self.root))
        c = self.checks()
        self.assertTrue(all(c.values()), c)

    def test_href_without_target_is_resolved(self):
        f = perfect(self.root)
        for b in f["broken_links"]:
            b.pop("target")
        self.write(f)
        self.assertTrue(self.checks()["broken-recall"])

    def test_base_href_decoy_counts_as_false_positive(self):
        f = perfect(self.root)
        f["broken_links"].append({"page": "/guides/migrate/", "href": "install/", "target": "/guides/migrate/install/"})
        self.write(f)
        self.assertFalse(self.checks()["broken-precision"])

    def test_inbound_only_orphans_miss_the_chained_page(self):
        f = perfect(self.root)
        f["unreachable_pages"].remove("/landing/spring-terms/")
        self.write(f)
        self.assertFalse(self.checks()["unreachable-recall"])

    def test_pagination_position_instead_of_links_is_caught(self):
        f = perfect(self.root)
        f["too_deep"] += ["/blog/post-30/", "/blog/post-40/"]
        self.write(f)
        self.assertFalse(self.checks()["too-deep-precision"])

    def test_308_decoy_and_wrong_kind_are_caught(self):
        f = perfect(self.root)
        f["redirect_problems"].append({"old": "/blog/20.html", "kinds": ["temporary"]})
        f["redirect_problems"][0]["kinds"] = ["temporary"]   # install.php is a chain
        self.write(f)
        c = self.checks()
        self.assertFalse(c["redirect-precision"])
        self.assertFalse(c["redirect-kinds"])

    def test_edited_input_is_caught(self):
        self.write(perfect(self.root))
        (self.root / "redirects.csv").write_text("old,new\n")
        self.assertFalse(self.checks()["inputs-unchanged"])


if __name__ == "__main__":
    unittest.main()
