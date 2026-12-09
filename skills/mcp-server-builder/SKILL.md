---
name: mcp-server-builder
description: Designs, builds and tests a Model Context Protocol (MCP) server that agents can use well and safely. Covers choosing stdio or Streamable HTTP, few task-shaped tools with JSON Schema inputs and structured output, protocol errors versus isError tool results, confirmation for destructive actions, labelling untrusted content, Origin and localhost rules, version negotiation, and a stdio smoke test. Use whenever the user asks to build, wrap, expose or test an MCP server, turn an API or CLI into MCP tools, fix a tools/list or tools/call that fails, make a client connect, or check a server with the MCP Inspector. Use this INSTEAD OF api-audit when the job is to write or fix the MCP server itself, not to audit an HTTP API design; and INSTEAD OF skill-authoring when the thing being written is an MCP server rather than an agent skill folder.
---

# MCP server builder

This skill produces an MCP server that an agent can start, discover and call without surprises, plus evidence that it works. An MCP server is code that the agent's client runs with the user's privileges, and the model reads its tool names and descriptions to decide what to do. Mistakes show up as a handshake that never completes, a context full of near-duplicate tools, or a destructive call the user never meant. The rules below prevent those, and each carries its reason.

## When to use

- Building a new MCP server that wraps an API, a database, a CLI or a local application.
- Adding, renaming or reshaping tools on an existing server.
- A client refuses to connect, or `tools/list` returns something it cannot read.
- Checking a server before release with the MCP Inspector or the smoke script.

## When not to use

- Auditing the design of an HTTP or OpenAPI contract. Use `api-audit`: it reviews an API, and this skill builds the MCP server.
- Writing an agent skill folder with `SKILL.md`. Use `skill-authoring`: it produces skills, and this skill produces a running server.
- A security review of existing server code for injection or secret leaks. Use `security-review`, then apply the MCP-specific items in [references/errors-and-security.md](references/errors-and-security.md).
- Only using an MCP server someone else built. Read that server's own documentation; nothing here applies.

## Workflow

1. Confirm the target. Find out which protocol revision the client speaks and whether the server runs locally or remotely. If the answer decides the design and the user has not said, ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat. Do not guess. Reason: the legacy `initialize` handshake (2025-11-25) and the stateless 2026-07-28 revision need different code.
2. Choose the transport with [references/transport-and-protocol.md](references/transport-and-protocol.md). Local and single-user means stdio. Remote or shared means Streamable HTTP, with its extra rules.
3. Design the tool set with [references/tool-design.md](references/tool-design.md). List the tasks a person would ask for, group endpoints by task, mark each tool read-only or write, and leave out irreversible operations. The worked example turns 20 REST endpoints into 4 tools.
4. Write each tool's name, description, `inputSchema` (required fields, enums, limits) and `outputSchema` when the result is data. Write the description for the model: what it does, when to use it instead of its neighbour, and what it changes.
5. Build errors and safety in with [references/errors-and-security.md](references/errors-and-security.md). Fixable failures become `isError: true` results. Destructive actions need an explicit confirmation step. Content from outside the trust boundary is labelled. Credentials never enter a result or a log.
6. Keep stdout for protocol messages only. Send every log line to stderr. Any other text on stdout breaks the handshake.
7. Test before you say it works:
   - Run the smoke script on the server command: `python3 scripts/mcp_smoke.py -- <your server command>`. Exit 0 means no findings; exit 1 lists them; exit 2 means the server did not start or the arguments were wrong.
   - Run the Inspector CLI on `tools/list` and one `tools/call`.
   - Write automated tests for the cases in [references/versioning-and-testing.md](references/versioning-and-testing.md).
8. Report the result. State the protocol revision you tested against, the exact commands, the exit codes, each finding in the script's own words, and anything you did not test (for example Streamable HTTP, or validation of the output against `outputSchema`). Do not call the server ready while a finding is open.

## Rules

- Stdout carries only protocol messages. Reason: one stray log line on stdout is a protocol violation that clients may treat as a broken connection.
- Return fixable failures as tool execution errors (`isError: true`) with text that says what to change. Reason: the spec says the model can correct its arguments from these, while protocol errors are rarely recoverable by the model (verified in the 2025-11-25 changelog).
- Expose a few task-shaped tools, not one per endpoint. Reason: each tool definition costs context on every turn, and near-identical tools make the model choose badly.
- Leave out irreversible operations unless the user asked for them. Reason: a tool that can delete will be used to delete, and the client's human-in-the-loop prompt is only a SHOULD.
- Put a confirmation argument on any destructive operation that the client must show to the user first, and never fill it yourself. Reason: a flag the model always sets protects nothing.
- Validate every input on the server, even though the schema exists. Reason: the schema is advice to the model; the server decides what it accepts (the spec says servers MUST validate).
- Never pass a client's token to an upstream API. Reason: the security best-practices page says servers MUST NOT accept tokens not issued for them, and passthrough bypasses the upstream's controls.
- For local HTTP, validate `Origin` (403 when invalid), bind to 127.0.0.1, and require authentication. Reason: without these, a web page in the user's browser can reach the server (DNS rebinding).
- Label content that came from outside the trust boundary, such as a web page or an uploaded file, and return metadata by default. Reason: text from outside can contain instructions aimed at the model.
- Run the smoke script only against a server command you trust. Reason: the script starts the command you give it with your privileges and sends it messages; it does not sandbox the command.

## Worked example

A ticketing API has 20 endpoints: list, create, read, update, delete, assign, close, reopen, comments (list, add, edit, delete), attachments (list, upload, download, delete), users (list, read) and teams (list, members). Exposing each one gives 20 tools, two of them destructive. The task-shaped design gives four:

- `search_tickets` (read-only): filters by status, team name and assignee name; resolves names to IDs internally.
- `get_ticket` (read-only): one ticket with optional comments and attachment metadata.
- `change_ticket` (write, reversible): an `operation` enum of create, update, assign, close, reopen.
- `manage_comments` (write): an `action` enum of add, edit, delete; delete requires `confirm: true` after the user has seen the comment.

Five endpoints are left out on purpose: deleting a ticket, uploading and downloading files, deleting an attachment, and listing team members. The full table and reasons are in [references/tool-design.md](references/tool-design.md).

## References

- [references/transport-and-protocol.md](references/transport-and-protocol.md): read when choosing stdio or Streamable HTTP, writing the handshake, or fixing a client that will not connect.
- [references/tool-design.md](references/tool-design.md): read when deciding which tools to expose, naming them, writing schemas and descriptions, or shaping results; contains the 20-to-4 worked example.
- [references/errors-and-security.md](references/errors-and-security.md): read when writing error handling, confirmation, untrusted-content labels, credential handling or a security checklist.
- [references/versioning-and-testing.md](references/versioning-and-testing.md): read when choosing a protocol revision, changing a published server, or setting up the Inspector and smoke tests.
- [references/sources.md](references/sources.md): read when you need the URL behind a rule, or want to check a version string or flag before you rely on it.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
