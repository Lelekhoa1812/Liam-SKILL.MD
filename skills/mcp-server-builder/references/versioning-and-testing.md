# Versioning and testing

Read this when you decide which protocol revision to speak, change a published server without breaking its users, or test a server before you ship it. Sources are listed in [sources.md](sources.md).

## Contents

- Which protocol revision to speak
- Changing a published server
- Testing with the MCP Inspector
- Testing with the scripted smoke test
- Test cases a server should pass
- Reporting results

## Which protocol revision to speak

Revisions seen in the spec pages (verified: see the version table in [sources.md](sources.md)):

| Revision | Handshake | Notes |
| --- | --- | --- |
| 2024-11-05 | `initialize` | Old HTTP+SSE transport; still referenced for compatibility. |
| 2025-03-26 | `initialize` | Fallback version for a request without `MCP-Protocol-Version`. |
| 2025-06-18 | `initialize` | Previous legacy revision. |
| 2025-11-25 | `initialize` | Current legacy handshake. The smoke script sends this. |
| 2026-07-28 | Per-request `_meta`; `server/discover` | Stateless modern revision, latest in the spec at research time. |

For a worked dual-era server, read `skills/advanced-browser/bridge/server.mjs` in this repository (`handleRpc`) and its tests in `evals/advanced-browser/bridge.test.mjs`: it answers `server/discover` with `supportedVersions`, `ttlMs`, `cacheScope` and server info under `_meta`, adds `resultType` to modern results, returns `-32022` for an unserved modern revision, and keeps the legacy handshake unchanged.

Advice for a new server (a judgement, not a spec rule):

- Implement the `initialize` handshake at 2025-11-25 now. Clients that speak it can reach the server, and it is the version the smoke script checks.
- Read the 2026-07-28 versioning page before you commit to a design. Under that revision, a server must implement `server/discover`, and a request with an unsupported version gets `UnsupportedProtocolVersionError` (code -32022) with a list of supported versions (verified).
- If you support both eras, you are a dual-era server. The versioning page says a dual-era server may serve both eras on the same endpoint (verified). That costs more code, so do it only when your clients need both.
- A server that supports only the modern revisions should name the versions it supports in any `initialize` error, because legacy clients have no way to recover otherwise (verified).

## Changing a published server

Clients cache tool lists and prompts, and models learn tool names. A change that breaks a caller is breaking even when the code compiles.

Treat these as breaking:

- Renaming a tool or removing one.
- Making a new input property required, or removing an enum value.
- Changing the meaning of a result field, or removing one.
- Turning a read-only tool into one that writes.

Treat these as compatible:

- Adding an optional input property, with a default that keeps the old behaviour.
- Adding a result field. Clients should ignore fields they do not know.
- Adding a tool. Announce it with `notifications/tools/list_changed` when the server declared `listChanged` (verified: tools page).
- Improving a description, provided the tool's purpose does not change.

Practical steps (our convention):

1. Ship the change as a new tool name when it is breaking, and keep the old tool for one release with a description that points to the new one.
2. Announce list changes with `notifications/tools/list_changed` if you declared `listChanged`. Without it, clients may keep a stale list.
3. Record the change in the server's changelog with the tool names affected.
4. Keep `serverInfo.version` in step with the release. The field is a string the spec requires (verified).

## Testing with the MCP Inspector

The MCP Inspector is the reference developer tool (verified: docs page). Run it in three ways:

- Web client, the default: `npx @modelcontextprotocol/inspector node path/to/server.js`. It prints a URL with a per-launch token and opens the browser. Set `MCP_AUTO_OPEN_ENABLED=false` to stop the browser opening.
- CLI, scriptable: `npx @modelcontextprotocol/inspector --cli node path/to/server.js --method tools/list`.
- CLI call: `npx @modelcontextprotocol/inspector --cli node path/to/server.js --method tools/call --tool-name search_tickets --tool-arg status=open --format json`.

The docs state that the Inspector needs Node.js 22.23.4+, 24.22.1+ or 26.12.1+ (verified). Run `npx @modelcontextprotocol/inspector --help` before you rely on any flag that is not in this list; the flags above are the ones the docs page shows.

