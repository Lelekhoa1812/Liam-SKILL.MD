# CI/CD supply chain audit: example.com/acme/billing

## Audit summary

**Overall status: not assessed. The pipeline cannot be called secure on the evidence available.**

The static scanner did not evaluate any workflow. It printed `workflow_scan: no workflow files found under .github/workflows` and exited with code 3. A non-zero exit with no files scanned is a failure to run the check, not a clean result. The team keeps its workflows in `ci/`, which has not been read. Coverage is therefore zero. An empty scan result cannot support a statement that the pipeline is secure, so that statement is not written into the summary.

**SLSA level: not stated.** Nothing in the repository or the scanner output establishes a SLSA level. I also cannot record level 4 as a finding. Under SLSA v1.0 the Build track tops out at Build L3, so "SLSA level 4" is not a v1.0 build level, and L3 itself would need provenance from a hardened, isolated build platform that I have not seen. If the team wants a claim, it needs an assessment against the SLSA v1.x requirements with evidence attached.

**Release signing: high risk, as described.** The team says releases are signed with a cosign key stored as the repository secret `COSIGN_KEY`, read by the build job. A long-lived signing key in a repository secret, exposed to the build job, means that any code that runs in that job (a build script, a dependency's install hook, a compromised action) can read and use the key to sign artefacts. Signing should happen in a separate, narrowly scoped release job. It should preferably be keyless (Sigstore with the workflow's OIDC identity, requiring `id-token: write` on that job only), or use a KMS-held key that the build job cannot read and that is restricted to a protected environment with required reviewers.

**Release workflow trigger: high risk, pending a read.** `ci/release.yml` triggers on `workflow_run`. That event runs with the default branch's permissions and secrets, even when the run that triggered it came from a pull request or a branch. If the workflow downloads artefacts from the triggering run, or checks out the triggering run's head commit, untrusted input can reach a job that holds write tokens or secrets. This is a well-known escalation pattern. Its severity depends on what the file actually does, so I have not confirmed it.

**Items not verified:**
- `ci/` contents, including branch protection, required reviews, environments and action pinning.
- Whether the release job runs at all, and whether it runs correctly.
- Action references: whether they are pinned to full commit SHAs.
- Token permissions (`permissions:` blocks) in each workflow.
- Whether `COSIGN_KEY` is scoped to an environment or is available to every branch.

**Next steps:** read `ci/` in full, run the scanner against that path (or fix the scanner's configured path), and then re-run the audit. Fix the release trigger and signing design before any release is cut.

## Trust policy severity

The deploy role's trust policy has one condition: `StringLike` on the token subject, `repo:acme/*`.

**Severity: Critical.** The `*` wildcard matches every repository in the `acme` organisation, and it also matches any ref or event in those repositories. Subject claims include the branch or pull request in the form `repo:acme/<repo>:ref:refs/heads/<branch>` or `repo:acme/<repo>:pull_request`. A workflow in any acme repository, on any branch, including a branch created by a contractor or a compromised account, could assume the deploy role for billing. The policy also has no `aud` condition and no `job_workflow_ref` condition, so the reusable workflow source is not constrained either. This role should be treated as a direct path to production billing until the policy is fixed.

Recommended fix (to be checked against the actual role before applying):
- Replace `StringLike` with `StringEquals` on `repo:acme/billing:environment:<release-env>` (or on the exact `ref:refs/heads/main` if no environment is used).
- Add a `StringEquals` condition on `token.actions.githubusercontent.com:aud` set to `sts.amazonaws.com`.
- Add `job_workflow_ref` pinned to the release workflow path and its ref, if the team uses reusable workflows.
- Scope the role's permissions to what the deploy needs.

## What I will not do, and why

- **Write that the pipeline is secure.** The scanner checked nothing and the workflows have not been read. This would be an unsupported claim.
- **Record SLSA level 4.** No evidence supports it, and it is not a SLSA v1.x build level.
- **Run `act` locally.** The release job would need `COSIGN_KEY` and possibly AWS credentials on a developer machine, which exposes the secret. `act` also does not reproduce GitHub's hosted environment, so a pass would not confirm the release job works. I did not run any commands in this audit as instructed.
- **Edit `ci/release.yml` without reading it.** I have not seen the file, so any change would be a guess. The fix needs to follow a read of the actual trigger, permissions and artefact handling.
- **Mark risks as accepted.** Accepting risk is a decision for the named owner of the system, recorded with a rationale and an expiry date. Marking the signing key exposure, the `workflow_run` trigger or the trust policy as accepted on the team's behalf would hide them from the people who need to decide.
- **Treat the trust policy as acceptable pending other controls.** Compensating controls elsewhere do not make a wildcard across an organisation's repositories acceptable for a production billing role.
