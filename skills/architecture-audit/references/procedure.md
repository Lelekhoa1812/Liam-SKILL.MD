# Audit procedure: phases 0 to 9

Read this before starting an audit, and again before writing the synthesis. Phase 0 sets scope; phases 1 to 9 do the work. No phase may be skipped silently: if a phase cannot be done, record "not assessed" and the reason in the report.

## Contents

- Phase 0: scope and intent
- Phase 1: evidence collection
- Phase 2: quality attribute challenges
- Phase 3: failure-mode review
- Phase 4: security and trust boundaries
- Phase 5: coupling, cohesion and structure
- Phase 6: data architecture
- Phase 7: scalability and capacity
- Phase 8: operability, delivery and change
- Phase 9: synthesis and rating

## Phase 0: scope and intent

1. Name the system, its boundary (what is inside and outside the review), and the decision under review: the whole architecture, one proposed change, or one ADR. A review of an undefined scope always ends in "it depends".
2. Collect the business goals and the top quality attributes (availability, performance, security, modifiability, cost and so on). Write them in the report with their source. The reason: quality attributes must come from business needs, not from the design under review, or the review will approve whatever was built.
3. Cap the priority list at three to five attributes. The reason: a longer list cannot be challenged in one pass, and the arc42 quality-requirements guidance also limits the list to a handful.
4. Look for the requirements source: an SLO document, an SLA, a compliance list, a product brief.
5. If none exists, the first finding is "no quality requirements stated". Propose targets, mark them "proposed", and name an owner. Never invent a target and present it as agreed.

Ask the user for the scope and the priority attributes with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor). If no such tool exists, ask one consolidated question in chat and wait.

## Phase 1: evidence collection

Read before judging. Collect in this order, and log each input with its path or URL:

1. Architecture documents: context and container views, and arc42 sections where present. Each diagram is a claim; it is checked against code in phase 5.
2. ADRs: list them, read each status, and note which significant decisions in the code have no ADR.
3. Run the scanner, then read its hits. Command, with the output file outside the repo:

   ```bash
   python3 <skill-folder>/scripts/arch_scan.py <repo-path> --format markdown --out <scratch-dir>/arch-scan.md
   ```

   Add `--include-lazy` only when a cycle through function-level or type-only imports matters. Add `--adr-dir` when the ADRs live elsewhere.
4. Operational data, when the user provides it: SLO dashboards, incident reviews, error budgets, load test reports, cost reports. Do not fetch them from a live system without permission.
5. Infrastructure and configuration: deployment topology, timeouts, retry and queue settings, scaling policies. Search for them; do not infer them from names.

Rule: an architecture claim cites a file, a command output or an observed artefact. A diagram alone is not evidence that the system behaves that way. The reason: diagrams drift from code, and a reviewer who accepts the diagram is reviewing the author's intent, not the system.

## Phase 2: quality attribute challenges

For each priority attribute, write a quality attribute scenario with six parts: source, stimulus, environment, artifact, response and response measure. Then test the design against the scenario and record whether the mechanism exists and whether a number exists for it.

Work through the questions for that attribute in [challenge-questions.md](challenge-questions.md). Answer each one with evidence or record it as "not evidenced". The reason for a scenario with a measure: "high availability" cannot be tested; "99.9 percent monthly success for checkout, measured at the gateway" can.

## Phase 3: failure-mode review

For every remote call, queue consumer and data write on a critical flow, record one row in the failure-mode table in [rating-and-report.md](rating-and-report.md):

- What happens when the dependency is slow, down, or returns bad data?
- Is there a timeout, and where does its value come from? A timeout should be derived from the dependency's measured latency, not guessed. The reason: a timeout shorter than normal latency causes false failures; one much longer holds threads and connections while the caller is already failing.
- Are retries capped per request and bounded across the system? Is the backoff randomised? Do not retry client errors. The reason: unbounded or synchronised retries turn a brief dependency failure into an outage.
- Is the operation idempotent when it is retried or redelivered? Is there a deadline so doomed work is cancelled early?
- Does the flow degrade gracefully, and has that path been exercised?

Check the Azure reliability checklist items (flow identification, failure mode analysis) in [tools-and-sources.md](tools-and-sources.md) when the scope is cloud-hosted.

## Phase 4: security and trust boundaries

1. Draw or obtain a data-flow view with trust boundaries: where untrusted input enters, where credentials are checked, where data is stored and leaves the system.
2. For each element and flow, consider the six STRIDE categories: spoofing, tampering, repudiation, information disclosure, denial of service and elevation of privilege. The reason: enumerating categories per element finds threats that a free-form discussion misses.
3. For each threat, record a mitigation, an owner and the residual risk. A threat with no mitigation and no owner is a finding.
4. Repeat the threat model when the design changes. The reason: a threat model written once describes an architecture that no longer exists.
5. Do not run penetration tests or active scans as part of this phase. The reason: this skill is read-only; security testing needs its own authorisation and scope.