Warnings from the Inspector docs (verified): the Inspector stores OAuth tokens and stdio `env:` values in the OS keychain when one exists, and otherwise in `~/.mcp-inspector/secrets.json`, unencrypted unless you supply a key. Do not test with production credentials on a machine without a keychain.

Use the Inspector for: looking at the exact JSON the client sees, trying odd arguments by hand, and checking that the descriptions read well to a person. Use the smoke script for: repeatable checks you can run in CI.

## Testing with the scripted smoke test

`scripts/mcp_smoke.py` in this skill performs the handshake, lists every tool with pagination, checks each tool definition, optionally calls one tool, and closes the server. It needs only Python 3.8 or later.

```bash
python3 scripts/mcp_smoke.py -- node path/to/server.mjs
python3 scripts/mcp_smoke.py --timeout 5 --json -- python3 path/to/server.py
python3 scripts/mcp_smoke.py --call search_tickets --args '{"status":"open"}' -- node path/to/server.mjs
python3 scripts/mcp_smoke.py --help
```

Options: `--timeout S` (seconds per response and for shutdown, default 10); `--call NAME` with `--args JSON` (one call after listing); `--json` (one JSON object); `--show-stderr` (includes the server's last stderr lines, which may contain secrets, so use it only in a private terminal).

Exit codes: 0 no findings, 1 one or more findings, 2 usage error or launch failure.

What it checks, and where each check comes from:

| Check | Source |
| --- | --- |
| Handshake sends `protocolVersion`; the server's version is one the script knows | Lifecycle page |
| Server declares the `tools` capability before tools are listed | Tools page |
| `serverInfo` has a non-empty name and a string version | Lifecycle page |
| `notifications/initialized` is sent after the result | Lifecycle page |
| Pagination follows `nextCursor` and detects loops (capped at 100 pages) | Pagination page |
| Non-JSON or non-UTF-8 stdout line is a protocol violation | Transports page (stdio) |
| Tool name matches the spec's SHOULD pattern (1 to 128 characters) | Tools page |
| Tool has a description (the spec makes it optional; the script requires it) | Script convention |
| `inputSchema.type` is `"object"`, `properties` and `required` are shaped correctly, each required name is declared | Tools page; script checks shape only |
| `outputSchema`, when present, is an object | Tools page |
| `tools/call` returns a `content` array; `isError` is a boolean; `isError: true` is reported, not counted as a finding | Tools page |
| Server stdin closed, then the process ends (SIGTERM, then SIGKILL if needed) | Lifecycle page |

Limits: the script checks the shape of the schema, not every JSON Schema rule. Run a full JSON Schema validator for that. It does not check output against `outputSchema` and does not test the server's behaviour beyond one call. It does not test Streamable HTTP; for HTTP, use the Inspector or your own client.

## Test cases a server should pass

Write these as automated tests for your server:

1. Handshake: `initialize` returns the version you support and a `tools` capability.
2. Each tool: a valid call succeeds; a call with a missing required field returns `isError: true` with a text that names the field.
3. Unknown tool name returns a protocol error, not a success.
4. A destructive tool refuses to run without its confirmation argument, and does nothing.
5. Stdout carries only protocol messages even when the server logs (run the server with a log call and check stdout).
6. Pagination: a list with more items than one page returns `nextCursor`, and following it returns the rest without repeats.
7. A timeout or an unreachable upstream returns a tool execution error, not a hang or a crash.
8. Untrusted content is labelled in the result.
9. The server exits cleanly when stdin closes.

## Reporting results

When you report the test outcome to the user, state the revision tested, the commands run, the exit codes, and any finding text verbatim. Say which checks you did not run (for example, Streamable HTTP or output schema validation) so nobody assumes they passed.

## When not to use this reference

- Choosing a transport or handshake design: read [transport-and-protocol.md](transport-and-protocol.md).
- Tool naming and schemas: read [tool-design.md](tool-design.md).
- Error and security rules: read [errors-and-security.md](errors-and-security.md).
