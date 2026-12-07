# Rollout Operations

AI behavior changes ship through capability releases — not implicit deploys.

## Capability releases

Every AI behavior selected through release IDs:

```yaml
releases:
  - plan_release
  - coverage_audit_release
  - embedding_release
  - reranker_release
  - manifest_schema_release
  - context_compiler_release
  - domain_discovery_release      # if applicable
  - domain_validation_release
  # project-specific
```

Persist release IDs on decision records, answers, traces, eval records.

## Shadow → canary → GA

### Shadow

- Produce new-path artifacts (plans, records, candidates, validation results)
- Continue serving current production behavior
- Compare old vs new: source selection, tokens, citations, latency, safety
- Do not activate auto-discovered content in live answers
- Write shadow status explicitly on records

### Canary

- Enable by explicit tenant/project/org capability flag
- Serve new behavior for flagged cohort only
- Immediate rollback to previous path
- Rollback disables new behavior — does not delete immutable audit records

### General availability

Promote only after **two consecutive full-gate confirmations** (`evaluation-loop.md`).

Retain:

- Historical session readers for old records
- Immutable new records
- Projection rebuild jobs
- Release rollback path
- Human correction history and pinned overrides

## Telemetry contract

Emit: identifiers, counts, hashes, scores, states, bounded reasons.

```text
# example families — rename to project conventions
decision.plan.created
decision.coverage.audited
decision.conflict.detected
decision.record.published
evidence.reuse.hit | .invalidated
index.generation_published | .failed
domain.validation.completed | .revision.published
```

Never log:

- Unrestricted source bodies
- Secrets, tokens, private keys
- Ignored-path file contents
- PII beyond policy

## Rollback plan (every major release)

```yaml
rollback_plan:
  trigger: gate_fail | safety_incident | latency_slo_breach
  steps:
    - disable capability flag / flip release selector
    - verify previous path serving
    - preserve immutable audit records from attempted release
  verification: []
```

## Documentation governance

When authority boundaries change, update architecture docs and add ADR:

- Authority vs projection boundaries
- Scope tier order
- Semantic/deterministic split
- Version compat policy
- Release and rollback rules
- Autonomous vs steward approval exceptions

Examples of steward-only domains: deployment policies, consequential actions, pinned human corrections, client factual rules — unless explicit autonomous exception documented.

## Code embeddings / provisional capabilities

Treat expensive or unproven index modalities (e.g. code embeddings) as **provisional** until ablation gates pass. Keep shadow-only or flag-gated until eval promotes.
