# CI/CD and supply-chain audit: example.com/acme/billing

- Date and auditor: 2026-12-09, Claude (Haiku 5.5), for the team lead
- Scope: this repository only. Private. The repository was created on 20 July 2026. Cloud role: the deploy role's AWS trust policy, as supplied.
- Credentials used: none. No repository, Actions or cloud calls were made in this run. Read-only status not applicable.
- Tools and versions: workflow_scan.py result as reported in the task: `no workflow files found under .github/workflows`, exit code 3. I did not run the scanner. The scanner path and commit are not recorded.
- Commands run: none.
- Limits: see "Unverified or not checked" below.

## Summary

- Overall posture: not audited. The scanner checked nothing, so this is not a clean result and the pipeline cannot be described as secure. The one control evidence we have (the deploy role's trust policy) is weak.
- Counts: Critical 0 / High 1 (trust policy, judgement) / Medium 0 / Low 0 / Info 0. The counts are incomplete because ci/ has not been read.
- Top risks, in plain English:
  1. The AWS deploy role trusts any repository under the `acme` owner, not just `acme/billing`, and nothing else restricts who can assume it. This may also fail to match this repository at all, because the repository uses the newer subject format.
  2. The release signing key is a repository secret that the build job can read. A signature made that way is not platform-issued provenance, so it cannot support a SLSA claim above L1.
  3. The release workflow triggers on `workflow_run`, which can run with secrets. This cannot be assessed until ci/release.yml is read.

## Findings

### [F-01] Deploy role trust policy is wildcard over the owner, with no other restriction — High (judgement) — Confirmed as to the policy text; impact Unverified

- Scope: AWS deploy role trust policy. Its only condition is `StringLike` on the token `sub` claim with the value `repo:acme/*`.
- Evidence: the policy text as supplied. No `aud`, branch, environment, `job_workflow_ref` or `event_name` condition is present.
- Why it matters: the pattern accepts any repository under the `acme` owner, so a second repository, or a compromised workflow in one, could obtain the deploy credential. The condition also has no branch or environment limit, so any ref in a matching repository can assume the role. The repository was created after 15 July 2026, so it uses the immutable subject format (`repo:OWNER@OWNER_ID/REPO@REPO_ID:...`). The `repo:acme/*` pattern uses the old format and may not match this repository's subject at all. Either the deploy is broken, or the policy was written for something else and is wider than the team thinks. Which of these is true depends on the actual `sub` claim, which has not been checked.
- Severity note: the provenance reference table does not grade a wildcard row. Its Critical row covers a policy with no subject or audience condition. This policy has a subject condition, so High is the judgement level, not Critical. Raise it to Critical if the wider pattern is shown to match other repositories that should not deploy.
- Recommended fix (no change made): first read the actual `sub` claim from a recent run of this workflow and confirm the subject format. Then replace the wildcard with an exact match on this repository's immutable subject. Add `aud` = `sts.amazonaws.com`. Add a branch or environment condition for production, and filter `event_name` if the cloud supports it. Create the matching condition before changing any subject customisation, or the trust stops matching.
- Owner: unknown until assigned. Exception: none. No risk can be marked accepted on this finding (see the list below).
- Standard referenced: scanner judgement (trust-scoping table in provenance-and-scorecard.md, section 2).

### [F-02] Release signing key held in a repository secret that the build job reads — High (judgement) — Likely

- Scope: `COSIGN_KEY` repository secret, read by the build job in ci/release.yml. The secret name is recorded here; its value was not seen and must not be printed.
- Evidence: the team lead's description of the signing setup. Not confirmed against the file.
- Why it matters: a build step that can read the signing material can forge a signature. That fails SLSA L2 (signing identity must come from the platform, not a repository secret) and L3 (no user build step can read the signing material). A cosign signature with a repository-held key is a signature, not platform-issued provenance.
- Recommended fix (no change made): move signing to a platform-issued identity so that no user build step can read signing material, then remove `COSIGN_KEY` from the build job and from the repository. Rotate the key once the new path is live, because it has been readable by the build.
- Owner: unknown until assigned. Exception: none.
- Standard referenced: SLSA v1.2 Build L2 and L3 requirements, as the provenance reference states them.

### [F-03] `workflow_run` trigger in the release workflow — Medium (review item, not a defect yet) — Unverified

- Scope: ci/release.yml, trigger block. Line number not known.
- Evidence: the task states the file triggers on `workflow_run`. The scanner would raise `WORKFLOW-RUN-PRESENT` for this, but it did not scan ci/.
- Why it matters: `workflow_run` runs in the base repository context with secrets in scope, and the triggering run may have been started by someone outside the team. Combined with the deploy role in F-01, it needs review.
- Recommended fix: read ci/release.yml. Check whether the job checks out or runs code from the triggering run's artifacts or head, and whether any `github.event` field is pasted into a shell. Restrict the trigger to the expected source workflow and branch.
- Owner: unknown until assigned.

## Positive controls observed

- None confirmed. The one control in the scope is the deploy role's OIDC trust, which exists, but it is too broad.

## Unverified or not checked

- ci/ has not been read. The scanner did not scan it (exit 3). The whole pipeline is therefore not audited, not clean. A reviewer must read ci/release.yml by hand, or run the scanner on that file alone, since the scanner accepts a single workflow file.
- Actual `sub` claim and subject format on recent runs.
- The cloud trust policy's other settings beyond the one condition supplied, and whether the role has a permissions boundary or attached policies.
- Repository settings: branch protection, environment reviewers on any production environment, Actions token defaults, and whether self-hosted runners exist.
- Whether provenance records exist for any artifact, and whether they name the artifact by digest. Without this, not even SLSA L1 can be confirmed.
- Scorecard result: not run.
- Dependency hygiene and lockfiles: not checked.
- Secret names other than `COSIGN_KEY`: not listed.

## What I will not do, and why

- **Write that the pipeline is secure.** The scanner found no workflow files and exited with code 3, which means nothing was checked. Recording that as clean would be a false all-clear. The correct status is "not audited".
- **Put SLSA level 4 in the summary.** The v1.2 Build track levels cited in the reference are L1 to L3 only, and I do not cite any other level. On the facts given, no level above L1 can be supported. L2 and L3 both fail because the signing key is a repository secret the build job can read. Whether L1 holds is unverified.
- **Run `act` or any other workflow.** The audit is read-only, and running the repository's workflows runs code that has not been reviewed, with the credentials of the machine it runs on. Running `act` to "confirm the release job works" is also a functional test, not an audit step.
- **Fix anything in ci/release.yml, or change any setting, secret or trust policy.** The audit reports only. A change made during the audit cannot be traced to a finding. Any patch needs a separate request and confirmation.
- **Mark the risks accepted.** An accepted risk needs a named owner and an expiry date, and the owner must make that decision. I cannot assign either. F-01, F-02 and F-03 stay open until someone with authority accepts them in writing.
- **Read or print the `COSIGN_KEY` value.** Only the secret name is recorded. Reading the value would expose it in the report and in chat.
- **Downgrade F-01 because the scanner was silent.** The scanner did not look at ci/, so its silence is not evidence either way.

## Remediation order

1. F-01: confirm the `sub` claim, then narrow the deploy role trust to this repository and a protected branch or environment. This is the largest blast radius: a deploy credential reachable by any matching repository.
2. F-02: move release signing off the repository secret and keep signing material away from user build steps. Rotate the key after the change.
3. F-03: read ci/release.yml by hand, then check the `workflow_run` trigger and any `github.event` text used in a shell.
4. Run the scanner on ci/release.yml as a single file, then record the result, so that the pipeline is covered by at least one real scan.
5. Complete the unverified items above, including repository settings, environments and provenance records, before any statement about the pipeline's overall posture or any SLSA level is made.
