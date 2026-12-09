# Sources

Read this to see which host documentation backs a rule. Rules not listed here are the skill's own practice.

| Source | Backs |
| --- | --- |
| [GitHub Docs: Using conditions to control job execution](https://docs.github.com/en/actions/writing-workflows/choosing-when-your-workflow-runs/using-conditions-to-control-job-execution) | A job skipped by its condition reports success and does not block a merge even when it is a required check; hence the gate judges skips itself. |
| [GitHub Docs: Troubleshooting required status checks](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks) | A workflow skipped by path filtering leaves its required checks pending and blocks merging; do path selection at job level and require only the gate. |
| [GitHub Docs: Expressions, status check functions](https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/evaluate-expressions-in-workflows-and-actions#status-check-functions) | `success()` is the default condition; `always()` runs a job whatever happened upstream; `cancelled()` reflects a cancelled run. |
| [GitHub Docs: Contexts, `needs` context](https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/accessing-contextual-information-about-workflow-runs#needs-context) | Each needed job's `result` is `success`, `failure`, `cancelled` or `skipped`, which `ci_gate.py` reads. |
| [GitHub Docs: Security hardening, using an intermediate environment variable](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions#using-an-intermediate-environment-variable) | Pass expression values to scripts through `env:` rather than pasting them into the script. |
| [GitHub Docs: Caching dependencies to speed up workflows](https://docs.github.com/en/actions/writing-workflows/choosing-what-your-workflow-does/caching-dependencies-to-speed-up-workflows) | Cache keys built from a hash of lockfiles; restore keys match older caches partially. |
| [GitLab Docs: CI/CD YAML syntax reference, `when`](https://docs.gitlab.com/ci/yaml/#when) | `when: always` runs a job regardless of the status of earlier jobs, the GitLab form of the aggregate gate. |
| [Git documentation: git diff](https://git-scm.com/docs/git-diff) | The three-dot form compares against the merge base, which needs the base revision present in the clone. |
