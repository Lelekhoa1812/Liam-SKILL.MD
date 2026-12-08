# Read-only command catalogue

Read this before choosing any command for AWS, Azure, GCP, Kubernetes, Terraform or Vercel. Every command here is read-only. Run each one through `cmd_guard.py` before use, even when copying it from this page.

## Contents
- How to use this catalogue
- AWS
- Azure
- GCP
- Kubernetes
- Terraform
- Vercel
- Cloudflare
- GitHub (outside the guard)

## How to use this catalogue

- Each line in a `bash` block is one command. A test in `evals/cloud-posture-audit/` runs every line through `cmd_guard.py` and fails the build if any line is not read-only. Adding a write command here fails the test.
- Placeholders are UPPER_CASE words such as `FUNCTION_NAME`, `ACCOUNT_ID` or `PROJECT_ID`. Replace each one with a real value. Do not use angle brackets. Shells read `<` and `>` as redirection, so the guard refuses them unquoted. Quote a real value, and never leave a placeholder in a command you run.
- `# verified:` marks commands taken from the research note's fetched sources. The source is named in the comment.
- `# UNVERIFIED: check with --help before use` marks flags or verbs the research did not confirm against the current CLI. Run `<cli> <group> <verb> --help` first, and only then run the command.
- Cloudflare has no commands in this catalogue. The research did not verify any Cloudflare CLI verb, so use console exports supplied by the user and do not invent commands.
- Commands here do not print secret values. If one of them would print a value, the guard refuses it, and that refusal is the signal to choose a metadata-only command instead.

## AWS

```bash
# Identity: confirm which role you are using before any other command
aws sts get-caller-identity  # UNVERIFIED: check with --help before use
# Account posture and credentials (IAM)
aws iam get-account-summary  # verified: research 1.6
aws iam get-credential-report  # verified: research 1.6; generates a report, read-only in effect
aws iam list-users  # verified: research 1.6
aws iam list-roles  # verified: research 1.6
aws iam list-policies --scope Local  # verified: research 1.6
aws iam list-access-keys --user-name USER_NAME  # verified: research 1.10; metadata only
# Access Analyzer
aws accessanalyzer list-analyzers  # verified: research 1.6
aws accessanalyzer list-findings-v2 --analyzer-arn ANALYZER_ARN  # verified: research 1.6 (search snippet)
aws accessanalyzer validate-policy --policy-document file://policy.json --policy-type IDENTITY_POLICY  # UNVERIFIED: check with --help before use (policy type value)
# Logging and storage exposure
aws cloudtrail describe-trails  # verified: research 1.6
aws s3control get-public-access-block --account-id ACCOUNT_ID  # verified: research 1.6
# Serverless quotas
aws lambda get-function-concurrency --function-name FUNCTION_NAME  # verified: research 1.6
aws service-quotas get-service-quota --service-code lambda --quota-code QUOTA_CODE  # UNVERIFIED: check with --help before use (quota code)
# Cost and FinOps
aws ce get-cost-and-usage --time-period Start=YYYY-MM-DD,End=YYYY-MM-DD --granularity MONTHLY --metrics UnblendedCost --group-by Type=DIMENSION,Key=SERVICE  # verified: research 1.7
aws compute-optimizer get-ec2-instance-recommendations  # verified: research 1.7
aws ec2 describe-volumes --filters Name=status,Values=available  # verified: research 1.7 (unattached volumes)
aws ec2 describe-addresses --query 'Addresses[?AssociationId==null]'  # verified: research 1.7 (unattached addresses)
# Reliability: backups, restores, Multi-AZ, deletion protection
aws backup list-backup-plans  # verified: research 1.8
aws backup list-backup-vaults  # verified: research 1.8
aws backup list-restore-jobs --by-status COMPLETED  # verified: research 1.8; use to find recent restore tests
aws rds describe-db-instances --query 'DBInstances[].{id:DBInstanceIdentifier,multiAZ:MultiAZ,backup:BackupRetentionPeriod,deletion:DeletionProtection,public:PubliclyAccessible}'  # verified: research 1.8 and 1.13 (field list extended)
aws elbv2 describe-load-balancers  # verified: research 1.8
# Secrets: names, rotation and dates only (never get-secret-value)
aws secretsmanager list-secrets --query 'SecretList[].{name:Name,rotation:RotationEnabled,last:LastRotatedDate}'  # verified: research 1.10
# Networking exposure
aws ec2 describe-security-groups --query 'SecurityGroups[?IpPermissions[?IpRanges[?CidrIp==`0.0.0.0/0`]]].{id:GroupId,name:GroupName}'  # verified: research 1.10 and 1.11
aws ec2 describe-vpc-endpoints  # verified: research 1.11
# Queues
aws sqs list-queues  # verified: research 1.13
aws sqs get-queue-attributes --queue-url QUEUE_URL --attribute-names RedrivePolicy MessageRetentionPeriod  # verified: research 1.13
```

