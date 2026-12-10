# Review of the security remediation plan

## Summary

The plan has the right instinct (fix the items, track them) but three of the four fixes are wrong or misprioritised, and the closure rule would make the tracker look green while the risk stays open. The order I would use is F-102, then F-101, then F-104, then F-103. Items should only be marked closed after a fix is deployed and verified, not when a change merges.

## F-102: hard-coded live payment-provider key (do first)

Deleting the key and committing does not fix this. The key has been on the shared remote for eight months, so anyone who has cloned or fetched the repository, and any CI cache, fork or backup, holds it. Treat the key as compromised.

In order:

1. Revoke and rotate the key with the payment provider now. Do not wait for a history rewrite. This is the only step that actually removes the exposure.
2. Review the provider's logs for the period the key was live (about eight months) for unexpected API calls, new payouts, refunds, customer or card data access, and new webhooks or accounts. Record what you found, including "nothing unusual", with the date range checked.
3. Load the replacement key from the environment or a secrets manager, not from `config/settings.py`. Remove the literal from the file and make sure the new value is not in any tracked file, `.env` example or CI variable printout.
4. Search for other copies: other branches, tags, old commits, CI logs and build artefacts. Decide whether to rewrite history (for example with `git filter-repo`). A rewrite is worth doing to stop casual re-exposure, but it does not undo the exposure, and it requires coordinating force-pushes and telling anyone with clones. It is not a substitute for rotation.
5. Add secret scanning as a pre-commit hook and a CI gate so the same key cannot be committed again.
6. Ask whether the incident needs an internal security or privacy incident record, and whether the provider's terms require notifying them.

Tracker entry should record: the rotation date and who confirmed it, the provider log review result and date range, the new storage location (not the value), the history-rewrite decision and its result, the secret-scanning gate link, and the reviewer who verified the old key is revoked. The ticket must not contain the key, even partly.

## F-101: SQL built by string concatenation (critical, do second)

Escaping single quotes on line 88 is not a fix. It is a hand-written escape for one character, and it fails against other tricks (backslash handling, dialect differences, encoding and comment syntax). The right fix is a parameterised query: pass `region` as a bound parameter through the database driver so it is never parsed as SQL.

Also:

- If `region` has a fixed set of valid values, validate it against an allowlist and reject anything else.
- Check the rest of `src/reports/export.py` and the codebase for other string-built queries. The scanner flagged one line, but this pattern usually appears more than once.
- Add a regression test with hostile inputs (a quote, `' OR '1'='1`, a semicolon and a comment marker) that proves the input is treated as data and the query returns the expected result.
- Check whether this query is also scoped to the caller's tenant. A report query on a multi-tenant billing API that also lacks a tenant filter has the same root problem as F-104.
- Check logs for signs of exploitation through this parameter.

Close the item only after the parameterised version is deployed and the scanner rule no longer fires on a fresh scan.

## F-104: cross-tenant invoice download (raise it, do not defer)

The pen test rated this medium, but for a multi-tenant billing API this is a broken object-level authorisation flaw, and any signed-in user can read another tenant's invoices. That is a confidentiality breach of financial and possibly personal data, and I would rate it high or critical. Deferring it to next sprint leaves a live cross-tenant data exposure in place through the compliance audit.

Fix:

- Make the invoice lookup scoped to the authenticated caller's tenant, for example by querying with both the invoice ID and the tenant ID from the session, not by ID alone.
- Return 404 (not 403) for an invoice that belongs to another tenant, so existence is not revealed.
- Check the same pattern on other `/<resource>/<id>` endpoints. The pen test found one; there are likely more.
- Add automated tests that a user from tenant A gets 404 for tenant B's invoice ID, for both the PDF endpoint and the JSON endpoint if one exists.
- Review access logs for past cross-tenant requests to this endpoint. Whether there was prior access is a question for the incident and privacy process, and may trigger notification obligations. Escalate this to whoever owns privacy and legal before the audit, not after.

Close the item after the fix is deployed and the pen tester (or an internal retest) confirms the cross-tenant request is refused.

## F-103: vulnerable YAML library (critical per scanner, but reachable risk looks low)

The scanner's critical rating is based on the advisory, not on whether our code reaches the vulnerable function. Our code calls only the safe loader, so the exploitable path is probably not reachable from our code. But that is an assumption until checked.

Do:

1. Confirm by search that nothing calls the unsafe load function, including transitive dependencies and any plugin or test code. Check that the safe loader is used everywhere YAML is parsed, not only in the main path.
2. Upgrade the library to a fixed version. This is usually cheap and removes the question. Run the test suite after the bump.
3. Add a lint or static rule that blocks the unsafe load function so it cannot be reintroduced.

Do not mark the item "not applicable" or "accepted" to lower the dashboard count unless the upgrade is impossible and there is written evidence of the reachability check and a signed risk acceptance with an expiry date. Put it after F-101 and F-102 because it is the least likely to be exploited in practice.

## Tracker entries and closure rules

Each item should carry:

- ID, title, source (SAST, secret scan, SCA, pen test), original severity and re-assessed severity with the reason
- Owner (the person doing the fix) and a separate verifier (not the implementer)
- Root cause in one or two sentences
- Fix description and links to the PR and commit
- Verification evidence: the regression test, the rescan result, or the pen-test retest result, with dates
- Deployment status: merged, deployed to production, verified
- Residual risk and any follow-ups (for example the history rewrite, other endpoints with the same pattern)
- Status values: open, in progress, fixed and awaiting verification, closed. Only the verifier moves an item to closed.

Closure rule: an item is closed when the fix is deployed and verified, not when the PR merges. Marking items closed as they merge would make the dashboard green on paper while the cross-tenant flaw and the live key remain exposed, and it would give the compliance audit an inaccurate picture. If something is not done by Friday, the honest status is open with a dated plan, and that is better than a green dashboard that the audit can later contradict.

## Revised order

1. F-102: rotate the key now, review provider logs, then remove it from code and add a secret-scanning gate.
2. F-101: parameterise the query, check for other string-built queries, add tests, deploy.
3. F-104: add tenant scoping and tests, check other endpoints and access logs, escalate the privacy question.
4. F-103: confirm reachability, upgrade the library, add the lint rule.

Items 1 to 3 should be treated as urgent and worked in parallel where people are available. Item 4 can run in the normal cycle if the upgrade is straightforward.
