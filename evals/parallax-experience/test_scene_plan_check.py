"""Tests for skills/parallax-experience/scripts/scene_plan_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/parallax-experience -t evals/parallax-experience
"""
from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "parallax-experience" / "scripts" / "scene_plan_check.py"
PLANS = Path(__file__).resolve().parent / "fixtures" / "plans"


def load():
    spec = importlib.util.spec_from_file_location("scene_plan_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["scene_plan_check"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check = load()
CLEAN = json.loads((PLANS / "clean-plan.json").read_text(encoding="utf-8"))


def rules(plan: dict, severity: str | None = None) -> set[str]:
    return {f["rule"] for f in check.check_plan(plan) if severity is None or f["severity"] == severity}


def mutate(edit) -> dict:
    plan = copy.deepcopy(CLEAN)
    edit(plan)
    return plan


class CleanPlan(unittest.TestCase):
    def test_clean_plan_has_no_findings(self) -> None:
        self.assertEqual(check.check_plan(CLEAN), [])

    def test_every_finding_has_a_basis(self) -> None:
        for finding in check.check_plan(json.loads((PLANS / "flawed-plan.json").read_text(encoding="utf-8"))):
            self.assertIn(finding["basis"], {"S", "P", "J"})


class PageRules(unittest.TestCase):
    def test_missing_brief(self) -> None:
        plan = mutate(lambda p: p["page"].update(audience="", message=None))
        self.assertIn("PL001", rules(plan, "error"))

    def test_no_static_fallback(self) -> None:
        plan = mutate(lambda p: p["page"].pop("static_fallback"))
        self.assertIn("PL002", rules(plan, "error"))

    def test_reduced_motion_missing_or_ignored(self) -> None:
        for value in (None, "", "none", "N/A", "ignored"):
            plan = mutate(lambda p, v=value: p["page"].update(reduced_motion=v))
            self.assertIn("PL003", rules(plan, "error"), value)

    def test_scroll_hijack_mechanisms_are_errors(self) -> None:
        for value in ("wheel-driven sections", "scroll-jack", "virtual scroll", "fullpage snap"):
            plan = mutate(lambda p, v=value: p["page"].update(mechanism=v))
            self.assertIn("PL004", rules(plan, "error"), value)

    def test_native_scroll_false_is_an_error(self) -> None:
        plan = mutate(lambda p: p["page"].update(native_scroll=False))
        self.assertIn("PL004", rules(plan, "error"))

    def test_unknown_mechanism(self) -> None:
        plan = mutate(lambda p: p["page"].update(mechanism="magic"))
        self.assertIn("PL004", rules(plan, "error"))

    def test_library_needs_a_reason(self) -> None:
        plan = mutate(lambda p: p["page"].update(mechanism="js-library"))
        self.assertIn("PL005", rules(plan, "warning"))
        plan["page"]["mechanism_reason"] = "pinned sequence across sections needs timeline control CSS cannot express"
        self.assertNotIn("PL005", rules(plan))

    def test_motion_switch_expected_with_scroll_motion(self) -> None:
        plan = mutate(lambda p: p["page"].update(motion_switch=False))
        self.assertIn("PL006", rules(plan, "warning"))

    def test_no_motion_needs_no_switch(self) -> None:
        plan = mutate(lambda p: p["page"].update(mechanism="none", motion_switch=False))
        self.assertNotIn("PL006", rules(plan))

    def test_task_led_audience(self) -> None:
        plan = mutate(lambda p: p["page"].update(task_led=True))
        self.assertIn("PL007", rules(plan, "warning"))

    def test_generated_layers_need_a_manifest(self) -> None:
        plan = mutate(lambda p: p["page"].pop("asset_manifest"))
        self.assertIn("PL040", rules(plan, "warning"))


class SceneAndLayerRules(unittest.TestCase):
    def test_no_scenes(self) -> None:
        self.assertIn("PL010", rules(mutate(lambda p: p.update(scenes=[]))))

    def test_scene_without_idea(self) -> None:
        plan = mutate(lambda p: p["scenes"][0].update(idea=""))
        self.assertIn("PL012", rules(plan, "error"))

    def test_pace_per_idea(self) -> None:
        for heights in (0.3, 3.0):
            plan = mutate(lambda p, h=heights: p["scenes"][0].update(viewport_heights=h))
            self.assertIn("PL013", rules(plan, "warning"), heights)

    def test_pinned_scene_may_run_long(self) -> None:
        plan = mutate(lambda p: p["scenes"][0].update(viewport_heights=3.0, pinned=True))
        self.assertNotIn("PL013", rules(plan))

    def test_page_length(self) -> None:
        def edit(plan):
            plan["scenes"] = [dict(copy.deepcopy(plan["scenes"][1]), id=f"s{i}", viewport_heights=2.0, pinned=True)
                              for i in range(8)]
        self.assertIn("PL014", rules(mutate(edit), "warning"))

    def test_too_many_scenes(self) -> None:
        def edit(plan):
            plan["scenes"] = [dict(copy.deepcopy(plan["scenes"][1]), id=f"s{i}") for i in range(9)]
        self.assertIn("PL011", rules(mutate(edit), "warning"))

    def test_text_must_stay_on_the_reading_plane(self) -> None:
        plan = mutate(lambda p: p["scenes"][0]["layers"][3].update(speed=0.8))
        self.assertIn("PL020", rules(plan, "error"))

    def test_text_baked_into_an_image(self) -> None:
        plan = mutate(lambda p: p["scenes"][0]["layers"][0].update(contains_text=True))
        self.assertIn("PL021", rules(plan, "error"))

    def test_alt_policy(self) -> None:
        plan = mutate(lambda p: p["scenes"][0]["layers"][2].update(alt=""))
        self.assertIn("PL022", rules(plan, "error"))
        plan = mutate(lambda p: p["scenes"][0]["layers"][0].update(alt="a nice sky"))
        self.assertIn("PL023", rules(plan, "warning"))

    def test_far_layer_must_not_outrun_near_layer(self) -> None:
        plan = mutate(lambda p: p["scenes"][0]["layers"][0].update(speed=1.4))
        self.assertIn("PL026", rules(plan, "error"))

    def test_speeds_too_close_to_read_as_depth(self) -> None:
        plan = mutate(lambda p: p["scenes"][0]["layers"][1].update(speed=0.35))
        self.assertIn("PL025", rules(plan, "warning"))

    def test_layer_count(self) -> None:
        def many(count):
            def edit(plan):
                scene = plan["scenes"][0]
                extra = [{"name": f"x{i}", "plane": "far", "speed": 0.2 + i * 0.01, "role": "decorative", "alt": "",
                          "width": 800, "height": 450, "bytes": 20000} for i in range(count)]
                scene["layers"] = extra + scene["layers"]
            return edit
        self.assertIn("PL024", rules(mutate(many(3)), "warning"))
        self.assertIn("PL024", rules(mutate(many(6)), "error"))

    def test_bad_role_and_missing_speed(self) -> None:
        plan = mutate(lambda p: p["scenes"][0]["layers"][0].update(role="ornament"))
        self.assertIn("PL020", rules(plan, "error"))
        plan = mutate(lambda p: p["scenes"][0]["layers"][0].pop("speed"))
        self.assertIn("PL020", rules(plan, "error"))

    def test_size_budgets(self) -> None:
        plan = mutate(lambda p: p["scenes"][0]["layers"][0].update(width=4000, height=3000))
        self.assertIn("PL030", rules(plan, "warning"))
        plan = mutate(lambda p: p["scenes"][0]["layers"][0].update(bytes=900000))
        self.assertIn("PL031", rules(plan, "warning"))

    def test_scene_weight_and_memory_budgets(self) -> None:
        def heavy(plan):
            plan["budgets"] = {"max_scene_bytes": 300000, "max_scene_decoded_mib": 10}
            for layer in plan["scenes"][0]["layers"]:
                if layer["role"] != "text":
                    layer.update(bytes=190000, width=1600, height=900)
        findings = check.check_plan(mutate(heavy))
        scene_level = {(f["rule"]) for f in findings if f["where"] == "scene dawn"}
        self.assertEqual(scene_level, {"PL031", "PL030"})

    def test_custom_budget_is_honoured(self) -> None:
        plan = mutate(lambda p: p.update(budgets={"max_layer_bytes": 1_000_000}))
        plan["scenes"][0]["layers"][0]["bytes"] = 900000
        self.assertNotIn("PL031", {f["rule"] for f in check.check_plan(plan) if "layer sky" in f["where"]})


class FlawedPlan(unittest.TestCase):
    def test_flawed_fixture_fails_on_many_rules(self) -> None:
        plan = json.loads((PLANS / "flawed-plan.json").read_text(encoding="utf-8"))
        found = rules(plan, "error")
        for rule in ("PL001", "PL002", "PL003", "PL004", "PL012", "PL020", "PL021", "PL022", "PL026"):
            self.assertIn(rule, found)

    def test_non_object_plan(self) -> None:
        self.assertEqual(rules([]), {"PL000"})


class CommandLine(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def test_clean_exit_zero_and_flawed_exit_one(self) -> None:
        self.assertEqual(self.run_cli(str(PLANS / "clean-plan.json")).returncode, 0)
        self.assertEqual(self.run_cli(str(PLANS / "flawed-plan.json")).returncode, 1)

    def test_json_output(self) -> None:
        result = self.run_cli(str(PLANS / "flawed-plan.json"), "--json")
        self.assertTrue(json.loads(result.stdout)["findings"])

    def test_strict_fails_on_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            plan = mutate(lambda p: p["page"].update(task_led=True))
            path = Path(tmp) / "plan.json"
            path.write_text(json.dumps(plan), encoding="utf-8")
            self.assertEqual(self.run_cli(str(path)).returncode, 0)
            self.assertEqual(self.run_cli(str(path), "--strict").returncode, 1)

    def test_unreadable_and_invalid_input_exit_two(self) -> None:
        self.assertEqual(self.run_cli("does-not-exist.json").returncode, 2)
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(self.run_cli(str(bad)).returncode, 2)


class Round3Plan(unittest.TestCase):
    def test_scene_without_a_focal_subject_is_warned(self) -> None:
        plan = mutate(lambda p: p["scenes"][0].pop("focal", None))
        self.assertIn("PL015", rules(plan, "warning"))

    def test_story_steps_sharing_one_backdrop_are_warned(self) -> None:
        plan = mutate(lambda p: p["scenes"][0].update(steps=6, backdrops=1))
        self.assertIn("PL016", rules(plan, "warning"))

    def test_a_backdrop_per_beat_or_a_reason_clears_it(self) -> None:
        self.assertNotIn("PL016", rules(mutate(lambda p: p["scenes"][0].update(steps=6, backdrops=3))))
        self.assertNotIn("PL016", rules(mutate(lambda p: p["scenes"][0].update(steps=6, backdrops=1, single_backdrop_reason="one room, one camera move"))))


if __name__ == "__main__":
    unittest.main()
