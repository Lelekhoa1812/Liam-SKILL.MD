"""Tests for skills/mcp-server-builder/scripts/mcp_smoke.py.

Each test writes tiny fake MCP servers into a temporary directory, runs the smoke
script against them as a subprocess, and checks the exit code and the report. The
bridge test runs the real advanced-browser server and is skipped when node is absent.

Run from the repository root:
    python3 -m unittest discover -s evals/mcp-server-builder -t evals/mcp-server-builder
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "mcp-server-builder" / "scripts" / "mcp_smoke.py"
BRIDGE = ROOT / "skills" / "advanced-browser" / "bridge" / "server.mjs"

# A fake server that speaks the legacy handshake. Behaviour is selected by the
# environment variable FAKE_MODE so one template covers several fixtures.
FAKE_SERVER = r'''
import json, os, sys, time

MODE = os.environ.get("FAKE_MODE", "good")
PID_FILE = os.environ.get("FAKE_PID_FILE")

GOOD_TOOLS_PAGE_1 = [{
    "name": "search_items",
    "description": "Search items by keyword. Read-only.",
    "inputSchema": {
        "type": "object",
        "properties": {"query": {"type": "string"}, "limit": {"type": "integer"}},
        "required": ["query"],
    },
}]
GOOD_TOOLS_PAGE_2 = [{
    "name": "get_item",
    "description": "Fetch one item by id. Read-only.",
    "inputSchema": {
        "type": "object",
        "properties": {"id": {"type": "string"}},
        "required": ["id"],
        "additionalProperties": False,
    },
}]
BAD_TOOLS = [
    {"name": "bad name", "inputSchema": {"type": "object", "properties": {"a": {"type": "string"}},
                                        "required": ["ghost"]}},
    {"name": "no_schema", "description": "Has no input schema."},
]

def reply(req_id, result=None, error=None):
    message = {"jsonrpc": "2.0", "id": req_id}
    if error is not None:
        message["error"] = error
    else:
        message["result"] = result
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()

if MODE == "silent":
    if PID_FILE:
        with open(PID_FILE, "w") as handle:
            handle.write(str(os.getpid()))
    while True:
        time.sleep(0.2)

if MODE == "stdout_log":
    sys.stdout.write("starting up, please wait\n")
    sys.stdout.flush()

capabilities = {} if MODE == "no_tools_cap" else {"tools": {}}
version = "1999-01-01" if MODE == "unknown_version" else "2025-11-25"

for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    method, req_id = message["method"], message["id"]
    if method == "initialize":
        reply(req_id, {"protocolVersion": version, "capabilities": capabilities,
                       "serverInfo": {"name": "fake", "version": "0.0.1"}})
    elif method == "tools/list":
        if MODE == "bad_schema":
            reply(req_id, {"tools": BAD_TOOLS})
        elif message.get("params", {}).get("cursor") == "page-2":
            reply(req_id, {"tools": GOOD_TOOLS_PAGE_2})
        else:
            reply(req_id, {"tools": GOOD_TOOLS_PAGE_1, "nextCursor": "page-2"})
    elif method == "tools/call":
        params = message.get("params", {})
        if params.get("name") == "search_items":
            if params.get("arguments", {}).get("query") == "fail":
                reply(req_id, {"content": [{"type": "text", "text": "No such keyword in catalogue."}],
                               "isError": True})
            else:
                reply(req_id, {"content": [{"type": "text", "text": "found 2 items"}], "isError": False})
        else:
            reply(req_id, error={"code": -32602, "message": "Unknown tool"})
    else:
        reply(req_id, error={"code": -32601, "message": "Method not found"})
'''


def run_script(args, env_extra=None, timeout=60):
    env = dict(os.environ)
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True, text=True, env=env, timeout=timeout,
    )


class FakeServerCase(unittest.TestCase):
    """Writes the fake server into a fresh temp directory for each test."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.server_path = self.dir / "fake_server.py"
        self.server_path.write_text(FAKE_SERVER, encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_fake(self, mode: str, extra_args=None, timeout: str = "5"):
        args = ["--timeout", timeout, "--json", *(extra_args or []), "--",
                sys.executable, "-I", str(self.server_path)]
        return run_script(args, {"FAKE_MODE": mode})

    @staticmethod
    def parse(proc: subprocess.CompletedProcess) -> dict:
        return json.loads(proc.stdout)


class PositiveFixtures(FakeServerCase):
    def test_good_server_passes_and_follows_pagination(self) -> None:
        proc = self.run_fake("good")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = self.parse(proc)
        self.assertTrue(data["ok"])
        self.assertEqual(data["findings"], [])
        self.assertEqual(data["protocolVersion"], "2025-11-25")
        self.assertEqual(data["serverInfo"]["name"], "fake")
        self.assertEqual(data["tools"], ["search_items", "get_item"])
        self.assertEqual(data["exit_code"], 0)

    def test_text_output_reports_pass(self) -> None:
        proc = run_script(["--timeout", "5", "--", sys.executable, "-I", str(self.server_path)],
                          {"FAKE_MODE": "good"})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS: no findings", proc.stdout)
        self.assertIn("tools: 2", proc.stdout)

    def test_call_success_is_reported_and_passes(self) -> None:
        proc = self.run_fake("good", ["--call", "search_items", "--args", '{"query":"lamp"}'])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = self.parse(proc)
        self.assertEqual(data["call"], {"name": "search_items", "isError": False, "text": "found 2 items"})

    def test_tool_execution_error_is_reported_but_is_not_a_finding(self) -> None:
        proc = self.run_fake("good", ["--call", "search_items", "--args", '{"query":"fail"}'])
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = self.parse(proc)
        self.assertTrue(data["call"]["isError"])
        self.assertIn("No such keyword", data["call"]["text"])
        self.assertEqual(data["findings"], [])


class NegativeFixtures(FakeServerCase):
    def test_stdout_log_line_is_a_protocol_violation(self) -> None:
        proc = self.run_fake("stdout_log")
        self.assertEqual(proc.returncode, 1)
        data = self.parse(proc)
        self.assertFalse(data["ok"])
        self.assertTrue(any("not JSON" in f and "starting up" in f for f in data["findings"]),
                        data["findings"])
        # The handshake still completes: the violation is reported, not fatal.
        self.assertEqual(data["tools"], ["search_items", "get_item"])

    def test_bad_tool_definitions_are_each_flagged(self) -> None:
        proc = self.run_fake("bad_schema")
        self.assertEqual(proc.returncode, 1)
        findings = " | ".join(self.parse(proc)["findings"])
        self.assertIn("bad name", findings)                    # name pattern
        self.assertIn("description is missing", findings)       # no_schema and bad name
        self.assertIn("ghost", findings)                        # required not in properties
        self.assertIn("no_schema: inputSchema must be a JSON object", findings)

    def test_missing_tools_capability_is_flagged(self) -> None:
        proc = self.run_fake("no_tools_cap")
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(any("tools capability" in f for f in self.parse(proc)["findings"]))

    def test_unknown_protocol_version_is_flagged(self) -> None:
        proc = self.run_fake("unknown_version")
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(any("1999-01-01" in f for f in self.parse(proc)["findings"]))

    def test_call_of_unknown_tool_is_a_finding(self) -> None:
        proc = self.run_fake("good", ["--call", "does_not_exist"])
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(any("does_not_exist" in f for f in self.parse(proc)["findings"]))

    def test_silent_server_times_out_and_is_terminated(self) -> None:
        pid_file = self.dir / "pid.txt"
        started = time.monotonic()
        proc = run_script(
            ["--timeout", "1", "--json", "--", sys.executable, "-I", str(self.server_path)],
            {"FAKE_MODE": "silent", "FAKE_PID_FILE": str(pid_file)},
        )
        elapsed = time.monotonic() - started
        self.assertEqual(proc.returncode, 1, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(any("no response to initialize" in f for f in data["findings"]), data["findings"])
        self.assertTrue(data["terminated"])
        self.assertLess(elapsed, 20)
        # The silent server must not be left running after the script returns.
        pid = int(pid_file.read_text())
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)


class UsageErrors(unittest.TestCase):
    def test_missing_server_command_exits_2(self) -> None:
        proc = run_script(["--timeout", "1"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("missing server command", proc.stderr)

    def test_nonpositive_timeout_exits_2(self) -> None:
        proc = run_script(["--timeout", "0", "--", sys.executable, "-c", "pass"])
        self.assertEqual(proc.returncode, 2)

    def test_args_must_be_a_json_object(self) -> None:
        proc = run_script(["--call", "x", "--args", "[1]", "--", sys.executable, "-c", "pass"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("JSON object", proc.stderr)

    def test_args_without_call_exits_2(self) -> None:
        proc = run_script(["--args", '{"a":1}', "--", sys.executable, "-c", "pass"])
        self.assertEqual(proc.returncode, 2)

    def test_missing_executable_exits_2(self) -> None:
        proc = run_script(["--timeout", "1", "--", "mcp-smoke-no-such-binary-xyz"])
        self.assertEqual(proc.returncode, 2)
        self.assertIn("could not launch", proc.stderr)

    def test_help_exits_0(self) -> None:
        proc = run_script(["--help"])
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--timeout", proc.stdout)


@unittest.skipUnless(shutil.which("node"), "node is not on PATH")
class RepositoryBridge(unittest.TestCase):
    def test_advanced_browser_bridge_completes_handshake(self) -> None:
        with tempfile.TemporaryDirectory() as home:
            proc = run_script(
                ["--timeout", "15", "--json", "--", "node", str(BRIDGE)],
                {"ADVANCED_BROWSER_HOME": home},
                timeout=120,
            )
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["serverInfo"]["name"], "advanced-browser")
        self.assertIn("tools", data["capabilities"])
        self.assertGreater(len(data["tools"]), 0)
        self.assertEqual(data["findings"], [], data["findings"])


if __name__ == "__main__":
    unittest.main()
