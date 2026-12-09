# Sources

Read this to check a rule against the official documentation. Facts marked "checked" were read on the official page while writing this skill; re-check version numbers before relying on them, because the platform changes.

| Rule in this skill | Source | Status |
|---|---|---|
| Worker stops after about 30 s idle; 5 min per event; slow `fetch` can end it; globals are lost; Chrome 120 lowered the alarm minimum to 30 s | https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle | checked |
| Listeners must be registered in the global scope, synchronously | https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/events | checked |
| Alarms may not persist across restarts; recreate on startup | https://developer.chrome.com/docs/extensions/reference/api/alarms | checked |
| Side panel: `sidePanel` permission, `side_panel.default_path`, `setPanelBehavior({ openPanelOnActionClick })`, `open()` needs a user action | https://developer.chrome.com/docs/extensions/reference/api/sidePanel | checked |
| A popup on the action stops `action.onClicked` from firing, so it also takes the click from the panel behaviour | https://developer.chrome.com/docs/extensions/reference/api/action | not re-checked for the panel case; test it |
| `activeTab`: which gestures grant it, what it grants, no install warning, revoked on cross-site navigation | https://developer.chrome.com/docs/extensions/develop/concepts/activeTab | checked |
| Offscreen: `offscreen` permission, url plus reasons plus justification, one open document, only `runtime` inside | https://developer.chrome.com/docs/extensions/reference/api/offscreen | checked |
| Extension pages CSP: minimum `script-src 'self' 'wasm-unsafe-eval'; object-src 'self'`, insecure values refused at install | https://developer.chrome.com/docs/extensions/reference/manifest/content-security-policy | checked |
| Content scripts: isolated worlds, APIs they can use, static, dynamic and programmatic injection, `run_at` values, main world uses page CSP | https://developer.chrome.com/docs/extensions/develop/concepts/content-scripts | checked |
| Required keys `manifest_version`, `name` (75), `version`; store needs `description` (132) and `icons` | https://developer.chrome.com/docs/extensions/reference/manifest | checked |
| Permission warnings and optional permissions | https://developer.chrome.com/docs/extensions/develop/concepts/permission-warnings | not re-checked |
| Rejection codes (Purple Potassium, Blue Argon, Red Titanium, Yellow Zinc and others) | https://developer.chrome.com/docs/webstore/troubleshooting | checked |
| Single purpose, data use and privacy policy rules | https://developer.chrome.com/docs/webstore/program-policies | not re-checked |
| Old headless mode cannot load extensions; fixed ID through `key` | https://developer.chrome.com/docs/extensions/how-to/test/end-to-end-testing | checked |
| Branded Chrome ignoring `--load-extension` | no official page found while writing | unverified |
| Remote code ban in Manifest V3 | https://developer.chrome.com/docs/extensions/develop/migrate/remote-hosted-code | not re-checked |
