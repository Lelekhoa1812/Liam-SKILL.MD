# Cloud posture audit: SCOPE

Fill every field. Write "none" where a section is empty; do not delete the section.

- Date (UTC):
- Auditor (agent name and version):
- Requester:
- Scope: each named account, subscription, project, cluster and repository, with the environment (production, staging)
- Credential: role or principal name (redacted per the rules in safety-and-evidence.md); read-only confirmed Y or N; how it was confirmed
- Tools and versions: TOOL@VERSION for each tool and CLI used
- Commands run, in order: each command, its cmd_guard verdict, and its exit code
- Commands refused or not run: each command, and the reason
- Limits: areas not checked and why; quotas or limits that were not verifiable

## Summary

- Overall posture: one sentence
- Counts: Critical n / High n / Medium n / Low n / Info n
- Top three risks, in plain English, each with its business impact

## Findings

### F-01: TITLE (SEVERITY, CONFIDENCE)

- Scope: resource, account, cluster, file and line, or repository
- Evidence: the command output excerpt, redacted; or the file and line. Never a secret value.
- Why it matters: impact in one or two sentences
- Recommended fix: the specific change. No change was applied during the audit.
- Owner: unknown until assigned
- Exception: none, or the reason, the owner and the expiry date
- Standard referenced: the benchmark or control ID with its version, and the URL read

Repeat for each finding. Order findings by severity, then by scope.

## Positive controls observed

- Control, and the evidence that showed it

## Unverified or not checked

- Item, and the reason it was not verified (for example: "command flag not confirmed with --help")

## Remediation order

1. Critical items, in order of exposure
2. High items
3. Medium items, grouped by area
4. Low items as a batch

No fix was applied. Any change needs a separate task with the owner's approval.

---

Example finding, for format only:

### F-01: Root account has no MFA (Critical, Confirmed)

- Scope: AWS account acct-****1234, root user
- Evidence: credential report row for the root user, MFA column (value shown as reported)
- Why it matters: the root user can change billing, close the account and override guardrails; without MFA a password alone is enough.
- Recommended fix: enable MFA on the root user through the console by the account owner, then re-run the credential report.
- Owner: unknown until assigned
- Exception: none
- Standard referenced: research severity guidance (root without MFA is Critical); cite the benchmark control with its version once confirmed
