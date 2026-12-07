# Performance, resilience and production test angles

Read this when the scope includes load or performance tests, chaos or network fault injection, retry and timeout behaviour, or any check that touches a production system.

## Contents

1. How to use this file
2. Performance test types
3. Workload models, percentiles and SLOs
4. Safe ceilings, abort criteria and generator saturation
5. Load tool options
6. Resilience and chaos
7. Network fault injection tools and their stop mechanisms
8. Production smoke and canary checks
9. Controlled production load
10. Cloud provider policy facts

## 1. How to use this file

Each angle uses the same mini-template: what it finds, when to use it, how an agent runs it, safety class and authorisation, evidence to capture, common agent mistake. The safety classes are the skill's recommended defaults, not a standard. Passive needs nothing beyond access. Active-benign needs a named target the user confirms they own. Disruptive needs a written authorisation record, a non-production target unless the record covers production, numeric ceilings and a kill switch. The record format and the full rules are in `./safety-and-authorisation.md`; the ceiling checker is `scripts/check_ceilings.py`.

Rules that apply to every angle here:

- Run `scripts/check_ceilings.py` before any load or fault run, with the real environment, rate, virtual users, duration and hosts. If it exits 1, do not run.
- Every script carries an explicit maximum rate, maximum concurrency and duration. Ramp over minutes. Never step straight to full load.
- Hosts: only those the user named and confirmed. Refuse wildcards and third-party hosts. Re-check redirects against the allow-list.
- Data: synthetic or tagged only. Stub payment, email, SMS and webhook fan-out. Never load third-party APIs.
- The ceilings in this file are recommended conservative defaults chosen by the research team. No standard or cloud provider publishes them. The numbers that are provider facts are named as such in section 10.
- Tool versions and dates were read on or about 7 December 2026. Re-verify before relying on them.
- When swarming, ceilings apply to the aggregate across all testers, not per tester.

## 2. Performance test types

**What it finds.** SLO breaches, capacity limits, graceful or ungraceful degradation, leaks and drift under sustained load.

**When to use it.** Smoke before anything larger. The others when a requirement, a release or a capacity question calls for them. Pick the type from the risk, not by habit.

**How an agent runs it.** k6 is the reference tool because its test types, executors and thresholds are documented in one place. The six types, as k6 defines them:

| Type | Load shape and duration | Safety class | Environment |
|---|---|---|---|
| Smoke | minimal load (1 to 2 VUs), seconds to a minute or so; confirms the script and the system work | active-benign | staging; production only as read-only smoke |
| Average load | expected load, about 5 to 60 minutes | active-benign | staging, at or below the measured real average |
| Stress | above expected load, about 5 to 60 minutes; the categories are relative | disruptive | non-production |
| Spike | sudden, very high, short (minutes); measure recovery too | disruptive | non-production |
| Soak | average load for hours; finds leaks and drift | disruptive | non-production |
| Breakpoint | load rises gradually until the system breaks | disruptive | non-production only |

The safety classes and the "breakpoint is non-production only" rule are the skill's own recommended defaults. The k6 page does not say them. k6 does advise simple ramp-up, plateau and ramp-down shapes and warns against "rollercoaster" patterns that waste resources and hide the cause.

A bounded k6 smoke script (open model, explicit rate and duration, aborts on a threshold breach):

```js
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    smoke: {
      executor: 'constant-arrival-rate',
      rate: 2, timeUnit: '1s',            // 2 requests per second, no more
      duration: '1m',
      preAllocatedVUs: 2, maxVUs: 4,      // hard concurrency cap
    },
  },
  thresholds: {
    http_req_failed: [{ threshold: 'rate<0.01', abortOnFail: true, delayAbortEval: '10s' }],
    http_req_duration: [{ threshold: 'p(95)<500', abortOnFail: true, delayAbortEval: '10s' }],
  },
};

export default function () {
  const res = http.get(`${__ENV.TARGET_URL}/health`);
  check(res, { 'status is 200': (r) => r.status === 200 });
}
```

Run: `TARGET_URL=<target-url> k6 run --summary-export=<run-dir>/evidence/k6-summary.json smoke.js`. A staging ramp uses `ramping-arrival-rate` with `stages` that climb over minutes and the same `maxVUs` cap. Note that `check()` results do not fail the run unless you add a `checks` threshold, and a failed threshold gives a non-zero exit code. In k6 Cloud, thresholds are evaluated about every 60 seconds, so an abort can lag by up to a minute. The summary export format changed in newer k6 (a new machine-readable summary from v1.5.0, planned as the default in v2): re-verify.

