# Audit areas

Read this when planning which checks to run, or when rating a finding in posture, cost, reliability, observability, serverless or managed data. Each area lists the questions to ask, the evidence to collect and the severity guidance. Sources are marked: **[P]** fetched primary source, **[S]** search snippet or secondary source, **[U]** unverified.

## Contents
1. Cloud posture and IAM
2. Cost (FinOps)
3. Reliability: SLOs, backups, restores, Multi-AZ
4. Observability and alerts
5. Serverless and edge limits
6. Managed databases and queues
7. Secrets and networking
8. Pitfalls

## 1. Cloud posture and IAM

**Ask**
- Which benchmark applies to each account, at which version, and what is the pass rate? List every exception with an owner. The benchmark version matters because controls change between versions. [P for the CIS version list, see tools.md]
- Is MFA on for the root user, and is there no root access key? Are any console users without MFA?
- Which roles can be assumed across accounts, from which principals, and under which conditions (for example an external ID)?
- Are there policies with `Action: *` or `Resource: *` on production, or a broad `iam:PassRole`?
- Which roles, access keys and passwords have not been used recently? Use last-used dates. [S: IAM Access Analyzer unused-access findings cover roles, keys, passwords and unused services]
- Is public access blocked for storage at account level? Are audit logs (CloudTrail, Azure Activity Log, GCP Audit Logs) enabled in all regions and protected from deletion or change?
- Is encryption on by default, and are keys rotated?
- Do guardrails stop regression: SCPs, Azure Policy, Organization Policy?

**Collect:** benchmark report (for example from Prowler or ScoutSuite), the AWS credential report, Access Analyzer findings, the policy inventory, trail status, the list of cross-account trusts.

**Severity**
- Critical: root without MFA; public storage holding sensitive data; an admin wildcard on production reachable by untrusted principals; no audit trail.
- High: unused admin credentials; cross-account trust without conditions; a `PassRole` wildcard.
- Medium: missing encryption on non-sensitive data; benchmark deviation without an exception.
- Low: tagging gaps.

Access Analyzer notes [S]: recommendations are not supported where a policy uses `NotAction`; billing is per analysed role or user per month.

## 2. Cost (FinOps)

**Ask**
- Which costs are allocated to owners through tags or accounts? What share is unallocated?
- What is the unit cost (per request, tenant or transaction), and which way is it trending?
- Are non-production environments switched off outside working hours?
- Are there idle resources: unattached volumes, unused IP addresses, empty load balancers, old snapshots, idle NAT gateways?
- What is egress spend by path (cross-AZ, cross-region, internet)? Are VPC or private endpoints used for high-volume services?
- Are commitments (savings plans, reservations) used above a utilisation threshold?
- Are rightsizing recommendations acted on, with p95 utilisation as evidence?
- Is there a forecast, and are spend anomalies alerted?

**Collect:** cost by account and tag, the top 10 services, unallocated share, the idle-resource list, commitment coverage and utilisation, egress breakdown, and any pre-merge cost diff (for example Infracost, see tools.md).

**Severity** is in money, not technical risk. Agree a threshold per organisation. Example set from the research:
- Critical: spend anomaly above a set percentage with no owner.
- High: unallocated spend above a threshold; no commitment review.
- Medium: idle resources.
- Low: naming and tagging.

Pitfall: an estimate is not spend. Compare any estimate with billing data before quoting it as a cost.

## 3. Reliability: SLOs, backups, restores, Multi-AZ

**Ask**
- What are the SLIs and SLOs for each user journey? Who approved them? Is there an error budget policy with consequences? [S: SRE Workbook Chapter 2 gives three conditions: stakeholder approval, organisational commitment to use the budget in decisions, and a process to refine the SLO]
- What is the RPO and RTO for each tier, and who signed them off?
- Has a restore been done in the last N days, with the measured time against the RTO? Is the evidence stored?
- Are stateful components Multi-AZ? Look for single points of failure: one NAT gateway, one region, one DNS provider, one secret store.
- Is there a runbook per alert? Have failovers been tested, in staging and in production?
- Are backups immutable, held in a separate account or region, and encrypted with a key that is itself backed up?
- Are chaos experiments run with a steady-state hypothesis and a blast-radius limit?

