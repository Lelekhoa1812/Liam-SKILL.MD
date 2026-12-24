"""Tests for skills/ai-chat-experience/scripts/chat_states_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/ai-chat-experience -t evals/ai-chat-experience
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
SCRIPT = ROOT / "skills" / "ai-chat-experience" / "scripts" / "chat_states_check.py"
SPEC_DOC = ROOT / "skills" / "ai-chat-experience" / "references" / "states-spec.md"


def load():
    spec = importlib.util.spec_from_file_location("chat_states_check", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["chat_states_check"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


check = load()


def documented_spec() -> dict:
    text = SPEC_DOC.read_text(encoding="utf-8")
    return json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))


def state(spec: dict, sid: str) -> dict:
    return next(s for s in spec["states"] if s["id"] == sid)


def tool(spec: dict, name: str) -> dict:
    return next(t for t in spec["tools"] if t["name"] == name)


class ChatStatesCheck(unittest.TestCase):
    def setUp(self) -> None:
        self.spec = documented_spec()

    def rules(self, spec: dict, required=None) -> list[str]:
        return [f["rule"] for f in check.check_spec(spec, required)]

    def assertFinding(self, spec: dict, rule: str, sid: str | None = None, text: str = "") -> None:
        findings = check.check_spec(spec)
        matches = [f for f in findings if f["rule"] == rule and (sid is None or f["state"] == sid)
                   and text in f["message"]]
        self.assertTrue(matches, f"no {rule} finding for {sid!r} containing {text!r} in {findings}")

    # The documented example and its variations.

    def test_documented_example_passes(self) -> None:
        self.assertEqual(check.check_spec(self.spec), [])

    def test_missing_required_state(self) -> None:
        self.spec["states"] = [s for s in self.spec["states"] if s["id"] != "offline"]
        for s in self.spec["states"]:
            s["transitions"] = [t for t in s.get("transitions", []) if t["to"] != "offline"]
        self.assertFinding(self.spec, "missing-state", text="'offline'")

    def test_not_applicable_with_reason_is_accepted(self) -> None:
        self.spec["states"] = [s for s in self.spec["states"] if s["id"] != "offline"]
        for s in self.spec["states"]:
            s["transitions"] = [t for t in s.get("transitions", []) if t["to"] != "offline"]
        self.spec["not_applicable"] = {"offline": "kiosk on a wired network; outage page handles it"}
        self.assertEqual(check.check_spec(self.spec), [])

    def test_not_applicable_without_reason(self) -> None:
        self.spec["states"] = [s for s in self.spec["states"] if s["id"] != "offline"]
        for s in self.spec["states"]:
            s["transitions"] = [t for t in s.get("transitions", []) if t["to"] != "offline"]
        self.spec["not_applicable"] = {"offline": "TBD"}
        self.assertFinding(self.spec, "not-applicable", text="without a reason")

    def test_approval_not_applicable_but_side_effect_tool_exists(self) -> None:
        self.spec["not_applicable"] = {"awaiting_approval": "we trust the model"}
        self.assertFinding(self.spec, "not-applicable", text="side-effecting tool")

    def test_tool_running_not_applicable_but_tools_listed(self) -> None:
        self.spec["not_applicable"] = {"tool_running": "no tools"}
        self.assertFinding(self.spec, "not-applicable", text="lists tools")

    def test_require_override_limits_required_kinds(self) -> None:
        minimal = {"start": "idle", "states": [
            {"id": "idle", "visible": "Composer", "transitions": [{"on": "send", "to": "done"}]},
            {"id": "done", "visible": "Reply shown", "announcement": "Reply complete",
             "transitions": [{"on": "send", "to": "idle"}]},
        ]}
        self.assertEqual(check.check_spec(minimal, ["done"]), [])
        self.assertIn("missing-state", self.rules(minimal))

    def test_required_kinds_from_spec(self) -> None:
        self.spec["required_kinds"] = ["done", "summarising"]
        self.assertFinding(self.spec, "missing-state", text="'summarising'")

    def test_kind_aliases_are_normalised(self) -> None:
        state(self.spec, "approve_email")["kind"] = "Waiting-For-Approval"
        state(self.spec, "cancelled")["kind"] = "canceled"
        state(self.spec, "done")["kind"] = "completed"
        self.assertEqual(check.check_spec(self.spec), [])

    # Visible text and announcements.

    def test_blank_visible(self) -> None:
        state(self.spec, "thinking")["visible"] = ""
        self.assertFinding(self.spec, "visible", "thinking")

    def test_animation_only_visible(self) -> None:
        state(self.spec, "thinking")["visible"] = "spinner"
        self.assertFinding(self.spec, "visible", "thinking", "animation only")

    def test_states_that_look_the_same(self) -> None:
        state(self.spec, "thinking")["visible"] = "Working..."
        state(self.spec, "searching")["visible"] = "Working…"
        self.assertFinding(self.spec, "not-distinct", "searching")

    def test_same_visible_text_within_one_kind_is_fine(self) -> None:
        state(self.spec, "searching")["visible"] = "Card: running tool"
        state(self.spec, "sending_email")["visible"] = "Card: running tool"
        self.assertNotIn("not-distinct", self.rules(self.spec))

    def test_same_announcement_for_different_kinds(self) -> None:
        state(self.spec, "thinking")["announcement"] = "Assistant is busy"
        state(self.spec, "streaming")["announcement"] = "Assistant is busy"
        self.assertFinding(self.spec, "not-distinct", "streaming", "announced the same")

    def test_missing_announcement(self) -> None:
        del state(self.spec, "error")["announcement"]
        self.assertFinding(self.spec, "announcement", "error")

    def test_idle_needs_no_announcement(self) -> None:
        self.assertNotIn("announcement", self.rules(self.spec))
        self.assertNotIn("announcement", state(self.spec, "idle"))

    def test_announcement_that_reads_tokens(self) -> None:
        state(self.spec, "streaming")["announcement"] = "{token}"
        self.assertFinding(self.spec, "announcement", "streaming", "streamed text")

    def test_announce_every_token_in_words(self) -> None:
        state(self.spec, "streaming")["announcement"] = "Reads each token as it arrives"
        self.assertFinding(self.spec, "announcement", "streaming")

    def test_assertive_streaming(self) -> None:
        state(self.spec, "streaming")["live"] = "assertive"
        self.assertFinding(self.spec, "live", "streaming", "polite")

    def test_live_off_on_error(self) -> None:
        state(self.spec, "error")["live"] = "off"
        self.assertFinding(self.spec, "live", "error", "never hear")

    def test_invalid_live_value(self) -> None:
        state(self.spec, "done")["live"] = "loud"
        self.assertFinding(self.spec, "live", "done", "not polite")

    # Stop and cancel.

    def test_missing_stop_action(self) -> None:
        state(self.spec, "streaming")["actions"] = ["copy"]
        self.assertFinding(self.spec, "stop", "streaming", "no stop or cancel action")

    def test_stop_without_transition_to_cancelled(self) -> None:
        s = state(self.spec, "searching")
        s["transitions"] = [t for t in s["transitions"] if t["on"] != "stop"]
        self.assertFinding(self.spec, "stop", "searching", "cancelled state")

    def test_stop_that_does_not_cancel_server(self) -> None:
        for t in state(self.spec, "streaming")["transitions"]:
            t.pop("cancels_server", None)
        self.assertFinding(self.spec, "stop-server", "streaming")

    def test_stop_to_wrong_kind(self) -> None:
        for t in state(self.spec, "thinking")["transitions"]:
            if t["on"] == "stop":
                t["to"] = "idle"
        self.assertFinding(self.spec, "stop", "thinking", "cancelled state")

    def test_cancel_synonym_counts_as_stop(self) -> None:
        s = state(self.spec, "searching")
        s["actions"] = ["cancel"]
        for t in s["transitions"]:
            if t["on"] == "stop":
                t["on"] = "cancel"
        self.assertEqual(check.check_spec(self.spec), [])

    # Failures.

    def test_error_without_retry_or_reason(self) -> None:
        s = state(self.spec, "error")
        s["actions"] = ["dismiss"]
        s["transitions"] = [{"on": "dismiss", "to": "idle"}]
        self.assertFinding(self.spec, "retry", "error")

    def test_error_with_no_retry_reason_passes(self) -> None:
        s = state(self.spec, "error")
        s["actions"] = ["dismiss"]
        s["transitions"] = [{"on": "dismiss", "to": "idle"}]
        s["no_retry_reason"] = "The file is over the 20 MB limit; retrying cannot help."
        self.assertEqual(check.check_spec(self.spec), [])

    def test_retry_action_without_transition(self) -> None:
        s = state(self.spec, "rate_limited")
        s["transitions"] = [{"on": "dismiss", "to": "idle"}]
        self.assertFinding(self.spec, "retry", "rate_limited")

    def test_rate_limit_that_does_not_say_when(self) -> None:
        s = state(self.spec, "rate_limited")
        s.pop("retry_after")
        s["visible"] = "Too many requests. Try again later."
        self.assertFinding(self.spec, "rate-limit", "rate_limited")

    def test_rate_limit_time_in_visible_text_is_enough(self) -> None:
        s = state(self.spec, "rate_limited")
        s.pop("retry_after")
        s["visible"] = "Too many requests. Try again in 40 seconds."
        self.assertEqual(check.check_spec(self.spec), [])

    def test_offline_reconnect_counts_as_retry(self) -> None:
        s = state(self.spec, "offline")
        s["actions"] = ["reconnect"]
        s["transitions"] = [{"on": "reconnect", "to": "thinking"}, {"on": "dismiss", "to": "idle"}]
        self.assertEqual(check.check_spec(self.spec), [])

    # Tools and approvals.

    def test_tool_without_side_effect_flag(self) -> None:
        del tool(self.spec, "search_help")["side_effects"]
        self.assertFinding(self.spec, "tool", text="does not say whether")

    def test_side_effect_flag_must_be_boolean(self) -> None:
        tool(self.spec, "search_help")["side_effects"] = "no"
        self.assertFinding(self.spec, "tool", text="search_help")

    def test_side_effect_tool_without_approval_state(self) -> None:
        del tool(self.spec, "send_email")["approval_state"]
        self.assertFinding(self.spec, "approval", text="has no approval_state")

    def test_approval_state_of_wrong_kind(self) -> None:
        tool(self.spec, "send_email")["approval_state"] = "sending_email"
        self.assertFinding(self.spec, "approval", "sending_email", "not of kind awaiting_approval")

    def test_approval_without_deny(self) -> None:
        s = state(self.spec, "approve_email")
        s["actions"] = ["approve"]
        s["transitions"] = [{"on": "approve", "to": "sending_email"}]
        self.assertFinding(self.spec, "deny", "approve_email", "no deny action")

    def test_deny_that_runs_the_tool_anyway(self) -> None:
        for t in state(self.spec, "approve_email")["transitions"]:
            if t["on"] == "deny":
                t["to"] = "sending_email"
        self.assertFinding(self.spec, "deny", "approve_email", "runs the tool anyway")

    def test_approval_without_approve_transition(self) -> None:
        s = state(self.spec, "approve_email")
        s["transitions"] = [{"on": "deny", "to": "streaming"}]
        self.assertFinding(self.spec, "approval", "approve_email", "no approve action")

    def test_approval_that_hides_arguments(self) -> None:
        state(self.spec, "approve_email")["shows"] = ["tool"]
        self.assertFinding(self.spec, "approval", "approve_email", "arguments")

    def test_auto_approve_without_undo(self) -> None:
        t = tool(self.spec, "send_email")
        t["auto_approve"] = True
        self.assertFinding(self.spec, "approval", text="without approval and has no undo")

    def test_undo_alone_does_not_authorize_side_effect(self) -> None:
        t = tool(self.spec, "send_email")
        t["auto_approve"] = True
        t["undo"] = "held for 20 seconds with a Cancel countdown before sending"
        self.assertFinding(self.spec, "approval", text="authorization_policy")

    def test_auto_approve_with_scoped_authorization_and_undo_passes(self) -> None:
        t = tool(self.spec, "send_email")
        t["auto_approve"] = True
        t["undo"] = "held for 20 seconds with a Cancel countdown before sending"
        t["authorization_policy"] = "User grants this draft-only action for this project and may revoke it"
        self.assertEqual(check.check_spec(self.spec), [])

    def test_placeholder_authorization_does_not_pass(self) -> None:
        t = tool(self.spec, "send_email")
        t["auto_approve"] = True
        t["undo"] = "recover within 20 seconds"
        t["authorization_policy"] = "TBD"
        self.assertFinding(self.spec, "approval", text="authorization_policy")

    def test_background_tool_needs_inbox(self) -> None:
        tool(self.spec, "send_email")["background"] = True
        self.assertFinding(self.spec, "inbox", "approve_email")
        state(self.spec, "approve_email")["inbox"] = True
        self.assertEqual(check.check_spec(self.spec), [])

    def test_running_state_must_be_tool_running(self) -> None:
        tool(self.spec, "search_help")["running_state"] = "done"
        self.assertFinding(self.spec, "tool", text="not a tool_running state")

    # Graph.

    def test_dead_end(self) -> None:
        state(self.spec, "done")["transitions"] = []
        self.assertFinding(self.spec, "dead-end", "done")

    def test_trap_with_no_way_back(self) -> None:
        self.spec["states"].append({"id": "retrying", "kind": "retrying", "visible": "Retrying connection",
                                    "transitions": [{"on": "fail", "to": "retrying_again"}]})
        self.spec["states"].append({"id": "retrying_again", "kind": "retrying", "visible": "Retrying again",
                                    "transitions": [{"on": "fail", "to": "retrying"}]})
        state(self.spec, "offline")["transitions"].append({"on": "auto", "to": "retrying"})
        self.assertFinding(self.spec, "trap", "retrying")
        self.assertFinding(self.spec, "trap", "retrying_again")

    def test_unreachable_state(self) -> None:
        self.spec["states"].append({"id": "orphan", "kind": "summary", "visible": "Weekly summary",
                                    "transitions": [{"on": "close", "to": "idle"}]})
        self.assertFinding(self.spec, "unreachable", "orphan")

    def test_transition_to_unknown_state(self) -> None:
        state(self.spec, "done")["transitions"].append({"on": "share", "to": "share_dialog"})
        self.assertFinding(self.spec, "transition", "done", "unknown state 'share_dialog'")

    def test_malformed_transition(self) -> None:
        state(self.spec, "done")["transitions"].append("idle")
        self.assertFinding(self.spec, "transition", "done", "malformed")

    def test_transition_without_event(self) -> None:
        state(self.spec, "done")["transitions"].append({"to": "idle"})
        self.assertFinding(self.spec, "transition", "done", "no 'on' event")

    def test_missing_start(self) -> None:
        self.spec["start"] = "welcome"
        self.assertFinding(self.spec, "start")

    def test_duplicate_ids(self) -> None:
        self.spec["states"].append(copy.deepcopy(state(self.spec, "done")))
        self.assertFinding(self.spec, "duplicate-id", "done")

    # Malformed input.

    def test_shape_errors_raise(self) -> None:
        for bad in ([], {"states": []}, {"states": "x"}, {"states": [1]}, {"states": [{"kind": "done"}]},
                    {"states": [{"id": "a"}], "tools": {"x": 1}}):
            with self.assertRaises(check.SpecError, msg=repr(bad)):
                check.check_spec(bad)


class CommandLine(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def write(self, folder: str, data: object, name: str = "spec.json") -> str:
        path = Path(folder) / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return str(path)

    def test_exit_0_on_documented_example(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(self.write(tmp, documented_spec()))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("ok", result.stdout)

    def test_exit_1_with_findings_and_json(self) -> None:
        spec = documented_spec()
        state(spec, "done")["transitions"] = []
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(self.write(tmp, spec), "--json")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertFalse(data["ok"])
        self.assertIn("dead-end", [f["rule"] for f in data["findings"]])

    def test_exit_2_on_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(self.write(tmp, "{not json"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("not valid JSON", result.stderr)

    def test_exit_2_on_missing_file(self) -> None:
        result = self.run_cli("/nonexistent/spec.json")
        self.assertEqual(result.returncode, 2)

    def test_exit_2_on_wrong_shape_with_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli(self.write(tmp, {"states": []}), "--json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("error", json.loads(result.stdout))

    def test_require_flag(self) -> None:
        spec = {"start": "idle", "states": [
            {"id": "idle", "visible": "Composer", "transitions": [{"on": "send", "to": "done"}]},
            {"id": "done", "visible": "Reply", "announcement": "Reply complete",
             "transitions": [{"on": "send", "to": "idle"}]}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, spec)
            self.assertEqual(self.run_cli(path, "--require", "done").returncode, 0)
            self.assertEqual(self.run_cli(path).returncode, 1)

    def test_help(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


if __name__ == "__main__":
    unittest.main()