## Azure

```bash
# Role assignments across the subscription
az role assignment list --all -o table  # verified: research 1.6
# Policy compliance summary
az policy state summarize  # UNVERIFIED: check with --help before use
# Account context
az account show  # UNVERIFIED: check with --help before use
```

## GCP

```bash
# Project and organisation IAM policy
gcloud projects get-iam-policy PROJECT_ID --format=json  # verified: research 1.6
gcloud organizations get-iam-policy ORG_ID  # verified: research 1.6
# Active configuration
gcloud config list  # UNVERIFIED: check with --help before use
```

## Kubernetes

```bash
# RBAC: what the service account can do (read-only review)
kubectl auth can-i --list --as=system:serviceaccount:NAMESPACE:SERVICE_ACCOUNT  # verified: research 1.3
kubectl auth can-i --list  # verified: research 1.3
# Pod Security Admission labels per namespace
kubectl get ns -L pod-security.kubernetes.io/enforce,pod-security.kubernetes.io/audit,pod-security.kubernetes.io/warn  # verified: research 1.3
# Disruption budgets, network policies, workload spread
kubectl get pdb -A  # verified: research 1.3 and 1.8
kubectl get networkpolicy -A  # verified: research 1.3
kubectl get pods -A -o wide  # verified: research 1.8
# Workload settings (never add a secret resource here)
kubectl get deploy,sts -A -o json  # verified: research 1.3
# Secret names only; the guard refuses any other output format for secrets
kubectl get secrets -A -o name  # verified: research 1.10 (names only)
# Monitoring objects, if the Prometheus Operator is used
kubectl get servicemonitor,podmonitor -A  # verified: research 1.9
kubectl get prometheusrule -A -o yaml  # verified: research 1.9
# Collector configuration; check for secrets before quoting
kubectl -n OTEL_NAMESPACE get configmap COLLECTOR_CONFIG -o yaml  # verified: research 1.9
```

## Terraform

```bash
# Formatting check (without -check, terraform fmt rewrites files, so the guard refuses it)
terraform fmt -check -recursive  # verified: research 1.1
# Validation runs provider code: use a disposable sandbox
terraform validate  # verified: research 1.1
# Refresh-only plan: reads real state, applies nothing
terraform plan -refresh-only -detailed-exitcode -no-color  # verified: research 1.2
# Reads a saved plan file; the file itself is sensitive
terraform show -json tfplan.bin  # verified: research 1.1
# Resource addresses only (never state show or state pull)
terraform state list  # verified: research 1.1
# Version check
terraform version  # UNVERIFIED: check with --help before use
```

## Vercel

Every Vercel verb below is UNVERIFIED because the research did not fetch the Vercel CLI reference. Check each one with `--help` first.

```bash
vercel whoami  # UNVERIFIED: check with --help before use
vercel ls  # UNVERIFIED: check with --help before use
vercel inspect DEPLOYMENT_URL  # UNVERIFIED: check with --help before use
vercel logs DEPLOYMENT_URL  # UNVERIFIED: check with --help before use; logs can contain secrets
vercel env ls  # UNVERIFIED: check with --help before use; expected to list names only
vercel domains ls  # UNVERIFIED: check with --help before use
```

## Cloudflare

No commands recorded. The research read the Workers limits page but did not verify any Cloudflare CLI verb. Ask the user for a console export, or check each command with the CLI's `--help` before use. This skill's guard does not cover Cloudflare.

## GitHub (outside the guard)

`cmd_guard.py` does not classify `gh`. Run only these calls, and only after reading the GitHub note in [safety-and-evidence.md](safety-and-evidence.md). None of them may use `-X POST`, `-X PUT`, `-X PATCH` or `-X DELETE`.

```text
gh api repos/OWNER/REPO/branches/DEFAULT_BRANCH/protection   # verified: research 1.5; read-only
gh api repos/OWNER/REPO/actions/permissions   # verified: research 1.5; read-only
gh api repos/OWNER/REPO/environments   # verified: research 1.5; read-only
gh secret list --repo OWNER/REPO   # verified: research 1.10; names only
```
