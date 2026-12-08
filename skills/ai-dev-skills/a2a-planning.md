# A2A Planning

Dense, machine-parseable plans for downstream coding agents. Human readability is not a goal.

## When to emit a full A2A plan

- Multi-file or multi-phase features
- Architectural changes touching contracts, persistence, or runtime topology
- AI pipelines (retrieval, synthesis, multi-agent coordination)
- Any work where getting the DAG wrong wastes an implementation cycle

Skip full A2A for trivial one-file fixes.

## Pre-plan deep scan (mandatory)

Before writing the plan:

1. Read project entry orientation docs
2. Run codebase graph/search over affected modules (graph tool if available)
3. Map current execution topology — how requests flow end-to-end today
4. Inventory existing contracts, releases, indexes, eval fixtures
5. Record strengths to retain and critical failures to correct

Plans grounded in repo reality — not idealized architecture.

## Required plan structure

Every substantial plan opens with an execution directive:

```yaml
mission:
  build: []      # concrete deliverables
preserve: []     # invariants, compat readers, user dirty files, system-of-record boundaries
prohibit: []     # anti-patterns — start from system-invariants.md template
```

Follow with numbered sections (minimum):

### 0. Execution directive
`mission` / `preserve` / `prohibit`. State implementation root and branch policy if applicable.

### 1. Architecture review snapshot
- Current execution topology (text diagram)
- Strengths to retain
- Critical failure table:

```yaml
critical_failures:
  - id: CA-01
    root_cause: ...
    manifestation: ...
    correction: ...
```

### 1.x Baseline quarantine (when tests exist)

```yaml
baseline:
  suites: {passed: N, failed: N, skipped: N}
  failure_classification:
    pre_existing: []
    regression: []
    environment: []
    overlap: []
  quarantined: []  # test_id, fingerprint, owner, justification
  rule: never claim improvement against moving baseline
```

### 2. Non-negotiable invariants
Load from `system-invariants.md`: authority boundaries, scope tiers, coverage semantics, lineage.

### 3. Contract-first foundation
- Schema inventory and canonical source
- Version policy (read vN, write vN+1)
- Capability release routes (see `prompt-releases.md`)
- Compatibility fixtures required

### 4.x Benchmark-derived hypotheses (when designing retrieval/eval/MAC)

External references are **hypotheses to reproduce locally** — not proof of quality:

```yaml
benchmark_hypotheses:
  - source: "<url or citation>"
    hypothesis: "what to try locally"
    falsifiable_check: "how to confirm or reject"
```

Encouraged domains: semantic+lexical code search, hierarchical indexing, agent harness design, permission-before-retrieval, contextual retrieval, agent eval methodology, concept/provenance standards (SKOS/PROV-style ideas).

### 5–N. Feature sections
Each feature: persistence, runtime flow (see `runtime-orchestration.md`), prompts, tests tied to acceptance.

### Implementation DAG

```text
P0 Baseline + preservation
  -> P1 Contract authority
    -> P2 ...
      -> Pn Evaluation + rollout decision
```

Each phase has **acceptance boundaries** — concrete pass/fail checks before next phase.

### Final acceptance definition

```yaml
architecture: []
features: []
quality: []
operations: []
```

## Planning rules

- Stable IDs everywhere (`CA-NN`, `P0`, claim IDs, schema versions)
- Cross-reference scanned code structure
- External research for enterprise patterns — cite as hypotheses
- No conversational filler; tables and YAML over prose
- Explicit rollback and quarantine rules for baseline failures
- Plans hand off to LLM coding agents only — density over friendliness

## Grill-me-first (planning gate)

Ask the user recursively before locking high-risk choices:

- Conflicting invariants or design principles
- Scope breaking compat or authority boundaries
- Performance/security trade-offs without project default
- Ambiguity in thesis, schema, or acceptance criteria
- Designs prone to rigidity, friction, or silent heuristic expansion

## Post-plan hardening

Blast-radius HIGH/CRITICAL, or auth/persistence/contracts touched:

→ If a project auditor skill is installed, run it and wait for its go or stop before coding. If none is installed, say so in the plan and get the user's go-ahead before coding.

## Handoff to implementation

1. Execution directive
2. DAG with phase boundaries
3. Critical failure corrections (what to fix, not just what's broken)
4. Contract shapes or schema paths
5. Verification vectors per atomic change
