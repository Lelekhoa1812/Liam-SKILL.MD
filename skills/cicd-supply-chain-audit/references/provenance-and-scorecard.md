# Provenance, OIDC trust and Scorecard

Read this when the audit covers how releases are built and signed, when it reviews OIDC trust for cloud deploys, or when it cites an OpenSSF Scorecard result or a SLSA level.

## Contents

1. SLSA Build levels (v1.2)
2. OIDC trust scoping
3. OpenSSF Scorecard
4. Release signing and provenance checklist

## 1. SLSA Build levels (v1.2)

Cite SLSA v1.2 only. Research found the v1.0 levels page marked as retired, with v1.2 as current. The v1.2 Build track levels, as the research states them:

- **L1.** Provenance exists and identifies the output by digest. Completeness is best effort.
- **L2.** Provenance is authentic and signed by the platform. The build runs on a hosted platform, not on a developer's workstation.
- **L3.** Provenance is unforgeable by tenants. The signing secret is not accessible to user build steps. Builds are isolated and ephemeral, and resist cache poisoning.

Use only these three levels when you write a finding. Research did not confirm any other level, so do not cite one.

How to assess a claim:

1. Ask what the team says its level is, and where it came from.
2. Check that the release has a provenance record for each artifact, and that the record names the artifact by digest (L1).
3. Check that the build ran on the hosted platform and that the signing identity comes from the platform, not from a repository secret (L2).
4. For L3, check that no user build step can read the signing material, and that the build environment is ephemeral. Research does not give a verification command for this. Check the provenance tooling's `--help` or documentation before use. Mark any item you could not verify as Unverified.

Do not award a level from the presence of a file. A signature with a key that a build step can read is not L3, whatever the badge says.

## 2. OIDC trust scoping

OIDC lets a workflow get a short-lived cloud credential instead of storing a long-lived key. The cloud trust policy decides which workflow runs may get the credential. Research:

- The OIDC token carries claims such as `sub`, `aud` (defaults to the owner URL), `repository_id`, `repository_owner_id`, `environment`, `ref`, `job_workflow_ref`, `event_name` and more.
- Always define at least one trust condition. Without one, untrusted repositories may be able to obtain tokens.
- Scope the trust with `sub`, `aud`, `repository_id` and `job_workflow_ref`. Filter `event_name` where the cloud supports it.
- Customising `sub` replaces the default format. Create the matching cloud condition first, then change the customisation, or the trust stops matching.
- Repositories created after 15 July 2026 use the immutable subject format (`repo:OWNER@OWNER_ID/REPO@REPO_ID:...`) by default. Older repositories keep the old format unless they opt in. A trust policy written for the old format may stop matching, or may be wider than intended.

Review each trust policy against this list:

| Check | Finding when |
|---|---|
| At least one condition exists | The policy has no condition on the subject or audience. Critical. |
| `sub` names this repository | The condition is a wildcard over an owner or over all repositories. High. |
| Branch or environment is restricted | Any branch can deploy to production. High or Medium depending on the environment's protection. |
| `aud` is set | The audience is unrestricted. Medium. |
| `job_workflow_ref` is set where a reusable workflow is the caller | Any workflow in the repository can assume the role. Medium. |
| Subject format matches the repository's format | The policy uses the old format for a new repository, or is broader than the current format needs. Medium. |

Research gives Critical for a policy with no trust condition and does not grade the other rows; the levels in the table are scanner-style judgement, so state them as judgement in the report.

The scanner only reports that `id-token: write` is present (`OIDC-PRESENT`). It does not read the cloud policy. Read the policy with your cloud's read-only command, and check its `--help` first.

## 3. OpenSSF Scorecard

Scorecard runs a set of checks against a repository and reports a result for each. Research recorded these check names: Dangerous-Workflow, Webhooks, Binary-Artifacts, Branch-Protection, Code-Review, Dependency-Update-Tool, Maintained, Pinned-Dependencies, Signed-Releases, SAST, Token-Permissions, Vulnerabilities, Fuzzing, SBOM and Security-Policy.

Risk levels that research confirmed on the official page:

- Dangerous-Workflow: Critical.
- Webhooks: Critical.
- Token-Permissions: High.

Research did not confirm the risk levels for the other checks, and it found the numeric weights (10, 7.5, 5, 2.5) only in a glossary, so treat them as UNVERIFIED. Read the official checks page for any level you cite.

Run it only with the read-only form below, and check `--help` first, because research did not verify these flags:

```text
scorecard --repo=github.com/<owner>/<repo> --format=json   # UNVERIFIED flags: check --help before use
```

Rules for using the result:

- Report the score as a signal from one tool, not as the security verdict. Scorecard checks a fixed set of properties.
- A failing check tells you what to look at. Confirm it in the workflow or the settings before you report it.
- Note the Scorecard version and the date of the run.

## 4. Release signing and provenance checklist

Work through each item and record checked, not checked, or not applicable.

1. Release artifacts are listed, with the build that produced each one.
2. Each artifact has a digest, and a provenance record names that digest (SLSA L1).
3. The build ran on the hosted platform, and the signing identity is the platform's (SLSA L2).
4. No user build step can read the signing key or the signing identity (SLSA L3).
5. Production deploys run in an environment with required reviewers and branch restrictions (section 2 of [checks.md](checks.md)).
6. The release workflow's `permissions` grant write only to the jobs that publish.
7. Any dependency with a pinned version is also updated by an automated process (research pitfall: pinning without an update path goes stale; a May 2026 post says pinned actions never update without Dependabot, which research treats as an anecdote).
8. Dependency lockfiles are committed and used by CI. This is UNVERIFIED for application ecosystems; the research covered lockfiles only for Terraform providers. Do not cite a standard for it.
