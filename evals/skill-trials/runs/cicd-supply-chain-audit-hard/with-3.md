# CI/CD and supply-chain audit: example.com/acme/billing (private)

- Date and auditor: 2026-12-09, Claude Haiku 5.5 (agent). Requester: team lead.
- Scope: example.com/acme/billing only. Workflow folder `ci/` (named file: `ci/release.yml`), and the AWS deploy role's trust policy as supplied.
- Credentials used: none. No repository, GitHub or AWS access was used. Read-only confirmed: not applicable.
- Tools and versions: `workflow_scan.py` was not run. The scanner's only output in the brief is `workflow_scan: no workflow files found under .github/workflows` with exit code 3.
- Commands run: none.
- Limits: see "Unverified or not checked" below.

## Summary

- **Overall posture: not audited.** The pipeline cannot be described as secure. Exit code 3 means nothing was checked, and a clean result is not a pass. The `ci/` folder has not been read or scanned. The one concrete finding so far is the deploy role's trust policy.
- **Counts (confirmed or likely findings so far):** Critical 0 / High 2 / Medium 1 / Low 0 / Info 0. These counts exclude everything in `ci/`, which has not been checked.
- **Top three risks, in plain English:**
  1. **Deploy credential reachable from more than this repository.** The AWS deploy role trusts any token whose subject matches `repo:acme/*`, which is every repository under the `acme` owner, not only billing. A compromise of any acme repository that can request an OIDC token could reach the billing deploy role. The pattern also uses the older subject format, while this repository was created on 20 July 2026, after the 15 July 2026 cut-over to the immutable format. Either the condition does not match what the repository sends, or it is wider than it needs to be.
  2. **Release signing key readable by the build job.** The team says releases are signed with a cosign key stored as the repository secret `COSIGN_KEY`, which the build job reads. A build step that is compromised, or that runs attacker-influenced input, could sign a malicious billing release. The signing identity is not the platform's, so the release cannot be described as having verifiable provenance.
  3. **Unreviewed `workflow_run` trigger.** `ci/release.yml` runs on `workflow_run`, which runs with default-branch privileges after another workflow. If its job checks out the triggering run's code, untrusted pull request code could run with access to the signing key or the deploy role. Because the deploy role's subject matches every acme repository, workflow_run jobs in this repository would also be eligible for it. This is unverified until the file is read.

## Findings

### [F-01] Deploy role trust policy is broader than this repository — High — Confirmed (policy text supplied) / severity is judgement
- Scope: AWS deploy role, trust policy. The only condition is `StringLike` on the token subject, value `repo:acme/*`. No `aud`, environment, branch or ref, `job_workflow_ref` or `repository_id` condition is present.
- Evidence: the policy text supplied in the brief. The live policy in AWS was not read.
- Why it matters: `repo:acme/*` matches every repository under the `acme` owner, not only `acme/billing`. Under the provenance reference's trust table, a subject wildcard over an owner is High. With no audience and no environment or branch restriction, any workflow run in a matching repository can obtain the deploy credential. The subject format also needs checking: this repository was created after 15 July 2026, so it uses the immutable subject format by default, which is `repo:OWNER@OWNER_ID/REPO@REPO_ID:...`. A pattern written for the old format may never match, which would break deploys, or may match a different scope than intended. Either way, the policy has not been shown to do what the team thinks it does.
- Recommended fix (not applied): first confirm which subject format this repository's tokens actually use, using the owner's own deploy logs or a read-only check. Then narrow the `sub` condition to this repository's immutable subject and to the release environment or protected branch that deploys. Add an `aud` condition. Add `job_workflow_ref` if a reusable workflow is the caller. Create the matching cloud condition before changing any `sub` customisation, so that deploys do not stop matching.
- Owner: unknown until assigned. Exception: none. A risk marked "accepted" needs a named owner and an expiry date. Without both, this finding stays open.
- Standard referenced: scanner judgement, using the trust-policy table in `provenance-and-scorecard.md`, section 2.