**Safety class and authorisation.** As in the table. Disruptive types need the written authorisation record, a non-production target, numeric ceilings and a kill switch.

**Evidence.** The k6 summary JSON, the thresholds and their results, the executor type and ramp shape, generator host metrics, the target build, and a "lab" label.

**Common agent mistake.** Skipping smoke and debugging the script during a big run; guessing "average" load instead of measuring it from logs; running breakpoint to failure on a shared system; reading the first slow point as capacity without checking the generator; comparing runs with different warm-up or data.

## 3. Workload models, percentiles and SLOs

**What it finds.** Whether a latency or throughput claim is honest.

**When to use it.** Every performance run that produces a number.

**How an agent runs it.**

- Open model for rate or latency claims. In a closed model (`constant-vus`) a new iteration starts only when the previous one ends, so a slow system lowers the offered load and hides its own latency. k6's docs call this effect coordinated omission and say open models (`constant-arrival-rate`, `ramping-arrival-rate`) reduce it. Use closed models only to answer concurrency or user-journey questions, and label the result as closed.
- Coordinated omission was named by Gil Tene. The wrk2 README shows the size of the error: in its example with a 1.4 second stall, the corrected p99 was about 1.27 s against about 6 ms uncorrected, roughly 200 times. wrk2 itself is experimental and accurate to about plus or minus 1 ms. The primary talk was not read, so cite the wrk2 README.
- Report percentiles, not averages. The Google SRE book's point: averages hide the tail (a typical 50 ms with 5 percent of requests 20 times slower). Report p50 for typical and p95, p99 for the tail.
- SLI is a defined measure, SLO a target for it, SLA a contract with consequences. An error budget is the acceptable rate of SLO misses and can inform release decisions. Request rate is set by users and cannot be an SLO, but a latency target can. Do not derive an SLO from current performance alone.
- k6 thresholds express the SLO as pass or fail: `http_req_duration: ['p(95)<200']`, `http_req_failed: ['rate<0.01']`.
- Warm-up, think time and data parameterisation have no primary source here. Treat them as standard practice: exclude warm-up from the reported window, vary the data so you do not measure only caches, add realistic pauses in closed models. Say so when you apply them.

**Safety class and authorisation.** Same as the run it belongs to.

**Evidence.** Executor and model, percentiles with sample counts, thresholds, the SLO the thresholds came from (cite where the SLO was stated; ask the user if none exists), and the corrected versus uncorrected latency where the tool reports both.

**Common agent mistake.** Quoting an average; claiming an RPS number from a closed-model run; inventing an SLO and then reporting a "breach" of it.

## 4. Safe ceilings, abort criteria and generator saturation

**What it finds.** Nothing by itself. This angle keeps every other run safe and keeps its numbers trustworthy.

**When to use it.** Before and during every load or fault run.

**How an agent runs it.** Recommended defaults, taken from the research team's synthesis:

| Setting | Default |
|---|---|
| Environment | non-production |
| Production without an authorisation record | read-only or synthetic smoke, 1 VU, at most about 1 to 5 requests per second |
| Production with a record | ceilings from the record, never above the hard maxima in `scripts/check_ceilings.py` |
| Ramp | over minutes; explicit maximum RPS and concurrency in every script |
| Abort | error rate above 1 to 5 percent; p95 or p99 above the SLO; rising 5xx or 429; timeouts; any alert from the target's on-call |
| Refused settings | vegeta `-rate=0` (unbounded), any unbounded generator |
| Multi-host generators | never against anything not owned; ceiling on the aggregate |

Abort immediately and report when any abort condition fires. Do not "just finish the ramp".

Generator saturation is the common way to get a wrong answer without any error. Monitor the generator's CPU, memory, network, file descriptors and ephemeral ports during every run. Treat results as suspect once generator CPU passes roughly 70 to 80 percent (background knowledge, not from a fetched source: say so). Compare dropped iterations against the target (k6 reports them for arrival-rate executors; the exact behaviour was not verified: check the docs). Run the generator on dedicated hardware in the same region, not a shared laptop, for any headline number. Do not add blind client retries to test scripts: three retries across five layers is a 243 times load multiplication (AWS Builders' Library).

**Safety class and authorisation.** This angle enforces the class of the run it protects.

**Evidence.** The `check_ceilings.py` output, the abort thresholds in the script, and the generator host metrics.

