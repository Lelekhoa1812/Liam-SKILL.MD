# Sources and confidence

What each decision rests on. "Verified" means a primary page was read during this work; "unverified" means from a search result or reasoning, to be checked before relying on it.

| Decision | Basis | Confidence |
| --- | --- | --- |
| Remote-debugging port ignored on the default profile from Chrome 136 | Chrome developer blog on remote debugging changes | Verified (research note) |
| Native messaging framing, 1 MiB limit to the browser, `allowed_origins` | Chrome extensions documentation, native messaging | Verified (research note) |
| Idle service workers stop; ports, events and alarms keep them alive | Chrome extensions documentation, service worker lifecycle | Verified (research note) |
| Accessibility-tree snapshots with refs | Common design in published browser-automation tools | Verified as a design pattern |
| robots.txt matching: group choice, longest match, Allow wins ties, 4xx means no restrictions, 5xx means disallow | RFC 9309 | Verified (research note); re-read before changing |
| Specific DevTools Protocol methods and fields used (`Accessibility.getFullAXTree`, `DOM.describeNode`, `Input.dispatchMouseEvent`, `DOM.setFileInputFiles` and others) | Documented protocol names | Unverified in this build: confirm each against the protocol viewer; not exercised in a real Chrome |
| Whether the accessibility tree exposes `type="password"` | Not found | Unverified, so the code reads the DOM attribute instead |
| Private Network Access behaviour for 2025 to 2026 | Not confirmed | Unverified; not relied on because no port is used |
| Chrome Web Store treatment of the debugger permission | Policy summary | Unverified; check live policy before publishing |
| Closed shadow roots and cross-origin iframes handling | Not implemented | Known gap |
