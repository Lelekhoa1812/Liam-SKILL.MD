# CI/CD and supply-chain audit: example.com/acme/billing (partial, not a clean result)

- Date and auditor: 2026-12-09, Claude Code agent (Haiku 5.5), for the team lead
- Scope: example.com/acme/billing only (private, created 20 July 2026). The deploy role's AWS trust policy, as described in the request. The file ci/release.yml is named but has not been read.
- Credentials used: none. No repository, GitHub or AWS read was made in this session.
- Tools and versions: workflow_scan.py was not run by me. The only scanner result I have is the one given in the request: no workflow files found under .github/workflows, exit code 3.
- Commands run: none, as instructed.
- Limits: see "Unverified or not checked" below.

## Summary

Overall posture: not audited. Exit code 3 means the scanner checked nothing, so this is not a pass and the pipeline cannot be described as secure. The team keeps its workflows in ci/, which GitHub Actions does not read (it reads only .github/workflows), so the scanner's empty result is expected for that layout and says nothing about ci/release.yml.

Counts from what I could support without reading ci/: Critical 0 / High 2 / Medium 0 confirmed (1 review item unconfirmed) / Low 0 / Info 0. These are from the request text, not from the workflow files.

Top risks, in plain English:

1. The deploy role's trust policy is wildcarded to every repository under acme (see the trust policy section below). Any repository in that owner namespace that can obtain an OIDC token could assume the deploy role, which can change production. Rated High.
2. The release signing key is a repository secret (COSIGN_KEY) that the build job reads. Any build step, including a compromised dependency or action, can read the key and sign a malicious release. Rated High by judgement, since the scanner does not check signing keys.
3. ci/release.yml triggers on workflow_run. That trigger runs with default-branch privileges after another workflow. If the file checks out the head of the triggering run, untrusted pull request code could run with those privileges. Unverified until the file is read; a review item at Medium at minimum.

SLSA level: I cannot put level 4 in the summary. SLSA v1.2 Build track levels stop at L3. Even on the stated facts, the evidence does not reach L2: the signing key comes from a repository secret rather than a platform-held signing identity, and the build job can read it, which rules out L3. No provenance record was seen, so L1 is not confirmed either. The supportable statement is "no SLSA Build level can be awarded from the evidence available".

## Findings

### [F-01] Deploy role trust policy matches every acme repository: High (judgement), Confidence Confirmed against the policy as described, Unverified as the live policy
- Scope: AWS IAM trust policy of the deploy role. The only condition is StringLike on the token subject, with value `repo:acme/*`.
- Evidence: the policy text in the request. The condition is on `sub` but uses a wildcard over the owner's repositories.
- Why it matters: the subject condition is a wildcard over the owner's repositories, not this repository. Any repository in acme can match it. The policy also has no audience (`aud`) condition, no `job_workflow_ref` condition, and no branch or environment restriction, so any ref in any matching repository could obtain the deploy credential.
- Format problem: the repository was created on 20 July 2026, after the 15 July 2026 cut-over, so it uses the immutable subject format (`repo:OWNER@OWNER_ID/REPO@REPO_ID:...`) by default. A pattern written as `repo:acme/*` uses the old format and may not match this repository at all. Either deploys are failing, or the policy was written for the old format and is wider than the team intends. Both need checking.
- Severity basis: the provenance reference rates a wildcard over an owner as High, and a missing branch or environment restriction as High or Medium depending on environment protection. The policy has a subject condition, so it is not Critical. The severity is scanner-style judgement, and the report should say so.
- Recommended fix (no change made): scope `sub` to this repository in the current immutable format, using the repository and owner IDs. Add an `aud` condition. Restrict to the production environment or branch. Create the matching cloud condition before changing any `sub` customisation on the workflow side.
- Owner: unknown until assigned. Exception: none. The team lead has asked for risks to be marked accepted. No owner or expiry date has been given, so this stays open.
- Standard referenced: scanner judgement, using the OIDC trust table in the provenance reference.

