"""Tests for the elicitation panel checker. Run from the repository root:

    python3 -m unittest discover -s evals/elicitation-judgement

Standard library only. Each test builds a panel in a temporary folder, so the
checker is exercised on exactly the JSON a sub-agent would return.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "elicitation-judgement" / "scripts" / "panel.py"

_spec = importlib.util.spec_from_file_location("panel", SCRIPT)
panel = importlib.util.module_from_spec(_spec)
sys.modules["panel"] = panel
_spec.loader.exec_module(panel)


def frame_obj(**overrides):
    base = {
        "question": "Which cache design should the service use?",
        "owner": "service owner",
        "reversibility": "O1 can be removed in a day; O2 needs a data migration; O3 is a no-op",
        "criteria": ["p95 latency under 200 ms at 300 requests per second", "rollback in under an hour"],
        "options": {"O1": "in-process LRU cache", "O2": "shared Redis cache", "O3": "no cache"},
        "evidence": {"E1": "Load test: 300 requests per second peak", "E2": "Ops has no Redis on-call rota",
                     "E3": "Team ran a restart test last quarter"},
        "mode": "parallel",
    }
    base.update(overrides)
    return base


def ent(verdict, claim="claim", falsifier="falsifier", missing="", sources=("E1",)):
    return {"verdict": verdict, "claim": claim, "falsifier": falsifier,
            "missing": missing, "sources": list(sources)}


def hat(name, round_no, options, findings=(), challenges=(), skipped=False, skip_reason=""):
    body = {"hat": name, "round": round_no, "skipped": skipped, "options": options,
            "findings": list(findings), "challenges": list(challenges)}
    if skipped:
        body["skip_reason"] = skip_reason
    return body


def finding(option, text="finding text", sources=("E1",)):
    return {"option": option, "text": text, "sources": list(sources)}


def challenge(to, option, text="challenge text", sources=("E1",)):
    return {"to": to, "option": option, "text": text, "sources": list(sources)}


def valid_round1():
    return {
        "black": hat("black", 1, {
            "O1": ent("no_issue", claim="the cache is lost on restart, so early requests are slow",
                      falsifier="looked for a restart test; none in the repo", sources=["E1"]),
            "O2": ent("issue", claim="Redis adds an on-call dependency", sources=["E2"]),
            "O3": ent("needs_evidence", claim="no cache may miss p95 at 300 rps",
                      missing="a load test without the cache", sources=["UNSUPPORTED"]),
        }, findings=[finding("O2", sources=["E2"]), finding("O3", sources=["UNSUPPORTED"])]),
        "green": hat("green", 1, {
            "O1": ent("no_issue", claim="the migration path is trivial",
                      falsifier="checked the migration path", sources=["E1"]),
            "O2": ent("no_issue", claim="the existing queue can absorb cache load",
                      falsifier="checked on-call load", sources=["E1"]),
            "O3": ent("issue", claim="skipping the cache lets v1 ship sooner", sources=["E1"]),
        }, findings=[finding("O3", sources=["E1"])]),
        "frontline": hat("frontline", 1, {
            "O1": ent("no_issue", claim="stale reads after a deploy are tolerable",
                      falsifier="checked the deploy notes", sources=["E1"]),
            "O2": ent("issue", claim="operators would page for a cache they do not own", sources=["E2"]),
            "O3": ent("no_issue", claim="p95 is measured today",
                      falsifier="checked the load test date", sources=["E1"]),
        }, findings=[finding("O2", sources=["E2"])]),
    }


def valid_round2():
    return {
        "black": hat("black", 2, {
            "O1": ent("no_issue", claim="the cache is lost on restart, so early requests are slow",
                      falsifier="looked for a restart test; none in the repo", sources=["E1"]),
            "O2": ent("issue", claim="Redis adds an on-call dependency", sources=["E2"]),
            "O3": ent("needs_evidence", claim="no cache may miss p95 at 300 rps",
                      missing="a load test without the cache", sources=["UNSUPPORTED"]),
        }, findings=[finding("O2", sources=["E2"]), finding("O3", sources=["UNSUPPORTED"])],
           challenges=[challenge("green", "O3", "green's delivery claim does not answer the p95 risk")]),
        "green": hat("green", 2, {
            "O1": ent("no_issue", claim="the migration path is trivial",
                      falsifier="checked the migration path", sources=["E1"]),
            "O2": ent("no_issue", claim="the existing queue can absorb cache load",
                      falsifier="checked on-call load", sources=["E1"]),
            "O3": ent("needs_evidence", claim="delivery speed is real but p95 is unmeasured without a cache",
                      missing="a p95 measurement with no cache", sources=["E1", "E2"]),
        }, findings=[finding("O3", sources=["E1", "E2"])],
           challenges=[challenge("black", "O2", "the on-call cost is real but ops already run a queue",
                                 sources=["E2"])]),
        "frontline": hat("frontline", 2, {
            "O1": ent("no_issue", claim="stale reads after a deploy are tolerable",
                      falsifier="checked the deploy notes", sources=["E1"]),
            "O2": ent("issue", claim="operators would page for a cache they do not own", sources=["E2"]),
            "O3": ent("no_issue", claim="p95 is measured today",
                      falsifier="checked the load test date", sources=["E1"]),
        }, findings=[finding("O2", sources=["E2"])],
           challenges=[challenge("green", "O3", "the p95 measurement exists today", sources=["E1"])]),
    }


VALID_DECISION = """# Decision: Which cache design should the service use?

