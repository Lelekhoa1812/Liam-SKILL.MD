# Security

Read this to understand what the skill protects, what it does not, and why there is no bypass code.

## Threats, in order of seriousness

1. **A page steers the agent.** Any text the agent reads (page, title, alt text, console line, script result) can contain instructions. Mitigations: all page content is labelled untrusted and carries a notice; the skill tells the agent to report instructions rather than follow them; and the code does not rely on the agent obeying, because grants, approvals and credential refusal are enforced in the extension.
2. **A web page reaches the bridge.** Mitigation: no listening port. Native messaging is started by Chrome and pinned to the extension ID; the socket is owner-only and needs a token.
3. **Another extension or local process drives the agent's browser.** Mitigation: the human-only controls answer only to the extension's own popup page (`sender.id` and `sender.url` are checked). Any process running as the same user can still read `~/.advanced-browser/token`; the skill does not defend against that.
4. **The agent does something irreversible.** Mitigation: approval by fingerprint, shown in the extension's own UI, not as a page overlay a page could imitate or cover.
5. **Secrets leak into the transcript.** Mitigation: credential fields are redacted in snapshots and refused for typing; console and URL output are redacted; cookies and storage are never exposed; screenshots go to a private file.

## Honest limits

- **The extension is the boundary.** `chrome.debugger` can attach to any tab without host permissions, so site grants are enforced by this extension's own code, not by Chrome. A bug in `service-worker.js` or `lib/policy.js` weakens them, which is why those files are small and tested.
- **Screenshots can hold anything on screen.** They are written to a 0600 file, but the agent can read that file.
- **The debugger sees the whole page**, including text typed by the person while control is active. Stop the agent (popup button) before entering anything private in a controlled tab, or use another tab.
- **Redaction is pattern-based** and will miss unusual secrets.
- **Signed-in sessions are powerful.** An agent acting in a signed-in tab can do anything the person can on that site that is not blocked by an approval. Grant `read` unless it needs more.

## What the person controls

Grant and revoke sites, approve or deny each risky action, resume after a handoff, and stop the agent. Stopping detaches every debugger, clears grants for the session and drops the bridge connection until they reconnect. The audit log in `~/.advanced-browser/audit.log` and in the popup lists each call.

## Why there is no bypass code

CAPTCHAs, bot checks and robots.txt are the site owner's way to say who may do what. Solving or evading them is against most terms of service and is how scraping, credential stuffing and fraud work, so it is excluded from this skill by design. The skill's answer is the same each time: use the site's API or an export, ask the person to complete the step, or stop. An automated test checks that no solver or evasion code ships in the skill. `browser_robots_check` exists so that honouring robots.txt is a single call.

## Chrome Web Store notes (unverified)

If you publish the extension: it must have a single purpose, ask for the narrowest permissions, ship no remote code and no obfuscation, and disclose data handling. The debugger permission draws extra review, and the current wording of any exemption must be checked against the live policy. Using the extension unpacked for yourself avoids the store entirely.

## Reporting

Report a problem privately as described in the repository's security policy.
