# Transport and protocol

Read this when you choose a transport, write the handshake, or debug a server that a client refuses to start. Sources are listed in [sources.md](sources.md).

## Choose the transport

| Situation | Transport | Why |
| --- | --- | --- |
| The server runs on the same machine as the agent and the user | stdio | The client launches it as a child process, so only that client can reach it. The spec says clients should support stdio whenever possible. |
| The server runs on another host, or many users share it | Streamable HTTP | One endpoint serves POST and GET. It is the transport designed for remote use. |
| You are not sure | stdio first | It has fewer moving parts: no ports, no Origin checks, no session IDs. Add HTTP when a second machine needs it. |

Do not expose a local server over HTTP just to make a demo easier. Local HTTP needs Origin validation, a loopback bind and authentication, all of which stdio avoids.

## stdio rules

- Read JSON-RPC from stdin and write it to stdout. Each message is one line and contains no embedded newline (verified: transports page).
- Write only valid MCP messages to stdout. A log line on stdout is a protocol violation, and most clients will fail the handshake or drop the connection. Send every log line to stderr instead. The spec allows stderr for informational, debug and error logging (verified).
- Do not treat stderr output as an error by itself; clients may capture, forward or ignore it (verified). Use it for logs, not as the error channel for tool results.
- Exit when stdin closes. The client closes stdin first, waits, then sends SIGTERM and finally SIGKILL (verified: lifecycle page). A server that ignores stdin EOF keeps running and the client has to kill it.
- Do not print a banner or a prompt. Anything before the first response breaks the handshake.

Repository example: `skills/advanced-browser/bridge/server.mjs` follows these rules. It writes `JSON.stringify(response)` plus a newline to stdout and logs to stderr with a `[advanced-browser]` prefix.

## Lifecycle (legacy handshake, revision 2025-11-25)

1. The client sends `initialize` with `protocolVersion`, `capabilities`, and `clientInfo`.
2. The server answers with the same `protocolVersion` if it supports it. Otherwise it answers with another version it supports, preferably its latest. The client should disconnect if it cannot support that version (verified).
3. The client sends the notification `notifications/initialized`. Until then, only ping and logging should flow (verified).
4. Normal operation: `tools/list`, `tools/call`, and notifications.
5. Shutdown: see the stdio rules above.

Declare only what you implement. For a tools-only server, the `initialize` result needs `"capabilities": {"tools": {}}` (add `"listChanged": true` only if you will emit `notifications/tools/list_changed`). Omitting the `tools` capability while exposing tools is a defect (verified: tools page says servers that support tools MUST declare it).

Minimal `initialize` result:

```json
{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-11-25","capabilities":{"tools":{}},"serverInfo":{"name":"ticket-tools","version":"0.1.0"}}}
```

If the client asks for a version you do not support, answer with a supported version (not an error) and name the versions you support. The versioning page says a server that supports only newer revisions SHOULD name the versions it supports in any error it returns to `initialize` (verified).

## Streamable HTTP rules

- One endpoint path accepts POST and GET (verified). Each client message is a new POST. Requests get either an SSE stream or a single JSON object, and the client must accept both (verified).
- Validate the `Origin` header on every connection. If it is present and invalid, respond 403 Forbidden (verified: transports page and changelog). This blocks DNS rebinding, where a web page uses your browser to reach a local server.
- When the server runs locally, bind to 127.0.0.1 and not 0.0.0.0 (verified: SHOULD).
- Require authentication for every connection (verified: SHOULD). For a local server, a shared secret or a restricted socket path is the minimum. Security practices page: local HTTP servers should require an authorization token or use a restricted IPC mechanism.
- Send the `MCP-Protocol-Version` header on every request after initialization. For a request with a missing version and no other way to identify it, assume `2025-03-26`. Return 400 for an unsupported version (verified).
- Session IDs are optional. If you issue `MCP-Session-Id`, make it cryptographically random, use visible ASCII only, and return 404 for an expired session so the client re-initializes (verified).

Minimal local binding in Node, for reference only:

```js
server.listen(port, "127.0.0.1");
```

Check the `Origin` header before handling the request body; a 403 is the correct response when it is present and not allowed.

## Logging

Log in the server to stderr, with a prefix, and never log secrets, tokens or full tool arguments that contain personal data. Logs are the only place for operator diagnostics on stdio. Clients also have a `logging` capability; use it only when you declared `"logging": {}`.

## When not to use this reference

- Designing what the tools do: read [tool-design.md](tool-design.md).
- Errors, confirmation and untrusted content: read [errors-and-security.md](errors-and-security.md).
- Versions and testing: read [versioning-and-testing.md](versioning-and-testing.md).
