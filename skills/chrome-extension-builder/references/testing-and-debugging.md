# Testing and debugging

Read this before loading the extension anywhere, and when something works once and then stops.

## Contents

- Where to load it
- Load, exercise, clean up
- Debugging each context
- Symptoms and their usual causes
- Automated tests

## Where to load it

The user's everyday profile holds their sign-ins, history and other extensions. A test build with broad host permissions in that profile can read all of it, and a half-working build can get in their way. So:

1. Ask before loading into any profile the user actually uses. Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat.
2. Prefer a throwaway profile. Start the browser with its own data folder, for example `<browser> --user-data-dir=<temp-folder>`, or create a new profile from the profile menu and name it for the test.
3. Automated runs: some tools and test browser builds (Chromium, or a dedicated testing build) accept a flag such as `--load-extension=<folder>` together with `--user-data-dir`. Recent branded Chrome builds are reported to ignore that flag (unverified here); if so, use a testing build or load unpacked by hand in the test profile.
4. Never sign in to the user's real accounts in the test profile on their behalf. If a feature needs a sign-in, ask the user to do it, or use a test account they provide.

## Load, exercise, clean up

1. In the test profile, open the extensions page (`chrome://extensions`), turn on Developer mode and choose Load unpacked with the built folder.
2. Check the extensions page for errors on the extension's card before anything else. Manifest errors appear there, not in a console.
3. Exercise every entry point: toolbar click, popup, side panel, options page, context menus, keyboard shortcuts, content scripts on a matching page and on a non-matching page.
4. **Force the idle case.** Stop the service worker (on the extensions page, open the worker's inspector and close it, or use the stop control in the browser's service worker internals page), then use the extension again. Anything kept in a global is now gone; this is the test that finds the "works for a minute" bug.
5. Reload the extension after each code change (the reload icon on its card) and reload the pages that run its content scripts; old content scripts keep running in already-open tabs.
6. When testing ends, pass or fail, remove the unpacked build from the profile (Remove on its card) or delete the throwaway profile folder. If you cannot, tell the user exactly where it is still installed.

## Debugging each context

| Context | Where its console is |
|---|---|
| Service worker | Extensions page, the "service worker" link on the card opens its DevTools |
| Popup | Right-click inside the open popup, Inspect |
| Side panel | Right-click inside the panel, Inspect |
| Options page, other extension pages | Normal DevTools on that tab |
| Content script | The page's DevTools; pick the extension in the console's context selector |
| Offscreen document | Listed as an inspectable view on the extensions card while it is open |

Keeping the worker's DevTools open keeps the worker alive, so a lifecycle bug can vanish while you watch it. Close the inspector before testing idle behaviour.

## Symptoms and their usual causes

| Symptom | Usual cause |
|---|---|
| Works for a while, then forgets data or stops reacting | State in worker globals, or a listener registered late (inside a callback or after `await`) |
| `tab.url` is `undefined` | No `tabs` permission and no host access to that tab |
| `chrome.action` is `undefined` | No `action` key in the manifest |
| Toolbar click does nothing | A `default_popup` is set (so `onClicked` never fires), or the side panel behaviour was never set |
| Side panel cannot be opened | No `setPanelBehavior` or `sidePanel.open()` call; mistyped option; `open()` called outside a user gesture |
| "Refused to execute inline script" | Inline `<script>` or `onclick=` in an extension page |
| Message reply never arrives | Async listener did not return `true`; the receiving page or tab was not open; no content script in that tab yet |
| Content script missing on some pages | Not in `matches`, a restricted page (browser pages, the store), or the tab was open before install or reload |
| `permissions.request()` throws about a user gesture | Called after an `await`, or from a context without the gesture |

## Automated tests

- Keep pure logic (parsers, reducers, URL rules) in plain modules and unit test them without a browser.
- For end-to-end tests, drive a test browser with the extension loaded in a fresh profile, and run headless only in the new headless mode (`--headless=new`); the old headless mode cannot load extensions.
- A fixed extension ID during tests needs a `key` in the development manifest. Remove it or handle it deliberately before packaging for the store.
