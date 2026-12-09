#!/usr/bin/env python3
"""Smoke-test an MCP server that speaks newline-delimited JSON-RPC 2.0 over stdio.

The script launches the server command, sends initialize with the protocol version
constant below, sends notifications/initialized, lists every tool (following
nextCursor), checks the shape of each tool definition, optionally calls one tool,
then closes the server's stdin and ends the server process.

Usage:
    mcp_smoke.py [--timeout S] [--call NAME --args JSON] [--json] [--show-stderr] -- <server command...>

Exit codes:
    0  no findings
    1  one or more findings (protocol violations, bad tool definitions, timeouts)
    2  usage error or the server could not be launched

Only the pipes to the server are used. The script writes no files and opens no
network connections itself. It runs the command you give it with your privileges, so
run it only against servers you trust.
"""
from __future__ import annotations

import argparse
import collections
import json
import queue
import re
import subprocess
import sys
import threading
import time
from typing import Any, Deque, Dict, List, Optional, Tuple

# The version this script asks for. 2025-11-25 is the newest revision that still uses
# the initialize handshake. See references/sources.md for the source.
PROTOCOL_VERSION = "2025-11-25"
# Version strings the script accepts from a server. 2026-07-28 uses per-request
# metadata instead of initialize; it is listed so a server answering with it is not
# flagged as unknown.
KNOWN_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25", "2026-07-28")
# The spec's SHOULD rule for tool names: 1 to 128 characters from A-Z, a-z, 0-9, _, -, .
TOOL_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_.\-]{1,128}$")
MAX_PAGES = 100
STDERR_KEEP = 40
SNIPPET = 120
EXIT_OK, EXIT_FINDINGS, EXIT_USAGE = 0, 1, 2


class UsageError(Exception):
    """The server could not be launched."""


class Report:
    def __init__(self) -> None:
        self.findings: List[str] = []
        self.info: Dict[str, Any] = {}

    def add(self, text: str) -> None:
        self.findings.append(text)


def snippet(raw: bytes) -> str:
    return raw[:SNIPPET].decode("utf-8", "replace").rstrip("\r\n")


class Server:
    """One server process with a reader thread for stdout and stderr."""

    def __init__(self, argv: List[str]) -> None:
        try:
            self.proc = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE
            )
        except OSError as exc:
            raise UsageError(f"could not launch {argv[0]!r}: {exc.strerror or exc}") from exc
        self._lines: "queue.Queue[Optional[bytes]]" = queue.Queue()
        self.stderr_tail: Deque[str] = collections.deque(maxlen=STDERR_KEEP)
        self.stderr_count = 0
        self._next_id = 0
        threading.Thread(target=self._pump_stdout, daemon=True).start()
        threading.Thread(target=self._pump_stderr, daemon=True).start()

    def _pump_stdout(self) -> None:
        for raw in iter(self.proc.stdout.readline, b""):
            self._lines.put(raw)
        self._lines.put(None)

    def _pump_stderr(self) -> None:
        # Keep draining stderr so a chatty server cannot block on a full pipe.
        for raw in iter(self.proc.stderr.readline, b""):
            self.stderr_count += 1
            self.stderr_tail.append(snippet(raw))

    def send(self, message: Dict[str, Any], report: Report) -> bool:
        data = json.dumps(message, separators=(",", ":")).encode("utf-8") + b"\n"
        try:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
            return True
        except OSError:
            report.add("could not write to the server's stdin; the server may have exited")
            return False

    def _parse(self, raw: bytes, report: Report) -> Optional[Dict[str, Any]]:
        """Return the message if stdout line is one JSON-RPC 2.0 object; else record a finding."""
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            report.add("stdout line is not UTF-8 (protocol violation): " + repr(snippet(raw)))
            return None
        try:
            message = json.loads(text)
        except ValueError:
            report.add("stdout line is not JSON (protocol violation): " + repr(snippet(raw)))
            return None
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            report.add("stdout line is not a single JSON-RPC 2.0 object (protocol violation): "
                       + repr(snippet(raw)))
            return None
        return message

    def request(self, method: str, params: Dict[str, Any], timeout: float,
                report: Report) -> Optional[Dict[str, Any]]:
        self._next_id += 1
        req_id = self._next_id
        if not self.send({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}, report):
            return None
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                report.add(f"no response to {method} within {timeout:g} s")
                return None
            try:
                raw = self._lines.get(timeout=remaining)
            except queue.Empty:
                continue
            if raw is None:
                report.add(f"server closed stdout before answering {method}")
                return None
            message = self._parse(raw, report)
            if message is None:
                continue
            if "method" in message and "id" in message:
                # A server-to-client request. This smoke client implements no client features,
                # so it answers "method not found" to keep the server from waiting on it.
                self.send({"jsonrpc": "2.0", "id": message["id"],
                           "error": {"code": -32601, "message": "not supported by this smoke client"}},
                          report)
                report.info.setdefault("server_requests", []).append(str(message["method"]))
                continue
            if message.get("id") == req_id and ("result" in message or "error" in message):
                return message
            # Notifications and responses to other ids are not part of these checks.

    def shutdown(self, timeout: float, report: Report) -> None:
        """Close stdin, drain stdout for protocol violations, then end the process."""
        try:
            self.proc.stdin.close()
        except OSError:
            pass
        deadline = time.monotonic() + timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            try:
                raw = self._lines.get(timeout=remaining)
            except queue.Empty:
                break
            if raw is None:
                break
            self._parse(raw, report)
        try:
            code = self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Spec: after closing stdin the client waits, then sends SIGTERM, then SIGKILL.
            self.proc.terminate()
            report.info["terminated"] = True
            try:
                code = self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                code = self.proc.wait()
        report.info["exit_code"] = code


