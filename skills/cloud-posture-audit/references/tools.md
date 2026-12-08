# Tools and standards to cite

Read this when choosing a scanner or benchmark for a cloud audit, or before citing a tool, a benchmark version or a framework in a finding. Check each tool's own documentation before use, because CLIs and status change.

## Contents
- Scanners and benchmarks
- Cost tools
- Reliability and observability references
- Tools that are not verified
- Rules for citing

## Scanners and benchmarks

| Tool or standard | Status (source) | Read-only notes | Use for |
|---|---|---|---|
| Prowler | Supports 17 providers including AWS, Azure, GCP, Kubernetes, GitHub, Cloudflare and Vercel; about 1,600 checks in the per-provider table; 50 compliance frameworks for AWS [P] | Read-only permission requirements and the AWS command form were not confirmed [U]. Check `--help` first. | Benchmark-style posture report |
| ScoutSuite | Point-in-time, API-driven, HTML report for AWS, Azure and GCP; alpha for others [P] | The page does not say whether it is read-only [U]. | Posture snapshot |
| Steampipe | SQL over cloud APIs through plugins; more than 2,000 tables; AGPL-3.0 [P] | Read-only behaviour and benchmark mods were not confirmed [U]. | Ad-hoc inventory queries |
| Cloud Custodian | CNCF Incubating; YAML policies with resource, filters, actions and mode [P] | It is an enforcement tool. Run only `custodian validate` and `custodian run --dryrun`. Never run it without `--dryrun` in an audit. | Policy checks in CI, not the audit itself |
| IAM Access Analyzer | Unused-access findings, policy validation, custom policy checks [S, AWS docs snippets] | Billed per analysed role or user per month [S]. | IAM least privilege |
| CIS Benchmarks | Current versions listed on the CIS site [P]: Kubernetes 2.1.0, EKS 2.1.0, EKS Auto Mode 1.1.0, AKS 2.1.0, AKS Automatic 1.0.0, GKE 2.1.0, GKE Autopilot 2.1.0, OKE 2.0.0, OpenShift 2.0.0 | Search results gave different numbers. The CIS site is authoritative. | Cite the exact version |
| Azure Well-Architected | Five pillars: Reliability, Security, Cost Optimization, Operational Excellence, Performance Efficiency [P] | Also has an Architecture Review assessment tool [P]. | Pillar-based review |
| AWS Well-Architected, Reliability pillar | Read [P]. The Security pillar was not read [U]. | | Reliability definitions |
| Google Cloud Architecture Framework | Not fetched [U]; the fetch redirected. | | Do not cite until checked |

## Cost tools

- **Infracost** [P]: estimates for Terraform, Terragrunt, CloudFormation and AWS CDK, covering over 1,100 resources across AWS, Azure and GCP; PR comments through CI. Usage-based costs such as S3 and Lambda, and the rule that an estimate is not spend, come from search snippets [S]. Infracost's pricing lookup is an outbound data flow, so get the user's yes first (see [safety-and-evidence.md](safety-and-evidence.md), section 6).
- **FinOps Framework** [P]: three domains: Understand Usage and Cost, Quantify Business Value, Optimize Usage and Cost. Use the domain names when grouping findings.
- **Native tools**: the cost-and-usage, compute-optimizer and idle-resource commands in the catalogue are the audit's own evidence.

## Reliability and observability references

- **Google SRE Workbook**: Chapter 5 "Alerting on SLOs" gives the multiwindow burn-rate table [P]; `scripts/burnrate.py` reproduces it. Chapter 2 "Implementing SLOs" gives the three conditions for an error-budget approach [S].
- **Principles of Chaos Engineering** [P]: five advanced principles, including building a hypothesis around steady-state behaviour and minimising blast radius. The search results had a four-principle summary; the primary page is authoritative.
- **OpenTelemetry Collector** [P]: component categories and per-component stability (see the component's README).
- **Sloth and Pyrra** [S]: generators of Prometheus SLO rules, from secondary sources only.

## Tools that are not verified

- **Dockle, tflint, zizmor, Checkov flags, KICS flags**: named in the research with open questions. They are outside this skill's cloud scope. Use them only after checking their own `--help` or documentation.
- **tfsec and Terrascan**: tfsec is being folded into Trivy and Terrascan is archived (Nov 2025) [P]. Do not recommend Terrascan for new work. Flag any finding that depends on it as legacy.

## Rules for citing

- Cite a benchmark with its exact version and the URL you read. A version number from memory or a snippet is not a citation.
- Cite a limit with the page it came from and the date you read it. Vercel's page was dated 2026-08-24 in the research; check again before quoting it.
- Name the rule set in the report. "Prowler passed" is not a posture; "Prowler CIS AWS check set at version X passed, 12 exceptions listed" is.
- When two sources disagree, say so in the report and quote the primary source.
