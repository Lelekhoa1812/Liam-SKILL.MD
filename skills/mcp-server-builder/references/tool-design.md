# Tool design

Read this when you decide which tools a server exposes, name them, write their descriptions and schemas, or shape their results. The worked example turns a 20-endpoint REST API into four tools.

## Contents

- Principle: tasks, not endpoints
- Naming and descriptions
- Input schema
- Output: content and structured results
- Pagination
- Worked example: 20 endpoints to 4 tools
- Anti-patterns

## Principle: tasks, not endpoints

An agent picks tools from a list, and every tool definition costs context on every turn. A server that mirrors each REST endpoint makes the agent choose among near-duplicates, and it forces several calls for one task. Design each tool around a task the agent would name, such as "find the open tickets for this team" or "change a ticket's status".

Rules:

- Expose the smallest set of tools that covers the tasks. Group endpoints by the job they serve, not by resource. Keep a tool when an agent would call it on its own.
- Hide plumbing inside the server. If a tool needs an ID that the agent would have to look up first, resolve it inside the tool. Name-to-ID lookups are the usual case.
- Leave out destructive operations unless the user asked for them. Put them behind a separate, deliberately scoped server or leave them to a human. The reason: an agent that can delete can delete by mistake, and a tool is always available to it.
- Do not expose a tool whose output is untrusted content unless you label it (see [errors-and-security.md](errors-and-security.md)).

The spec's tools page is neutral on tool count. This is a design choice with a reason, not a protocol rule.

## Naming and descriptions

- Use a verb and a noun: `search_tickets`, `get_ticket`, `change_ticket`. Stick to letters, digits, `_`, `-` and `.`, with 1 to 128 characters. The spec makes these SHOULD rules (verified: tools page).
- Keep names unique within the server. Clients that join several servers may prefix names, so a generic name such as `search` collides easily (verified: spec note on uniqueness).
- Write the description for the model, not for a developer. Say what the tool does, when to use it instead of the nearest alternative, what it returns, and what it changes. The description is what makes the agent pick the right tool.
- Put the effect in the first sentence: "Read-only. Searches tickets..." or "Changes a ticket. Closing is reversible; deleting is not offered here."
- Say what a state or cursor means in the description, for example "Pass `next_cursor` back to fetch the next page. Cursors expire after 10 minutes."

Weak: `"description": "Ticket operations."`

Better: `"description": "Read-only. Returns one ticket with its status, assignee and comment count. Pass include: ["comments"] to get the comment bodies. Use search_tickets to find a ticket when you only know a keyword."`

## Input schema

- Declare `"type": "object"` at the top. The spec requires an object schema and the tools page recommends `"additionalProperties": false` for tools with no parameters (verified).
- List every required field in `required`. Each name in `required` must exist in `properties`. The smoke script checks this.
- Use `enum` for closed choices such as status values. The model then cannot invent a value.
- Give each property a `description` with an example and the units. The model reads these.
- Keep arguments flat. Nested objects are harder for the model to fill correctly.
- Set `minimum`, `maximum`, `maxLength` and `pattern` where the API has limits, so mistakes are caught before a call is made. Remember that the server still validates them (see the security rules).

Example fragment:

```json
{
  "type": "object",
  "properties": {
    "status": {"type": "string", "enum": ["open", "pending", "closed"], "description": "Ticket status to match."},
    "limit": {"type": "integer", "minimum": 1, "maximum": 50, "description": "Results per page. Default 20."},
    "cursor": {"type": "string", "description": "Opaque value from the previous page's next_cursor. Omit for the first page."}
  },
  "additionalProperties": false
}
```

Unknown property names: `additionalProperties: false` tells the model and the client that extra keys are not allowed. Your server must still reject them, because a schema is advice, not enforcement.

## Output: content and structured results

- A text block is the minimum. The tools page allows text, images, audio, resource links and embedded resources (verified).
- For data, return `structuredContent` as a JSON object and declare an `outputSchema`. The spec requires servers to return results that conform to the declared output schema, and says clients should validate against it (verified).
- When you return `structuredContent`, also return the same JSON as a text block. The spec says this SHOULD hold for backwards compatibility (verified). Clients that ignore structured output still see the data.
- Keep output small. Return identifiers and the fields the next step needs, not whole records. Include a short summary sentence first so the model knows what it got.
- Return a clear empty result. "No tickets match status=open in team Billing" is better than an empty array with no explanation.

## Pagination

