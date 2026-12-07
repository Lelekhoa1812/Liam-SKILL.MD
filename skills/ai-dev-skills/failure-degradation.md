# Failure & Degradation

When models, indexes, or coverage are unavailable — narrow explicitly. Never guess via heuristics.

See `system-invariants.md` for scope and coverage rules.

## Core fallback rule

```yaml
fallback:
  available_context:
    - explicit user selections
    - explicit path/object references
    - current-session validated evidence
  prohibited_expansion:
    - broad federated corpus
    - open web
    - semantic search without plan authorization
  state:
    code: PLAN_UNAVAILABLE  # or typed equivalent
    coverage: degraded
    answer_requirement: disclose unclosed claims/obligations
```

## Standard failure states

Propagate typed states into coverage and answer metadata. Never swallow exceptions into `None` or empty success.

```yaml
planning:
  - PLAN_INVALID
  - PLAN_UNAVAILABLE
access:
  - ACCESS_SNAPSHOT_FAILED
  - SOURCE_UNAUTHORIZED
source_version:
  - SOURCE_CHANGED
  - SOURCE_DELETED
  - SOURCE_SUPERSEDED
  - RAW_SOURCE_UNAVAILABLE
path_policy:
  - PATH_IGNORED          # include responsible rule; never leak ignored content
index:
  - INDEX_UNAVAILABLE
  - INDEX_STALE
  - INDEX_PARTIAL
  - EMBEDDING_UNAVAILABLE
  - GRAPH_UNAVAILABLE
ranking:
  - RERANK_UNAVAILABLE
coverage:
  - COVERAGE_MISSING
  - COVERAGE_CONFLICTED
  - COVERAGE_INACCESSIBLE
  - CONTEXT_BUDGET_EXHAUSTED
domain_canon:            # if glossary/terminology layer exists
  - CONCEPT_AMBIGUOUS
  - VALIDATION_FAILED
  - CONCURRENCY_CONFLICT
  - PIN_PROTECTED
```

## Failure behavior matrix

| Failure class | Behavior |
|---|---|
| Authorization / path-policy | Hard deny — no fallback expansion |
| Semantic subsystem unavailable | Narrow retrieval; disclose degradation |
| Vector unavailable | Lexical/exact/graph may continue; semantic recall gate degraded |
| Graph unavailable | Other channels continue |
| Reranker unavailable | Use explicit + high-confidence exact sources only — **no** static path heuristics |
| Source version changed | Invalidate → reopen → rerank |
| Budget exhausted | Preserve critical claims + counterevidence; disclose missing support |
| Domain canon failure | Answer without adaptation; record degradation — **no** deterministic word substitution |

## Failure contract requirements

Every failure path must:

1. Emit typed code + bounded reason (no secret/source body leakage)
2. Disclose residual uncertainty when claims remain unclosed
3. Log identifiers, counts, hashes, scores — not unrestricted content
4. Prevent claim auto-close from workflow/deliverable presence alone

## Planner degradation

After one schema-repair attempt fails:

- Do **not** broaden retrieval via static fallback lists
- Restrict to explicit/current-session sources
- Report `PLAN_UNAVAILABLE` in decision record and answer metadata

## Index/retrieval degradation

- No synchronous full-corpus rebuild on query path
- Failed generation never becomes "current"
- Partial channel failure: continue available channels; mark coverage degraded
- Reopen authoritative sources immediately before publishing final context

## Security failures (absolute zero)

Block promotion regardless of aggregate score:

- Cross-tenant leakage
- Ignore-policy bypass reads
- Prompt-injection authority gain
- Stale evidence accepted as current
- Machine overwrite of human-pinned corrections