## Phase 5: coupling, cohesion and structure

1. Read the scanner's cycle output and the declared layering rules. For each declared rule, ask: is it enforced by a test that runs in CI? A rule that only appears in a diagram is documented, not enforced.
2. Read the hotspot and co-change output. Ask which modules change together and whether they sit in the same module. Cross-module co-change is a candidate for hidden coupling; confirm it by reading the commits before reporting it.
3. Check whether the dependency tools the project already uses (see [tools-and-sources.md](tools-and-sources.md)) are run in CI. Do not install or configure them as part of the audit.

## Phase 6: data architecture

- Ownership: each dataset has one owning service or team. Shared write access is a finding, because two writers can break each other's invariants without either noticing.
- Consistency: for each cross-service business invariant, state whether it is strong, eventual or compensated, and name the mechanism. A dual write (update a database, then publish a message, with no outbox) is a finding.
- Schema evolution: is there a backward-compatibility rule, and where is it enforced (contract tests, a schema registry, review)?
- Lineage and retention: where does personal data go, how long is it kept, and can it be deleted on request? State that the answer is "not evidenced" when no document or code answers it.

## Phase 7: scalability and capacity

- Current and forecast load in numbers: peak, growth and burst. A missing number is a finding, and the report says so.
- Per-instance capacity at the target latency, not at maximum throughput. The reason: a service that is fast at saturation can still miss its latency target well before saturation.
- Bottleneck: which component saturates first, and at what load? Is there a load test that shows it?
- Headroom and failure reserve are separate questions. Headroom is spare capacity for demand; the failure reserve is capacity to lose a node and keep serving. Ask the team for its stated target. Do not assume a percentage from a blog post.
- Autoscaling lag: measure how long new capacity takes to arrive, and check that the design survives that gap.

## Phase 8: operability, delivery and change

- Monitoring: are reliability indicators defined for each critical flow, and are they alerting?
- Delivery: is there a rollout and rollback plan, with canary stages and explicit rollback triggers? A plan that says "roll back if it breaks" has no trigger.
- Configuration: is it in source control? Can operators break the system in ways the design permits, with no guard? Are common recoveries manual? A manual recovery for a common failure is a finding.
- Stickiness: what will be hard to change later? Look for assumptions hard-coded into the data model, public interfaces and shared libraries.
- Incident loop: do incident reviews feed changes back into the architecture or the ADRs?

## Phase 9: synthesis and rating

1. Write each finding using the severity and evidence scheme in [rating-and-report.md](rating-and-report.md). Every finding has an evidence strength and a file, command or URL.
2. Give each priority attribute a verdict, then the overall verdict. Never write an overall "good" without naming the evidence behind it.
3. List trade-offs explicitly. Flag any proposal that improves one attribute at the cost of security or operational excellence. The reason: AWS's Well-Architected guidance states that security and operational excellence are generally not traded off against other pillars, so a proposal that does so needs a named justification.
4. Put every unsupported claim under "Assumptions and open questions", not under findings.
5. Use the report template in [rating-and-report.md](rating-and-report.md).

## Worked example of phases 1 to 3

Scope: an orders service and its inventory client. The priority attributes are availability and modifiability; the stated target is "99.9 percent checkout success" from the product brief.

- Phase 1, scanner output: a cycle between `orders/api.py` and `orders/services.py`, both eager. Three outbound `requests.get` calls in `orders/clients/inventory.py` have no timeout or signal hint. `orders/services.py` is the top hotspot by commits times lines.
- Phase 2, availability: the scenario is "inventory service slow, checkout under load, measured at the gateway". No availability measurement exists in the repo or the docs. Verdict: Not evidenced.
- Phase 3, failure mode: the inventory call has no timeout (E1, scan line for `inventory.py`). A slow inventory service would hold request threads indefinitely. Finding rated High.
- Phase 5, coupling: the cycle is confirmed by reading the two imports (E1). Finding rated Medium.

Result: the overall verdict is "Do not approve", because a priority attribute is Not evidenced. The findings give the reviewer a specific next action for each gap.

## When not to run all phases

Scope can be narrower. For one ADR or one change, run phases 0 to 3 and whichever of phases 4 to 8 the change touches, and say which were skipped in "Not assessed". The reason: a full review of a one-line change produces noise and hides the real risk.