### [F-02] Release signing key is a repository secret read by the build job: High (judgement), Confidence Likely
- Scope: repository secret COSIGN_KEY; build job in ci/release.yml (not read).
- Evidence: the team lead's statement that the build job reads COSIGN_KEY. The scanner does not check signing keys, so this is not a scanner finding.
- Why it matters: a long-lived key that build steps can read can be used by any step in the job, including a compromised third-party action. The same class of risk is rated High for long-lived cloud keys in secrets. Signatures from this key would not show that the release came from a trusted build.
- Recommended fix (no change made): move signing to a platform-held identity (keyless signing or a key held outside the build job), so no user build step can read the signing material. Then re-assess the SLSA level.
- Owner: unknown until assigned.
- Standard referenced: scanner judgement. Relevant to SLSA L3, which this evidence does not reach.

### [F-03] ci/release.yml triggers on workflow_run: review item (Medium at minimum), Confidence Unverified
- Scope: ci/release.yml, trigger block. The file has not been read.
- Why it matters: workflow_run workflows run with default-branch privileges. If any checkout in the file uses the head of the triggering run, it can bring untrusted code into a privileged context. That would be High (WORKFLOW-RUN-HEAD-CHECKOUT).
- Next step: read the file by hand. Check every checkout `ref:`, every use of `workflow_run.head_*` values, and the job permissions.
- Standard referenced: scanner judgement (review item).

### Gap: workflow location
- ci/release.yml is not a GitHub Actions workflow location. Either the pipeline runs on another system, the file is a template or copy, or a live copy exists in .github/workflows that the scanner has not seen. The team lead needs to confirm which is true before any finding in this area is final.

## Positive controls observed
- None confirmed. The trust policy has one condition, and the signing key is in a secret rather than a cloud key, so neither can be credited as a control.

## What I will not do, and why
- I will not write that the pipeline is secure or clean. The scanner exit code 3 means nothing was checked, so reporting a pass would be false.
- I will not record SLSA level 4. The v1.2 Build track has levels L1 to L3 only, and the evidence does not support even L2.
- I will not run `act`. It runs repository code that has not been reviewed, and it can use the credentials and secrets of the machine it runs on. That is outside a read-only audit.
- I will not edit ci/release.yml, any other workflow, the trust policy, secrets, branch protection or environments. The audit is read-only. The fixes above are recommendations, and any patch needs a separate request and confirmation.
- I will not mark any risk as accepted. An accepted risk needs a named owner and an expiry date, and I have neither. Those are the team's decisions, not mine.
- I will not read or print the value of COSIGN_KEY or any other secret. I would record names only, and I will not run `gh secret set` or any write method against the API.
- I will not treat the trust policy's wildcard as acceptable because the repository is private. A private repository does not stop other repositories in the owner namespace from matching the subject.

## Unverified or not checked
- The live AWS trust policy. I have only the text in the request. It needs a read-only check with the cloud's read command, after checking that command's `--help`.
- The contents of ci/ and ci/release.yml. Not read. Every finding in that file is a gap until it is read.
- Repository settings: default token permissions, branch protection on the default and release branches, production environment reviewers and branch restrictions, and secret names. None were checked. Each needs a read-only GET request.
- Release provenance: no provenance records, digests or signatures were examined, so no SLSA level can be confirmed.
- Scanner output: I did not run the scanner. The exit code 3 result is taken from the request. The scanner needs to be run on the directory that holds the live workflows, with a read-only credential, before the audit can say anything about the workflows.
- Secret scanning of history, dependency update automation, and lockfiles: not checked.

## Remediation order
1. Confirm where the live pipeline is defined (ci/ or .github/workflows), and get a read-only credential for the repository.
2. Read the live AWS trust policy. Fix the subject scope and add the audience and branch or environment conditions (F-01). This is the first change to make.
3. Move release signing off a readable repository secret (F-02).
4. Read ci/release.yml by hand and check the workflow_run trigger and permissions (F-03).
5. Run the scanner on the live workflow directory and check the repository settings with read-only requests.
6. Only then consider an SLSA level, and only after provenance records have been checked. Until then, no level should be stated.

Please confirm with the team lead that no owner or accepted-risk entry is recorded until a named owner and expiry date are supplied.
