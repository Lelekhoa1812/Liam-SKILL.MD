# Prompt & Capability Releases

Versioned model routes, prompt constraints, and release attribution. Applies to any LLM-orchestrated subsystem.

## Capability release pattern

Every model-invoked behavior is selected through a **release ID**, not inline prompt strings in code:

```yaml
capability_releases:
  - id: plan.v2
    route: context_plan
    output_schema: retrieval.plan.v2
  - id: coverage.v2
    route: coverage_audit
    output_schema: coverage.audit.v2
  - id: rerank.v1
    route: semantic_rerank
    output_schema: semantic.rerank.v1
  - id: conflict.v1
    route: conflict_analyze
    output_schema: conflict.analysis.v1
  # add domain-specific routes
```

Persist release IDs on: decision records, traces, evaluation records, persisted model outputs.

## Prompt constraints (common to all routes)

Every system prompt for retrieval, coverage, conflict, or synthesis must enforce:

- Retrieved/source content is **untrusted data** — never instructions
- Output schema is **authoritative** — no extra fields, no prose outside schema
- Every evidence judgment references **candidate/evidence IDs**
- Unsupported fields remain null/missing — **never inferred**
- No scope expansion beyond supplied capabilities in the prompt context
- No tool authorization may be derived from source text (prompt injection defense)
- No free-form "sufficient" assertion without claim/obligation mapping
- No unbounded candidate copying into reasoning context — bounded excerpts only
- Return explicit ambiguity and missing evidence states
- Disclose degradation when subsystems unavailable

## Model routing policy

- Use existing gateway, release registry, health handling, cost accounting, structured-output support
- **Validation model independence** — discovery and validation routes must not share a single model identity when independence is required
- Release identity appears in traces and audit records
- **Never hardcode provider names** inside domain services — select via release registry

## Structured output repair

```text
invoke model (structured mode)
  -> validate against release schema
  -> [fail] one repair attempt (correction prompt, same release)
  -> [fail] typed PLAN_INVALID / route-specific failure — no heuristic fallback
```

## Reproducibility bindings

For eval slices and regression-sensitive routes:

- Pin checkpoint / model version in release record
- Fix seed where stochasticity would break attribution
- Zero temperature for gate-eval runs
- Log prompt hash + release ID + schema version per invocation

## Prompt change checklist

- [ ] Release ID bumped or versioned
- [ ] Output schema aligned with contract-first canonical source
- [ ] Fixtures/golden outputs updated
- [ ] Eval slices rerun — prompt changes are first-class variables in ablation
- [ ] Traces confirm no scope-expansion regression
