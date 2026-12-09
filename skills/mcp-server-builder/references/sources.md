# Sources

Every factual claim in the skill traces to one of these. Research date: 2026-12-09. Re-check the pages before you rely on a claim for a new release, because the specification moves.

## Protocol version strings

| Version string | Where it appears | Notes |
| --- | --- | --- |
| `2024-11-05` | Lifecycle error example; transports backward compatibility (old HTTP+SSE transport) | Legacy handshake revision. |
| `2025-03-26` | Transports: the fallback version when `MCP-Protocol-Version` is absent | Legacy handshake revision. |
| `2025-06-18` | Changelog: "the previous revision" before 2025-11-25 | Legacy handshake revision. The advanced-browser bridge negotiates it. |
| `2025-11-25` | Current legacy spec pages used here; the changelog compares to 2025-06-18 | Still uses the `initialize` handshake. The script sends this. |
| `2026-07-28` | "latest" spec pages; per-request `_meta`, `server/discover`, `UnsupportedProtocolVersionError` (code -32022) | Stateless modern revision. |

Release dates: the pages fetched did not print a release date for any revision. The version strings are the dates the specification uses. UNVERIFIED: any calendar release date beyond the strings. Check with the specification changelog before you quote one.

## Pages and what each supported

| URL | Supported |
| --- | --- |
| https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle | `initialize` request and result fields (`protocolVersion`, `capabilities`, `clientInfo`, `serverInfo`, `instructions`); the server must answer with the requested version or another it supports; the client should disconnect if it cannot support the server's version; `notifications/initialized` must follow the result; only ping and logging before initialization; stdio shutdown order (close stdin, wait, SIGTERM, then SIGKILL); timeouts should be set for every request. |
| https://modelcontextprotocol.io/specification/2025-11-25/basic/transports | stdio: newline-delimited, no embedded newlines, server must not write non-MCP text to stdout, may write UTF-8 to stderr for logging; Streamable HTTP: single MCP endpoint for POST and GET, servers must validate `Origin` (and respond 403 when it is invalid, per the changelog), should bind to 127.0.0.1 when local, should authenticate; `MCP-Protocol-Version` header; `MCP-Session-Id` and HTTP 404 handling. |
| https://modelcontextprotocol.io/specification/2025-11-25/server/tools | `tools` capability; `tools/list` with cursor; `tools/call`; tool fields (`name`, `title`, `description`, `inputSchema`, `outputSchema`, `annotations`); inputSchema must be an object, and `{"type":"object","additionalProperties":false}` is the recommended no-parameter form; tool name SHOULD rule (1 to 128 characters, A-Z a-z 0-9 _ - .); `isError` tool execution errors versus JSON-RPC protocol errors; `structuredContent` plus a serialized text block SHOULD; servers MUST return structured results that conform to `outputSchema`; servers MUST validate inputs, control access, rate-limit and sanitize outputs; clients SHOULD confirm sensitive operations. |
| https://modelcontextprotocol.io/specification/2025-11-25/server/utilities/pagination | Opaque cursors; page size chosen by the server; `nextCursor` absent means the end; clients must not parse cursors; invalid cursors SHOULD return -32602. |
| https://modelcontextprotocol.io/specification/2025-11-25/changelog | stdio servers may use stderr for all logging; input validation errors should be Tool Execution Errors, not Protocol Errors (SEP-1303); tool naming guidance (SEP-986); Origin invalid returns 403. |
| https://modelcontextprotocol.io/specification/latest/basic/lifecycle | Returned the 2026-07-28 "Versioning and Compatibility" page: no negotiation handshake; every request carries its version in `_meta`; unsupported version returns `UnsupportedProtocolVersionError` (-32022) with a `supported` list; servers MUST implement `server/discover`; dual-era compatibility matrix; a legacy-only server SHOULD name its supported versions in an `initialize` error. |
| https://modelcontextprotocol.io/specification/latest/basic/transports | 2026-07-28 binding overview: stdio is newline-delimited messages over the standard streams; Streamable HTTP mirrors metadata into headers; custom transports SHOULD reuse stdio framing over a byte stream. |
| https://modelcontextprotocol.io/specification/latest/server/tools | 2026-07-28 tool rules: list order SHOULD be deterministic; `tools/list` MAY vary by the authorization presented but not by connection state; `x-mcp-header` annotation (warn against sensitive values); annotations are untrusted unless from a trusted server; state handles (explicit IDs in arguments, expiry errors as execution errors); human in the loop with ability to deny SHOULD. |
| https://modelcontextprotocol.io/specification/latest/basic/security_best_practices | Token passthrough: servers MUST NOT accept tokens not issued for the MCP server; confused deputy and per-client consent for proxies; SSRF (clients SHOULD block private ranges); state handle hijacking: MUST NOT treat a handle as authentication, SHOULD bind handles to the verified user; local server compromise: stdio limits access to the client, HTTP transports should require a token or a restricted IPC path; scope minimization. |
| https://modelcontextprotocol.io/docs/tools/inspector | `npx @modelcontextprotocol/inspector --cli <server command> --method tools/list`; `--method tools/call --tool-name NAME --tool-arg key=value --format json`; web client is the default; Node 22.23.4+, 24.22.1+ or 26.12.1+ required. Fetched through the docs index that now shows the 2026-07-28 docs. |
| https://www.jsonrpc.org/specification | Error codes -32700 (parse), -32600 (invalid request), -32601 (method not found), -32602 (invalid params), -32603 (internal), -32000 to -32099 reserved for server errors; a notification has no `id` and must not be answered. |

## Repository examples

- `skills/advanced-browser/bridge/server.mjs` in this repository: a stdio MCP server with no dependencies that writes only protocol messages to stdout and logs to stderr; it is a dual-era server: legacy `initialize` at `2025-11-25`, `2025-06-18`, `2025-03-26` and `2024-11-05`, and stateless `2026-07-28` with `server/discover`; it labels web-page content with a notice that it is untrusted. The smoke script passed against it on 2026-12-09 with 21 tools and exit code 0 (no browser was attached).

## Not verified in this research

- The stdio page of the 2026-07-28 revision was not fetched directly. Only its overview was read.
- No official Inspector flag beyond those listed above was checked. Run `npx @modelcontextprotocol/inspector --help` before you rely on any other flag.
- Security guidance was read at the level of the pages listed; no external audit was done.