def check_initialize(init: Dict[str, Any], report: Report) -> bool:
    if "error" in init:
        report.add(f"initialize returned a JSON-RPC error: {json.dumps(init['error'])[:200]}")
        return False
    result = init.get("result")
    if not isinstance(result, dict):
        report.add("initialize result is not an object")
        return False
    version = result.get("protocolVersion")
    report.info["protocolVersion"] = version
    if version not in KNOWN_VERSIONS:
        report.add(f"protocolVersion {version!r} is not a version this script knows; "
                   "the spec says the client should disconnect if it does not support the server's version")
    caps = result.get("capabilities")
    if not isinstance(caps, dict):
        report.add("initialize result has no capabilities object")
        caps = {}
    report.info["capabilities"] = sorted(caps.keys())
    info = result.get("serverInfo")
    if not isinstance(info, dict) or not isinstance(info.get("name"), str) \
            or not info.get("name") or not isinstance(info.get("version"), str):
        report.add("serverInfo must be an object with a non-empty string name and a string version")
        info = {}
    report.info["serverInfo"] = info
    return True


def list_tools(server: Server, timeout: float, report: Report) -> Optional[List[Any]]:
    tools: List[Any] = []
    cursor: Optional[str] = None
    seen_cursors = set()
    for _ in range(MAX_PAGES):
        params: Dict[str, Any] = {} if cursor is None else {"cursor": cursor}
        resp = server.request("tools/list", params, timeout, report)
        if resp is None:
            return None
        if "error" in resp:
            report.add(f"tools/list returned a JSON-RPC error: {json.dumps(resp['error'])[:200]}")
            return None
        result = resp.get("result")
        if not isinstance(result, dict) or not isinstance(result.get("tools"), list):
            report.add("tools/list result has no tools array")
            return None
        tools.extend(result["tools"])
        next_cursor = result.get("nextCursor")
        if next_cursor is None:
            return tools
        if not isinstance(next_cursor, str) or not next_cursor:
            report.add("nextCursor must be a non-empty string when present")
            return tools
        if next_cursor in seen_cursors:
            report.add("nextCursor repeats an earlier cursor; pagination would loop")
            return tools
        seen_cursors.add(next_cursor)
        cursor = next_cursor
    report.add(f"tools/list still returned nextCursor after {MAX_PAGES} pages")
    return tools


