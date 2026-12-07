# Runtime Orchestration

End-to-end pipeline pattern for AI systems combining planning, retrieval, coverage, synthesis, and audit.

Adapt step names to the project; preserve ordering invariants.

## Reference pipeline

```text
01 authenticate actor
02 resolve tenant/workspace/session scope
03 capture access snapshot and source capabilities
04 compile explicit references + session evidence
05 invoke typed plan model
06 validate plan against scope and capabilities
07 query validated prior evidence (if reuse enabled)
08 validate every reusable source fingerprint
09 federate Tier-0 candidates
10 rerank + run coverage audit
11 if named gaps remain → retrieve Tier-1 candidates
12 rerank full pool + rerun coverage
13 if authorized named gaps remain → retrieve Tier-2 federated extracts
14 rerank full pool + rerun coverage
15 if authorized/required → Tier-3 external research
16 analyze conflicts, authority, time, ambiguity
17 select complete token-bounded source bundles
18 reopen authoritative sources + revalidate fingerprints
19 resolve domain concept layers (glossary/terminology if applicable)
20 publish immutable decision record + context pack
21 attach record to run and agent assignments
22 execute agent/tool jobs against manifest slices
23 persist evidence receipts with source fingerprints
24 reduce child returns using evidence IDs — not child prose
25 publish final lineage if new evidence acquired
26 synthesize answer from final context and evidence
27 validate material claims, citations, coverage disclosures
28 write immutable final answer/artifact
29 update rebuildable search/discovery projections
30 emit trace/metrics without raw unrestricted bodies
31 trigger async discovery jobs (if applicable)
```

## Transaction boundaries

Commit atomically at:

- access snapshot publication
- index-generation pointer swap
- decision record (manifest) publication
- answer/artifact finalization
- domain revision publication (glossary, config canon)
- outbox/event publication

**Never hold database transactions open across model or external-tool calls.**

## Async vs sync rules

- Index/corpus refresh: background publication; queries consume published generation + bounded live delta
- Full-tree walk/hash during user query path: **prohibited**
- Failed index generation never becomes "current"
- Discovery/validation pipelines: async with explicit publication gate

## Context assembly

- Estimate tokens per **complete** bundle before inclusion
- Reduce candidate count or excerpt span to fit budget
- **Never** cut serialized structured objects mid-field
- Preserve at least one support or explicit missing state for every critical claim
- Preserve counterevidence even when it lowers source diversity
- Changed final content hash invalidates selection → one bounded rerank/refill pass

## Child agent reduction

When orchestrating sub-agents:

- Pass decision record slices + evidence IDs + capability release refs
- Child returns cite evidence IDs and typed states — not prose chains as authority
- Merge via schema-validated artifacts, not freeform summarization
