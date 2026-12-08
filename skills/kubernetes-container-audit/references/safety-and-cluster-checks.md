# Safety, cluster checks and output template

Read this before any cluster command, before writing the output, or when credentials or data egress are unclear.

## Contents

- Read-only cluster checks
- Forbidden commands
- Credentials and data egress
- Output template
- Remediation order
- Stop conditions

## Read-only cluster checks

Run only these, and only against the cluster context and namespaces the user named. Each check is read-only. The flags come from each tool's primary documentation; check `--help` if your version differs.

```bash
# Pod Security Admission labels per namespace (enforce, audit, warn)
kubectl get ns -L pod-security.kubernetes.io/enforce,pod-security.kubernetes.io/audit,pod-security.kubernetes.io/warn

# PodDisruptionBudgets and NetworkPolicies across the named namespaces
kubectl get pdb -A
kubectl get networkpolicy -A

# Workload specs for the scanner. Write to a scratch directory outside the repo,
# scan it, then delete it. The output can hold literal env values.
kubectl get deploy,sts -A -o yaml > <scratch-dir>/workloads.yaml

# RBAC of one service account, to confirm it cannot read secrets
kubectl auth can-i --list --as=system:serviceaccount:<ns>:<sa>
```

Reasons for the choices:

- The output format is YAML because the scanner reads block-style YAML. JSON is flow style, which the scanner reports as not parsed, so JSON output gives no useful findings.
- The namespace labels show what admission enforces. A label in `audit` or `warn` mode only reports.
- The scratch copy is deleted after the scan because workload files can hold sensitive literal values.
- Do not widen a scope the user did not name.

## Forbidden commands

Never run these during an audit. Reason: each one changes cluster or chart state, or reads secret values.

- kubectl: `apply`, `patch`, `edit`, `delete`, `create`, `exec`, `cp`, and any other verb that writes, such as `replace`, `scale`, `label` or `annotate`.
- kubectl reads of secret values: `get secret`, `describe secret`, and any `-o yaml` or `-o json` on Secret objects.
- helm: `install`, `upgrade`, `uninstall`, and `get values` on a release (it can print secret values supplied to the chart).
- docker: `build`, `push`, `run`, `pull`. Inspect only images already present locally (`docker image inspect`, `docker history`).
- Shell: `env` or `printenv` in a context that holds credentials.

## Credentials and data egress

- Use a read-only kubeconfig context: a ClusterRole that can read the named resources but not secrets. If you only have a broader context, stop and ask for a read-only one. Reason: a read role limits what a mistake can expose.
- Record in the output which context and role were used, and whether it was read-only.
- Before running a tool that uploads data or downloads check data (Trivy, Kubescape, a SaaS-backed scanner), confirm the user allows manifests to leave the machine. Reason: manifests can contain internal names and, in mistakes, values.
- Never send a rendered manifest that contains secret values to an external service.

## Output template

Keep every finding's evidence redacted: names and line numbers, never values.

```markdown
# Kubernetes and container audit: <scope>

- Date / auditor (agent and version) / requester
- Scope: paths, cluster context, namespaces (named explicitly)
- Credentials used: <context and role; read-only confirmed Y/N>
- Tools and versions: <manifest_scan.py; companion tools with --version>
- Commands run: <list; all read-only confirmed>
- Limits: <the scanner's limits and what was not checked>

## Summary

- Overall posture: <one line>
- Counts: Critical n / High n / Medium n / Low n / Info n
- Top three risks in plain English, with impact

## Findings

### [F-01] <title>: <Severity>, <Confidence>

- Scope: <file:line, namespace/workload, or container name>
- Evidence: <scanner check ID and message, redacted>
- Why it matters: <impact in one or two sentences>
- Proposed fix: <specific change; nothing applied>
- Owner: <unknown until assigned> | Exception: <none, or reason, owner, expiry>
- Standard: <PSS Restricted control, or the judgement basis from references/checks.md>

## Positive controls observed

- <control and evidence, for example runAsNonRoot set at pod level>

## Not checked or unverified

- <item and reason, including Helm or Kustomize output not rendered, and any PSS Baseline citation not confirmed>

## Remediation order

1. Critical findings
2. High findings
3. Medium findings, grouped by workload
```

Reasons for the template's shape:

- Positive controls appear because a clean run means only that the checked rules passed.
- Owner and expiry matter because an accepted risk without an owner and expiry is an undated exception.
- "Not checked" comes before the remediation order so the reader sees the limits before trusting the findings.

## Remediation order

Order by severity first, then by how many workloads a fix covers. Present every fix as a proposal and do not apply it. Reason: the owner of a workload decides the change, and an audit that edits manifests has changed the thing it was meant to judge.

## Stop conditions

Stop and ask the user if any of these holds:

- A finding suggests an active compromise, such as an unknown privileged workload running in a production namespace.
- A command would need a write verb, or the only available credential is broader than read-only.
- The scope is ambiguous, or the audit would have to enumerate namespaces or repositories the user did not name.
