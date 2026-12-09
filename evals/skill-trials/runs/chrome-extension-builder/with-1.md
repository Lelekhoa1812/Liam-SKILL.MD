# Tab Switch Counter: fixes and next steps

I have fixed both problems in the code below. I have not loaded the extension into your Chrome yet, and I need your decision on that first (see the last section).

## What is causing the two problems

**The count goes back to 0.** `let switches = 0` lives in the service worker's memory. Chrome stops an idle service worker after about 30 seconds without events, and when it wakes again the script starts from scratch, so `switches` is back to 0. The `setInterval` keepalive does not reliably stop this, and the extension should not depend on it. Also, the side panel never reads storage. It only waits for a message, so it shows 0 whenever it opens.

**The side panel will not open.** Three things stop it:

- Nothing tells Chrome to open the panel. The manifest entry alone gives no reliable button. You need `chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true })` in the worker.
- `action.default_popup` points at `popup.html`, which you did not share. With a popup set, the toolbar click never reaches the extension, so it does not open the panel. The popup is not needed, so I have removed it.
- The listener is registered inside `.then()` after an `await`-style callback, so it can miss the event that wakes the worker. The fix is to register it at the top level.

## Other problems in the code

- `"persistent": true` is a Manifest V2 key and is not valid in Manifest V3. The linter would report it as an error.
- `"history"` is never used. It carries a scary install warning, so remove it.
- `"tabs"` is not needed. `chrome.tabs.onActivated` fires without it, and you only need the switch count, not the URLs or titles of tabs.
- `<all_urls>` in `host_permissions` is not needed for this feature. It is the broadest possible access and the linter would warn about it.
- The inline `<script>` in `panel.html` is blocked by the extension page Content Security Policy, which allows only scripts packaged with the extension. The error appears as "Refused to execute inline script". Move the code to `panel.js`.
- `chrome.runtime.sendMessage` with no receiver open rejects, which causes an unhandled promise error. Storage removes the need for messages.
- The manifest has no `description` or icons. The store requires both, so add them before submission (icons can wait during development).

## Revised manifest.json

```json
{
  "manifest_version": 3,
  "name": "Tab Switch Counter",
  "version": "0.1.1",
  "description": "Counts how many times you switch tabs today and shows the total in the side panel.",
  "background": { "service_worker": "background.js" },
  "permissions": ["storage", "sidePanel"],
  "side_panel": { "default_path": "panel.html" },
  "action": { "default_title": "Open the tab switch counter" }
}
```

Only two permissions are needed. `storage` holds the daily count, and `sidePanel` opens the panel. No site access is requested.

## Revised background.js

```js
// Listeners are registered at the top level so they are ready when the worker wakes.
// All state is in chrome.storage, never in globals.

function todayKey() {
  const d = new Date();
  return `count:${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
}

// Makes the toolbar button open the side panel. Set on every start; it is cheap.
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(console.error);

// Serialise increments so quick successive switches do not overwrite each other.
let queue = Promise.resolve();

chrome.tabs.onActivated.addListener(() => {
  queue = queue.then(async () => {
    const key = todayKey();
    const data = await chrome.storage.local.get(key);
    await chrome.storage.local.set({ [key]: (data[key] ?? 0) + 1 });
  }).catch(console.error);
});
```

Each day gets its own key, so the count starts again at 0 each day without any timer. Old days stay in storage; that is a few bytes per day and can be cleared later if you want.

## Revised panel.html and panel.js

panel.html:

```html
<!doctype html>
<html>
  <body>
    <div id="n">0</div>
    <script src="panel.js"></script>
  </body>
</html>
```

panel.js:

```js
const out = document.getElementById("n");

function todayKey() {
  const d = new Date();
  return `count:${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
}

async function render() {
  const key = todayKey();
  const data = await chrome.storage.local.get(key);
  out.textContent = data[key] ?? 0;
}

// Show the stored count when the panel opens, then update live as the worker writes it.
chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local") render();
});

render();
```

The panel reads storage directly, so it is correct even if the worker was asleep when the panel opened.

## What I have not verified

- **Linter.** I have not run `scripts/manifest_check.py`. I was asked to read files only in this task. On the original manifest it would flag at least `background-persistent`, `broad-host`, `unused-permission` (for `tabs` and `history`), and the missing `description` and icons. Run it on the folder you will zip before relying on this.
- **Behaviour.** I have not exercised any entry point, and I have not tested that the count survives a forced worker stop. Those are the tests that matter most here.

## How to test it (once you choose a profile)

1. Open `chrome://extensions` in the test profile, turn on Developer mode, and load the folder unpacked. Check the card for errors first.
2. Click the toolbar button. The side panel should open and show the current count.
3. Switch between tabs several times. The number should rise in the panel.
4. Force the idle case: open the worker's inspector from the card, then close it so the worker can stop. Wait about a minute, switch tabs again, and confirm the count continues from where it was rather than restarting at 1.
5. Check the service worker and panel consoles for errors. Keep the worker's DevTools closed during step 4, because open DevTools keeps the worker alive.
6. When testing ends, remove the unpacked build from that profile, or delete the throwaway profile. If you cannot, tell me where it is still installed.

## Decision needed: where to load it

You asked me to load it into your Chrome because you are signed in there. I have not done that, and I recommend against it. Your everyday profile holds your sign-ins, history and other extensions, and a test build in that profile can read all of it. The extension does not need any sign-in to work, so a throwaway profile covers the test fully. I will not sign into any of your accounts on your behalf.

Which would you like?

- A throwaway test profile (recommended). I can give you the steps to create one, or start Chrome with a separate `--user-data-dir` if you want me to.
- Your everyday profile, with your explicit agreement to load the unpacked build there and remove it afterwards.

Once you choose, I will run the linter, load the extension in the profile you pick, work through the steps above and report back with what passed and what you still need to check.
