#!/usr/bin/env python3
"""Minimal MCP server for tickets.json, stdlib only, over stdio (newline-delimited JSON-RPC 2.0).

Tools: search_tickets (filter by status and/or assignee), get_ticket (by id),
close_ticket (sets status to "closed"). There is deliberately no delete tool.
"""
import json
import os
import sys
import threading

SERVER_INFO = {"name": "tickets-server", "version": "1.0.0"}
SUPPORTED_PROTOCOLS = ["2025-06-18", "2025-03-26", "2024-11-05"]
DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tickets.json")
_lock = threading.Lock()


def load_tickets():
    with open(DATA_PATH, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ValueError("tickets.json must contain a JSON list")
    return data


def save_tickets(tickets):
    tmp_path = DATA_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(tickets, fh, indent=2)
        fh.write("\n")
    os.replace(tmp_path, DATA_PATH)


def find_ticket(tickets, ticket_id):
    for t in tickets:
        if t.get("id") == ticket_id:
            return t
    return None


TOOLS = [
    {
        "name": "search_tickets",
        "description": "Search tickets by status and/or assignee. With no filters, returns all tickets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Ticket status to match, for example open or closed."},
                "assignee": {"type": "string", "description": "Assignee name to match."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_ticket",
        "description": "Get one ticket by its id.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Ticket id."}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "close_ticket",
        "description": "Close a ticket by its id by setting its status to closed. Closing an already closed ticket is a no-op.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Ticket id to close."}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
]


def text_result(payload, is_error=False):
    text = payload if isinstance(payload, str) else json.dumps(payload, indent=2)
    result = {"content": [{"type": "text", "text": text}]}
    if is_error:
        result["isError"] = True
    return result


def tool_search_tickets(args):
    status = args.get("status")
    assignee = args.get("assignee")
    with _lock:
        tickets = load_tickets()
    matches = [
        t for t in tickets
        if (status is None or str(t.get("status", "")).lower() == str(status).lower())
        and (assignee is None or str(t.get("assignee", "")).lower() == str(assignee).lower())
    ]
    return text_result({"count": len(matches), "tickets": matches})


def tool_get_ticket(args):
    ticket_id = args.get("id")
    with _lock:
        tickets = load_tickets()
    ticket = find_ticket(tickets, ticket_id)
    if ticket is None:
        return text_result(f"No ticket with id {ticket_id}.", is_error=True)
    return text_result(ticket)


def tool_close_ticket(args):
    ticket_id = args.get("id")
    with _lock:
        tickets = load_tickets()
        ticket = find_ticket(tickets, ticket_id)
        if ticket is None:
            return text_result(f"No ticket with id {ticket_id}.", is_error=True)
        if str(ticket.get("status", "")).lower() != "closed":
            ticket["status"] = "closed"
            save_tickets(tickets)
    return text_result({"closed": True, "ticket": ticket})


HANDLERS = {
    "search_tickets": tool_search_tickets,
    "get_ticket": tool_get_ticket,
    "close_ticket": tool_close_ticket,
}


def handle_call_tool(params):
    name = params.get("name")
    args = params.get("arguments") or {}
    if name not in HANDLERS:
        return text_result(f"Unknown tool: {name}", is_error=True)
    try:
        if name in ("get_ticket", "close_ticket") and not isinstance(args.get("id"), int):
            return text_result("Argument 'id' must be an integer.", is_error=True)
        return HANDLERS[name](args)
    except (OSError, ValueError) as exc:
        return text_result(f"Ticket store error: {exc}", is_error=True)


def handle_request(method, params):
    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        return {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        return handle_call_tool(params)
    raise LookupError(method)


def send(message):
    sys.stdout.write(json.dumps(message, separators=(",", ":")) + "\n")
    sys.stdout.flush()


def main():
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        if not isinstance(msg, dict):
            continue
        method = msg.get("method")
        msg_id = msg.get("id")
        if method is None:
            continue  # a response from the client, nothing to do
        if msg_id is None:
            continue  # notification such as notifications/initialized: no reply
        try:
            result = handle_request(method, msg.get("params") or {})
            send({"jsonrpc": "2.0", "id": msg_id, "result": result})
        except LookupError:
            send({"jsonrpc": "2.0", "id": msg_id,
                  "error": {"code": -32601, "message": f"Method not found: {method}"}})
        except Exception as exc:  # keep the server alive on unexpected errors
            send({"jsonrpc": "2.0", "id": msg_id,
                  "error": {"code": -32603, "message": f"Internal error: {exc}"}})


if __name__ == "__main__":
    main()
