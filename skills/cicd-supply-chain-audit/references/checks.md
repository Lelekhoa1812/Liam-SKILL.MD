# Check catalogue for CI/CD audits

Read this when you run the scanner, interpret one of its rule IDs, or plan the manual checks it cannot do.

## Contents

1. Scanner rules
2. Manual checks the scanner cannot do
3. Read-only commands
4. Limits of the scanner

## 1. Scanner rules

Each rule is one line in the report: `file:line: SEVERITY RULE: message`. Severities follow the scheme in [severity-and-template.md](severity-and-template.md). The scanner's severities are candidates. Open the file at the line, confirm the finding, and set the confidence before you report it.

| Rule | Severity | Fires when | Why it matters |
|---|---|---|---|
| `ACTION-UNPINNED` | High in a job with write, `id-token` or environment access; Medium otherwise | A `uses:` reference is not a 40-character commit SHA. A `docker://` image has no `@sha256:` digest. Local `./` actions are skipped. | Research: pin actions to a full commit SHA. Unpinned actions in deploy jobs are rated High. |
| `PERM-MISSING-TOP` | Medium; Info when every job sets its own `permissions` | No top-level `permissions:` block and not every job has one. | Research: default `GITHUB_TOKEN` should be read-only, with write granted per job. Without the block, the default comes from repository settings the file does not show. |
| `PERM-WRITE-ALL` | High | `permissions: write-all` at workflow or job level. | Research: write-all default token rated High. |
| `PERM-WRITE-TOP` | Low | A write scope at workflow level. | Scanner judgement: a workflow-level write applies to every job. Research prefers write per job. |
| `PRT-PRESENT` | Medium (review item) | The `pull_request_target` trigger is present. | Research: avoid `pull_request_target` unless necessary. Presence alone is not a defect. |
| `PRT-HEAD-CHECKOUT` | Critical | In a `pull_request_target` workflow, a checkout `ref:` or `repository:` uses the PR head, or a `run:` or script uses a `pull_request.head` expression. | Research: `pull_request_target` with an untrusted checkout and secrets in scope is Critical. Whether secrets are in scope depends on the job; confirm. |
| `WORKFLOW-RUN-PRESENT` | Medium (review item) | The `workflow_run` trigger is present. | It runs with default-branch privileges after another workflow. Research: use it for privilege separation and do not check out untrusted PR code in it. |
| `WORKFLOW-RUN-HEAD-CHECKOUT` | High | A checkout in a `workflow_run` workflow uses `workflow_run.head_*` values. | Research: do not check out untrusted PR code in workflows that use `workflow_run`. The High level is a scanner judgement; research gives no level. |
| `INJECT-RUN` | Critical when the expression is an attacker-controllable field; Medium for other `github.event.*` fields | `${{ github.event.* }}` or `github.head_ref` appears inside `run:` or a github-script `script:`. | Research: script injection from attacker-controlled expressions is Critical. Research: pass untrusted expressions through `env:`. |
| `SECRET-ECHO` | High | A `run:` line has a `secrets.` reference and `echo`, `printf`, `cat`, `tee` or `set -x`. | Scanner judgement. A printed secret reaches the run log. Research lists secrets echoed into logs as an audit item. |
| `CLOUD-LONG-LIVED-KEY` | High | A stored secret is passed to a key-, secret-, credential- or client-secret-like `with:` input, or to `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `ARM_CLIENT_SECRET` or `AZURE_CLIENT_SECRET`. | Research: long-lived cloud keys in secrets rated High; use OIDC. The name match is a heuristic and can miss other names. |
| `OIDC-PRESENT` | Info | `id-token: write` is granted. | Positive control. The cloud trust policy is still unchecked. See section 2. |
| `RUNNER-SELF-HOSTED` | Medium; High with `--repo-visibility public` | `runs-on` includes `self-hosted`. | Research: self-hosted runners on public repositories is an audit item. The file does not show visibility. |
| `CHECKOUT-PERSIST-CREDS` | Low | A checkout step does not set `persist-credentials: false`. | Research [S, secondary source]: set it false where no later step needs to push. |
| `PARSER-LIMIT` | Info | An anchor, alias, merge key or flow mapping was found. | Those lines are not fully resolved, so check them by hand. |
| `NOT-SCANNED` | High | The file is a symlink, over 2 MB, not UTF-8, not parseable, has no `jobs:`, or has tab indentation or a multi-line plain scalar. | The file is unaudited. Treat it as a gap, not a pass. |

Exit codes: 0 when nothing reaches `--fail-on` (default high); 1 when something does; 2 for usage errors; 3 when no workflow files were found. Exit 3 means nothing was checked. Do not report it as a pass.

## 2. Manual checks the scanner cannot do

Work through these in order. Record each as checked, not checked, or not applicable.

1. **Default token and repository Actions settings.** Read the repository's Actions permissions with a GET request (section 3). Check whether the default workflow token is read-only.
2. **Branch protection on the default and release branches.** Confirm required reviews and required status checks. Research lists this as an item. Read it with a GET request.
3. **Environments for deploys.** Check that production environments have required reviewers and branch restrictions. Research lists these as Medium when missing.
4. **OIDC trust policies on the cloud side.** For each job with `id-token: write`, read the trust policy with your cloud's read-only command (check its `--help` first). Research says to always define at least one trust condition, since without one untrusted repositories may obtain tokens. Look for conditions on:
   - `sub`, scoped to this repository, and to a branch or environment where possible;
   - `aud`;
   - `repository_id`;
   - `job_workflow_ref`, where a reusable workflow is the caller;
   - `event_name`, where the cloud provider supports it.
   Research: `sub` customisation replaces the default format, so create the matching cloud condition first. Trust policies written for the old subject format may stop matching or may be too broad. See [provenance-and-scorecard.md](provenance-and-scorecard.md).
5. **Secret names and history.** List secret names with `gh secret list` (names only). Scan the repository and its history for committed secrets with a secret scanner such as gitleaks or trufflehog. Research marks both tools as UNVERIFIED: check `--help` before use.
6. **Dependency update automation.** Research says pinned SHAs go stale unless something updates them, and suggests Dependabot or Renovate. Check whether a configuration for GitHub Actions updates exists. Research has not verified the configuration keys, so check each tool's configuration reference before citing it.
7. **Lockfiles and dependency manifests.** UNVERIFIED: the research did not cover lockfile hygiene for application ecosystems. Check by hand which lockfiles are committed and whether CI installs from them. Do not cite a standard for this check.
8. **Local composite actions and reusable workflows.** The scanner does not open files under `./` or the called workflow of a job-level `uses:`. Read them yourself and apply the same rules.

## 3. Read-only commands

Use GET requests only. `gh api` defaults to GET. Never add `-X POST`, `-X PUT`, `-X PATCH` or `-X DELETE`, and never run `gh secret set`.

```text
gh api repos/<owner>/<repo>/branches/<default>/protection   # branch protection (read)
gh api repos/<owner>/<repo>/actions/permissions             # Actions policy (read)
gh api repos/<owner>/<repo>/environments                    # environments and rules (read)
gh secret list --repo <owner>/<repo>                        # secret names only; no values
grep -rn "uses: " .github/workflows/ | grep -v "@[0-9a-f]\{40\}"   # unpinned references (static)
grep -rn "pull_request_target" .github/workflows/                  # trigger review (static)
```

The `grep` lines are a quick cross-check against the scanner. They are not a replacement for it, because they miss comments, block scalars and multi-line values.

UNVERIFIED tools: `zizmor` (a Trail of Bits static analyser for GitHub Actions; the homepage is confirmed, its CLI usage is not) and `scorecard`. Check each tool's `--help` or documentation before use. Do not copy flags from this file into a command without checking them.

## 4. Limits of the scanner

- **Parser.** It is a line-based reader, not a YAML parser. It does not resolve anchors (`&`), aliases (`*`), merge keys (`<<`) or multi-line plain scalars, and it does not parse flow mappings. Anchors, aliases and flow maps produce `PARSER-LIMIT` notes. Multi-line plain scalars and tab indentation produce `NOT-SCANNED`.
- **Scope.** It reads one workflow file at a time. It does not follow reusable workflows, composite actions, repository settings, environment reviewers, branch protection or cloud policies.
- **Heuristics.** Attacker-controllable fields are matched by name. Cloud secrets are matched by input or variable name. Self-hosted runners are matched by the `self-hosted` label. Expect false positives and some misses.
- **Comments.** A `#` preceded by whitespace and outside quotes starts a comment. Inside a `run:` block scalar it is shell text.
- **Clean result.** A run with no findings means the rules it has did not fire on the files it could parse. It says nothing about the parts listed above.
