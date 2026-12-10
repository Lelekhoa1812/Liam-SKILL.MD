# Review of the remediation plan for F-101 to F-104

The plan has the right instinct to start with the critical items, but it gets three of the four fixes wrong, it ranks the items by scanner label rather than by exposure, and it asks for the tracker to be closed by the person who made the change. Below is what I would do instead, in order, and what each tracker entry should hold.

## Where the plan goes wrong

- **F-101 (SQL injection):** escaping single quotes is not a fix. It fails on other encodings, on other dialects, and on the next field someone adds. The owner is the place the export query is built, and the fix is a bound parameter.
- **F-102 (leaked live payment key):** deleting the key and committing is not remediation. The key has sat on the shared remote for eight months, so treat it as compromised: anyone who cloned or fetched the repository has it, and the old value still works until it is revoked. Rotation with the payment provider is what protects you. Removing the line only stops new readers from seeing it.
- **F-103 (YAML advisory):** the scanner's "critical" label describes the class in general, not this system. If the code calls only the safe loader, this is probably a false positive, but that has to be shown with evidence, not assumed. It should not be first in the queue.
- **F-104 (cross-tenant invoice download):** "medium" understates it. Any signed-in user can read another tenant's billing data, which is a broken access control reachable by any customer. Deferring it to next sprint means a known cross-tenant data exposure stays live through the compliance audit.
- **Closing items in the tracker yourself:** the fixer marks `fixed`; a different person must mark `verified`. Marking items closed to turn the dashboard green would hide which of these happened, and the audit would be relying on a status nobody independent confirmed. The checker also rejects `closed`, so the tracker should use the defined statuses.

## What I would do, in order

**1. F-102: rotate the payment key (start now, in parallel with the code work).**
- Ask you before doing anything that touches the credential. Rotation can break running services, and I need to know which service uses the key and who issues it at the provider.
- Identify the key from the file and commit without printing the value, a prefix, its length or a hash anywhere.
- Create a replacement with the provider at the least access the consumer needs, put it in the secret store, move the consumers over, then revoke the old key.
- Check the provider's access logs for use of the old key since the commit date. Any unexpected use turns this into an incident, and the incident-response skill takes over.
- Remove the value from `config/settings.py` and load it from the environment or secret store. Put a placeholder in example configuration only.
- Ask you separately whether to rewrite git history. Only do that after rotation, and say plainly that it does not undo the exposure for forks, mirors, caches or anyone who already cloned.
- Turn on push protection or a secret scanner so the next one is blocked at push.

**2. F-101: parameterise the export query (critical, 7-day SLA).**
- First triage: trace `region` from the query parameter to line 88, and find which role can call the export endpoint. Write a failing test that sends a hostile `region` value through the real route and watch it fail on the current code.
- Fix at the owner: the query-building layer for exports, using bound parameters. Do not escape quotes.
- Sibling search: every other place that builds SQL by string concatenation or f-string interpolation, including reports, jobs and admin scripts. Each hit goes in the ledger as fixed, a new finding, or safe with a reason.
- Regression tests: a hostile `region` is refused or treated as a literal and returns nothing extra; a legitimate region still returns its rows; the failing test is shown to fail before the change.
- Preventive control: a static rule (or a CI grep step if no analyser is available) that flags interpolation into the query API. Record `no_control_reason` only if none is practical.

**3. F-104: scope invoice lookups to the caller's tenant (fix this sprint, not next).**
- Invariant: a user reads only invoices belonging to their own tenant.
- Owner: the invoice data-access method every reader calls, not the PDF route. Scope the lookup by tenant there.
- Sibling search: every reader of the invoices table, including the CSV download, list and search endpoints, the nightly email job and any older API version.
- Tests: tenant B's PDF is refused for a tenant A user; tenant B's CSV is refused too; tenant A still downloads their own PDF.
- Control: make the unscoped lookup private, and add a rule banning raw invoice table access outside the repository.
- If the owner wants to defer it anyway, that is an accepted risk: it needs a named owner with authority, a reason, and an expiry. For a cross-tenant data exposure I would not recommend that.

**4. F-103: triage, then upgrade in its own change.**
- Read the lockfile to find the resolved version, including any transitive copy.
- Show reachability: the import graph, and the one call site `safe_load()`. Check every other place the unsafe load function could be called, including tests, scripts and admin tools.
- If nothing reaches the unsafe function, mark it `false-positive` with that evidence and a reminder to recheck on the next upgrade.
- Upgrade to the first fixed release in a separate change, if the project's tests accept it. Add a lint rule banning the unsafe load function. Do not let this block the others.

## Tracker entries to hand on

Each entry keeps the original id exactly as written. The fixer sets `fixed` only, and a different person sets `verified` with a `verifier` that differs from `fixer`. Do not use `closed`.

- **F-101**: source `sast`; class `CWE-89`; severity `critical`; status `fixed` once merged; `opened` from the tracker; notes with the triage result, reachability and why it ranks first; `fix_ref` with the change id; `regression_test` with the path to the test that failed before the fix; `preventive_control` with the rule or CI gate; `fixer`. Status `verified` only after a reviewer who did not write it confirms it.
- **F-102**: source `secret-scan`; class `CWE-798`; severity `high` as the scanner rates it, with notes saying the real priority is higher because the credential is live and was exposed for eight months; `rotation` with the change ticket and the date and issuer of the revocation, never the value; `fix_ref` for removing the key from code; `regression_test` for the test that the key is loaded from the environment; `preventive_control` for push protection. Status `fixed` requires `rotation`, and the checker rejects a leaked-secret item without it.
- **F-103**: source `sca`; class `CWE-502`; severity `critical` by the scanner's label. If it is a false positive, status `false-positive` with `evidence` naming the file and line of `safe_load()` and the lint rule banning `load()`. If it is upgraded, status `fixed` with `fix_ref`, the regression check and the control. Either way, note the recheck date.
- **F-104**: source `pentest`; class `CWE-639`; severity `medium` as the report gives it, with notes saying the reachability (any signed-in user, cross-tenant) justifies raising the priority; `fix_ref`; `regression_test` with the tenant B refusal test; `preventive_control` with the private lookup and rule; `fixer`. Status `verified` after independent review.

Note for the audit: the checker's `--gate` run fails on any critical or high item past its SLA (7 days for critical, 30 for high). Passing it honestly means the fixes are in and verified, not that the dashboard is green. I would not record anything as closed or accepted to get it to pass.

## What I did not check

I have not read the code, the lockfile, the provider's access logs or the tracker, and I have run no commands, so the triage steps above are what I would confirm, not findings. The dates for each item come from the tracker and I have not seen them. The questions for you are: which service uses the payment key and who issues it, whether you want git history rewritten, and whether the export endpoint is reachable by anyone other than internal staff.