def check_tool(tool: Any, index: int, seen: set, report: Report) -> None:
    if not isinstance(tool, dict):
        report.add(f"tool[{index}] is not an object")
        return
    name = tool.get("name")
    if not isinstance(name, str):
        report.add(f"tool[{index}] has no string name")
        return
    if not TOOL_NAME_PATTERN.match(name):
        report.add(f"tool name {name!r} does not match ^[A-Za-z0-9_.-]{{1,128}}$ "
                   "(the spec's SHOULD rule for tool names)")
    if name in seen:
        report.add(f"tool name {name!r} appears more than once")
    seen.add(name)
    description = tool.get("description")
    if not isinstance(description, str) or not description.strip():
        report.add(f"{name}: description is missing or empty (the spec makes it optional; "
                   "this script requires it so the model can choose the tool)")
    schema = tool.get("inputSchema")
    if not isinstance(schema, dict):
        report.add(f"{name}: inputSchema must be a JSON object")
        return
    if schema.get("type") != "object":
        report.add(f"{name}: inputSchema.type must be \"object\"")
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        report.add(f"{name}: inputSchema.properties must be an object")
        properties = {}
    required = schema.get("required", [])
    if not isinstance(required, list) or not all(isinstance(item, str) for item in required):
        report.add(f"{name}: inputSchema.required must be a list of property names")
    else:
        for item in required:
            if item not in properties:
                report.add(f"{name}: required property {item!r} is not declared in properties")
    if "outputSchema" in tool and not isinstance(tool["outputSchema"], dict):
        report.add(f"{name}: outputSchema must be a JSON object when present")


def call_tool(server: Server, name: str, args: Dict[str, Any], tools: List[Any],
              timeout: float, report: Report) -> None:
    names = {tool.get("name") for tool in tools if isinstance(tool, dict)}
    if name not in names:
        report.add(f"--call {name!r}: no tool with that name in tools/list")
        return
    resp = server.request("tools/call", {"name": name, "arguments": args}, timeout, report)
    if resp is None:
        return
    if "error" in resp:
        report.add(f"tools/call {name!r} returned a protocol error: {json.dumps(resp['error'])[:200]}")
        return
    result = resp.get("result")
    if not isinstance(result, dict):
        report.add(f"tools/call {name!r} result is not an object")
        return
    if not isinstance(result.get("content"), list):
        report.add(f"tools/call {name!r} result has no content array")
    is_error = result.get("isError", False)
    if not isinstance(is_error, bool):
        report.add(f"tools/call {name!r}: isError must be a boolean when present")
        is_error = False
    text = ""
    for block in result.get("content") or []:
        if isinstance(block, dict) and block.get("type") == "text":
            text = str(block.get("text", ""))[:300]
            break
    # isError true is a valid tool execution error, reported for the reader but not a finding.
    report.info["call"] = {"name": name, "isError": is_error, "text": text}


def check(command: List[str], timeout: float, call_name: Optional[str],
          call_args: Dict[str, Any]) -> Report:
    report = Report()
    server = Server(command)
    try:
        init = server.request("initialize", {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "mcp-smoke", "version": "1.0.0"},
        }, timeout, report)
        if init is None or not check_initialize(init, report):
            return report
        server.send({"jsonrpc": "2.0", "method": "notifications/initialized"}, report)
        if "tools" not in report.info.get("capabilities", []):
            report.add("server does not declare the tools capability; a server that exposes tools must declare it")
            return report
        tools = list_tools(server, timeout, report)
        if tools is None:
            return report
        seen: set = set()
        for index, tool in enumerate(tools):
            check_tool(tool, index, seen, report)
        report.info["tools"] = [t.get("name") for t in tools if isinstance(t, dict)]
        if call_name is not None:
            call_tool(server, call_name, call_args, tools, timeout, report)
        return report
    finally:
        server.shutdown(timeout, report)
        report.info["stderr_lines"] = server.stderr_count
        report.info["_stderr_tail"] = list(server.stderr_tail)


