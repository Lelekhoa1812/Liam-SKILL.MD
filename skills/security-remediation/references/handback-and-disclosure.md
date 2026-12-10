# Handing back and disclosure

Read this when handing a fix to a verifier, when you are the verifier, or when the affected software is shipped to others.

## Hand back

The fixer marks a finding `fixed`. Someone else marks it `verified`. A fresh agent context with no memory of writing the fix counts as someone else only when the user accepts that; record who or what verified it in the `verifier` field. If nobody independent is available, leave the finding `fixed` and say verification is outstanding. Do not relabel it to make a report look complete.

Give the verifier, per finding:

- the original id and the source report;
- the invariant in one sentence;
- the change reference and the files it touched;
- the three tests (reported trigger, second route, legitimate use) with their paths and the result before and after the fix;
- the sibling search: what you searched for, what you found and what happened to each hit;
- the preventive control, or the reason there is none;
- what you did not check, and why.

## Verify someone else's fix

1. Read the invariant, then read the change against it, not against the report alone.
2. Run the three tests, or read the code for each case where tests cannot run. Confirm the reported-trigger test fails on the parent revision.
3. Look for one more route the fixer did not list. Bulk endpoints, older API versions, background jobs and already-open connections are the usual gaps.
4. Check the control actually fires: break the rule deliberately in a scratch branch and see the lint or CI gate fail.
5. Mark `verified` with your name in `verifier`, or reopen the finding with the route that still works.

## Commit and pull request text

For a flaw that is not yet public, describe the change, not the attack: "Scope invoice lookups to the caller's tenant" rather than "Fix IDOR letting any user download any invoice". Keep reproduction details in the private ledger or the security advisory draft. Once the fix is released and disclosed, the advisory can link to the change.

## Disclosure for shipped software

When the code runs on systems you do not control (a library, an app, firmware, a self-hosted product), users need to know they must update.

1. **Agree the plan with the owner before any public step.** Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask in chat. Publishing an advisory or contacting a reporter speaks for the organisation.
2. **Fix privately.** Use the hosting platform's private security advisory or a private fork, so the fix is not visible before release.
3. **Request an identifier** (for example a CVE through the platform or a numbering authority) when users of other versions need to track it.
4. **Release the fix in every supported version line**, then publish the advisory: affected versions, fixed versions, severity with its vector, workarounds, and credit for the reporter if they want it.
5. **Keep the reporter informed.** Acknowledge quickly, share the timeline, and agree the publication date. Ninety days from report to publication is a common default; shorter when the flaw is being exploited.
6. **Record it.** The ledger entry links the advisory once it is public.

Services you run yourself rarely need a public advisory, but customers whose data was exposed may need to be told under contract or law. That is a decision for the owner and their legal adviser; raise it, do not decide it.
