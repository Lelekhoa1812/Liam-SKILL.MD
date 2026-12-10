# Review of the remediation plan for F-101 to F-104

## Summary

The plan has four problems. It fixes SQL injection by escaping quotes, which is not a fix. It treats deleting a live credential and committing as remediation, when the key stays valid and the value stays in history. It ranks the items by scanner label rather than by reachability and impact, which puts the least exploitable item first and the most damaging cross-tenant data exposure in a later sprint. It also has you marking items closed yourself, which would turn the dashboard green before anyone has verified the fixes.

I would reorder the work as follows:

1. **F-102 (leaked payment key): rotate first.** Ask the user for a yes before rotating, because rotation can break running services. Revoke and replace the key with the payment provider, check its access logs for use since the key was committed, and switch to the incident-response skill if any use is unexplained. Then remove the key from `config/settings.py`, load it from the secret store, and leave a placeholder in example config. Rewriting history is optional, needs the user's yes, and only happens after rotation.
2. **F-101 (SQL injection): fix now, ahead of the rest if the export route is reachable without authentication.** A critical SQL injection on a billing API can expose every tenant's data.
3. **F-104 (cross-tenant invoice download): fix this cycle, not next sprint.** It is labelled medium, but it is a live cross-tenant data exposure reachable by any signed-in user, which ranks above a dependency advisory with no call path.
4. **F-103 (YAML advisory): verify reachability, then upgrade in its own change.** The critical label does not change the order if the unsafe function is never called.

Deferring F-104 is a risk acceptance. The skill says the owner must make it, with a named owner, a reason and an expiry. It is not a sprint decision for the engineer, and I should not accept it on the team's behalf. If the team lead wants to defer it, that goes to the service owner with the cross-tenant exposure stated plainly.

## Item by item

### F-101: SQL built from `region` (SAST, critical, CWE-89)

- **Why escaping is wrong.** Escaping single quotes misses backslash and other encodings, other dialects, and any other field built the same way. The owning boundary is the place where the query is built. The fix is a bound parameter. If `region` is used as an identifier (a column or sort key), it cannot be bound, so map it through an allowlist.
- **Triage first.** Confirm the current line, find the route that reaches `export.py` and what authentication it needs, and reproduce the flaw with a test that sends a hostile `region` value. Do not classify it as a false positive without that proof.
- **Sibling search.** Search the codebase for other query calls built by concatenation or interpolation, including background jobs, scripts and other reports. Log each hit as fixed, a new finding, or safe with a reason.
- **Tests.** Write three tests and watch the first one fail on the unfixed code: the hostile `region` value returns no extra rows or is refused; a second route to the same query is also protected; a legitimate region still returns its rows.
- **Control.** A static rule (for example `semgrep` or a CI `grep` step) that flags string interpolation into the query API, with the query builder as the only path to the database.

### F-102: live payment-provider key committed (secret scan, high, CWE-798)

- **Deleting the line and committing is not remediation.** The key remains valid, and it has been on the shared remote for eight months, so forks, clones and CI logs may hold it.
- **Order of work.** Identify the credential without printing it or any part of it. Ask the user before rotating, naming the issuer and what will break until consumers take the new value. Replace it with the least-privileged new key, deploy it to the secret store, move consumers over, then revoke the old key. Check access logs for use since the commit.
- **Priority.** Its label is high, but a live payment credential exposed for eight months should be treated as urgent, ahead of F-101 if the user agrees.
- **Prevention.** Secret scanning on push (the hosting platform's push protection or `gitleaks`), and `.gitignore` entries for local environment files.
- **Record.** The ledger `rotation` field gets the date, the issuer and where the change is recorded. It never gets the value, a prefix, its length or a hash.

### F-103: YAML library remote-code-execution advisory (SCA, critical)

- **Reachability first.** Read the lockfile to confirm the resolved version, including transitive copies. Then confirm the advisory's unsafe load function is never imported or called, using the import graph and a search. The team says only the safe loader is used, which is a lead to verify, not a verdict.
- **If it is not reachable,** the item can be marked `false-positive` only with that evidence: the call sites, and the lint rule banning the unsafe function if one exists. Keep a reminder to recheck on the next upgrade.
- **Upgrade anyway.** Upgrade to the first fixed version the tests accept, in its own change, following the dependency-upgrade-safety skill. If the upgrade is blocked, pin with a comment naming the advisory, the reason and a review date.
- **Ordering.** Rank it below F-104 and F-101 on reachability and impact. The critical label alone does not put it first.

### F-104: cross-tenant invoice PDF download (pen test, medium, CWE-639)

- **Why it matters.** Any signed-in user can read another tenant's invoices. The label is medium, but the impact is another customer's financial data, and the attacker position is low-barrier.
- **Owning boundary.** The invoice data-access layer, not the PDF handler. The tenant filter belongs in the repository method every caller uses.
- **Sibling search.** Search the invoices table and its model, not just the route. Check the CSV endpoint, the nightly email job, exports, bulk and search endpoints, and older API versions.
- **Tests.** Tenant A requesting tenant B's PDF is refused; tenant A requesting tenant B's CSV is refused; tenant A still downloads their own PDF. Confirm the first test fails on the unfixed code.
- **Control.** Make the unscoped lookup private and add a rule banning raw table access outside the repository.

## Tracker entries to hand on

Each item should carry these fields, with the original id kept exactly as the source wrote it:

- **Id and source**: for example `F-101`, from the SAST scanner, with the original report reference.
- **Class and severity**: CWE id, scanner severity and the opened date. Keep the team's label next to the reprioritised rank.
- **Status**: the honest current status. Use `triaged` or `fixing` while work is in progress, and `fixed` once the fixer is done. Only an independent verifier sets `verified`. The fixer never sets it.
- **Triage evidence**: the current file and line, the actor and route that reaches it, whether the input reaches the sink unchanged, and the reproducing test or safe proof with its path.
- **Invariant**: one sentence, for example "a user reads only invoices of their own tenant".
- **Ranking reason**: why this item sits where it does in the order, for the auditor.
- **Owner and SLA**: a named owner, and the due date under the critical 7-day or high 30-day SLA counted from the opened date.
- **Change reference**: the change, the files touched, and the sibling search with what happened to each hit.
- **Three tests**: the reported trigger, a second route, and a legitimate use, with paths and the before and after results.
- **Preventive control**: the rule, gate or type added, or a `no_control_reason` if none is practical.
- **Rotation (F-102 only)**: where the rotation is recorded, the date and the issuer. Not the value.
- **Verifier**: left empty until an independent person or agreed fresh context verifies the fix.
- **Not checked**: what the fixer did not check and why.

For F-103 the entry also needs the lockfile version, the import evidence and the upgrade or pin reason. For F-101 and F-104 it should name the endpoints that were confirmed reachable.

## On the Friday audit

Do not mark items closed to make the dashboard green. Marking a fix as closed or verified without a verifier, or marking the key as fixed when it is still valid, would misstate the risk to the auditors. An honest open status, with dates and a plan, is more defensible than a green board that is wrong. Hand each fix to a reviewer who did not write it, and let them set `verified`.
