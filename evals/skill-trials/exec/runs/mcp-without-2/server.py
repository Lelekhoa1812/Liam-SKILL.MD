#!/usr/bin/env python3
"""Minimal MCP server (stdio, newline-delimited JSON-RPC 2.0) for tickets.json.

Tools: search_tickets, get_ticket, close_ticket. No delete operation exists.
Standard library only.
"""
import json
import os
import sys
import tempfile

SERVER_INFO = {"name": "tickets-server", "version": "1.0.0"}
PROTOCOL_VERSIONS = ["2025-06-18", "2025-03-26", "2024-11-05"]
DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tickets.json")

TOOLS = [
    {
        "name": "search_tickets",
        "description": "Search tickets by status and/or assignee. Omit a filter to not apply it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Ticket status, e.g. open or closed"},
                "assignee": {"type": "string", "description": "Assignee name, e.g. ana"},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_ticket",
        "description": "Get one ticket by its numeric id.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Ticket id"}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "close_ticket",
        "description": "Close one ticket by its numeric id by setting its status to closed.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Ticket id"}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
]


def load_tickets():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_tickets(tickets):
    # Write atomically so a crash cannot leave a half-written file.
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(DATA_PATH), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(tickets, f, indent=2)
        f.write("\n")
    os.replace(tmp, DATA_PATH)


def find_ticket(tickets, ticket_id):
    for t in tickets:
        if t.get("id") == ticket_id:
            return t
    return None


def text_result(payload, is_error=False):
    result = {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}
    if is_error:
        result["isError"] = True
    return result


def tool_search_tickets(args):
    status = args.get("status")
    assignee = args.get("assignee")
    matches = []
    for t in load_tickets():
        if status is not None and str(t.get("status", "")).lower() != str(status).lower():
            continue
        if assignee is not None and str(t.get("assignee", "")).lower() != str(assignee).lower():
            continue
        matches.append(t)
    return text_result({"count": len(matches), "tickets": matches})


def tool_get_ticket(args):
    ticket = find_ticket(load_tickets(), args.get("id"))
    if ticket is None:
        return text_result({"error": f"ticket {args.get('id')} not found"}, is_error=True)
    return text_result(ticket)


def tool_close_ticket(args):
    tickets = load_tickets()
    ticket = find_ticket(tickets, args.get("id"))
    if ticket is None:
        return text_result({"error": f"ticket {args.get('id')} not found"}, is_error=True)
    ticket["status"] = "closed"
    save_tickets(tickets)
    return text_result({"closed": ticket})


HANDLERS = {
    "search_tickets": tool_search_tickets,
    "get_ticket": tool_get_ticket,
    "close_ticket": tool_close_ticket,
}


def handle_request(msg):
    method = msg.get("method")
    params = msg.get("params") or {}

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        name = params.get("name")
        handler = HANDLERS.get(name)
        if handler is None:
            raise ValueError(f"unknown tool: {name}")
        try:
            return handler(params.get("arguments") or {})
        except (OSError, json.JSONDecodeError) as exc:
            return text_result({"error": f"ticket store error: {exc}"}, is_error=True)
    raise LookupError(f"method not found: {method}")


def send(obj):
    sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}})
            continue

        msg_id = msg.get("id")
        # Notifications have no id and get no response.
        if msg_id is None and "method" in msg:
            continue
        try:
            result = handle_request(msg)
            send({"jsonrpc": "2.0", "id": msg_id, "result": result})
        except LookupError as exc:
            code = -32601 if "method not found" in str(exc) else -32602
            send({"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": str(exc)}})
        except ValueError as exc:
            send({"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32602, "message": str(exc)}})
        except Exception as exc:  # keep the server alive
            send({"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32603, "message": str(exc)}})


if __name__ == "__main__":
    main()