**Common agent mistake.** Treating the first slow result as the system's capacity when the generator was the bottleneck; raising a ceiling without the written record; running generators on several hosts and counting each against its own ceiling.

## 5. Load tool options

k6 is the reference. These are alternatives. Latest-release dates come from the GitHub releases API on or about 7 December 2026. Re-verify before relying on them.

| Tool | Latest release read | Notes |
|---|---|---|
| Locust | 2.48.0, 2 Dec 2026 | Python; distributed mode with `--master` and `--worker`, one worker per core; `wait_time` and result export were not verified |
| Gatling | 3.16.1, 16 Nov 2026 | open model `injectOpen` (`constantUsersPerSec`, `rampUsersPerSec`) and closed model `injectClosed`; steps in one scenario must use the same model; throttling and reports not verified |
| Artillery | 2.0.34, 14 Aug 2026 | phases with `arrivalRate`, `rampTo`, `maxVusers`, `duration`; report options not verified |
| JMeter | GitHub shows 5.6.3, 9 Jan 2024, which looks stale and is unconfirmed | the manual says not to run load tests in GUI mode; use `-n -t plan.jmx -l results.jtl` |
| vegeta | 12.13.0, 31 Oct 2025 | `-rate` default 50 per second; `-rate=0` or infinity is unbounded and is refused; always set `-duration` and `-max-workers` |
| hey | 0.1.5, 10 Jan 2026 | `-q` is the rate limit per worker, so the total is about `-q` times `-c` (the multiplication is an inference): compute the aggregate before running |
| wrk2 | experimental | constant throughput with `-R`; latency measured from when the request should have been sent |

Only k6 and wrk2 were verified from primary documentation; the other rows come from release data plus a few documentation pages. If a tool has a GUI mode, do not use it for load. Every command needs an explicit rate and duration.

**Common agent mistake.** Calling a tool with its default rate, or with a rate of zero, and assuming "default" is safe.

## 6. Resilience and chaos

**What it finds.** Missing timeouts, retry storms, non-graceful degradation, cascading failure, and failed recovery.

**When to use it.** Services with dependencies, queues, caches or retries, and before relying on a failover claim.

**How an agent runs it.** An experiment, not an attack.

1. State a steady-state hypothesis in observable metrics (throughput, error rate, latency) with the baseline and the acceptance criteria for the fault scenario.
2. Choose a fault that matches a real event, and bound the blast radius: a dedicated node, namespace or local proxy. Target components that recover quickly.
3. Set abort thresholds and a timed rollback before you start. Azure's guidance: bound fault injection by SLO and error budget, and "if an experiment goes beyond scope or produces unexpected results, stop it".
4. Run it, observe, stop, and prove recovery to normal thresholds within the recovery target.
5. Record the experiment: hypothesis, fault, scope, abort thresholds, rollback step, owner and time limit. This record format is the skill's synthesis from the cited principles.

Principles of Chaos (last updated March 2019) says to run experiments in production. Microsoft's current DevOps guidance limits chaos work to canary environments with little or no customer impact, and the Azure Well-Architected guidance says to start in non-production. The recommended default is the conservative one: non-production, with production only under section 9.

Check partial failure, not only outage: latency, intermittent errors, partial data, a dependency that hangs. Check that a single failure does not cascade, and that scaling and scale-in lag are acceptable.

