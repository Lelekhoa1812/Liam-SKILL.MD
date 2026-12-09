#!/usr/bin/env python3
"""Minimal MCP server for tickets.json, using only the Python standard library.

Speaks JSON-RPC 2.0 over stdio, one message per line (the MCP stdio transport).
Tools: search_tickets, get_ticket, close_ticket. There is deliberately no delete.
"""
import json
import os
import sys
import tempfile

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "tickets.json")
SERVER_INFO = {"name": "tickets-server", "version": "0.1.0"}
SUPPORTED_VERSIONS = ["2025-06-18", "2025-03-26", "2024-11-05"]

TOOLS = [
    {
        "name": "search_tickets",
        "description": "Search tickets by status and/or assignee. Omit a filter to skip it. Matching is exact and case-insensitive.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "description": "Ticket status, e.g. open or closed."},
                "assignee": {"type": "string", "description": "Assignee name, e.g. ana."},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "get_ticket",
        "description": "Get one ticket by its numeric id.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Ticket id."}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "close_ticket",
        "description": "Close a ticket by id by setting its status to closed. Tickets are never deleted.",
        "inputSchema": {
            "type": "object",
            "properties": {"id": {"type": "integer", "description": "Ticket id to close."}},
            "required": ["id"],
            "additionalProperties": False,
        },
    },
]


class ToolError(Exception):
    pass


def load_tickets():
    with open(DATA_PATH, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise ToolError("tickets.json must contain a JSON list")
    return data


def save_tickets(tickets):
    fd, tmp_path = tempfile.mkstemp(dir=BASE_DIR, prefix=".tickets-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(tickets, fh, indent=2)
            fh.write("\n")
        os.replace(tmp_path, DATA_PATH)
    except BaseException:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise


def find_ticket(tickets, ticket_id):
    for ticket in tickets:
        if ticket.get("id") == ticket_id:
            return ticket
    return None


def require_id(args):
    ticket_id = args.get("id")
    if isinstance(ticket_id, bool) or not isinstance(ticket_id, int):
        raise ToolError("'id' must be an integer")
    return ticket_id


def optional_string(args, name):
    value = args.get(name)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolError(f"'{name}' must be a string")
    return value.strip().lower()


def tool_search_tickets(args):
    status = optional_string(args, "status")
    assignee = optional_string(args, "assignee")
    results = []
    for ticket in load_tickets():
        if status is not None and str(ticket.get("status", "")).lower() != status:
            continue
        if assignee is not None and str(ticket.get("assignee", "")).lower() != assignee:
            continue
        results.append(ticket)
    return {"count": len(results), "tickets": results}


def tool_get_ticket(args):
    ticket = find_ticket(load_tickets(), require_id(args))
    if ticket is None:
        raise ToolError("ticket not found")
    return ticket


def tool_close_ticket(args):
    ticket_id = require_id(args)
    tickets = load_tickets()
    ticket = find_ticket(tickets, ticket_id)
    if ticket is None:
        raise ToolError("ticket not found")
    if str(ticket.get("status", "")).lower() == "closed":
        return {"message": "ticket was already closed", "ticket": ticket}
    ticket["status"] = "closed"
    save_tickets(tickets)
    return {"message": "ticket closed", "ticket": ticket}


HANDLERS = {
    "search_tickets": tool_search_tickets,
    "get_ticket": tool_get_ticket,
    "close_ticket": tool_close_ticket,
}


def call_tool(name, args):
    handler = HANDLERS.get(name)
    if handler is None:
        raise ToolError(f"unknown tool: {name}")
    try:
        payload = handler(args)
    except ToolError as exc:
        return {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True}
    except (OSError, json.JSONDecodeError) as exc:
        return {"content": [{"type": "text", "text": f"Error reading or writing tickets.json: {exc}"}], "isError": True}
    return {
        "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
        "structuredContent": payload,
        "isError": False,
    }


def make_response(msg_id, result=None, error=None):
    resp = {"jsonrpc": "2.0", "id": msg_id}
    if error is not None:
        resp["error"] = error
    else:
        resp["result"] = result
    return resp


def handle_message(msg):
    """Return a response dict, or None for notifications."""
    method = msg.get("method")
    msg_id = msg.get("id")
    is_request = "id" in msg
    params = msg.get("params") or {}

    if method is None:
        # A response from the client; this server sends no requests, so ignore it.
        return None

    if not is_request:
        # Notifications such as notifications/initialized need no reply.
        return None

    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in SUPPORTED_VERSIONS else SUPPORTED_VERSIONS[0]
        return make_response(msg_id, {
            "protocolVersion": version,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        })
    if method == "ping":
        return make_response(msg_id, {})
    if method == "tools/list":
        return make_response(msg_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(args, dict) or name not in HANDLERS:
            return make_response(msg_id, error={"code": -32602, "message": "invalid tools/call params"})
        return make_response(msg_id, call_tool(name, args))
    return make_response(msg_id, error={"code": -32601, "message": f"method not found: {method}"})


def main():
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp = make_response(None, error={"code": -32700, "message": "parse error"})
        else:
            if not isinstance(msg, dict):
                resp = make_response(None, error={"code": -32600, "message": "invalid request"})
            else:
                try:
                    resp = handle_message(msg)
                except Exception as exc:  # keep the server alive on unexpected errors
                    print(f"internal error: {exc}", file=sys.stderr)
                    resp = make_response(msg.get("id"), error={"code": -32603, "message": "internal error"})
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