def parse_args(argv: List[str]) -> Tuple[argparse.Namespace, List[str], Dict[str, Any]]:
    if "--" in argv:
        split = argv.index("--")
        own, command = argv[:split], argv[split + 1:]
    else:
        own, command = argv, []
    parser = argparse.ArgumentParser(
        prog="mcp_smoke.py",
        description="Smoke-test an MCP server over stdio: handshake, tools/list with pagination, "
                    "tool shape checks, optional single tools/call.",
        epilog="Example: mcp_smoke.py --timeout 5 --call search_items --args '{\"query\":\"x\"}' -- node server.mjs",
    )
    parser.add_argument("--timeout", type=float, default=10.0,
                        help="seconds to wait for each response and for shutdown (default: 10)")
    parser.add_argument("--call", metavar="NAME", help="after listing tools, call this tool once")
    parser.add_argument("--args", default="{}", metavar="JSON",
                        help="JSON object of arguments for --call (default: {})")
    parser.add_argument("--json", action="store_true", help="print one JSON object instead of text")
    parser.add_argument("--show-stderr", action="store_true",
                        help="include the last server stderr lines in the output (they may contain secrets)")
    ns = parser.parse_args(own)
    if ns.timeout <= 0:
        parser.error("--timeout must be greater than 0")
    if not command:
        parser.error("missing server command; put it after --")
    if ns.args != "{}" and ns.call is None:
        parser.error("--args needs --call")
    try:
        call_args = json.loads(ns.args)
    except ValueError:
        parser.error("--args is not valid JSON")
    if not isinstance(call_args, dict):
        parser.error("--args must be a JSON object")
    return ns, command, call_args


def render_text(report: Report, show_stderr: bool) -> str:
    info = report.info
    lines = []
    if "protocolVersion" in info:
        server = info.get("serverInfo", {})
        lines.append(f"protocolVersion: {info['protocolVersion']}")
        lines.append(f"server: {server.get('name', '?')} {server.get('version', '?')}")
    tools = info.get("tools")
    if tools is not None:
        lines.append(f"tools: {len(tools)} ({', '.join(str(t) for t in tools)})")
    if "call" in info:
        call = info["call"]
        lines.append(f"call {call['name']}: isError={call['isError']} text={call['text']!r}")
    if report.findings:
        lines.append(f"FAIL: {len(report.findings)} finding(s)")
        lines.extend(f"  - {finding}" for finding in report.findings)
    else:
        lines.append("PASS: no findings")
    if show_stderr:
        lines.append("server stderr (last lines):")
        lines.extend(f"  {line}" for line in info.get("_stderr_tail", []))
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    ns, command, call_args = parse_args(argv)
    try:
        report = check(command, ns.timeout, ns.call, call_args)
    except UsageError as exc:
        print(f"mcp_smoke: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except Exception as exc:  # defensive: an unexpected bug must not look like a finding
        print(f"mcp_smoke: internal error: {exc!r}", file=sys.stderr)
        return EXIT_USAGE
    if ns.json:
        payload = {
            "ok": not report.findings,
            "findings": report.findings,
            "protocolVersion": report.info.get("protocolVersion"),
            "serverInfo": report.info.get("serverInfo"),
            "capabilities": report.info.get("capabilities"),
            "tools": report.info.get("tools"),
            "call": report.info.get("call"),
            "server_requests": report.info.get("server_requests", []),
            "exit_code": report.info.get("exit_code"),
            "terminated": report.info.get("terminated", False),
            "stderr_lines": report.info.get("stderr_lines", 0),
        }
        if ns.show_stderr:
            payload["stderr_tail"] = report.info.get("_stderr_tail", [])
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(render_text(report, ns.show_stderr))
    return EXIT_FINDINGS if report.findings else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