- Return a page with `next_cursor` (or the spec's `nextCursor` on list responses from `tools/list`). Omit it on the last page. A missing cursor means the end (verified: pagination page).
- Treat the cursor as opaque on the server side too. Encode the position in it, do not expose the database offset. Clients must not parse cursors (verified).
- Choose page size on the server, cap it, and state the cap in the description.
- Return JSON-RPC error -32602 for a malformed cursor. The pagination page says invalid cursors SHOULD use -32602 (verified).
- For a cursor that has expired, return a tool execution error (`isError: true`) that says so, so the model can start again from the first page. The spec does not state this for cursors. It says so for expired state handles, on the 2026-07-28 tools page (verified), and this skill applies the same rule to cursors (our convention, not a spec rule).

## Worked example: 20 endpoints to 4 tools

This example is hypothetical. It describes a ticketing REST API with 20 endpoints, and shows how to fold them into four task-shaped tools. The REST paths are invented for the example. The reasoning is the lesson.

The API:

| # | Method and path | Purpose |
| --- | --- | --- |
| 1 | GET /tickets | List tickets with filters |
| 2 | POST /tickets | Create a ticket |
| 3 | GET /tickets/{id} | Read one ticket |
| 4 | PATCH /tickets/{id} | Update fields |
| 5 | DELETE /tickets/{id} | Delete a ticket |
| 6 | POST /tickets/{id}/assignment | Assign to a user |
| 7 | POST /tickets/{id}/close | Close |
| 8 | POST /tickets/{id}/reopen | Reopen |
| 9 | GET /tickets/{id}/comments | List comments |
| 10 | POST /tickets/{id}/comments | Add a comment |
| 11 | PATCH /comments/{id} | Edit a comment |
| 12 | DELETE /comments/{id} | Delete a comment |
| 13 | GET /tickets/{id}/attachments | List attachment metadata |
| 14 | POST /tickets/{id}/attachments | Upload a file |
| 15 | GET /attachments/{id}/content | Download file bytes |
| 16 | DELETE /attachments/{id} | Delete an attachment |
| 17 | GET /users | List or search users |
| 18 | GET /users/{id} | Read one user |
| 19 | GET /teams | List teams |
| 20 | GET /teams/{id}/members | List team members |

The four tools:

| Tool | Kind | Endpoints folded in | Notes |
| --- | --- | --- | --- |
| `search_tickets` | read-only | 1, 17, 19 | Filters by status, team name and assignee name. The server resolves names to IDs with 17 and 19. Returns one page and `next_cursor`. |
| `get_ticket` | read-only | 3, 9, 13, 18 | One call returns the ticket, the assignee's display name (18), and optionally comments (9) and attachment metadata (13) through `include` values. |
| `change_ticket` | write, reversible | 2, 4, 6, 7, 8 | One tool with an `operation` enum: `create`, `update`, `assign`, `close`, `reopen`. Each operation requires only its own fields. |
| `manage_comments` | write; edit and delete need confirmation | 10, 11, 12 | An `action` enum: `add`, `edit`, `delete`. Delete requires the caller to pass `confirm: true` after showing the comment to the user. |

Not exposed, with the reason for each:

- 5, DELETE a ticket: irreversible and not needed for the tasks; leave it to a human admin path.
- 14 and 15, file upload and download: an upload needs a local path that the model should not choose freely, and downloaded bytes are untrusted content entering the context. Expose attachment names and sizes through `get_ticket` instead.
- 16, DELETE an attachment: irreversible, and the same reason as 5.
- 20, list team members: no task needs it; the names it would return come through 17 and 19 inside `search_tickets`.

Result: 15 endpoints are reachable through the four tools; 5 are deliberately absent. Endpoints 17, 18, 19 are used inside tools and are not exposed directly.

Sketch of the `change_ticket` schema, showing the enum-driven shape:

```json
{
  "name": "change_ticket",
  "description": "Changes one ticket. Reversible operations only: create, update fields, assign, close, reopen. To delete a ticket, ask a person; this tool cannot delete.",
  "inputSchema": {
    "type": "object",
    "properties": {
      "operation": {"type": "string", "enum": ["create", "update", "assign", "close", "reopen"]},
      "ticket_id": {"type": "string", "description": "Required for every operation except create."},
      "title": {"type": "string", "maxLength": 200, "description": "Required for create. Optional for update."},
      "assignee": {"type": "string", "description": "User display name or email, for assign."},
      "status": {"type": "string", "enum": ["open", "pending", "closed"], "description": "For update only."}
    },
    "required": ["operation"],
    "additionalProperties": false
  }
}
```

The description states the scope limit, so the model does not guess that delete exists. The schema says `ticket_id` is required for everything except create; the server checks that rule too, because a schema cannot express every conditional.

Why this shape: the agent calls `search_tickets`, then `get_ticket`, then `change_ticket`, which is three calls for the common flow. Twenty one-to-one tools would need the agent to pick among near-identical names and to resolve every name to an ID itself.

## Anti-patterns

- One tool per endpoint, with names copied from the REST routes. The agent has to learn the API instead of the task.
- A catch-all `call_api(method, path, body)` tool. It bypasses every schema and makes confirmation and audit impossible.
- Free-text parameters for values that have a fixed set. Use `enum`.
- Returning raw API JSON with dozens of fields. Return the fields the next step needs.
- Hidden side effects in a read tool. A `get_` tool must not change state; put the change in a write tool with a name that says so.

## When not to use this reference

- The transport or handshake is failing: read [transport-and-protocol.md](transport-and-protocol.md).
- You need the rules for errors and confirmations: read [errors-and-security.md](errors-and-security.md).
