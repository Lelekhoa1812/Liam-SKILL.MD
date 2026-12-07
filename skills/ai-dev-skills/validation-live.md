# Live Validation

Unit tests alone do not mean done. Validate where the system actually runs.

Extended-plan requirement: run live app (or faithful staging), simulate actors/roles, pre-populate realistic data, observe behavior at scale.

## Done is not

- Unit tests green
- Schema validators pass
- Single happy-path smoke test

## Done requires

1. **Deterministic suites** — contract, ACL, regression, census (`evaluation-loop.md`)
2. **Trace audit** — plans, candidate pools, coverage states, evidence lineage on representative cases
3. **Live-app / integration** — actual runtime environment
4. **Actor simulation** — multiple roles, tenants, personas with realistic domain background
5. **Edge-case sweep** — broad variation, adversarial inputs, degraded-mode paths
6. **Gate confirmation twice** — consecutive full-gate pass before promotion

## Live validation protocol

```yaml
live_validation:
  environment: local | staging | canary
  seed_data:
    actors: []        # roles, permissions, domain expertise
    tenants: []       # orgs, workspaces, isolated data
    pre_populated: [] # realistic corpus, prior runs, conflicts
  scenarios:
    - id: S01
      actors: []
      action: ...
      expected: ...
      trace_checks: []   # decision record IDs, claim states, citations
  verdict: pass | fail | degraded_acceptable
```

## Collaborative flow simulation (when applicable)

- Iterative user inputs with confirmation
- Conflicting claims from different parties
- Progressive ingestion from heterogeneous sources
- Multi-party projects with reinforcement of preferences via structured feedback
- Observe: synthesis quality, conflict handling, uncertainty disclosure, surgical domain accuracy on complex requests

## Deep diagnostic rigor

Evaluate against analytical criteria — not surface heuristics:

| Structural failure | Signal |
|---|---|
| Context dilution | Signal drowned by irrelevant tokens |
| Flawed reasoning path | Plan/coverage/synthesis disconnect |
| Schema ambiguity | Validates but semantically wrong |
| Silent heuristic expansion | Behavior changed without typed degrade |
| Claim gaps | Critical questions neither supported nor explicitly missing |

Identify structural failure points — not symptoms.

## Final acceptance checklist

```yaml
architecture:
  - immutable decision records for context choices
  - evidence sources versioned and revalidated before use
  - critical claims: supported | conflicted | inaccessible | explicitly missing
  - child jobs preserve context/access/capability lineage
features:
  - scope tiers enforced; ACL before retrieval
  - independent retrieval channels where designed
  - warm evidence reuse safe and measurable (if enabled)
quality:
  - absolute safety gates zero
  - per-slice quality gates pass twice
  - full regression + contract census clean
operations:
  - shadow/canary telemetry where releases used
  - rollback tested
  - no unrestricted source bodies or secrets in logs
```

Adapt to A2A plan final acceptance section.

## When live validation is blocked

Document:

- Substitute verification performed
- What could not be verified
- Residual risk
- Request explicit user sign-off before calling done

Never silently equate partial verification with complete.
