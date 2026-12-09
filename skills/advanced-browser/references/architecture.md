# Architecture

Read this before changing the extension, the bridge or the protocol.

```text
agent (MCP client)
   | MCP over stdio
bridge/server.mjs         MCP server; owns a private socket; answers robots checks itself
   | newline-delimited JSON over a Unix socket (0600) or named pipe, token in the first message
bridge/host.mjs           native messaging host, started by Chrome
   | Chrome native messaging (4-byte length + JSON), pinned to the extension ID
extension/service-worker  the policy gate and all browser calls
   | chrome.debugger (DevTools Protocol), chrome.tabs, chrome.downloads
the person's Chrome
```

## Why this shape

- **An extension, not a debugging port.** Chrome 136 and later ignore `--remote-debugging-port` on the default profile, so the person's signed-in session cannot be reached that way. An extension can attach to a tab with `chrome.debugger`.
- **Native messaging, not a localhost server.** Chrome starts the host, so no port is open for a web page to reach (including through DNS rebinding). `allowed_origins` limits it to this extension.
- **A socket between host and server.** Owner-only permissions keep other local users out, and a token in the first message keeps stray processes out.
- **The service worker is the only policy point.** The bridge is plumbing and can be replaced; the rules live in `extension/lib/` and are tested.
- **No content script.** Reads go through the accessibility tree over the debugger, so no script runs in the page and the extension needs no host permissions.

## MCP revisions

The bridge is a dual-era MCP server. A legacy client opens with `initialize` and gets `2025-11-25`, `2025-06-18`, `2025-03-26` or `2024-11-05` (an unknown or modern version asked for there is offered `2025-11-25`). A `2026-07-28` client needs no handshake: it names the revision in `params._meta["io.modelcontextprotocol/protocolVersion"]` on every request, every result then carries `resultType: "complete"`, and `tools/list` adds `ttlMs` and `cacheScope: "private"`. `server/discover` lists both eras. A modern request naming a revision the bridge does not serve gets error `-32022` with `data.supported` and `data.requested`, so a dual-era client picks a listed revision instead of guessing. `ping` is still answered in both eras although `2026-07-28` removed it. The spec does not say what to do with a request whose `_meta` has no version key; the bridge serves it with legacy semantics, as before.

## Protocol between bridge and extension

Every request is versioned and has an id:

```json
{"v":1,"id":"r_1a2b","tool":"browser_click","args":{"tabId":412,"snapshotId":"s_7f3a","ref":"e42"}}
```

Success and failure:

```json
{"v":1,"id":"r_1a2b","ok":true,"result":{"clicked":true,"url":"https://shop.example/cart"}}
{"v":1,"id":"r_1a2b","ok":false,"error":{"code":"STALE_REF","message":"that snapshot is no longer current; call browser_snapshot again"}}
{"v":1,"id":"r_1a2c","ok":false,"error":{"code":"CONFIRMATION_REQUIRED","confirmId":"c_91","origin":"https://shop.example","summary":"click \"Place order\""}}
```

Page text is returned as `{"trust":"untrusted_page_content","content":"..."}` and the bridge adds a notice ahead of it. Chrome limits a host's message to the browser to 1 MiB, so results stay under 900 KiB and the bridge writes screenshots to a file instead of returning bytes.

## Snapshots and refs

A snapshot walks the accessibility tree and keeps interactive and labelled nodes, one line each: `- button "Place order" [ref=e42]`. Refs are numbered per snapshot and stored with the node's role and name. Before acting, the extension asks Chrome for that node again and compares role and name; a mismatch returns `STALE_REF`. Page-derived text is flattened to one line, stripped of control and bidirectional characters, and has square brackets replaced, so a name cannot forge another line or ref. Password, card and one-time-code fields are recognised by their real DOM `type` and `autocomplete` and their values are never emitted.

## Approvals

For a risky call the extension stores a pending approval keyed by a fingerprint of the tool and arguments, returns `CONFIRMATION_REQUIRED`, and waits. The person approves in the popup; the agent repeats the same call with the `confirmId`. A changed argument changes the fingerprint, so an approval cannot be reused for a different action. Approvals are single use and expire after five minutes.

## State and the service worker

Chrome stops an idle service worker. An open native messaging port and a 30-second alarm keep reconnecting it. Grants live in `chrome.storage` (session or local), so a restart does not lose them. Snapshots, pending approvals and handoffs are held in memory and are lost on a restart, which fails safe: the agent must snapshot again and ask again.

## Known gaps

- Cross-origin iframes: the snapshot covers the top frame; `browser_frames` lists the others. Acting inside them is not implemented.
- Closed shadow roots and canvas content are not visible to snapshots.
- A bridge restart drops the in-flight call and the agent receives `NOT_CONNECTED`.
