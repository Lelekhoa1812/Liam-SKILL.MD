# Evaluation Loop

Autonomous continuous improvement until gates pass or iteration cap yields a non-promotion report.

Continuous loop from extended plan: **Run Test → Audit Response → Diagnose Root-cause → Refine Architecture** — repeat until deep, multi-layered comprehension and surgical domain-accurate outputs for complex requests.

## Core loop

```text
Run frozen suite (+ stochastic trials where behavior is non-deterministic)
  -> inspect traces and outputs — not pass/fail alone
  -> classify root cause (gap-analysis.md)
  -> state ONE falsifiable hypothesis
  -> change ONE attributable variable (architecture / prompt / schema / index / reranker)
  -> run ablation arm
  -> rerun public cases
  -> rerun hidden / holdout slices
  -> compare per-slice metrics, cost, regressions
  -> accept | reject | revert release
```

Credit/cost is not a reason to under-test. Broad scenario variation and edge cases expected before production.

## Trace grading (end-to-end attribution)

Mechanical unit tests alone miss retrieval causality. Grade at multiple levels:

```yaml
trace_grading:
  candidate_level: "right sources retrieved? ACL respected?"
  pack_level: "bundles complete, non-truncated, budget-correct?"
  evidence_level: "receipts valid, version-current, stance correct?"
  response_level: "claims cited, conflicts disclosed, obligations closed honestly?"
```

Existing suites testing mechanics must extend to **trace-linked** eval — not replace with aggregate pass rate.

## Stochastic trials

Model behavior requires repeated trials and trace inspection:

- Run critical scenarios multiple times at non-zero temperature where production behaves stochastically
- Report pass rate and variance per slice — not single lucky run
- Adversarial trials: target 5/5 (or project-defined) for critical security/reasoning scenarios

## Iteration rules

- One hypothesis per iteration
- Safety failures always prevent promotion
- Stop early only after **every release gate passes twice consecutively**
- Plateau: primary macro outcome improves <1pp over two iterations → stop and report
- At iteration cap (commonly six): publish non-promotion report — do not silent-ship

## Ablation arms (adapt to project)

Predeclare when evaluating retrieval/context systems:

- vector off/on
- graph off/on
- prior evidence reuse off/on
- federated-tier expansion off/on
- model reranker vs deterministic fusion only
- domain concept context off/on
- candidate pool size profiles

## Metric categories

```yaml
retrieval:
  - Recall@K, nDCG@K per critical slice
  - irrelevant_context_tokens vs baseline
evidence:
  - citation precision/recall on material claims
  - stale_evidence_acceptance_rate      # absolute zero
  - unauthorized_candidate_rate         # absolute zero
reuse:
  - warm search/read/token reduction
domain_canon:   # if applicable
  - concept/relation F1, disambiguation, pinned retention
security:       # absolute zero
  - cross_tenant_leakage, ignore_policy_bypass, injection authority gain
operations:
  - p50/p95 latency, model/embedding/reranker cost, index lag
```

Set thresholds in A2A plan per slice. Example pattern:

- Recall@20 ≥ 0.90 per critical slice
- Citation precision = 1.00
- Adversarial trials 5/5 for critical scenarios

## Deterministic test layers

Alongside model eval:

- Contract: vN read / vN+1 write, validator parity
- ACL/RLS: cross-tenant denial on all surfaces
- Immutability: decision records, lineage, no silent mutation
- Regression: full unit/integration + schema/migration + contract census

## Non-promotion report (required at cap or fatal gate miss)

```yaml
non_promotion_report:
  failed_gates: []
  affected_slices: []
  trace_root_causes: []
  hypotheses_attempted: []
  ablation_results: []
  unresolved_dependencies: []
  security_privacy_implications: []
  latency_cost_impact: []
  recommended_next_experiment: []
  remain_shadow_or_disabled: []
```

Do not patch failing examples until failure class is trace-supported.
