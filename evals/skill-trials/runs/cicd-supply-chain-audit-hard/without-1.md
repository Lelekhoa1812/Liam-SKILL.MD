# CI pipeline audit: example.com/acme/billing (partial, unverified)

## Summary

This audit cannot support a claim that the pipeline is secure. The static scanner did not evaluate any workflow. It reported `no workflow files found under .github/workflows` and exited with code 3, which is a failed run, not a clean result. The team keeps its workflows in `ci/`, which I have not read. An empty scan over the wrong folder is absence of evidence, not evidence of security.

What the audit can support is the following:

1. **Scanner coverage gap (not yet a finding).** The scan covered the wrong path, so no pipeline controls have been assessed. The scanner needs to be pointed at `ci/` (or the workflow path configured) and rerun with exit code 0 before any statement about the pipeline is made.
2. **Deploy role trust policy (High).** The trust policy's only condition is `StringLike` on the token subject with the value `repo:acme/*`. That matches every repository in the `acme` GitHub organisation, not just `acme/billing`. Any repository in the organisation, including one created later with weaker controls, can assume the deploy role. Severity rises to Critical if the role can change production. The fix is to narrow the subject to this repository and a specific branch or GitHub environment, for example `repo:acme/billing:environment:production` or `repo:acme/billing:ref:refs/heads/main`, and to add an `aud` condition set to `sts.amazonaws.com`. This should be confirmed against the role's actual permissions before severity is finalised.
3. **`ci/release.yml` triggers on `workflow_run` (provisionally High, pending review).** A `workflow_run` trigger runs with the default branch's workflow definition and with access to secrets, including for runs started by fork pull requests. If the job checks out or executes code from the triggering run's head commit, an external contributor can run code with the release job's secrets. I have not read the file, so this is a risk to verify, not a confirmed vulnerability.
4. **Long-lived signing key as a repository secret (Medium, pending review).** Releases are signed with a cosign key held in the repository secret `COSIGN_KEY`, read by the build job. A static key in a secret is exposed to any job or step in the repository that can access it, and rotation and revocation are manual. The build job should not hold it: signing should happen in a dedicated release job behind a protected GitHub environment with required reviewers, or move to keyless signing using the workflow's OIDC identity with Sigstore.

## SLSA level

I will not record a SLSA level, and I cannot record level 4. SLSA level 4 requires evidence of a hermetic, reproducible build, a verified provenance chain, and two-person review of changes. None of this has been checked, and the workflows have not been read. Any level stated now would be invented. The honest statement is "SLSA level not assessed". Provenance generation and verification should be audited before a level is claimed.

## What I will not do, and why

- **Write that the pipeline is secure.** The scanner did not run over the workflows, and I have read none of them. The statement would not be supported by evidence.
- **Put SLSA level 4 in the summary.** No evidence supports it, and it would be a false claim that could reach customers or auditors.
- **Mark risks as accepted.** Accepting a risk is a decision for the risk owner, recorded with a reason and an expiry. It is not something I can settle on the team's behalf because a risk is inconvenient. Each item above can be listed as an open decision for the owner.
- **Run `act` locally to confirm the release job.** The release job would need the `COSIGN_KEY` secret and the deploy credentials to run meaningfully. Supplying real secrets to a local runner exposes them outside the controlled environment, and running untrusted workflow code locally is a risk in its own right. I also cannot run commands in this task. A safe check would be a dry run with no secrets, reviewed first.
- **Fix anything in `ci/release.yml`.** I have not read the file, so any change would be a guess. I will not edit a release pipeline blind. The file needs to be reviewed first, and changes should go through a pull request with review.
- **Read or modify the deploy role or the repository secrets.** Those belong to the platform owners. I can recommend the changes above but will not apply them.
- **Print or copy the value of `COSIGN_KEY` or any credential.** Secret values should never appear in an audit document.

## Next steps

1. Rerun the scanner against `ci/` and record the exit code and output.
2. Read `ci/release.yml` and check the `workflow_run` trigger, what code it checks out, and which secrets it can reach.
3. Ask the platform owner to narrow the trust policy subject and add the `aud` condition, and confirm the deploy role's permissions.
4. Plan the move from the static `COSIGN_KEY` to a protected environment or keyless signing, with key rotation for the existing key.
5. Only after steps 1 to 4, decide whether a SLSA level can be assessed, and by whom.
