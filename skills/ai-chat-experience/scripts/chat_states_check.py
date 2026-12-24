#!/usr/bin/env python3
"""Check a chat UI states spec (JSON) for missing states, paths and announcements.

Usage:
    python3 chat_states_check.py <spec.json> [--require thinking,streaming,...] [--json]

The spec format is described in references/states-spec.md. The checker reports:

- required state kinds that are neither present nor declared not applicable with a reason;
- states with no visible text, or text that is only an animation ("spinner", "...");
- required states with no accessible announcement, an announcement that reads the
  streamed text, or an assertive or silent live setting where it does harm;
- two states of different kinds that look or sound the same to the user;
- side-effecting tools without an approval state that offers both approve and deny,
  shows the arguments, and routes deny somewhere other than running the tool;
  auto-approved side effects without a scoped authorization policy or an undo; background tools without an inbox entry;
- thinking, streaming and tool-running states without a stop that reaches a cancelled
  state and is marked as cancelling the server work;
- error, rate-limited and offline states with no retry path and no reason given, and
  rate-limited states that do not say when the user can try again;
- dead ends (no way out), traps (no way back to a resting state), transitions to
  unknown states, and states unreachable from the start.

Exit codes: 0 no findings, 1 findings, 2 the file could not be read or is not a spec.
Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import deque
from pathlib import Path

DEFAULT_REQUIRED = [
    "thinking",
    "streaming",
    "tool_running",
    "awaiting_approval",
    "error",
    "rate_limited",
    "offline",
    "cancelled",
    "done",
]

KIND_ALIASES = {
    "waiting_for_approval": "awaiting_approval",
    "pending_approval": "awaiting_approval",
    "needs_approval": "awaiting_approval",
    "approval": "awaiting_approval",
    "tool_call": "tool_running",
    "running_tool": "tool_running",
    "tool": "tool_running",
    "rate_limit": "rate_limited",
    "throttled": "rate_limited",
    "failed": "error",
    "failure": "error",
    "complete": "done",
    "completed": "done",
    "finished": "done",
    "canceled": "cancelled",
    "stopped": "cancelled",
    "generating": "streaming",
    "ready": "idle",
    "empty": "idle",
}

STOP_FROM = ("thinking", "streaming", "tool_running")
FAILURE_KINDS = ("error", "rate_limited", "offline")
RESTING_KINDS = ("idle", "done", "cancelled")
# Kinds that need an accessible announcement when they are present.
ANNOUNCED_KINDS = set(DEFAULT_REQUIRED)

STOP_WORDS = {"stop", "cancel", "abort", "interrupt"}
APPROVE_WORDS = {"approve", "allow", "confirm", "accept", "run", "yes"}
DENY_WORDS = {"deny", "reject", "decline", "refuse", "no", "cancel"}
RETRY_WORDS = {"retry", "try_again", "resend", "regenerate", "reconnect", "online", "resume"}

PLACEHOLDER = re.compile(r"^\s*(tbd|tbc|todo|n/?a|none|unknown|\?+|-+|\.+)\s*\.?\s*$", re.I)
ANIMATION_ONLY = re.compile(
    r"^\s*(an?\s+|the\s+)?(spinner|loader|loading|loading\s+dots|dots|ellipsis|animation|"
    r"pulse|pulsing\s+dots|shimmer|skeleton|typing\s+indicator|\.{3}|…)\s*\.?\s*$",
    re.I,
)
TOKEN_ANNOUNCEMENT = re.compile(
    r"(\{\s*(token|tokens|delta|chunk|text|content|reply)\s*\}|"
    r"\b(each|every)\s+(token|chunk|delta|word)\b|\bstreamed\s+text\b|\bfull\s+reply\b)",
    re.I,
)
WHEN_WORDS = re.compile(
    r"(\d|\{[^}]*\}|\bsecond|\bminute|\bhour|\bretry[-_ ]after\b|\bcountdown\b|\bat\s+\d|"
    r"\buntil\b|\btomorrow\b|\breset)",
    re.I,
)
LIVE_VALUES = {"polite", "assertive", "off"}


class SpecError(Exception):
    """The input is not a usable spec (exit 2)."""


def norm(value: object) -> str:
    return re.sub(r"[\s\-]+", "_", str(value).strip().lower())


def norm_kind(value: object) -> str:
    kind = norm(value)
    return KIND_ALIASES.get(kind, kind)


def blank(value: object) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip() or bool(PLACEHOLDER.match(value))
    if isinstance(value, (list, dict)):
        return not value
    return False


def action_names(state: dict) -> set[str]:
    names = set()
    for action in state.get("actions") or []:
        if isinstance(action, str):
            names.add(norm(action))
        elif isinstance(action, dict) and action.get("name"):
            names.add(norm(action["name"]))
    return names


def transitions_of(state: dict) -> list[dict]:
    result = []
    for item in state.get("transitions") or []:
        if isinstance(item, dict):
            result.append(item)
    return result


def load_spec(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SpecError(f"cannot read {path}: {exc}") from exc
    try:
        spec = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SpecError(f"{path} is not valid JSON: {exc}") from exc
    validate_shape(spec)
    return spec


def validate_shape(spec: object) -> None:
    if not isinstance(spec, dict):
        raise SpecError("the spec must be a JSON object")
    states = spec.get("states")
    if not isinstance(states, list) or not states:
        raise SpecError("the spec needs a non-empty 'states' list")
    for index, state in enumerate(states):
        if not isinstance(state, dict):
            raise SpecError(f"state #{index + 1} is not an object")
        if blank(state.get("id")) or not isinstance(state.get("id"), str):
            raise SpecError(f"state #{index + 1} has no string 'id'")
    tools = spec.get("tools", [])
    if not isinstance(tools, list) or any(not isinstance(t, dict) for t in tools):
        raise SpecError("'tools' must be a list of objects")


def check_spec(spec: dict, required: list[str] | None = None) -> list[dict]:
    """Return findings as dicts with rule, state and message."""
    validate_shape(spec)
    findings: list[dict] = []

    def add(rule: str, state: str | None, message: str) -> None:
        findings.append({"rule": rule, "state": state, "message": message})

    states: dict[str, dict] = {}
    for state in spec["states"]:
        sid = state["id"]
        if sid in states:
            add("duplicate-id", sid, f"state id '{sid}' is used more than once")
            continue
        states[sid] = state
    kinds = {sid: norm_kind(s.get("kind", sid)) for sid, s in states.items()}

    if required is None:
        required = spec.get("required_kinds") or DEFAULT_REQUIRED
    required = [norm_kind(k) for k in required]

    not_applicable = spec.get("not_applicable") or {}
    if not isinstance(not_applicable, dict):
        add("not-applicable", None, "'not_applicable' must map a state kind to a reason")
        not_applicable = {}
    na = {norm_kind(k): v for k, v in not_applicable.items()}

    # Required kinds present or declared not applicable with a reason.
    present = set(kinds.values())
    for kind in required:
        if kind in present:
            continue
        if kind in na:
            if blank(na[kind]):
                add("not-applicable", None, f"'{kind}' is declared not applicable without a reason")
            continue
        add("missing-state", None, f"no state of kind '{kind}' and no not_applicable reason for it")

    tools = spec.get("tools") or []
    side_effect_tools = [t for t in tools if t.get("side_effects") is True]
    if "awaiting_approval" in na and any(not t.get("auto_approve") for t in side_effect_tools):
        add("not-applicable", None,
            "'awaiting_approval' is declared not applicable but a side-effecting tool needs approval")
    if "tool_running" in na and tools:
        add("not-applicable", None, "'tool_running' is declared not applicable but the spec lists tools")

    # Start state.
    start = spec.get("start")
    if blank(start) or start not in states:
        add("start", None, f"start state '{start}' is missing or not a declared state")
        start = None

    # Per-state content checks.
    seen_visible: dict[str, tuple[str, str]] = {}
    seen_announce: dict[str, tuple[str, str]] = {}
    for sid, state in states.items():
        kind = kinds[sid]
        visible = state.get("visible")
        if blank(visible):
            add("visible", sid, "no visible text or indicator; say what the user sees in words")
        elif ANIMATION_ONLY.match(str(visible)):
            add("visible", sid, f"visible indicator '{visible}' is animation only; add text that names the state")
        else:
            key = re.sub(r"\W+", " ", str(visible).lower()).strip()
            other = seen_visible.get(key)
            if other and other[1] != kind:
                add("not-distinct", sid, f"looks the same as '{other[0]}' ({other[1]}); the user cannot tell them apart")
            seen_visible.setdefault(key, (sid, kind))

        announcement = state.get("announcement")
        live = norm(state.get("live", "polite"))
        if live not in LIVE_VALUES:
            add("live", sid, f"live setting '{state.get('live')}' is not polite, assertive or off")
        if kind in ANNOUNCED_KINDS:
            if blank(announcement) and live != "off":
                add("announcement", sid, "no accessible announcement for this state")
            if live == "off" and kind in FAILURE_KINDS + ("awaiting_approval",):
                add("live", sid, "live is off, so screen reader users never hear this state")
        if live == "assertive" and kind in ("streaming", "thinking", "tool_running", "done", "cancelled"):
            add("live", sid, "assertive interrupts the user; use polite for routine progress")
        if not blank(announcement):
            if TOKEN_ANNOUNCEMENT.search(str(announcement)):
                add("announcement", sid, "announcement reads the streamed text; announce the state change only")
            key = str(announcement).strip().lower()
            other = seen_announce.get(key)
            if other and other[1] != kind:
                add("not-distinct", sid, f"announced the same as '{other[0]}' ({other[1]})")
            seen_announce.setdefault(key, (sid, kind))

        # Transitions must be well formed and point at known states.
        for item in state.get("transitions") or []:
            if not isinstance(item, dict) or blank(item.get("to")):
                add("transition", sid, f"malformed transition {item!r}; use {{\"on\": ..., \"to\": ...}}")
            elif item["to"] not in states:
                add("transition", sid, f"transition to unknown state '{item['to']}'")
            elif blank(item.get("on")):
                add("transition", sid, f"transition to '{item['to']}' has no 'on' event")

    def targets(sid: str, words: set[str]) -> list[dict]:
        return [t for t in transitions_of(states[sid])
                if norm(t.get("on", "")) in words and t.get("to") in states]

    # Stop from thinking, streaming and tool running.
    for sid, kind in kinds.items():
        if kind not in STOP_FROM:
            continue
        if not action_names(states[sid]) & STOP_WORDS:
            add("stop", sid, "no stop or cancel action offered")
        stops = targets(sid, STOP_WORDS)
        to_cancelled = [t for t in stops if kinds.get(t["to"]) == "cancelled"]
        if not to_cancelled:
            add("stop", sid, "no stop transition to a cancelled state")
        elif not any(t.get("cancels_server") is True for t in to_cancelled):
            add("stop-server", sid,
                "stop is not marked cancels_server; closing the client stream leaves the server working")

    # Failures offer retry or say why not.
    for sid, kind in kinds.items():
        if kind not in FAILURE_KINDS:
            continue
        state = states[sid]
        has_retry = bool(action_names(state) & RETRY_WORDS) and bool(targets(sid, RETRY_WORDS))
        if not has_retry and blank(state.get("no_retry_reason")):
            add("retry", sid, "no retry path and no 'no_retry_reason' explaining why")
        if kind == "rate_limited" and state.get("retry_after") is not True:
            if not WHEN_WORDS.search(str(state.get("visible") or "")):
                add("rate-limit", sid, "does not tell the user when they can try again")

    # Tools.
    for index, tool in enumerate(tools):
        name = tool.get("name") or f"tool #{index + 1}"
        if "side_effects" not in tool or not isinstance(tool.get("side_effects"), bool):
            add("tool", None, f"tool '{name}' does not say whether it has side effects (true or false)")
            continue
        running = tool.get("running_state")
        if running is not None and (running not in states or kinds[running] != "tool_running"):
            add("tool", None, f"tool '{name}' running_state '{running}' is not a tool_running state")
        if not tool["side_effects"]:
            continue
        if tool.get("auto_approve") is True:
            policy = tool.get("authorization_policy")
            if not isinstance(policy, str) or blank(policy):
                add("approval", None, f"tool '{name}' auto-approves side effects without a scoped authorization_policy")
            if blank(tool.get("undo")):
                add("approval", None, f"tool '{name}' runs side effects without approval and has no undo")
            continue
        approval = tool.get("approval_state")
        if blank(approval) or approval not in states:
            add("approval", None, f"side-effecting tool '{name}' has no approval_state")
            continue
        if kinds[approval] != "awaiting_approval":
            add("approval", approval, f"approval_state for '{name}' is not of kind awaiting_approval")
        state = states[approval]
        actions = action_names(state)
        if not actions & APPROVE_WORDS or not targets(approval, APPROVE_WORDS):
            add("approval", approval, f"no approve action with a transition for '{name}'")
        if not actions & DENY_WORDS or not targets(approval, DENY_WORDS):
            add("deny", approval, f"no deny action with a transition for '{name}'")
        for t in targets(approval, DENY_WORDS):
            if kinds.get(t["to"]) == "tool_running" and (running is None or t["to"] == running):
                add("deny", approval, f"deny leads to '{t['to']}', which runs the tool anyway")
        shows = {norm(x) for x in state.get("shows") or [] if isinstance(x, str)}
        if "arguments" not in shows:
            add("approval", approval, f"approval for '{name}' does not show the arguments being approved")
        if tool.get("background") is True and state.get("inbox") is not True:
            add("inbox", approval,
                f"background tool '{name}' waits for approval with no inbox entry; the user may not be in the chat")

    # Graph: dead ends, traps, reachability.
    graph = {sid: [t["to"] for t in transitions_of(s) if t.get("to") in states] for sid, s in states.items()}
    for sid, outs in graph.items():
        if not outs:
            add("dead-end", sid, "no transitions out; the user is stuck here")
    resting = {sid for sid, kind in kinds.items() if kind in RESTING_KINDS}
    if start:
        resting.add(start)
    reverse: dict[str, list[str]] = {sid: [] for sid in states}
    for sid, outs in graph.items():
        for target in outs:
            reverse[target].append(sid)
    can_rest = set(resting)
    queue = deque(resting)
    while queue:
        node = queue.popleft()
        for prev in reverse[node]:
            if prev not in can_rest:
                can_rest.add(prev)
                queue.append(prev)
    for sid in states:
        if graph[sid] and sid not in can_rest:
            add("trap", sid, "no path back to a resting state (idle, done or cancelled)")
    if start:
        seen = {start}
        queue = deque([start])
        while queue:
            node = queue.popleft()
            for nxt in graph[node]:
                if nxt not in seen:
                    seen.add(nxt)
                    queue.append(nxt)
        for sid in states:
            if sid not in seen:
                add("unreachable", sid, f"not reachable from start state '{start}'")

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Check a chat UI states spec for missing states, stop and approval paths, "
        "retry paths, dead ends and unreachable states.")
    parser.add_argument("spec", help="path to the states spec JSON file")
    parser.add_argument("--require", help="comma-separated state kinds to require "
                        "(default: the spec's required_kinds, else the built-in list)")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    args = parser.parse_args(argv)

    path = Path(args.spec)
    try:
        spec = load_spec(path)
    except SpecError as exc:
        if args.json:
            print(json.dumps({"file": str(path), "ok": False, "error": str(exc)}))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 2
    required = [k for k in args.require.split(",") if k.strip()] if args.require else None
    findings = check_spec(spec, required)
    if args.json:
        print(json.dumps({"file": str(path), "ok": not findings, "findings": findings}, indent=2))
    elif findings:
        for f in findings:
            where = f" [{f['state']}]" if f["state"] else ""
            print(f"{path}: {f['rule']}{where}: {f['message']}")
        print(f"{len(findings)} finding(s)")
    else:
        print(f"{path}: ok, {len(spec['states'])} states checked")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