**Collect:** SLO documents and dashboards, error budget reports, the DR runbook, the last restore test record with its duration, backup plan settings, Multi-AZ flags, the chaos log.

**Definitions** [P, AWS Well-Architected reliability pillar]: RTO and RPO are targets for the organisation. RTO differs from MTTR because it is a target for a single event, not a measured average.

**Strategies** (backup and restore, pilot light, warm standby, multi-site) and their RPO and RTO ranges come from search snippets and a secondary source [S/U]. Verify against the AWS REL13-BP02 guidance before citing a range.

**Severity**
- Critical: no backup for the stateful data of a critical service, or no restore ever tested.
- High: RTO or RPO not defined, or not met in the last test; a single-AZ database for a critical service without an accepted risk.
- Medium: no SLO for a critical journey; alerts not tied to an SLO.
- Low: runbook formatting.

**Burn-rate thresholds:** use `scripts/burnrate.py`, not hand arithmetic. The multiwindow table [P, SRE Workbook Chapter 5]: for a 99.9% SLO, a page at 1h/5m with burn rate 14.4 spends 2% of budget; a page at 6h/30m with burn rate 6 spends 5%; a ticket at 3d/6h with burn rate 1 spends 10%. An alert fires only when both windows exceed the threshold. SLO alerts built on durations can miss a burn [S].

## 4. Observability and alerts

**Ask**
- For each critical service, is there an SLI from the user's side (availability, latency, correctness), not only host metrics?
- Do the page-level alerts describe user impact, or causes such as CPU? Is each page-level alert actionable, with a runbook?
- Is the monitoring pipeline itself watched: collector down, scrape failure, log ingestion drop?
- Are log retention, redaction (personal data, tokens) and access controls defined?
- Is trace sampling defined? Is tail-based sampling used where high-value traces matter? [S: tail-based sampling claims not verified]
- Is there a heartbeat or dead man's switch alert?

**Collect:** the alert list with severity, owner, runbook link and last fire date; SLO dashboards; collector configuration; retention settings; redaction rules.

**Notes**
- OpenTelemetry Collector [P]: receivers, processors, exporters, connectors and extensions. Each component has its own stability level in its README. Memory limiter and pipeline details were not read [U].
- Prometheus SLO rule generators such as Sloth and Pyrra are mentioned in secondary sources [S]. Event-based SLIs are preferred over time-based ones [S].

**Severity**
- Critical: no alerting on a customer-facing outage; personal data in logs with broad access.
- High: pages with no runbook; no monitoring on the collector.
- Medium: alert noise above the agreed threshold; traces not sampled.
- Low: dashboard hygiene.

## 5. Serverless and edge limits

**Ask**
- What are the timeout, memory, concurrency and payload limits, and does the design sit inside them?
- Is reserved or provisioned concurrency used on latency-sensitive paths? Does it reduce the shared pool used by other functions?
- Is cold start measured, from the init duration, on the critical path?
- For edge runtimes: is CPU time per request bounded, and are subrequests counted?

**AWS Lambda** [P, AWS Lambda limits page as fetched]
- Default regional concurrency quota is 1,000 and can be raised. New accounts get reduced concurrency and memory quotas that AWS raises automatically as usage grows. An audit of a new account shows lower limits than 1,000.
- Timeout up to 1,800 seconds for standard functions. Memory 128 MB to 10,240 MB.
- Synchronous request and response payload 6 MB.
- Deployment package 50 MB zipped (API upload) and 250 MB unzipped.
- `/tmp` 512 MB to 10,240 MB.
- Scaling: up to 1,000 new execution environments per 10 seconds per function.
- Provisioned concurrency avoids cold starts; `AWS_LAMBDA_INITIALIZATION_TYPE` shows which mode a function uses.
- Reserved concurrency caps or guarantees capacity; it is not a warm pool. The claim that reserved concurrency still causes cold starts after inactivity is [U].

