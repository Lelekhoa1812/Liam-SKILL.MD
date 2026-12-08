# Severity scheme and audit output template

Read this before you assign a severity to a finding or write up the audit output.

## Contents

1. Severity scheme
2. Confidence, scope and ownership
3. Mapping scanner output
4. Output template
5. Remediation order

## 1. Severity scheme

Use one scheme for every finding, whatever tool found it. Scanner severities are not comparable across tools, so map them to this scheme before you report.

| Level | Meaning | CI/CD examples (from research) |
|---|---|---|
| Critical | Likely compromise, data exposure or outage with a practical path. Fix before the next release or within 24 hours. | `pull_request_target` with an untrusted checkout and secrets in scope. Script injection from an attacker-controlled expression into `run:`. OIDC trust with no conditions. |
| High | Material weakness. Plan the fix in the current sprint. | `write-all` token default. Unpinned third-party action in a deploy job. Long-lived cloud keys in secrets. |
| Medium | Raises risk or cost, with compensating controls in place. | No environment reviewers on production. No provenance. |
| Low | Hygiene. | Missing `persist-credentials: false`. |
| Info | An observation, not a defect. | OIDC permission present. Anchor or alias not resolved. A positive control confirmed. |

Research also gives the scanner's rules their levels, listed in [checks.md](checks.md). Where a rule's level is a scanner judgement and research gives none, say so in the finding's "Why it matters" line.

## 2. Confidence, scope and ownership

Every finding carries three more fields:

- **Confidence.** Confirmed: you have the evidence in hand (the file and line, or command output). Likely: indirect evidence, such as a scanner hit you have not yet opened in context. Unverified: you could not check it.
- **Scope.** The repository, workflow file, job and line, or the cloud account and role name. Name the exact one.
- **Owner and exception.** Unknown until someone is assigned. An accepted risk needs a named owner and an expiry date. Without both, the finding stays open.

## 3. Mapping scanner output

- A scanner Critical or High is a candidate. Open the file at the reported line, confirm it, and set the confidence.
- A scanner Medium that is a review item (`PRT-PRESENT`, `WORKFLOW-RUN-PRESENT`, `RUNNER-SELF-HOSTED`) is a question for the owner, not a defect until someone answers it.
- `NOT-SCANNED` is a coverage gap. Record it as a limit, and review the file by hand.
- Exit code 3 from the scanner means nothing was scanned. Record CI/CD as not audited, not as clean.
- A clean scan does not show that the pipeline is secure. State which rules ran and what was out of scope.

## 4. Output template

Copy this structure. Keep the section headings.

```markdown
# CI/CD and supply-chain audit: <scope>

- Date and auditor (agent and model) / requester
- Scope: repositories, workflow files, environments and cloud roles named explicitly
- Credentials used: <role or token name, read-only confirmed Y/N>
- Tools and versions: workflow_scan.py (path and commit), other tools with version
- Commands run: <list; all read-only>
- Limits: <what was not checked, and why>

## Summary
- Overall posture: <one line>
- Counts: Critical n / High n / Medium n / Low n / Info n
- Top three risks, in plain English, with business impact

## Findings
### [F-01] <title> — <Severity> — <Confidence>
- Scope: <repo / file:line / job / cloud role>
- Evidence: <rule ID and line; redacted excerpt if needed; never a secret value>
- Why it matters: <impact in one or two sentences>
- Recommended fix: <specific change; no change was made>
- Owner: <unknown until assigned> | Exception: <none, or reason, owner, expiry>
- Standard referenced: <SLSA v1.2 level, Scorecard check, or "scanner judgement">

## Positive controls observed
- <control and evidence, e.g. "all 12 action references pinned to SHA (scanner)">

## Unverified or not checked
- <item and reason>

## Remediation order
1. Critical items, then High items, by blast radius
2. Medium items with an owner
3. Low and Info items as hygiene
```

## 5. Remediation order

Order fixes by how much damage an attacker could do, not by scanner order:

1. Anything that lets untrusted code reach secrets or a deploy credential (`PRT-HEAD-CHECKOUT`, `INJECT-RUN` with an attacker field, a trust policy with no condition).
2. Long-lived cloud keys and write-all tokens, because they stay valid after the workflow that used them has finished.
3. Unpinned actions in jobs that can write or deploy.
4. Review items and hygiene.

Do not apply any of these fixes during the audit. Write the recommended change in the finding. If the user later asks for a patch, that is a separate request, and it needs its own confirmation.
