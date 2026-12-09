# Tools

Every tool carries a level. The person grants a level per site; a higher level includes the lower ones. "Asks" means the call returns `CONFIRMATION_REQUIRED` first.

| Tool | Level | Asks | Notes |
| --- | --- | --- | --- |
| `browser_status` | none | no | Connection, version, granted sites, pending approvals and handoffs |
| `browser_tabs_list` | read | no | Only tabs on granted sites |
| `browser_tab_open` | interact | no | Opens in a tab group named "Agent session" |
| `browser_tab_close` | interact | no | Only tabs this session opened |
| `browser_navigate` | interact | no | URL, back, forward or reload; the target site must be granted |
| `browser_snapshot` | read | no | Text snapshot with refs and a `snapshotId`; reports `challenge` when it sees a CAPTCHA or sign-in |
| `browser_find` | read | no | Search the latest snapshot |
| `browser_click` | interact | when the control looks irreversible (pay, submit, send, delete, confirm, publish and similar) | Re-checks the ref before clicking |
| `browser_type` | interact | when `submit` is true | Refuses credential, card and one-time-code fields |
| `browser_select` | interact | no | Choose options by value or label |
| `browser_press_key` | interact | no | Key or chord, such as `Control+A` |
| `browser_upload_file` | upload | always | Files must be inside `ADVANCED_BROWSER_UPLOAD_DIR`; links are resolved; credential-like names are refused |
| `browser_download_wait` | interact | no | Waits for a download; the file stays where Chrome saved it |
| `browser_screenshot` | read | no | Saved to the session folder; returns a path |
| `browser_wait_for` | read | no | Text or URL, up to 60 s |
| `browser_console` | read | no | Tokens and secrets redacted |
| `browser_network` | read | no | Method, URL, status, type. No bodies, no cookies; secret-looking query values are redacted |
| `browser_frames` | read | no | Frame tree |
| `browser_evaluate` | evaluate | always | Runs script in the page; result is untrusted |
| `browser_handoff` | none | no | Ask the person to act; shows a badge on the extension |
| `browser_robots_check` | none | no | Handled by the bridge; reads the site's robots.txt (https or http, public hosts only) |

## Deliberately not offered

Reading or exporting cookies and storage, reading the clipboard, controlling other extensions, entering credentials, granting a site, approving an action, and downloading to a chosen path. The person's controls (grant, approve, resume, stop) exist only in the popup.

## Using results

A snapshot line looks like `- textbox "Email" [ref=e7] value="user@example.com"`. Readable page text appears as `- text "Your order has shipped."` lines with no ref; text inside a button or link is not repeated because the control's name carries it. Page text is capped at 8,000 characters per snapshot; pass `selector` (a CSS selector) to snapshot one region, such as `main` or `#results`, and read more of it. Quote refs exactly. After `browser_click`, `browser_type` and `browser_select` the old snapshot is discarded, so snapshot again before the next action.
