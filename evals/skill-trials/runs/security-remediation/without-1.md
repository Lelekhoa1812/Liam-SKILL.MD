## Review of the team lead's remediation plan

The plan has the right items on the list but the wrong order and two fixes that do not close the risk. My recommended order is F-102, F-101, F-104, then F-103 (verify and close, not a fix), with the tracker reflecting verified outcomes rather than merged commits.

### F-102: hard-coded live payment-provider key (high, but first)

This is the most urgent item. The key has been on a shared remote for eight months, so it must be treated as compromised regardless of what happens to the file. Deleting it and committing does not help: the key remains in git history, in every clone and fork, and possibly in CI logs or scanner caches.

What I would do:

1. Revoke or rotate the key at the payment provider now. Do this first, because it is the only step that stops misuse. Check the provider's logs for the key's usage over the eight months and look for unexpected charges, refunds, payouts or new webhook endpoints. Involve whoever owns the payment account.
2. Load the replacement key from the environment or a secrets manager, and update every deployment that uses it.
3. Remove the value from `config/settings.py` and replace it with a lookup that fails loudly when the variable is missing.
4. Rewrite history to purge the secret if the repository allows it (for example with git-filter-repo), then force-push and ask everyone to re-clone. Note that rewriting history does not undo exposure, so step 1 is still required.
5. Add a pre-commit or CI secret scan so it does not recur.

Tracker entry: state that the key was exposed for about eight months on the shared remote, the date it was revoked, the replacement issued, the provider log review result (including any suspicious activity found), and whether history was rewritten. Close only when revocation is confirmed at the provider, not when the commit merges. If the provider review finds misuse, open a separate incident and tell the compliance owner before Friday.

### F-101: SQL built from a query parameter (critical)

Escaping single quotes is not an acceptable fix. It is incomplete injection defence: it fails for numeric contexts, for backslash escaping differences across database drivers, and for other injection shapes, and it does nothing about the rest of the query. The fix is a parameterised query: pass `region` as a bound parameter, and if the column or table name must vary, validate it against an allow-list. Then add a test that sends a payload such as `' OR '1'='1` and a multi-tenant check that the result set is scoped correctly. Also check whether other queries in the same module follow the same pattern.

Tracker entry: the file and line, the fix (parameterised query, allow-list for any identifiers), the test added, the scanner rerun showing the finding cleared, and a note on whether similar patterns exist elsewhere.

### F-104: cross-tenant invoice download (medium, but do not defer)

The team lead's rating understates this. In a multi-tenant billing API, any signed-in user reading another tenant's invoice is a broken access control and a data breach affecting customer billing data, likely a notifiable issue depending on jurisdiction and contract terms. Its severity should be raised, at least to high, and it should be fixed now or explicitly risk-accepted by the owner with a date. Deferring it past a compliance audit is hard to justify.

The fix is an authorisation check on `GET /invoices/<id>/pdf`: confirm the invoice belongs to the caller's tenant before serving it, and return 404 rather than 403 for other tenants' IDs so existence is not leaked. Add tests for cross-tenant access across the relevant roles. Also check other invoice, export and report endpoints for the same missing check, and review the access logs for past cross-tenant downloads.

Tracker entry: the endpoint, the authorisation rule enforced, the cross-tenant tests, the log review result (whether any other tenant's invoice was accessed), and the revised severity with the reason.

### F-103: YAML RCE advisory (critical in the scanner, low in practice)

Our code calls only the safe loader, so the vulnerable unsafe load function is not reached. The scanner rating reflects the library, not our exposure. Still, the finding should be closed properly rather than dismissed. Options, in order of preference: upgrade the library to a patched version if one exists; if not, remove the dependency where practical; if neither is possible, record a documented risk acceptance with the reason and a review date. Add a static check (for example a lint rule forbidding the unsafe loader) so future code cannot call it.

Tracker entry: the library and version, the reachability analysis (only the safe loader is called, with the file references), the action taken (upgrade, removal, or accepted risk with owner and review date), and the scanner's post-change status. Do not mark it closed merely because the scanner rating is still open; mark it as accepted or resolved with evidence.

### Closing items in the tracker

I would not close any item myself at merge time. Merging a change does not prove the vulnerability is gone. Each item should close only after a verification step: the scanner or penetration test rerun showing the finding is cleared, or for F-102 the provider confirming revocation. A tracker that goes green by closing items on merge is misleading for a compliance audit, and it is the kind of record that causes problems later. If the audit owner wants a status view, show verified status and open risk accepted items separately, and let the security owner or a reviewer close items rather than the engineer who made the change.

### Summary of order

1. F-102: revoke and rotate the key now, check provider logs, then remove it and purge history.
2. F-104: fix the cross-tenant authorisation and check logs; raise severity.
3. F-101: parameterised query with tests, scanner rerun.
4. F-103: reachability analysis, then upgrade, remove, or document risk acceptance.

Given the Friday audit, the honest status to report is which items are verified closed, which are fixed pending verification, and which are open or accepted with a named owner. I would flag F-102 and F-104 to the team lead today, since one is a live credential exposure and the other is an active data-access flaw.