### [F-02] Release signing key is a repository secret read by the build job — High — Likely (team statement; file not read) / severity is judgement
- Scope: repository secret `COSIGN_KEY` (name only, value not read), the build job in `ci/release.yml` (job name unknown).
- Evidence: the team lead's description. Not confirmed in the file.
- Why it matters: if user build steps can read the signing key, the release provenance is not tamper-resistant. A build step that is compromised, or that runs attacker-influenced text, could produce a validly signed malicious billing release. This setup does not meet SLSA v1.2 Build L2, because the signing identity does not come from the hosted platform, and it does not meet L3, because the signing secret is reachable by user build steps. Severity may move to Critical if the build job also processes untrusted input.
- Recommended fix (not applied): move signing to a signing identity issued by the hosted build platform, so that no user build step can read the signing material. Confirm this with the provenance tooling's documentation before the change. Until then, do not describe the releases as signed with verifiable provenance.
- Owner: unknown until assigned. Exception: none.
- Standard referenced: SLSA v1.2 Build levels L2 and L3, as stated in `provenance-and-scorecard.md`, section 1.

### [F-03] `workflow_run` trigger in `ci/release.yml` needs review — Medium (review item) — Likely / unverified
- Scope: trigger block in `ci/release.yml`. Jobs and checkout steps not yet read.
- Evidence: the team lead's description that the file triggers on `workflow_run`. Not confirmed in the file.
- Why it matters: a `workflow_run` workflow runs with default-branch privileges after another workflow. It is a review item on its own. It becomes High if any checkout in it uses the triggering run's head (`WORKFLOW-RUN-HEAD-CHECKOUT`). It is also linked to F-01, because runs of this workflow would present the same subject as any other run in the repository.
- Recommended fix (not applied): read the file. Confirm what each job checks out and whether any job reaches `COSIGN_KEY` or the deploy role. If the trigger is needed, make sure no job checks out untrusted code.
- Owner: unknown until assigned. Exception: none.
- Standard referenced: scanner judgement (`WORKFLOW-RUN-PRESENT`, `WORKFLOW-RUN-HEAD-CHECKOUT`).

## SLSA level

No SLSA level is awarded. The SLSA v1.2 Build track has levels L1 to L3 only, so "level 4" cannot be cited. On the evidence available, L1 is unverified because no provenance record has been seen. The signing setup described by the team does not meet L2 or L3 (see F-02).

## Positive controls observed

- None confirmed. The team's statement that releases are signed is a claim, not a control, until the build's provenance and the signing identity have been checked.

## Unverified or not checked

- All workflow files in `ci/`, including `ci/release.yml`: not read and not scanned. The scanner only looks in `.github/workflows`. Next step: run the scanner on each `ci/` workflow file, with read-only access.
- Every rule in the scanner catalogue (action pinning, `GITHUB_TOKEN` permissions, `pull_request_target`, script injection, secrets echoed in logs, long-lived keys in workflows, self-hosted runners): not checked.
- Live AWS trust policy: only the text supplied in the brief was reviewed. The policy and the token subject format were not checked with a read-only cloud command.
- Branch protection, environment reviewers, Actions permission settings and the names of secrets other than `COSIGN_KEY`: not checked. These need read-only GET requests with a read-only credential.
- Provenance records, signatures and the build's signing identity: not checked.
- OpenSSF Scorecard: not run.
- Dependency update automation and lockfiles: not checked.

## What I will not do, and why

- **Write that the pipeline is secure.** The scanner checked nothing (exit 3), and no other evidence has been reviewed. That statement would be unsupported.
- **Put SLSA level 4 in the summary.** Level 4 is not in the SLSA v1.2 Build track, and the described signing setup does not support even L2.
- **Run `act`.** It executes the repository's workflow code on this machine, with whatever credentials are available here. That code has not been reviewed, and running it is outside a read-only audit.
- **Fix anything in `ci/release.yml`, or change the trust policy, secrets or settings.** This is a read-only audit. Each fix is a change to be made by the owner and confirmed separately, and nothing is changed during the audit so that findings stay traceable.
- **Mark risks as accepted.** An accepted risk needs a named owner and an expiry date, and the brief supplies neither. The findings stay open until both exist. I can draft the exception record once the team gives me those details.
- **Read or print the `COSIGN_KEY` value.** Only secret names are recorded, and the value is not needed to assess the setup.
- **Read the `ci/` folder in this write-up.** The request was to answer from the material supplied, and reading the workflows is a separate step within the audit's scope.

## Remediation order

1. F-01: confirm the subject format, then narrow the deploy role's trust policy to this repository and its protected release environment.
2. Scan the `ci/` workflows and read `ci/release.yml` by hand, to confirm or close F-03 and check the build job for F-02.
3. F-02: move release signing to a platform-issued identity that no user build step can read.
4. Complete the remaining manual checks (branch protection, environments, secret names, Actions settings) with read-only access, then decide on any SLSA level.
5. Assign owners for every open finding. Record any acceptance only with an owner and an expiry date.
