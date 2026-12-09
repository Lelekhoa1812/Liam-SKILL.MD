# Tab Switch Counter: diagnosis and fixed code

I have not loaded the extension into your Chrome or run it. I have no way to test it here, so the fixes below come from how Manifest V3 works. Please load it yourself and check the steps at the end. I would also use a separate Chrome profile for testing, so the extension is not running alongside your everyday sign-ins.

## Why the number resets to 0

1. **The service worker is killed when idle.** In Manifest V3, the background service worker shuts down after roughly 30 seconds without extension activity. Your `let switches = 0` lives in memory, so it is wiped each time that happens. The `setInterval` "keepalive" does not stop this. A plain timer does not keep the worker alive, and the `console.log` only proves the interval ran while the worker was already awake. The fix is to keep the count in `chrome.storage`, not in a variable.
2. **The listener is registered inside an async callback.** `chrome.storage.local.get(...).then(...)` runs later than the top-level script. When Chrome wakes the worker to deliver a tab event, the listener may not be registered yet, so the event is dropped. Event listeners must be registered synchronously at the top level of the service worker.
3. **`"persistent": true` is not valid in MV3.** It is a Manifest V2 key. Remove it.
4. **`sendMessage` has no receiver most of the time.** The panel is closed most of the time, so `chrome.runtime.sendMessage` rejects with "Receiving end does not exist". Nothing catches that rejection, and the panel never gets the number when it opens. The panel should read the stored value on load and listen to `chrome.storage.onChanged`.
5. **Inline scripts are blocked.** MV3 extension pages do not allow inline `<script>` blocks, so `panel.html` would fail. The script must move to its own file.

## Why you cannot open the side panel

- `chrome.sidePanel.open()` must be called in response to a user gesture, such as a click. You cannot open it from a timer or from a message on its own.
- The manifest has `"action": { "default_popup": "popup.html" }`. A default popup takes priority over the side panel when the toolbar icon is clicked. `popup.html` is also not in your file list, so this may be failing as well.

The simplest fix is to remove the popup and tell Chrome to open the side panel when the toolbar icon is clicked. Chrome 114 or later is required for the side panel API.

## Fixed code

Store the count per day, so it also resets at midnight.

**manifest.json**

```json
{
  "manifest_version": 3,
  "name": "Tab Switch Counter",
  "version": "0.2",
  "background": { "service_worker": "background.js" },
  "permissions": ["storage", "sidePanel"],
  "side_panel": { "default_path": "panel.html" }
}
```

I removed `tabs`, `history` and `<all_urls>`. Counting `tabs.onActivated` does not need them. Fewer permissions also means fewer warnings at install time and an easier review if you publish the extension later.

**background.js**

```js
const todayKey = () => new Date().toLocaleDateString("en-CA"); // local date, YYYY-MM-DD

// Clicking the toolbar icon opens the side panel. Runs on each worker start; harmless to repeat.
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true }).catch(console.error);

// Chain updates so rapid tab switches do not overwrite each other.
let queue = Promise.resolve();

async function bump() {
  const day = todayKey();
  const { daily } = await chrome.storage.local.get("daily");
  const current = daily && daily.date === day ? daily : { date: day, count: 0 };
  current.count += 1;
  await chrome.storage.local.set({ daily: current });
}

// Registered at the top level so Chrome can deliver events to a freshly woken worker.
chrome.tabs.onActivated.addListener(() => {
  queue = queue.then(bump).catch(console.error);
});
```

Note that `tabs.onActivated` also fires when closing a tab makes another tab active. If you want only deliberate switches, that needs a different approach. For a personal counter, this is probably acceptable.

The `tabs.onActivated` event does not require the `tabs` permission. It only exposes `tabId` and `windowId`.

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
const el = document.getElementById("n");
const todayKey = () => new Date().toLocaleDateString("en-CA");

function render(daily) {
  el.textContent = daily && daily.date === todayKey() ? daily.count : 0;
}

chrome.storage.local.get("daily").then(({ daily }) => render(daily));

chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && changes.daily) render(changes.daily.newValue);
});
```

## How to check it works

1. Open `chrome://extensions`, turn on Developer mode, and choose Load unpacked. Select the folder that contains the files.
2. Click the extension's toolbar icon. The side panel should open. If it does not, check that `popup.html` is gone and that the manifest was reloaded.
3. Switch between tabs a few times. The number should go up each time, and it should update live while the panel is open.
4. Close the panel, wait several minutes, then reopen it. The number should still be there. This shows the count survives the worker being shut down.
5. To see errors, click "service worker" on the extension card in `chrome://extensions`. The console there shows any failures.

If you want to be sure the worker has been shut down, you can wait a few minutes and then check the number again, or use the "Stop" option on the service worker in `chrome://extensions`.

## Things I have not verified

- I have not loaded or run this code.
- The exact behaviour of `openPanelOnActionClick` depends on the Chrome version. It is available from Chrome 116 onwards in the form shown above, with 114 and 115 needing a different approach.
- `toLocaleDateString("en-CA")` gives `YYYY-MM-DD` in most current browsers. If it does not on your system, use a manual date formatter.