**Cloudflare Workers** [P, Workers limits page as fetched]
- CPU: free plan 10 ms per request; paid plan default 30 seconds, maximum 5 minutes via `limits.cpu_ms`.
- Memory 128 MB per isolate. Subrequests 50 (free) and 10,000 (paid). Script size 64 MiB uncompressed.
- I/O wait does not count toward CPU time.
- Cold-start claims are marketing; no measured figures were fetched [U].

**Vercel Functions** [P, fetched page dated 2026-08-24; re-check before quoting]
- Max memory: Hobby 2 GB; Pro and Enterprise 4 GB.
- Max duration: Hobby 300 s (default and max). Pro and Enterprise default 300 s, max 800 s, extended beta up to 1,800 s.
- Uncompressed bundle 250 MB (500 MB for Python); large-function beta up to 5 GB.
- Request body 4.5 MB by default (20 MiB public beta with conditions). Response body 4.5 MB except when streaming.
- Edge runtime must start responding within 25 s; streaming up to 300 s.
- File descriptors: 1,024 shared across concurrent executions.
- Active CPU and provisioned memory are billed; I/O wait is not active CPU.
- Default region iad1; Pro and Enterprise can set several regions.

**Severity:** the research does not set a severity for limit breaches. Rate a breach on a critical path High, and elsewhere Medium, and state the reason in the finding.

## 6. Managed databases and queues

Best-practice sources for databases and queues were not fetched [U]. Treat the questions below as questions, not as standards.

**Ask**
- Is the database Multi-AZ, or does it have a cross-region replica for DR? Is deletion protection on? Is point-in-time recovery on, and has it been tested?
- Are connection pool limits set, and do functions pool connections so they do not exhaust the database?
- Are maintenance windows and minor-version upgrades planned?
- For queues: is there a dead-letter queue, does the retention period cover the recovery window, and are consumers idempotent?
- Are encryption, public access and IAM authentication configured?

**Collect:** the RDS and SQS metadata from the catalogue. Do not read queue message bodies.

## 7. Secrets and networking

**Ask**
- Where are secrets held, and are any in Git history, Terraform state, CI variables, container images or environment files?
- Are secrets rotated on a set cadence, and is rotation automated?
- Do applications use workload identity or OIDC rather than static keys?
- Are secret access logs enabled and reviewed?
- Which services are publicly reachable, and is each one documented as intended? Are databases and internal APIs on private endpoints only?
- Is there default-deny at network and pod level, with explicit allows? Is egress controlled?

**Collect:** names and dates of secrets and keys, a count of static cloud keys, rotation dates, the list of rules open to `0.0.0.0/0` or `::/0` on non-web ports, private endpoint configuration, NetworkPolicy inventory.

**Severity:** Critical for public stateful data with no authentication and for OIDC trust with no conditions; High for long-lived cloud keys in CI secrets and for a write-all CI token. Zero-trust, PrivateLink and secrets-standard sources were not fetched [U].

## 8. Pitfalls

- **A clean scan is not a posture.** A passing run means the checked rules passed. State the rule set and list what was out of scope.
- **Suppressions hide risk.** Count them, and require a reason, an owner and an expiry.
- **Backups without restores are not evidence.** Require a dated restore test with the measured time against RTO.
- **Vendor numbers are not measurements.** Ask for the test method before quoting "zero cold starts" or similar.
- **Secondary sources disagree.** The research found conflicting CIS versions, Lambda quotas and SLSA levels. Check the primary source before quoting a number.
- **Quotas differ by account age.** A new account can show lower Lambda limits than the default.
- **SLO alerts on durations miss burns.** Use multiwindow burn rates.
- **Scope creep.** One audited account is not a reason to enumerate others.
