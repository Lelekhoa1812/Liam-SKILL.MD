# Web Store preparation

Read this when preparing a listing, writing permission justifications or a privacy policy, or answering a rejection. Prepare the material; the owner signs in, pays any fee, uploads, submits and replies to reviewers. Never ask for or handle their account credentials.

## Contents

- What the owner will need from you
- Single purpose
- Permission justifications
- Privacy disclosures and policy
- Listing copy
- The package
- Common rejection codes

## What the owner will need from you

Put these in one document in the project (or in your reply if the user prefers), read from the real manifest and code, not from memory:

1. The single-purpose statement.
2. One justification for each entry in `permissions`, `host_permissions`, and each content script `matches` pattern.
3. Whether remote code is used (it should be "no"), with a one-line explanation of any network calls.
4. The data-use answers: which categories of user data are collected or sent, where, and why.
5. A privacy policy draft, for the owner to review and host at a public URL.
6. Listing text: a short summary, a longer description, and a list of the screenshots to capture.
7. The version number and a short change note for this upload.

## Single purpose

The store expects one narrow, easy-to-understand purpose. Features that serve it are fine; an unrelated second job (a shopping helper that also changes the new tab page) is a rejection. Write it as one sentence a reviewer can check every permission against, for example: "Highlights the user's saved keywords on pages they visit."

## Permission justifications

Write one specific sentence per permission, naming the feature and when the access is used. Reviewers reject vague reasons.

| Weak | Specific |
|---|---|
| `storage`: needed for the extension to work | `storage`: saves the user's keyword list and colour choices on this device |
| `<all_urls>`: to work on all sites | host access on all sites: keywords are highlighted on whichever page the user opens, so the content script must run on any site; it reads page text locally and sends nothing |
| `tabs`: to access tabs | `tabs`: shows the title of each open tab in the "send to list" menu |

If you cannot write a specific sentence, the permission is probably not needed; remove it and re-run `manifest_check.py`.

## Privacy disclosures and policy

- Base every answer on the code: search for `fetch`, `XMLHttpRequest`, `WebSocket`, `sendBeacon`, analytics libraries, `chrome.storage.sync` (data leaves the device through the user's browser sync), cookies and identity calls.
- The policy says what is collected, why, where it goes, how long it is kept, who it is shared with, and how the user can delete it. "We collect nothing" is acceptable only if true for every build.
- Data must travel over HTTPS. Collecting browsing activity needs a user-facing reason tied to the single purpose, and personal or sensitive data needs prominent disclosure and the user's consent before collection.
- The policy URL goes in the dashboard's privacy field and must be reachable.

## Listing copy

- Lead with what the extension does for the user. Leave out how it is built (APIs, frameworks).
- No keyword stuffing, no lists of unrelated brands, no claims of endorsement.
- The title and description must match what the extension actually does; reviewers compare them.

## The package

- Zip the built folder, with `manifest.json` at the root of the zip.
- Leave out `.git`, `node_modules`, source maps you do not want public, test files, `.env` files and any secret. Search the folder for keys and tokens before zipping.
- Keep code readable. Minification is fine; obfuscation (encoded strings, packed logic) is a rejection.
- Every file the manifest or a page names must be present, with the same case; the store's servers are case-sensitive even if the development machine is not.

## Common rejection codes

The store labels violations with a colour and an element. The ones that most often hit a first submission:

| Code | Meaning | Fix |
|---|---|---|
| Purple Potassium | Permissions requested but not used, or broader than the features need | Remove or narrow; prefer `activeTab` and optional permissions |
| Blue Argon | Remotely hosted code under Manifest V3 | Bundle all code; fetch data only |
| Red Titanium | Obfuscated code | Ship readable or merely minified code |
| Yellow Zinc | Missing or poor title, description, icon or screenshots | Complete the listing; real 128 px icon and screenshots |
| Yellow Magnesium | Does not work as described (missing files, errors) | Test the exact zip in a fresh profile |
| Red Magnesium (and related red codes) | More than one purpose | Split, or cut the unrelated feature |
| Purple Lithium | Privacy policy missing or unreachable | Host it and put the URL in the privacy field |
| Purple Nickel | Data collected without prominent disclosure and consent | Add a clear in-product notice and opt-in |
| Purple Copper | User data sent insecurely | HTTPS only; no personal data in URLs |

When the owner shares a rejection, read the exact code and quoted reason, fix that issue in the code or listing, re-run the linter, re-test the zip, and draft a short factual reply for the owner to send.