## Frame
- Owner: service owner
- Reversibility: O1 can be removed in a day

## Options
- O1: in-process LRU cache
- O2: shared Redis cache
- O3: no cache

## Open disagreements
- O2: black and frontline say issue (on-call dependency); green says no_issue.
- O3: black says needs_evidence; green says needs_evidence after round 2; frontline says no_issue.

## Recommendation
Recommendation by the orchestrator, not a panel verdict.
Recommended option: O1
Why: it is reversible and the on-call question does not arise.
What would change it: a measured p95 above 200 ms without a cache.

## Human decision
Accepted: pending
Chosen option:
Notes:
"""


class PanelCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def make(self, name="panel", frame=None, r1=None, r2=None, decision=None, extra_dirs=()):
        folder = self.root / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "frame.json").write_text(json.dumps(frame or frame_obj()), encoding="utf-8")
        for round_no, hats in ((1, valid_round1() if r1 is None else r1), (2, r2)):
            if hats is None:
                continue
            sub = folder / f"round{round_no}"
            sub.mkdir(exist_ok=True)
            for hat_name, body in hats.items():
                (sub / f"{hat_name}.json").write_text(json.dumps(body), encoding="utf-8")
        for extra in extra_dirs:
            (folder / extra).mkdir(exist_ok=True)
        if decision is not None:
            (folder / "decision.md").write_text(decision, encoding="utf-8")
        return folder

    def codes(self, folder):
        rep, state = panel.analyse(folder)
        if state is not None:
            panel.check_decision(folder, state, rep)
        return {code for _, code, _, _ in rep.halts()}, {code for _, code, _, _ in rep.warnings()}


class HappyPath(PanelCase):
    def test_valid_two_round_panel_has_no_halts(self):
        folder = self.make(r2=valid_round2(), decision=VALID_DECISION)
        halts, warns = self.codes(folder)
        self.assertEqual(halts, set())
        self.assertEqual(warns, set())

    def test_ledger_is_written_and_keeps_disagreements_visible(self):
        folder = self.make(r2=valid_round2())
        result = subprocess.run([sys.executable, str(SCRIPT), "ledger", str(folder)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        ledger = (folder / "ledger.md").read_text(encoding="utf-8")
        self.assertIn("**O2: hats disagree**", ledger)
        self.assertIn("What would settle it (black)", ledger)
        self.assertIn("## Challenges (round 2)", ledger)

    def test_ledger_never_ranks_scores_or_averages(self):
        folder = self.make(r2=valid_round2())
        panel.main(["ledger", str(folder)])
        ledger = (folder / "ledger.md").read_text(encoding="utf-8").lower()
        for banned in ("score", "majority", "winner", "average", "consensus", "unanimous", "best option"):
            self.assertNotIn(banned, ledger.replace("nothing here ranks options, counts votes or averages verdicts", ""))

    def test_the_ledger_preamble_does_not_trip_the_wording_check(self):
        clean = self.make(r2=valid_round2())
        out = subprocess.run([sys.executable, str(SCRIPT), "ledger", str(clean)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertNotIn("CONSENSUS_IN_LEDGER", out.stdout)

    def test_hat_text_claiming_agreement_is_flagged_in_the_ledger(self):
        r1 = {h: hat(h, 1, {oid: ent("no_issue", claim=f"{h}: the panel agreed {oid} is fine",
                                     falsifier="checked", sources=["E1"])
                            for oid in ("O1", "O2", "O3")}) for h in ("black", "green", "frontline")}
        folder = self.make(r1=r1)
        out = subprocess.run([sys.executable, str(SCRIPT), "ledger", str(folder)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, "a warning does not stop the ledger")
        self.assertIn("CONSENSUS_IN_LEDGER", out.stdout)
        self.assertIn("panel agreed", out.stdout)

    def test_round1_only_with_no_disagreement_passes_with_warning(self):
        agree = {h: hat(h, 1, {oid: ent("no_issue", claim=f"{h} sees no defect in {oid}",
                                        falsifier="checked", sources=["E1"])
                               for oid in ("O1", "O2", "O3")}) for h in ("black", "green", "frontline")}
        folder = self.make(r1=agree)
        halts, warns = self.codes(folder)
        self.assertEqual(halts, set())
        self.assertIn("NO_DISSENT", warns)

    def test_disagreement_without_round2_or_reason_halts(self):
        folder = self.make()
        halts, warns = self.codes(folder)
        self.assertIn("ROUND2_REASON_MISSING", halts)
        self.assertNotIn("ROUND2_SKIPPED", warns)

    def test_disagreement_without_round2_passes_with_recorded_reason(self):
        folder = self.make(frame=frame_obj(round2_skip_reason="both hats cite the same unexplored load test; no new source exists"))
        halts, warns = self.codes(folder)
        self.assertEqual(halts, set())
        self.assertIn("ROUND2_SKIPPED", warns)
        self.assertNotIn("ROUND2_REASON_MISSING", warns)

    def test_blank_round2_reason_is_refused_as_frame_error(self):
        folder = self.make(frame=frame_obj(round2_skip_reason="   "))
        halts, _ = self.codes(folder)
        self.assertIn("FRAME_INVALID", halts)

    def test_round2_reason_shows_in_ledger_status(self):
        folder = self.make(frame=frame_obj(round2_skip_reason="no time before the release freeze"))
        result = subprocess.run([sys.executable, str(SCRIPT), "ledger", str(folder)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        ledger = (folder / "ledger.md").read_text(encoding="utf-8")
        self.assertIn("reason recorded: no time before the release freeze", ledger)

    def test_ledger_refuses_disagreement_without_round2_or_reason(self):
        folder = self.make()
        result = subprocess.run([sys.executable, str(SCRIPT), "ledger", str(folder)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("ROUND2_REASON_MISSING", result.stdout)
        self.assertFalse((folder / "ledger.md").exists())

    def test_skipped_hat_is_allowed_with_reason(self):
        r1 = valid_round1()
        r1["precedent"] = hat("precedent", 1, {}, skipped=True, skip_reason="no earlier decision to compare")
        folder = self.make(r1=r1, r2=valid_round2())
        halts, _ = self.codes(folder)
        self.assertEqual(halts, set())
        panel.main(["ledger", str(folder)])
        self.assertIn("Skipped: precedent (no earlier decision to compare)",
                      (folder / "ledger.md").read_text(encoding="utf-8"))


class HatSchemaHalts(PanelCase):
    def _edit_black(self, mutate):
        r1 = valid_round1()
        mutate(r1["black"])
        return self.make(r1=r1)

    def test_vote_returned(self):
        folder = self._edit_black(lambda h: h.update(vote="O1"))
        self.assertIn("VOTE_RETURNED", self.codes(folder)[0])

    def test_score_returned(self):
        folder = self._edit_black(lambda h: h["options"]["O1"].update(score=7))
        self.assertIn("SCORE_RETURNED", self.codes(folder)[0])

    def test_score_text_halts(self):
        folder = self._edit_black(lambda h: h["options"]["O1"].update(claim="scores 7/10 for safety"))
        self.assertIn("SCORE_TEXT", self.codes(folder)[0])

    def test_unknown_key_halts(self):
        folder = self._edit_black(lambda h: h.update(mood="cautious"))
        self.assertIn("UNKNOWN_KEY", self.codes(folder)[0])

    def test_missing_option_halts(self):
        folder = self._edit_black(lambda h: h["options"].pop("O3"))
        self.assertIn("OPTION_MISSING", self.codes(folder)[0])

    def test_unknown_option_halts(self):
        folder = self._edit_black(lambda h: h["options"].update(O9=ent("no_issue", sources=["E1"])))
        self.assertIn("OPTION_UNKNOWN", self.codes(folder)[0])

    def test_bad_verdict_halts(self):
        folder = self._edit_black(lambda h: h["options"]["O1"].update(verdict="maybe"))
        self.assertIn("VERDICT_INVALID", self.codes(folder)[0])

    def test_issue_without_source_halts(self):
        folder = self._edit_black(lambda h: h["options"]["O2"].update(sources=[]))
        self.assertIn("UNSOURCED", self.codes(folder)[0])

    def test_unsupported_on_issue_halts(self):
        folder = self._edit_black(lambda h: h["options"]["O2"].update(sources=["UNSUPPORTED"]))
        self.assertIn("UNSUPPORTED_MISUSE", self.codes(folder)[0])

    def test_no_issue_without_falsifier_halts(self):
        folder = self._edit_black(lambda h: h["options"]["O1"].update(falsifier=""))
        self.assertIn("FALSIFIER_MISSING", self.codes(folder)[0])

    def test_needs_evidence_without_missing_halts(self):
        folder = self._edit_black(lambda h: h["options"]["O3"].update(missing=""))
        self.assertIn("MISSING_EMPTY", self.codes(folder)[0])

    def test_unknown_source_halts(self):
        folder = self._edit_black(lambda h: h["options"]["O1"].update(sources=["E9"]))
        self.assertIn("SOURCE_INVALID", self.codes(folder)[0])

    def test_file_and_url_sources_are_accepted(self):
        def mutate(h):
            h["options"]["O1"]["sources"] = ["docs/load-test.md:12", "https://example.com/report"]
        folder = self._edit_black(mutate)
        self.assertNotIn("SOURCE_INVALID", self.codes(folder)[0])

    def test_finding_limit_halts(self):
        def mutate(h):
            h["findings"] = [finding("O2"), finding("O3"), finding("O2"), finding("O3")]
        folder = self._edit_black(mutate)
        self.assertIn("FINDING_LIMIT", self.codes(folder)[0])

    def test_finding_on_no_issue_option_halts(self):
        folder = self._edit_black(lambda h: h["findings"].append(finding("O1")))
        self.assertIn("FINDING_CONTRADICTS", self.codes(folder)[0])

    def test_issue_without_finding_halts(self):
        folder = self._edit_black(lambda h: h.update(findings=[finding("O3")]))
        self.assertIn("FINDING_UNLINKED", self.codes(folder)[0])

    def test_unknown_hat_halts(self):
        r1 = valid_round1()
        r1["sales"] = copy.deepcopy(r1["green"])
        r1["sales"]["hat"] = "sales"
        folder = self.make(r1=r1)
        self.assertIn("HAT_UNKNOWN", self.codes(folder)[0])

    def test_hat_name_must_match_file(self):
        folder = self._edit_black(lambda h: h.update(hat="red"))
        self.assertIn("HAT_FILE_INVALID", self.codes(folder)[0])

    def test_too_many_hats_halts(self):
        r1 = valid_round1()
        for extra in ("white", "yellow", "blue", "cost-owner"):
            r1[extra] = copy.deepcopy(r1["green"])
            r1[extra]["hat"] = extra
        folder = self.make(r1=r1)
        self.assertIn("HAT_LIMIT", self.codes(folder)[0])

    def test_identical_claims_across_hats_halt(self):
        r1 = valid_round1()
        r1["green"]["options"]["O1"]["claim"] = r1["black"]["options"]["O1"]["claim"]
        folder = self.make(r1=r1)
        self.assertIn("HAT_OVERLAP", self.codes(folder)[0])

    def test_round1_challenges_halt(self):
        r1 = valid_round1()
        r1["black"]["challenges"] = [challenge("green", "O3")]
        folder = self.make(r1=r1)
        self.assertIn("CHALLENGE_IN_ROUND1", self.codes(folder)[0])

    def test_frame_missing_question_halts(self):
        frame = frame_obj()
        del frame["question"]
        folder = self.make(frame=frame)
        self.assertIn("FRAME_INVALID", self.codes(folder)[0])

    def test_invalid_json_halts(self):
        folder = self.make()
        (folder / "round1" / "black.json").write_text("{not json", encoding="utf-8")
        self.assertIn("HAT_FILE_INVALID", self.codes(folder)[0])


class RoundTwoHalts(PanelCase):
    def _edit_round2(self, mutate, hat_name="black"):
        r2 = valid_round2()
        mutate(r2[hat_name])
        return self.make(r2=r2)

    def test_verdict_change_without_new_source_halts(self):
        def mutate(h):
            h["options"]["O2"] = ent("no_issue", claim="the queue absorbs cache load", falsifier="checked the queue", sources=["E1"])
            h["challenges"] = [challenge("green", "O3")]
        folder = self._edit_round2(mutate)
        self.assertIn("CAPITULATION_NO_EVIDENCE", self.codes(folder)[0])

    def test_verdict_change_with_new_source_passes(self):
        def mutate(h):
            h["options"]["O2"] = ent("no_issue", claim="the queue absorbs cache load", falsifier="checked the queue", sources=["E1", "E3"])
            h["challenges"] = [challenge("green", "O3")]
        folder = self._edit_round2(mutate)
        halts, _ = self.codes(folder)
        self.assertNotIn("CAPITULATION_NO_EVIDENCE", halts)

    def test_repeat_without_challenge_halts(self):
        r2 = valid_round2()
        r2["black"]["challenges"] = []
        r2["black"]["options"] = copy.deepcopy(valid_round1()["black"]["options"])
        folder = self.make(r2=r2)
        halts, _ = self.codes(folder)
        self.assertIn("HASH_REPEAT", halts)

    def test_conflicted_hat_without_challenge_halts(self):
        def mutate(h):
            h["challenges"] = []
            h["options"]["O1"] = ent("no_issue", falsifier="restart test added", sources=["E1", "E2"])
        folder = self._edit_round2(mutate)
        self.assertIn("CHALLENGE_MISSING", self.codes(folder)[0])

    def test_challenge_to_agreeing_hat_halts(self):
        def mutate(h):
            h["challenges"] = [challenge("frontline", "O1")]
        folder = self._edit_round2(mutate)
        self.assertIn("CHALLENGE_NOT_CONFLICT", self.codes(folder)[0])

    def test_challenge_to_self_or_unknown_halts(self):
        def mutate(h):
            h["challenges"] = [challenge("black", "O3")]
        folder = self._edit_round2(mutate)
        self.assertIn("CHALLENGE_TARGET", self.codes(folder)[0])

    def test_challenge_limit_halts(self):
        def mutate(h):
            h["challenges"] = [challenge("green", "O3"), challenge("frontline", "O2"), challenge("green", "O2")]
        folder = self._edit_round2(mutate)
        self.assertIn("CHALLENGE_LIMIT", self.codes(folder)[0])

    def test_round_three_halts(self):
        folder = self.make(r2=valid_round2(), extra_dirs=("round3",))
        self.assertIn("ROUND_LIMIT", self.codes(folder)[0])

    def test_round2_hat_not_in_round1_halts(self):
        r2 = valid_round2()
        r2["white"] = copy.deepcopy(r2["green"])
        r2["white"]["hat"] = "white"
        folder = self.make(r2=r2)
        self.assertIn("HAT_NOT_IN_ROUND1", self.codes(folder)[0])

    def test_round2_missing_for_conflicted_hat_halts(self):
        r2 = valid_round2()
        del r2["green"]
        folder = self.make(r2=r2)
        self.assertIn("CHALLENGE_MISSING", self.codes(folder)[0])


class DecisionHalts(PanelCase):
    def _decision(self, text):
        return self.make(r2=valid_round2(), decision=text)

    def test_consensus_wording_halts(self):
        folder = self._decision(VALID_DECISION.replace("Why: it is reversible",
                                                       "Why: the panel agreed it is reversible"))
        self.assertIn("CONSENSUS_CLAIMED", self.codes(folder)[0])

    def test_averaging_wording_halts(self):
        folder = self._decision(VALID_DECISION.replace("Why: it is reversible",
                                                       "Why: a weighted average favours it"))
        self.assertIn("CONSENSUS_CLAIMED", self.codes(folder)[0])

    def test_dropped_dissent_halts(self):
        text = VALID_DECISION.replace("- O2: black and frontline", "- Cache risks: black and frontline")
        text = text.replace("- O3: black says", "- Cache risks: black says")
        folder = self._decision(text)
        self.assertIn("DISSENT_DROPPED", self.codes(folder)[0])

    def test_accepted_must_be_pending_true_or_false(self):
        folder = self._decision(VALID_DECISION.replace("Accepted: pending", "Accepted: yes"))
        self.assertIn("DECISION_ACCEPTED", self.codes(folder)[0])

    def test_accepted_true_is_allowed_for_human_set_value(self):
        folder = self._decision(VALID_DECISION.replace("Accepted: pending", "Accepted: true"))
        self.assertNotIn("DECISION_ACCEPTED", self.codes(folder)[0])

    def test_recommendation_must_be_labelled(self):
        folder = self._decision(VALID_DECISION.replace("Recommendation by the orchestrator, not a panel verdict.",
                                                       "Recommendation."))
        self.assertIn("RECOMMENDATION_UNLABELLED", self.codes(folder)[0])

    def test_recommendation_must_name_an_option(self):
        folder = self._decision(VALID_DECISION.replace("Recommended option: O1", "Recommended option: O7"))
        self.assertIn("RECOMMENDATION_MISSING", self.codes(folder)[0])

    def test_missing_section_halts(self):
        folder = self._decision(VALID_DECISION.replace("## Human decision", "## Sign-off"))
        self.assertIn("DECISION_SECTION", self.codes(folder)[0])


class CommandLine(PanelCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_check_exit_zero_on_valid_panel(self):
        folder = self.make(r2=valid_round2(), decision=VALID_DECISION)
        self.assertEqual(self.run_cli("check", str(folder)).returncode, 0)

    def test_check_exit_one_on_halt(self):
        folder = self.make(decision=VALID_DECISION.replace("Accepted: pending", "Accepted: maybe"))
        result = self.run_cli("check", str(folder))
        self.assertEqual(result.returncode, 1)
        self.assertIn("HALT DECISION_ACCEPTED", result.stdout)

    def test_check_json_output(self):
        folder = self.make(frame=frame_obj(round2_skip_reason="recorded for the test"))
        result = self.run_cli("check", str(folder), "--json")
        data = json.loads(result.stdout)
        self.assertEqual(data["result"], "ok")
        self.assertEqual(data["halts"], [])
        self.assertTrue(any(w["code"] == "ROUND2_SKIPPED" for w in data["warnings"]))

    def test_check_json_halts_on_unchallenged_disagreement(self):
        folder = self.make()
        result = self.run_cli("check", str(folder), "--json")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertEqual(data["result"], "halted")
        self.assertTrue(any(h["code"] == "ROUND2_REASON_MISSING" for h in data["halts"]))

    def test_ledger_refuses_to_write_when_halted(self):
        r1 = valid_round1()
        r1["black"]["options"]["O2"]["sources"] = []
        folder = self.make(r1=r1)
        result = self.run_cli("ledger", str(folder))
        self.assertEqual(result.returncode, 1)
        self.assertFalse((folder / "ledger.md").exists())

    def test_usage_error_exit_two(self):
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli("frobnicate", "x").returncode, 2)

    def test_missing_directory_halts(self):
        result = self.run_cli("check", str(self.root / "absent"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("PANEL_MISSING", result.stdout)


class RealTrial(unittest.TestCase):
    """The trial in fixtures/csv-import-trial was run by real sub-agents and is checked unedited.

    rejected/ holds each sub-agent's first round-two reply, which the checker refused on its sources.
    The corrected reply sits beside it in round2/ after a single re-ask.
    """

    FIXTURE = ROOT / "evals" / "elicitation-judgement" / "fixtures" / "csv-import-trial"

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.work = Path(self._tmp.name) / "trial"
        shutil.copytree(self.FIXTURE, self.work, ignore=shutil.ignore_patterns("rejected", "ledger.md"))

    def tearDown(self):
        self._tmp.cleanup()

    def test_two_round_trial_passes_and_writes_ledger(self):
        check = subprocess.run([sys.executable, str(SCRIPT), "check", str(self.work)],
                               capture_output=True, text=True)
        self.assertEqual(check.returncode, 0, check.stdout)
        ledger = subprocess.run([sys.executable, str(SCRIPT), "ledger", str(self.work)],
                                capture_output=True, text=True)
        self.assertEqual(ledger.returncode, 0, ledger.stdout)
        text = (self.work / "ledger.md").read_text(encoding="utf-8")
        self.assertIn("**O1: hats disagree**", text)
        self.assertNotIn("**O2: hats disagree**", text)
        self.assertNotIn("**O3: hats disagree**", text)
        self.assertIn("## Challenges (round 2)", text)

    def test_rejected_first_replies_are_each_halted_on_sources_only(self):
        for hat, rejected in (("black", "black-round2-attempt1.json"),
                              ("frontline", "frontline-round2-attempt1.json"),
                              ("green", "green-round2-attempt1.json")):
            with self.subTest(hat=hat):
                folder = self.work.parent / f"case-{hat}"
                shutil.copytree(self.FIXTURE, folder, ignore=shutil.ignore_patterns("rejected", "ledger.md"))
                shutil.copy(self.FIXTURE / "rejected" / rejected, folder / "round2" / f"{hat}.json")
                rep, _ = panel.analyse(folder)
                codes = {code for _, code, _, _ in rep.halts()}
                self.assertIn("SOURCE_INVALID", codes)
                self.assertTrue(codes <= {"SOURCE_INVALID"}, codes)


class ForbiddenWording(unittest.TestCase):
    def test_pattern_catches_aggregation_language(self):
        for phrase in ("the panel agreed", "a consensus view", "unanimous support", "majority vote",
                       "weighted score", "fusion score", "averaged verdicts", "they voted"):
            self.assertIsNotNone(panel.FORBIDDEN.search(phrase), phrase)

    def test_pattern_leaves_ordinary_words_alone(self):
        for phrase in ("the cache reduces latency", "a reversible change", "average latency is 120 ms"):
            self.assertIsNone(panel.FORBIDDEN.search(phrase), phrase)


if __name__ == "__main__":
    unittest.main()
