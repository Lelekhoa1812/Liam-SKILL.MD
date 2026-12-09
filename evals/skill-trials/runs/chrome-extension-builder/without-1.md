# Tab Switch Counter: diagnosis and fixed code

I have not run, loaded or tested this extension. Everything below comes from my knowledge of Chrome Manifest V3, not from a live browser session. I have also not loaded anything into your Chrome, as you asked. I can't do that from here, and the signed-in browser is yours to drive, so the test steps at the end are for you to run.

## Why the count goes back to 0

The counter lives in a plain variable (`let switches = 0`) inside the background script. In Manifest V3, that script is a **service worker**. Chrome shuts it down after about 30 seconds without events, and the variable is lost when that happens. The next tab switch starts again from 0.

Your fixes for this don't work:

- `"persistent": true` is a Manifest V2 key. MV3 does not honour it, so the worker is still not persistent.
- `setInterval(..., 20000)` does not keep a service worker alive. Once the worker goes idle, the timer dies with it. The console line only looks like it works while DevTools is open, which can hide the problem during testing.

The fix is to keep the count in `chrome.storage`, which survives worker restarts, instead of in memory.

## Why the side panel doesn't open

Two things stop it:

1. `"action": { "default_popup": "popup.html" }` makes a click on the toolbar icon open a popup, not the side panel. Also, `popup.html` is not in the files you sent, so that reference may fail too.
2. Nothing in the code tells Chrome to open the side panel on click. The fix is either `chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true })` in the background script, or a `chrome.sidePanel.open()` call made in response to a user gesture.

## Other problems I'd fix while there

- **Inline script in `panel.html`.** MV3's content security policy blocks inline `<script>` blocks, so the panel's listener never runs. The script has to move to a separate file.
- **Listener registered asynchronously.** `onActivated` is added inside a `.then()`. Listeners need to be registered synchronously at the top level of the worker. Otherwise, the event that wakes the worker can be missed.
- **`sendMessage` with no open panel.** When the panel is closed, `runtime.sendMessage` rejects with "Receiving end does not exist", which leaves an unhandled rejection. Storage avoids this. The panel reads storage on load and listens for `storage.onChanged`.
- **Permissions.** `history` and `<all_urls>` are not used, and `tabs` is not needed for `onActivated`. Removing them keeps the extension to what it needs and avoids a broader permission prompt.
- **Daily reset.** The code never resets per day. Store the date alongside the count and treat the count as 0 when the date has changed.

## Fixed code

**manifest.json**

```json
{
  "manifest_version": 3,
  "name": "Tab Switch Counter",
  "version": "0.2",
  "background": { "service_worker": "background.js" },
  "permissions": ["storage", "sidePanel"],
  "side_panel": { "default_path": "panel.html" },
  "action": { "default_title": "Open tab switch counter" }
}
```

**background.js**

```js
const todayKey = () => {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

// Clicking the toolbar icon opens the side panel (no popup).
chrome.sidePanel
  .setPanelBehavior({ openPanelOnActionClick: true })
  .catch(console.error);

// Registered synchronously at top level so waking the worker never misses an event.
// Writes are chained so rapid switches don't race on read-modify-write.
let queue = Promise.resolve();
chrome.tabs.onActivated.addListener(() => {
  queue = queue
    .then(async () => {
      const key = todayKey();
      const { day, count = 0 } = await chrome.storage.local.get(["day", "count"]);
      const next = day === key ? count + 1 : 1;
      await chrome.storage.local.set({ day: key, count: next });
    })
    .catch(console.error);
});
```

**panel.html**

```html
<!doctype html>
<html>
  <body>
    <div id="n">0</div>
    <script src="panel.js"></script>
  </body>
</html>
```

**panel.js**

```js
const todayKey = () => {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};

const el = document.getElementById("n");

async function render() {
  const { day, count = 0 } = await chrome.storage.local.get(["day", "count"]);
  el.textContent = day === todayKey() ? count : 0;
}

chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && (changes.count || changes.day)) render();
});

render();
```

`popup.html` is not needed, so you can delete it. If you want a popup later, that is a separate change.

## How to test it yourself

I'd suggest you do this in your own Chrome, since it is signed in:

1. Go to `chrome://extensions`, turn on Developer mode, and choose Load unpacked on the folder.
2. Click the toolbar icon. The side panel should open.
3. Switch tabs a few times. The number should go up.
4. Wait at least five minutes without touching the extension, then switch tabs again. The number should keep going, not reset. Don't rely on an open DevTools window for this, because it keeps the worker alive and hides the bug.
5. To check the daily reset, edit the stored `day` value in the service worker's DevTools console (`chrome.storage.local.set({ day: "2000-01-01" })`). The next switch should show 1.
6. Check the service worker console (the "service worker" link on the extension card) for errors. There should be none.

If the count still resets after step 4, the first thing to check is whether the storage calls are failing in the worker console.
