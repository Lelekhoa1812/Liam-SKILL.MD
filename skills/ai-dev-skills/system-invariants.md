# System Invariants

Universal authority, scope, and prohibition patterns for AI systems with retrieval, evidence, and multi-agent flows.

Apply when designing or reviewing any context-heavy pipeline — adapt names to the project's domain.

## Authority boundaries

```yaml
authoritative:        # system of record — disputes reopen here
  content: "Git, blob store, or durable bytes for source material"
  decisions: "immutable decision records (manifests, audit logs)"
  evidence: "durable evidence receipts with source fingerprints"
  permissions: "current membership, roles, ACL state"
  domain_canon: "pinned human corrections, glossary revisions"  # if applicable

rebuildable:          # disposable projections — rebuild from authoritative sources
  lexical_indexes: true
  vector_indexes: true
  graphs: true
  search_projections: true
  discovery_hints: true

never_authoritative:  # must not satisfy claims or citations alone
  - vector similarity scores
  - graph topology
  - cached excerpts
  - prior model answer prose
  - model confidence without cited evidence
  - reranker scores without linked sources
```

**Rule:** If index and authoritative source disagree, reopen the authoritative bytes.

## Scope tiers (progressive expansion)

Expand scope only when typed coverage identifies **named unresolved claims**. Never append broader scope silently.

```text
Tier 0: explicit user selections + session tail + validated prior evidence
Tier 1: active workspace artefacts + linked local sources
Tier 2: federated/shared corpus — only for named unresolved claims
Tier 3: external research — only when explicitly required or typed as necessary
```

Cross-tier rules:

- ACL filter **before** retrieval, not after
- Normalize all authorized candidates → dedupe → joint rerank → preserve conflicts
- Sibling/cross-tenant scope never eligible
- Broader tier cannot create ambient memory outside active workspace boundary

## Execution directive: prohibit pattern

Every substantial plan must list explicit prohibitions. Universal anti-patterns:

```yaml
prohibit:
  - prior_answer_prose_as_evidence
  - cross_scope_artefact_retrieval
  - post_generation_regex_paraphrasing
  - keyword_or_path_heuristics_as_semantic_routing
  - broad_corpus_fallback_after_planner_failure
  - synchronous_full_corpus_rebuild_during_user_query
  - swallowed_subsystem_exceptions
  - machine_overwrite_of_human_pinned_corrections
  - retrieval_before_acl_filtering
  - unrestricted_source_bodies_or_secrets_in_telemetry
  - substring_truncation_of_structured_context_objects
  - obligation_auto_close_from_deliverable_presence_alone
```

Add project-specific prohibitions under the same block.

## Coverage semantics

Boolean sufficiency is forbidden. Every claim/question (obligation) must resolve to a typed state:

```yaml
states:
  - supported
  - conflicted
  - missing
  - inaccessible
  - stale
  - degraded
```

Mark supported only when evidence receipts exist, remain authorized, pass version validation, and contain an explicit support stance.

## Lineage and provenance

- Decision records are immutable audit artefacts, not mutable caches
- Child jobs/agents inherit context, access, obligation, and capability-release references
- Evidence IDs in handoffs — not intermediate agent prose
- Final lineage published when new evidence acquired mid-run

## Autonomy vs steward approval

Document exceptions explicitly:

- **Autonomous paths** — e.g. machine-discovered glossary candidates requiring independent validation before publication
- **Steward paths** — policies, deployments, consequential actions, pinned human corrections

Never silently expand autonomous scope into steward-only domains.
