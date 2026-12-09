# Contexts and lifecycle

Read this when writing the service worker, content scripts, messaging, popup, options page, side panel or an offscreen document. An extension is several separate programs that only meet through messages and storage; most bugs come from forgetting which one you are in.

## Contents

- The contexts at a glance
- Service worker
- Content scripts and isolated worlds
- Messaging
- Popup, options page and side panel
- Offscreen documents
- Content Security Policy

## The contexts at a glance

| Context | Lives | Has | Lacks |
|---|---|---|---|
| Service worker | Starts on an event, stops when idle | Every `chrome.*` API the manifest allows | DOM, `window`, `localStorage`, long-lived globals |
| Content script | As long as the page | Shared DOM with the page; `storage`, `i18n` and `runtime` messaging | The page's JavaScript variables; most `chrome.*` APIs |
| Popup | While open; destroyed when it loses focus | DOM and `chrome.*` APIs | Any state after it closes |
| Options page, side panel | While the tab or panel is open | DOM and `chrome.*` APIs | Guarantee that the worker is awake |
| Offscreen document | Until closed (audio reason: closes after about 30 s of silence) | DOM and web APIs; `chrome.runtime` messaging only | Almost all other `chrome.*` APIs |

## Service worker

- Chrome stops an idle extension worker after about 30 seconds without events or extension API calls. A single event that takes more than about 5 minutes, or a `fetch` whose response takes more than about 30 seconds to start arriving, can also end it. Design every handler to start from nothing.
- Keep state in `chrome.storage` (`session` for per-browser-session data, `local` for durable data) or IndexedDB. `localStorage` is not available in a worker.
- Register listeners synchronously at the top level of the worker script. A listener added inside `.then()`, after `await`, or inside another listener is missing when the next wake-up event is delivered.
- Use `chrome.alarms` for periodic or delayed work. Chrome 120 lowered the minimum period to 30 seconds; check the alarms reference for the current floor. Alarms may not survive a browser restart or update, so on startup call `chrome.alarms.get()` and recreate any that are missing.
- Use `runtime.onInstalled` for one-time setup (context menus, default settings, alarms). It fires on install, update and browser update, not on every worker start.
- Do not keep the worker alive with `setInterval`, self-messaging or held ports. If a task needs DOM APIs for a long time (audio, recording), give it an offscreen document instead.

```js
// worker.js: listeners at top level, state in storage
chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create("sync", { periodInMinutes: 15 });
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name !== "sync") return;
  const { lastSync = 0 } = await chrome.storage.local.get("lastSync");
  // ... do the work ...
  await chrome.storage.local.set({ lastSync: Date.now() });
});
```

## Content scripts and isolated worlds

- A content script runs in an isolated world: it shares the page's DOM but not its JavaScript objects, and the page cannot see the script's variables. The page and the script can exchange data only through the DOM or `window.postMessage`, so treat anything that arrives that way as attacker-controlled.
- Three ways to run one: declared in the manifest (`content_scripts`, runs on every matching page), registered at run time (`chrome.scripting.registerContentScripts`) for patterns known later, or injected once (`chrome.scripting.executeScript`) after a user action under `activeTab` or host permission.
- `run_at` defaults to `document_idle`. Use `document_start` only when you must act before the page's own scripts.
- `world: "MAIN"` runs the script inside the page's own JavaScript environment, under the page's CSP. Use it only to touch page variables you cannot reach otherwise, send it no secrets, and assume the page can tamper with it.
- An "injected script" (a `<script>` element the content script appends to the page) is the old way to reach the main world. Prefer `world: "MAIN"`; either way the code is no longer isolated.
- For large DOM changes, work in small batches so the page stays responsive.

## Messaging

- One-off: `chrome.runtime.sendMessage` and `chrome.tabs.sendMessage`, received by `chrome.runtime.onMessage`. To answer asynchronously, return `true` from the listener (or return a promise where supported) and call `sendResponse` later.
- Long-lived: `chrome.runtime.connect` gives a port. Ports do not keep a worker alive forever; handle `onDisconnect` and reconnect.
- Validate every incoming message in the worker: check `sender.id` is your extension, check `sender.tab` and `sender.url` where it matters, and check the message shape before acting. Never run a message's contents as code or use them as a URL without checking.
- Messages from web pages (`externally_connectable`) are off by default. Turn them on only for the specific origins that need it.

## Popup, options page and side panel

- **Popup.** Set `action.default_popup`. It is destroyed when it loses focus, so save input as the user types. While a popup is set, `chrome.action.onClicked` does not fire.
- **Options page.** `options_ui.page` (embedded in the extensions page) or `options_page` (own tab). Read and write settings through `chrome.storage.sync` or `local`, and react to `chrome.storage.onChanged` in other contexts.
- **Side panel.** Needs the `sidePanel` permission and `side_panel.default_path`, and also a way to open:
  - `chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true })` in the worker, with no `default_popup` on the action, so the toolbar button opens the panel; or
  - `chrome.sidePanel.open({ windowId })` or `({ tabId })` called in response to a user action (action click, shortcut, context menu, or a click in an extension page). It is not allowed outside a user gesture.
  - The option is spelled `openPanelOnActionClick`. A mistyped key fails at run time, not at load.
  - `chrome.sidePanel.setOptions({ tabId, path, enabled })` shows a different panel, or none, per tab.

## Offscreen documents

- For work that needs DOM or web APIs without a visible page: audio playback, recording, parsing HTML, clipboard access, canvas work.
- Needs the `offscreen` permission. `chrome.offscreen.createDocument({ url, reasons, justification })` takes a packaged HTML file, at least one reason and a plain-language justification.
- Only one offscreen document can be open at a time per profile. Check for an existing one (`chrome.runtime.getContexts`) before creating another.
- Inside it only `chrome.runtime` is available. Send results to the worker by message and let the worker call `downloads`, `notifications`, `action` and the rest.

## Content Security Policy

- Default for extension pages: `script-src 'self'; object-src 'self';`. You may add `'wasm-unsafe-eval'` and nothing looser; Chrome refuses to install a manifest with an insecure `extension_pages` policy.
- So: no remote scripts, no inline `<script>` blocks, no `onclick=` attributes, no `eval` or `new Function` in popup, options, side panel, offscreen or worker code.
- If the extension must evaluate strings (a template engine, a user formula), put that code in a page listed under `sandbox.pages`, load it in an iframe and talk to it with `postMessage`. A sandboxed page has no `chrome.*` access.
- Remotely hosted code is also a store policy breach, not just a CSP error: logic fetched at run time and executed, whatever the mechanism, is grounds for rejection. Fetching data (JSON, text) is fine.
