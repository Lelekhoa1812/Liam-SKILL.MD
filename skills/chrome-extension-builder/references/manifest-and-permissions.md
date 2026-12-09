# Manifest and permissions

Read this when writing or reviewing `manifest.json`, choosing permissions, or acting on a `manifest_check.py` finding.

## Contents

- A minimal manifest
- Required and store-required keys
- Choosing access: the least-privilege ladder
- Permission notes that catch people out
- Linter checks and what to do about each

## A minimal manifest

```json
{
  "manifest_version": 3,
  "name": "Reading Ruler",
  "version": "1.2.0",
  "description": "Draws a movable guide line over the page you are reading.",
  "icons": { "16": "icons/16.png", "48": "icons/48.png", "128": "icons/128.png" },
  "action": { "default_title": "Toggle the reading ruler" },
  "background": { "service_worker": "worker.js", "type": "module" },
  "permissions": ["activeTab", "scripting", "storage"]
}
```

Nothing here grants standing access to any site. The ruler is injected into the current tab when the user clicks the toolbar button, which is what `activeTab` plus `scripting` allow.

## Required and store-required keys

| Key | Rule |
|---|---|
| `manifest_version` | Must be `3`. |
| `name` | Required, at most 75 characters. |
| `version` | Required, one to four dot-separated integers, each 0 to 65535. Bump it for every store upload. |
| `description` | Required by the Web Store, at most 132 characters. Say what it does, not how. |
| `icons` | Required by the Web Store (a 128 px icon). Ship 16, 48 and 128 as separate files at those sizes, or omit icons during early development rather than pointing at files that do not exist. |
| `action` | Needed before any `chrome.action` call works; `"action": {}` is enough. |
| `background.service_worker` | One script. `background.persistent`, `background.page` and an MV2-style `background.scripts` without a worker do not work in Chrome's Manifest V3. |

Other Manifest V3 shapes that differ from V2: `host_permissions` is separate from `permissions`; `web_accessible_resources` is a list of objects with `resources` and `matches`; `content_security_policy` is an object with `extension_pages` and optionally `sandbox`; `action` replaces `browser_action` and `page_action`.

## Choosing access: the least-privilege ladder

Climb only as far as the feature needs, and write down why at each step.

1. **No site access.** Many extensions (a timer, a notes popup) need only `storage` or `alarms`.
2. **`activeTab`.** Temporary access to the tab the user just invoked the extension on: by clicking the toolbar action, choosing a context-menu item, pressing a declared keyboard shortcut or accepting an omnibox suggestion. It lasts until the user navigates to another site or closes the tab, and it adds no install warning. Pair it with `scripting` to inject on demand.
3. **Optional permissions at run time.** Put the permission or origin in `optional_permissions` or `optional_host_permissions` and call `chrome.permissions.request()` from a user gesture, at the moment the feature is used. The user sees exactly what they are agreeing to and can revoke it.
4. **Specific host permissions.** List only the origins the feature works on, for example `https://*.example.com/*`.
5. **Every site (`<all_urls>`, `*://*/*`).** Only when the purpose genuinely is "works on any page the user visits" and on-demand injection cannot serve it. Expect closer review and write a justification that names the feature.

A content script with `"matches": ["<all_urls>"]` is the same as rung 5: it grants access to every page. If the script is only needed after the user asks, inject it with `chrome.scripting.executeScript` under `activeTab` instead.

## Permission notes that catch people out

- `tabs` is not needed to call `chrome.tabs.query` or `chrome.tabs.create`. It is needed to read `url`, `title` and `favIconUrl` of tabs you have no host access to; without it those fields are silently absent. It carries a "read your browsing history" warning.
- `scripting` alone injects nothing; it needs `activeTab` or matching host permissions.
- `chrome.permissions.request()` needs a live user gesture. If a popup or panel button sends a message to the worker, the worker must call `request()` before any `await`; better still, call it from the page that received the click.
- `storage` covers `local`, `sync` and `session`. `session` is held in memory, cleared when the browser closes, and by default not visible to content scripts.
- Declaring a permission you do not call is a common rejection reason. Remove it or show where it is used.
- Adding a permission that triggers a new warning to an existing extension disables it for current users until they accept. Prefer optional permissions for features added later.

## Linter checks and what to do about each

`manifest_check.py` prints a level, a check id and a message.

| Check id | Level | Meaning and fix |
|---|---|---|
| `mv3-version`, `required-field` | error | Missing or invalid `manifest_version`, `name` or `version`. Fix the field. |
| `store-field` | warn | Missing or overlong `description`. |
| `mv2-key` | error | A Manifest V2 key or shape. Convert it as described above. |
| `background`, `background-persistent` | error | Background declared the V2 way. Use `service_worker` only and move state to storage. |
| `host-in-permissions` | error | A URL pattern inside `permissions`. Move it to `host_permissions`. |
| `broad-host` | warn | Every-site access in host permissions or content script matches. Narrow it, use `activeTab`, or make it optional; accept only with a written justification. |
| `icon-sizes` | warn | Icons missing, missing a size, or one file reused for every size. |
| `missing-file` | error | The manifest names a file that is not in the folder. Usually the linter was pointed at sources instead of the build. |
| `remote-code` | error | A remote script in HTML, a remote `import`, or a remote source in the CSP. Bundle the code. |
| `csp-relaxed` | error | `unsafe-eval`, `unsafe-inline` or another value in an extension page's script policy. Remove it; use a sandbox page if you must evaluate strings. |
| `inline-script`, `eval` | warn | Inline `<script>`, `onclick=` or `eval` in an extension page. Move code to files and use `addEventListener`. |
| `side-panel`, `side-panel-no-opener` | error or warn | Side panel without its permission, without an opener, with a mistyped option, or with a popup that captures the toolbar click. |
| `action-key` | error | Code calls `chrome.action` but the manifest has no `action`. |
| `unused-permission` | warn | A permission whose API never appears in the scripts the manifest and its pages load (including local modules they import). Remove it, or explain the indirect use. Minified or dynamically built calls can cause false positives; check by hand before deleting. |
