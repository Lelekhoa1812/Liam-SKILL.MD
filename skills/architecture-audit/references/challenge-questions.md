# Challenge questions per quality attribute

Read this in phase 2 of an audit, once per priority attribute. Each question is answered with evidence (a file, a command output, a metric, a document). A question with no answer is recorded as "not evidenced" in the report, and that absence counts against the attribute's verdict. Do not tick questions off as a checklist; the reason is that a ticked box can hide a missing measurement.

## Contents

- 4.1 Availability and reliability
- 4.2 Performance and scalability
- 4.3 Overload, backpressure and cascading failure
- 4.4 Timeouts, retries and deadlines
- 4.5 Idempotency, messaging and consistency
- 4.6 Data architecture
- 4.7 Security (threat model)
- 4.8 Modifiability and coupling
- 4.9 Operability and delivery
- 4.10 Cost and sustainability
- 4.11 Architecture documentation and decisions

## 4.1 Availability and reliability

- What availability and recovery targets are stated, and what is measured today? A target with no measurement is "documented only".
- Which flows are critical, and how were they identified and rated? The Azure reliability checklist asks for this explicitly (item RE:02).
- For each dependency on each critical flow, what is the failure behaviour? Run the phase 3 table. (Azure item RE:03 asks for failure mode analysis.)
- Where is the single point of failure, and is redundancy present at the levels the target needs? (Azure item RE:05.)
- Is disaster recovery documented, and has it been tested against the recovery target? A DR plan that has never been exercised is "documented only". (Azure item RE:09.)
- Do health checks reflect the health of the service's dependencies, or only that the process is running? Separate liveness from readiness where the platform allows it.

## 4.2 Performance and scalability

- What are the current and forecast load figures: peak, growth and burst? Ask for the numbers; do not estimate them for the team.
- What is per-instance capacity at the target latency, and where is that measured?
- Which component saturates first, and at what load? Is there a load or breaking-point test that shows it? The SRE guidance recommends testing to breaking point.
- Does scaling respond to usage patterns with minimal manual action? (Azure item RE:06.)
- How long does new capacity take to arrive, and does the design survive that gap? This is an operational measurement; do not assume a figure.
- Are load tests re-run after meaningful change, or only once at launch?

## 4.3 Overload, backpressure and cascading failure

- What happens when total load exceeds capacity? Is there load shedding, and at what threshold? The SRE guidance describes rejecting excess requests early (for example with a 503 response) once in-flight work passes a threshold.
- Are queues bounded, and are they sized relative to the worker pool? Is stale work dropped rather than processed late?
- Is there a graceful degradation path, and has it been exercised under load?
- Are rate limits applied per client, with priority for critical traffic?
- Can one tenant or one key range consume all resources?

## 4.4 Timeouts, retries and deadlines

- Does every remote call have an explicit timeout? Is the value derived from the dependency's measured latency (for example a chosen percentile, with a stated false-timeout rate) rather than guessed? (Secondary source: the AWS Builders' Library article on timeouts, retries and jitter. Check the article before quoting it.)
- Are retries capped per request, and bounded by a budget across the service? The reason: per-request caps alone still multiply when layers retry independently.
- Are retries stacked across layers, so one user action triggers many attempts? Name each layer that retries.
- Is backoff exponential and randomised (jitter)? Synchronised retries recreate the load spike they were meant to smooth.
- Are client errors (4xx-type failures, validation errors) excluded from retry?
- Are deadlines propagated with the request and checked before each stage, so that work the caller has already abandoned is cancelled?

## 4.5 Idempotency, messaging and consistency

- Which operations can be retried or redelivered? Are they idempotent, through a request key or a record of processed messages? Brokers can deliver a message more than once, so consumers must tolerate duplicates.
- Does any service write to its database and publish a message in separate steps, with no outbox or equivalent? That is a dual-write risk: one step can succeed while the other fails.
- For each cross-service business invariant, is it strong, eventually consistent or compensated? Name the mechanism.
- For each saga, is every compensating step defined, and is it idempotent?
- Is there a call loop, where service A calls B and B calls A, or two services call each other through a shared backend? Loops can deadlock under load.

## 4.6 Data architecture

- Does each dataset have one owning service or team? Is there shared write access?
- Is there a schema-change policy with a backward-compatibility rule, and an enforcement point (contract tests, registry, review)?
- Are consumer contracts checked where data is ingested and where it is served?
- Can personal data be located, kept for a stated period, and deleted on request? Record "not evidenced" unless a document or code path answers it. The retention and deletion requirement comes from the organisation's obligations, which the reviewer should not assume.

## 4.7 Security (threat model)

- Is there a data-flow view with trust boundaries?
- Is there a STRIDE pass per element and per flow? The six categories are spoofing, tampering, repudiation, information disclosure, denial of service and elevation of privilege.
- Is each threat mitigated, owned and tracked, with its residual risk stated?
- Is the threat model repeated as the design changes?
- Does any proposal trade security against another attribute? Flag it. AWS's guidance says security is generally not traded off against other pillars.

## 4.8 Modifiability and coupling

- Which modules form cycles? Are the layering rules declared, and are they enforced by a check that runs in CI? The scanner shows cycles; it does not prove a rule is enforced.
- Which hotspots combine high churn and large size? Treat them as candidates for deeper review. Hotspot ranking is probabilistic, and a file can be high-churn for good reasons.
- Which modules change together across boundaries? Confirm the pattern by reading the commits before reporting hidden coupling.
- What is hard to change later? Look for assumptions in the data model, public interfaces and shared libraries.
- Can a team change its component without coordinating with other teams? Check ownership in the ownership output. Ownership findings describe knowledge spread, not individual performance.

## 4.9 Operability and delivery

- Is uptime and reliability monitored across components and critical flows? (Azure item RE:10.)
- Is there a rollout and rollback plan, with canary stages and explicit rollback triggers?
- Are configurations in source control? Can operators break the system through settings the design allows?
- Are common recoveries manual? If so, that is a finding.
- Does an incident-review loop feed changes into the architecture or the ADRs?

## 4.10 Cost and sustainability

- What is the cost per unit of business value? Does the design hold idle capacity that nobody uses?
- Is sustainability assessed? Google's framework lists it as a pillar; AWS's six pillars include it; Azure's five pillars do not. Say which framework the review follows, and do not mix their pillar lists.

## 4.11 Architecture documentation and decisions

- Is there a context view and a container view, and do the containers match real deployable units in the code? Components should map to real code groupings. Dynamic and deployment views are useful but supplementary.
- Are significant decisions recorded as ADRs, with context, alternatives, consequences and status?
- Are accepted ADRs left unedited, with a new superseding record for any change? An ADR edited after acceptance hides what was decided and when.
- Are arc42 sections 10 (quality requirements, top three to five) and 11 (risks and technical debt, ordered by priority) filled in?
