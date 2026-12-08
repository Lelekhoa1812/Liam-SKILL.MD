# MAC Coordination (multi-agent coordination)

Multi-agent coordination for context-heavy AI systems. Prefer flexible LLM resolver networks over rigid deterministic pipelines.

## When to apply

- Multi-source ingestion (chat, email, transcripts, SOPs, internal docs, business rules, industry practices)
- Iterative user inputs with confirmation — progressive claim ingestion
- Conflict/resonance resolution across users or parties
- Evidence relevance, reconciliation, and data-quality consolidation
- Retrieval fusion across lexical, vector, graph, and exact channels

## Design principles

1. **MAC over monolith** — Specialized agents with typed roles beat one prompt doing everything
2. **Role hats (as many as needed)** — Evidence gatherer, conflict analyst, gap challenger, concept resolver, coverage auditor, synthesis critic — fuse Six-Hats-style diligence where useful
3. **Typed handoffs** — Schema-validated artifacts (plans, coverage audits, context packs), not freeform prose chains
4. **Deterministic shell, semantic core** — Orchestration enforces ACL, budgets, scope tiers; agents decide semantic inclusion and stance
5. **High-effort reasoning** — Deeply analyse what to implement; external research to enrich plans against best practices

## Document & user-input intelligence

Systems acting as intelligent middle-man / Senior BA must:

- Resolve data conflicts, resonance, and gaps collaboratively with users
- Challenge users on contradictions — not silent overwrite
- Support multi-party opinion weighting without collapsing dissent
- Classify source kind, trust class, and relevance dynamically (model-driven schema output)
- Weight relevance **per claim/obligation**, not globally
- Reinforce data quality through iterative confirmation
- Adapt to user behavior/preferences via structured feedback — not keyword profiles

## Scope tiers and retrieval

See `system-invariants.md` for tier definitions. Summary:

```text
Tier 0: explicit + session + validated prior evidence
Tier 1: workspace artefacts + linked local sources
Tier 2: federated corpus — named unresolved claims only
Tier 3: external research — explicitly required only
```

Independent channels in parallel:

- Lexical (BM25/FTS)
- Vector (embeddings + ANN/HNSW)
- Graph (relational/symbol/KG)
- Exact (user-supplied identifiers)

Federation: normalize → ACL filter before retrieval → dedupe → joint rerank → preserve conflicts.

MAC resolves: evidence relevance, reconciliation, consolidation — not a single static ranker.

## Anti-patterns

- Appending broader-tier results after local results without federation
- Cross-tenant or sibling-scope leakage
- Boolean sufficiency ("some hit" = covered)
- Claim auto-close from deliverable/answer presence without evidence
- Mid-object truncation of structured context by character count
- Rigid deterministic rules where natural language edge cases fail

## External research

When designing MAC or retrieval, research current patterns (contextual retrieval, agent harnesses, permission-before-retrieval, company-knowledge systems, agent eval methodology). Cite in A2A plans as local hypotheses.
