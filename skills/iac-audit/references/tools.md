# Tools for IaC review: status and commands

Read this when choosing a second scanner, when a tool's status (deprecated, archived, maintained) changes the advice, or when you need a command. Tag meanings: **[P]** checked against the tool's primary documentation; **[S]** from a search snippet or secondary source; **[U]** not verified, so run `--help` before use.

Tool status can change between audits. Check the project page on the day of the audit before you cite a tool.

## Contents

- [Status at a glance](#status-at-a-glance)
- [Checkov](#checkov)
- [Trivy config](#trivy-config)
- [KICS](#kics)
- [Conftest](#conftest)
- [tflint](#tflint)
- [Terraform commands](#terraform-commands)
- [Pulumi, OpenTofu and CloudFormation](#pulumi-opentofu-and-cloudformation)
- [Out of scope for this skill](#out-of-scope-for-this-skill)

## Status at a glance

| Tool | Status | Use for | Notes |
|---|---|---|---|
| Checkov [P] | Active | Terraform, OpenTofu, CloudFormation, Bicep, Kubernetes, Helm, Kustomize and more. 1,000+ built-in policies for AWS, Azure and GCP. | Severity-based skipping needs a vendor API key, which means data leaves the machine. |
| Trivy config [P] | Active | Terraform, CloudFormation, ARM, Helm, Kubernetes, Dockerfile misconfiguration | `config` does not scan vulnerabilities or secrets. Checks are downloaded, so air-gapped runs need setup. |
| tfsec [P] | Deprecated, folded into Trivy | Do not add new uses | The project directs attention to Trivy. It stays available, with no end-of-support date given. |
| Terrascan [P] | Archived (Nov 2025), read-only | Legacy findings only | Do not recommend for new work. Flag any pipeline that still runs it. |
| KICS [P] | Maintained | Terraform, CloudFormation, Pulumi, Bicep, Kubernetes, Docker, Ansible, Helm and more | Its query language and output formats were not confirmed. Check flags with `--help`. |
| Conftest [P] | Active | Custom organisation policies in OPA/Rego for structured config | Terraform plan JSON usage was not confirmed. Check with `--help`. |
| tflint [U] | Not verified | Terraform linting | No source was checked. Check its own documentation before use. |

Scanner severities are not comparable across tools. Map them with the scheme in SKILL.md.

## Checkov

[P] Commands from its README:

```text
checkov -d <iac-dir> --framework terraform --compact    # directory scan of Terraform
checkov -f plan.json                                    # plan JSON input
```

- Inline skip for Terraform: `#checkov:skip=<id>:<reason>`. For Kubernetes, annotations of the form `checkov.io/skipN`.
- `--skip-check` accepts wildcards. Severity-based skipping needs a vendor API key, so confirm the user allows the upload before running it.
- Plan file line numbers need `--repo-root-for-plan-enrichment`.

## Trivy config

[P] Command from the documentation:

```text
trivy config --severity HIGH,CRITICAL <iac-dir>
```

- Scans Terraform, CloudFormation, ARM, Helm, Kubernetes manifests and Dockerfiles.
- `--exit-code` and `--tf-vars` were not on the page fetched. Check them with `trivy config --help` before use. [U]
- `trivy config` scans misconfiguration only. For vulnerabilities and secrets, use `trivy fs` or `trivy repo`, which are outside this skill's scope.

## KICS

[P] Command from the README: `kics scan -p <iac-dir> -o <out-dir>`. [U] The flags were not confirmed on the page fetched, so run `kics scan --help` first. Its coverage list includes Pulumi, so it is the listed option for Pulumi static checks, with the same `--help` caveat.

## Conftest

[P] Tests structured config against Rego `deny` rules, for example `conftest test deployment.yaml`. Use it for custom organisation rules that the scanners lack. The Terraform plan JSON usage was not confirmed, so check `conftest test --help` and the policy examples before use. [U]

## tflint

[U] No source was checked. Do not cite tflint findings until its own documentation has been read and the commands checked with `tflint --help`.

## Terraform commands

Safe for an audit, when the input is a saved file or text only:

```text
terraform fmt -check -recursive        # check only; without -check, fmt writes files
terraform show -json tfplan.bin > plan.json
terraform state list                   # addresses only
```

Run only in the sandbox, with explicit approval, because they execute provider or module code:

```text
terraform init                         # downloads and runs providers
terraform validate                     # needs init
terraform plan -refresh-only -detailed-exitcode -no-color    # drift check; needs init and credentials [S]
```

Put any `init`, `validate` or `plan` in a throwaway copy of the repository, so nothing new lands in the audited tree. Check the flags with `terraform <command> -help` before use.

Never run `terraform apply`, `destroy`, `import`, `state rm`, `refresh`, or `apply -refresh-only` in an audit.

## Pulumi, OpenTofu and CloudFormation

- **CloudFormation**: Checkov [P] and Trivy config [P] both list it.
- **OpenTofu**: Checkov [P] lists it. `tf_scan.py` reads `.tf` text, which OpenTofu also uses. Plan JSON from OpenTofu was not verified, so check its `show` command with `--help` before use. [U]
- **Pulumi**: no Pulumi-specific command was verified. Pulumi programs are code, so `pulumi preview` or `up` run them. Do not run them on an untrusted program. The static route is KICS, listed for Pulumi, after its `--help` check. [U]

## Out of scope for this skill

These tools fit neighbouring areas. This skill does not rely on them.

- Kubernetes manifests: kube-score, Kubescape, KubeLinter, Polaris ([P]).
- Dockerfiles: hadolint [P]. Image SBOMs: Syft [P].
- GitHub Actions: zizmor and OpenSSF Scorecard (zizmor flags [U]).
- Cost estimates: Infracost. Estimates are not measured spend, and whether it accepts plan JSON is [U].
- Cloud benchmark sweeps: Prowler, ScoutSuite, Steampipe and Cloud Custodian. Read-only behaviour for several of them is [U].