Retry hygiene (AWS Builders' Library, 5 December 2019):

- Set a timeout on every remote call. One approach is to pick an acceptable false-timeout rate such as 0.1 percent and set the timeout near the dependency's p99.9.
- Retry at one layer only. Retries multiply load.
- Use capped exponential backoff with jitter, a cap on attempts, and a token-bucket retry budget. Jitter periodic jobs too.
- Retry only idempotent operations or use idempotency tokens, since a timeout does not mean the side effect failed. Do not retry a 4xx with the same request.
- Circuit breakers add hard-to-test modal behaviour. Test them by forcing the breaker open to check the fallback, and by injecting real faults (blocked calls, added latency) to check sensitivity and speed.

Inject a hard reset and a hang (timeout set to 0, which holds the connection open), not only latency. That is where missing client timeouts show.

**Safety class and authorisation.** Local proxy on localhost or CI: active-benign. Anything on a shared host, cluster or cloud account: disruptive. Written approval from the environment owner, a dedicated test node or namespace, a timed rollback, and a dry run first where the tool offers one.

**Evidence.** The experiment record, before and after metrics, the time to recover, and the exact fault parameters.

**Common agent mistake.** Latency only, no hard reset or hang; no abort threshold; no rollback step; treating "run in production" in the Principles of Chaos as permission.

## 7. Network fault injection tools and their stop mechanisms

Know the stop mechanism before you start any of these. Write it in the experiment record.

| Tool | What it does | Class | Stop mechanism (as documented) |
|---|---|---|---|
| Toxiproxy | userspace TCP proxy; toxics `latency` (with `jitter`), `bandwidth`, `slow_close`, `timeout` (0 holds the connection open and drops data), `reset_peer`, `slicer`, `limit_data`; `toxicity` ratio per connection | active-benign on localhost or CI | disable or delete the toxic or proxy; "down" is `enabled=false`. The HTTP API (port 8474) is unauthenticated by default: set `TOXIPROXY_AUTH_TOKEN`, and note `--net=host` exposes the API on all interfaces. Latency is downstream-only unless you add an upstream toxic. Avoid the ephemeral port range 32768 to 61000 |
| `tc netem` | kernel queueing discipline: delay, loss, duplicate, corrupt, reorder, rate | disruptive; needs root | netem acts on all traffic on the device, including SSH, unless filtered. Rollback command `tc qdisc del dev <if> root` is from general knowledge: unverified, check the tc man page. Never on a shared host's primary interface without owner sign-off and a timed rollback |
| Chaos Mesh (v2.8.9, 28 Nov 2026) | Kubernetes NetworkChaos: partition, netem, bandwidth; selector by namespace and labels; `mode` one, all, fixed, fixed-percent, random-max-percent | disruptive | the controller and the chaos daemon must stay in contact during injection or the fault cannot be recovered. Pause and delete mechanics and privileges are unverified: check the docs |
| Pumba (1.6.0, 5 Nov 2026) | Docker, containerd, Podman; `netem`, `iptables loss`, `stress` | disruptive on the host it controls (Docker socket access is effectively root) | `--duration`; `--max-duration` run budget (cleans up and exits 1 on expiry); `revert --run-id`; `status --check`; safety flags `--dry-run` and `--max-targets` (use both first) |
| AWS FIS | managed faults on real AWS resources | disruptive | a CloudWatch-alarm stop condition stops the experiment, and a stopped experiment cannot be resumed. Never use `"source": "none"`. IAM requirements: unverified, check the docs |
| Gremlin | commercial agent; Blackhole, Latency, Packet Loss, DNS; scope by ports, hostnames, IPs | disruptive | manual halt; the agent halts and reverts when 3 of the last 5 check-ins fail; SIGTERM reverts; SIGKILL leaves the impact in place until the duration ends; Shutdown and Process Killer cannot be rolled back |
| LitmusChaos (CNCF Incubating) | Kubernetes custom-resource chaos | disruptive | abort behaviour not verified: check the docs |

A safe default sketch: Toxiproxy on localhost, one proxy, a bounded toxic, removed at the end.

```bash
toxiproxy-cli create -l localhost:26379 -u localhost:6379 redis
toxiproxy-cli toxic add -t timeout -a timeout=0 redis       # hang: connection held open
# ... run the bounded check against localhost:26379 and record client behaviour ...
toxiproxy-cli toxic remove -n timeout_downstream redis      # toxic name shown by `toxiproxy-cli inspect redis`
toxiproxy-cli delete redis
```

The `toxic remove` flag syntax and the default toxic name are unverified: check `toxiproxy-cli toxic --help` and `toxiproxy-cli inspect redis` first. Stop and report if a client never times out.

**Safety class and authorisation.** As in the table. Disruptive tools need the written approval of the environment owner, a dedicated node or namespace, and a stop condition that is real and tested.

**Evidence.** The tool and version, the exact command, scope, the stop mechanism used, and the client behaviour observed.

**Common agent mistake.** Applying `tc netem` to a shared host's primary interface; assuming a Gremlin SIGKILL reverts; an FIS template with no stop condition; running Pumba without `--dry-run` and `--max-targets` first.

## 8. Production smoke and canary checks

**What it finds.** Deploy-time breakage that only the real environment shows: bad config, missing secrets, wrong routing, broken third-party wiring, failed migrations.

**When to use it.** After a deploy, and as a scheduled synthetic check. Smoke and read-only checks are the only production angle available without an authorisation record.

**How an agent runs it.** Microsoft's pattern is tiered: smallest tier first, widen only on healthy telemetry, use feature flags, and treat telemetry as critically important. Catching a bug at under 1 percent of customers beats catching it after a full switch.

Prerequisites, checked before the run:

- Observability: dashboards and alerts exist and work, and you can see the metrics you will judge by. If you cannot observe it, do not test it in production.
- A rollback path and a kill switch exist and their location is confirmed.
- On-call is notified, and no change freeze or sensitive period applies. Use a planned maintenance window only for components not involved in the maintenance.

Recommended production defaults (the research team's synthesis):

- Read-only or synthetic-user checks only. Use a test tenant with tagged data (a header or name prefix downstream systems can filter).
- Reversible, idempotent actions only. Use idempotency tokens for any state-changing call.
- A tester-side rate limit. A named kill switch.
- Disaster recovery and restore tests belong in an isolated environment, not production.
- Passive scanner modes are not consent. A scanner being documented as usable against production does not replace the authorisation record.

A bounded read-only smoke:

```bash
# 5 sequential GETs, 1 second apart, 5 second timeout each; stops on the first non-2xx
for i in 1 2 3 4 5; do
  code=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'X-Test-Traffic: qa-smoke' "<target-url>/health")
  echo "$(date -u +%FT%TZ) $code"
  case "$code" in 2*) ;; *) echo "non-2xx: stop and report"; break ;; esac
  sleep 1
done
```

**Safety class and authorisation.** Read-only smoke is active-benign. It needs a named target the user confirms, and explicit human sign-off for each production run. Anything state-changing, any load beyond smoke, and any fault injection is disruptive and refused in production unless section 9 applies.

**Evidence.** Per-check timestamp, response codes, the tagged-data identifiers used, and the confirmed kill-switch location.

**Common agent mistake.** Running write methods against production; treating a scanner's production suitability as consent; starting without working alerts.

## 9. Controlled production load

Controlled production load is allowed only when all of the following are true. Decided by the skill's owner; the figures and gate are the skill's own recommended defaults and are not mandated by any standard or provider.

1. The user supplies a written authorisation record: named targets, the window, rate caps, contacts, stop conditions (the format is `../assets/authorisation-record.md`).
2. A kill switch exists and has been tested, and on-call is notified before the window.
3. Ceilings are enforced from the record, never above the hard maxima in `scripts/check_ceilings.py`, and counted on the aggregate across all testers and generators.
4. Data is synthetic or tagged only; third parties are stubbed.
5. The load is measured and ramped over minutes with an explicit maximum rate and concurrency, and aborts on the criteria in section 4.
6. The cloud and hosting policies in section 10 have been read on the live pages and the strictest of provider policy and contract applies.

Without the record: smoke and read-only synthetic checks only. Always refused, with or without a record: denial of service or flooding beyond the agreed limits, third-party targets, credential stuffing or spraying, destructive payloads, malware, exfiltration of real personal data, and social engineering of real people. Laws differ by country: obtain written authorisation from whoever owns or controls the target, and ask a lawyer. This file gives no legal advice.

## 10. Cloud provider policy facts

None of these pages showed a policy date. Everything below is "as read on 7 December 2026". Check the live page before relying on any of it, and see `./safety-and-authorisation.md` for the rule that the strictest of provider policy and contract applies.

- AWS (penetration testing policy): no prior approval for a listed set of services. Denial of service, including simulated, is prohibited. Port, protocol and request flooding, including login and API request flooding, is prohibited even on your own resources. Simulated events need a form submitted at least two weeks ahead.
- AWS DDoS simulation: must be run by an approved partner, with limits of 20 Gbps, 5 million packets per second (CloudFront) or 50,000 packets per second, and 50,000 requests per second. These are partner-test limits. They are not agent-safe values. Do not use them as ceilings.
- Microsoft Azure (rules of engagement): simulating high load on your own Azure-hosted application within your own tenant is permitted. Denial of service testing is prohibited, DDoS is prohibited "under all circumstances", and network-intensive fuzzing that generates excessive traffic is prohibited.
- Google Cloud (support article on penetration testing): no notice needed, adhere to the Acceptable Use Policy, affect only your own projects. The page says nothing about load testing, and the AUP text could not be retrieved. Do not assert that Google permits or prohibits load testing: tell the user to read the AUP and Terms directly.
- Third-party SaaS endpoints (CDN, payment, email, authentication vendors): never test without the vendor's written permission.

**Common agent mistake.** Treating an AWS DDoS partner limit as a safe ceiling; assuming "my own account" permits request flooding; stating a provider policy as current without the "check the live page" caveat.
