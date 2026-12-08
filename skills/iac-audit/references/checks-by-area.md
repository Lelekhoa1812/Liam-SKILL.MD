# Area checks: IaC, drift, secrets, networking, IAM

Read this when a review needs more than the static scan: the questions to ask, the evidence to collect, and the read-only commands. Each area lists challenge questions, evidence, and commands. Every command here is read-only by design, and each one must still be run only under the safety rules in SKILL.md.

## Contents

- [Read-only credentials](#read-only-credentials)
- [IaC code and plans](#iac-code-and-plans)
- [Drift](#drift)
- [Secrets](#secrets)
- [Networking](#networking)
- [IAM](#iam)
- [Commands never to run](#commands-never-to-run)

## Read-only credentials

Ask for these roles before any command that calls a cloud API. Refuse admin credentials.

| Platform | Role set |
|---|---|
| AWS | SecurityAudit plus ReadOnlyAccess, plus a service-specific read role for Access Analyzer and Backup where those are reviewed |
| Azure | Reader plus Security Reader |
| GCP | Viewer plus Security Center Viewer |
| Kubernetes | A read-only ClusterRole with no read on `secrets` |
| GitHub | A fine-grained token with read on contents, actions and administration metadata |

Record the credential identity used (role name) and whether it was confirmed read-only.

## IaC code and plans

**Challenge questions**

- Which scanner is the source of truth, and do its rule IDs map to the team's baseline? Are exceptions tracked with an owner and an expiry, or only skipped inline?
- Does the scan run on the plan JSON (resolved values, modules expanded) or only on the HCL? Raw HCL misses values computed at plan time. Prefer plan JSON for accuracy, and treat the file as sensitive.
- Are modules pinned to a version or commit? Are providers version-constrained, with a lock file committed?
- Does any suppression lack a reason? How many suppressions exist, and when were they last reviewed?
- Does the plan show deletions or replacements of stateful resources (databases, buckets, KMS keys, IAM roles)? Is there a `prevent_destroy` guard?
- Is state remote, encrypted, locked and access-controlled? Do not print state contents to check this.

**Evidence to collect**

- Scanner name, version, rule set, and the exact command used.
- Counts of findings by severity, and counts of suppressions with and without reasons.
- The plan summary: create, update, delete and replace counts by resource type (from `scripts/plan_summary.py`).
- Provider and module version pins.

**Read-only commands**

```text
terraform fmt -check -recursive                     # reports formatting only; writes nothing
terraform show -json tfplan.bin > plan.json         # reads a saved plan file; treat plan.json as sensitive
terraform state list                                # lists addresses only; never `state show`
```

Run `terraform validate` only after `init`, which runs provider code. Treat it as a sandbox-only step (see SKILL.md, rule 2). Scanners that read code without executing it are the default: see [tools.md](tools.md).

## Drift

Drift is the difference between the code and the real resources, caused by changes made outside Terraform (console edits, break-glass access, scripts).

**Challenge questions**

- When was drift last checked, and does the check compare against the real cloud, not only the state file?
- Who has console or CLI write access outside Terraform, including break-glass roles?
- Does a drift report create a ticket with an owner, or is it only logged?

**Evidence**

- The last refresh-only plan output: change count and resource addresses.
- The list of drifted resources.
- Change-log events for manual changes to those resources. The specific query was not verified, so check the cloud's own audit log documentation before writing one.

**Command, with a gate**

```text
terraform plan -refresh-only -detailed-exitcode -no-color
```

This is a refresh-only plan, so it should not change infrastructure. It still needs `init` (which runs provider code) and real credentials, so run it only in the sandbox with read-only credentials and explicit approval. Check the flags with `terraform plan -help` before use. Do not run `terraform refresh`, and do not run `apply -refresh-only` in an audit.

## Secrets

**Challenge questions**

- Where are secrets stored (a managed secret store, Vault, or a cloud KMS-backed store)? Are any secrets in Git history, Terraform state, CI variables, container images or env files?
- Are secrets rotated on a defined cadence, and is rotation automated?
- Do application identities use workload identity or OIDC rather than static keys?
- Are secret access logs enabled and reviewed?

**Evidence**

- Secret scanner output on the repository and its history. gitleaks and trufflehog are examples whose flags were not verified, so check `--help` before use.
- Count of static cloud keys, and their last-used dates.
- Rotation dates for secrets in the store.
- IAM policies on the secret store (names and principals only).

**Read-only commands (names and metadata only)**

```text
aws secretsmanager list-secrets --query 'SecretList[].{name:Name,rotation:RotationEnabled,last:LastRotatedDate}'
aws iam list-access-keys --user-name <user>         # metadata only; never prints secret keys
gh secret list --repo <owner>/<repo>                # names only
```

Never run `aws secretsmanager get-secret-value`, `kubectl get secret -o yaml`, or `terraform state show` on sensitive resources during an audit.

## Networking

**Challenge questions**

- Which services are publicly reachable, and is that intentional and documented?
- Are databases and internal APIs reachable only on private endpoints? Is public access blocked on each resource?
- Is there default-deny at the network and pod level, with explicit allow rules?
- Is egress controlled (NAT, firewall, allow-list)? Are DNS and metadata endpoints protected?
- Is identity enforced on every hop (mTLS or tokens), not only at the perimeter?

Zero-trust, private endpoint and PrivateLink reference material was not checked. Treat these questions as prompts, and cite a primary source before stating a rule.

**Evidence**

- Public IP and public endpoint inventory.
- Security group and firewall review: `0.0.0.0/0` and `::/0` on ports other than web ports.
- Private endpoint configuration.
- Network policy inventory, where Kubernetes is in scope.

**Read-only commands (AWS)**

```text
aws ec2 describe-security-groups --query 'SecurityGroups[?IpPermissions[?IpRanges[?CidrIp==`0.0.0.0/0`]]].{id:GroupId,name:GroupName}'
aws ec2 describe-vpc-endpoints
```

## IAM

**Challenge questions**

- What is the CIS benchmark and version for each account, and what is the pass rate with exceptions listed? (The benchmark versions must be checked on the CIS site for the cloud in scope.)
- Is root MFA enabled, with no root access key? Are there console users without MFA?
- Which roles can be assumed cross-account, from where, and under what external ID or conditions?
- Are there IAM policies with `Action: *` or `Resource: *` on production, or `iam:PassRole` granted broadly?
- Are there unused roles, access keys or passwords? When was each last used?
- Is public access blocked at the account level for storage? Are audit logs (CloudTrail, Activity Log, Audit Logs) enabled in all regions and protected from tampering?
- Is encryption on by default, and are keys rotated?
- Are guardrails (service control policies, Azure Policy, organisation policies) in place to stop regression?

**Evidence**

- A benchmark report from a read-only scanner (see [tools.md](tools.md)).
- The IAM credential report (generating it is a read call).
- Access Analyzer findings, where AWS Access Analyzer is enabled.
- Inventory of guardrail policies.
- Status of audit logging.

**Read-only commands (AWS)**

```text
aws iam get-account-summary
aws iam get-credential-report                       # generates the report; read in effect
aws accessanalyzer list-analyzers
aws accessanalyzer list-findings-v2 --analyzer-arn <arn>
aws cloudtrail describe-trails
aws s3control get-public-access-block --account-id <id>
```

`aws accessanalyzer validate-policy` takes a policy type value that was not verified. Check it with `aws accessanalyzer validate-policy --help` before use.

**Read-only commands (Azure and GCP)**

```text
az role assignment list --all -o table
gcloud projects get-iam-policy <project> --format=json
gcloud organizations get-iam-policy <org-id>
```

`az policy state summarize` was not verified. Check it with `az policy state summarize --help` before use.

## Commands never to run

These are forbidden during an audit, whatever the user asks, unless the user takes the action themselves outside this skill:

- Any `apply`, `destroy`, `import`, `state rm`, or `refresh` in Terraform or OpenTofu.
- `kubectl apply`, `patch`, `edit`, `delete`, `create`, `exec` or `cp`.
- `helm install`, `upgrade` or `uninstall`.
- Any cloud CLI verb that creates, updates, deletes, puts or attaches: for example `aws ... create|update|delete|put|attach`, `az ... create|delete`, `gcloud ... create|delete|add-iam-policy-binding`.
- `gh api -X POST`, `PUT`, `PATCH` or `DELETE`.
- Any secret-reading command listed under Secrets above, and `env`.
