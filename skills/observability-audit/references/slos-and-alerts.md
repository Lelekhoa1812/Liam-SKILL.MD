# SLOs, burn-rate alerts and paging

Read this when you review SLIs, SLOs, alert rules, pages, runbooks or on-call ownership.

## Contents
1. Defining SLIs per user journey
2. Writing the SLO and error budget
3. Burn-rate alerts
4. Symptoms before causes
5. Every page has a runbook and an owner
6. Alert noise
7. Worked check of one journey

## 1. Defining SLIs per user journey

An SLI is a carefully defined quantitative measure of one aspect of the service. The
Google SRE book says to start from what users care about, not from what is easy to
measure, and to keep the number of SLIs small because too many dilute attention. [S1]

Map each journey to the SLI type that fits the kind of work:

| Service type | SLI types named by the source |
| --- | --- |
| Request/response (user-facing serving) | availability, latency, throughput [S1] |
| Storage | latency, availability, durability [S1] |
| Data processing | throughput, end-to-end latency [S1] |
| Any system | correctness: the right answer, data or analysis [S1] |

Availability is often measured as the fraction of well-formed requests that succeed. Use
percentiles rather than averages, because averages can hide slow tail requests. [S1]

Write the journey table before judging anything:

| Journey | Good event | Valid event (what is counted) | SLI | SLO and window |
| --- | --- | --- | --- | --- |
| Checkout | order accepted with 2xx | well-formed POST /orders from a real client | good / valid | target and window, as written in the repo or the SLO document |

If a journey has no row, the service has no SLO for it, and users will find its failures first.

## 2. Writing the SLO and error budget

An SLO is a target for an SLI, of the form "SLI <= target". It should say how the SLI
is measured and the conditions under which it applies. [S1]

The error budget is the rate at which the SLO can be missed: 1 minus the SLO. The SRE
book says demanding 100% is unrealistic and that the budget is usually tracked daily or
weekly. [S1]

Check that each SLO states: the SLI, the measurement point, the window, the target, and
who acts when the budget runs out. A target with no window or no measurement point
cannot be checked.

## 3. Burn-rate alerts

The SRE Workbook's multiwindow, multi-burn-rate table for a 99.9% SLO gives: [S2]

| Severity | Long window | Short window | Burn rate | Budget consumed when it fires |
| --- | --- | --- | --- | --- |
| Page | 1 hour | 5 minutes | 14.4 | 2% |
| Page | 6 hours | 30 minutes | 6 | 5% |
| Ticket | 3 days | 6 hours | 1 | 10% |

The short window lets the alert stop soon after errors end, so the team is notified only
while it is still burning budget. [S2]

The Workbook advises against duration-based criteria in SLO alerting. A duration does
not scale with severity, and its timer resets if the metric briefly recovers. [S2]

Do the threshold arithmetic with the calculator in the sibling skill rather than by hand:

    python3 <cloud-posture-audit-folder>/scripts/burnrate.py --slo 99.9

Pass `--error-rate <percent>` to test an observed rate. The calculator lives in
`cloud-posture-audit`; link to it and do not copy it. Hand arithmetic on burn rates is
where threshold errors creep in.

Check the alert rules for: a long and a short window, a burn-rate threshold, a severity
that matches the table, and no `for:`-style duration gate standing in for a burn rate.

## 4. Symptoms before causes

The SRE book separates two questions: what is broken (the symptom) and why (the cause,
which may be intermediate). For paging, focus mainly on symptoms, such as users getting
HTTP 500s. Use cause-based alerts only for a definite, imminent cause. Causes are better
as debugging aids. [S3]

Flag a page that fires on CPU, queue depth or a pod restart count with no user-visible
symptom behind it. It may be a useful dashboard panel, but it should not wake someone.

## 5. Every page has a runbook and an owner

The SRE book says every page should be actionable. A page should also need human
judgement; if a robotic response is enough, the alert should not page anyone. [S3]

Check every page-severity alert for:
- a runbook link that opens and says the first three checks and the safe first action;
- a named owner (a team, not a person's name in a rule);
- an action a responder can take at 3 a.m. with only the runbook.

A page without these fails the actionable test. Record it as read-only evidence unless it was run.

## 6. Alert noise

The SRE book warns that frequent non-actionable pages cause fatigue and cause real
incidents to be missed. Pages should concern novel problems, not repeated noise. [S3]

Measure noise from the alerting system's history when read access exists: pages per
owner per week, the share that were acknowledged with no action, and the alerts that
fired and cleared within minutes. Any numeric threshold for "too noisy" is a team choice;
none is set by the sources here. Check with the team's own on-call standard before using a number.

## 7. Worked check of one journey

Journey: "customer pays for an order". Repo shows a `payments` service with a Prometheus-style
alert `PaymentErrorsHigh` that pages when error count exceeds 50 over 5 minutes, linked to
no runbook, owner `payments`.

Findings:
- No SLO for the payment journey, so the 50-error threshold has no budget behind it.
  Fix: define the good/valid event, SLO target and window, then replace the count with a
  burn-rate pair from the table above.
- Duration gate and absolute count do not scale with traffic. Fix: use the ratio.
- No runbook. Fix: add a runbook link with the first checks and the rollback step.
  Grade: read only, because the alert config was read and no alert was fired.
