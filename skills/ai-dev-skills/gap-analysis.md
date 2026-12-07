# Gap Analysis

Pressure-test plans and implementations against codebase reality. Iterate until grounded or blocked.

Mirrors extended-plan Tasks 3–4: plan review, gap analysis, risk assessment, further improvements.

## When to run

- After deep scan, before implementation starts
- After initial A2A plan is drafted
- After each major DAG phase completes
- When user reprompts: review, gaps, what's missing, extended-plan tasks
- Before declaring work complete

## Four-task extended-plan protocol

### Task A — Baseline refactor review
- Schema/prompt/migration version hygiene
- Retire dead duplicates; grep legacy refs
- → `execution-preservation.md`, `contract-first.md`

### Task B — Domain intelligence gaps
- Multi-source ingestion, conflict resolution, collaborative challenge flows
- MAC role coverage, source classification, per-claim weighting
- → `mac-coordination.md`, `system-invariants.md`

### Task C — Plan vs implementation
- Map every plan action → code reality
- Root-cause table for defects found
- Cross-reference scanned structure and design
- → this file + `a2a-planning.md`

### Task D — Further improvements
- Enterprise stress-test: runtime perf, UX, adversarial input, scale
- One attributable hypothesis per iteration
- → `evaluation-loop.md`, `validation-live.md`

## Gap analysis loop

```text
1. Deep scan — graph/search affected modules
2. Map plan tasks → code reality
3. Pressure-test: design flaws, perf, security, missing invariants
4. Update root-cause table (ID → cause → manifestation → correction)
5. Cross-reference plan coverage vs scanned structure
6. Risk-assess: scale, adversarial input, model stochasticity
7. Emit delta plan, questions, or non-promotion report
```

## Root-cause classification (before any patch)

Trace evidence required. Do not patch until class is supported:

| Class | Example manifestation |
|---|---|
| retrieval miss | wrong channel, insufficient recall |
| ACL leak | cross-tenant candidate surfaced |
| schema drift | valid model output rejected by stale validator |
| claim laundering | deliverable presence closes coverage without evidence |
| truncation corruption | mid-JSON cut by char budget |
| semantic shortcut | regex/keyword routing wrong channel |
| provenance break | child job missing decision-record lineage |
| evaluator defect | grader contradicts authoritative fixture |
| context dilution | excessive irrelevant tokens |
| flawed reasoning path | plan/coverage/synthesis disconnect |
| schema ambiguity | validates but semantically wrong |

## Grill-me-first protocol

On conflict or ambiguity, ask the user recursively:

- Design principle vs technical approach
- Authority boundary decisions
- Compat vs clean-break version policy
- Acceptable degradation behavior
- Eval gate thresholds for this slice

Never assume idealized designs prone to rigidity or high friction.

## Enterprise stress-test dimensions

- Runtime: p50/p95 latency, index lag, token/cost
- UX: error recovery, disclosure of uncertainty, concurrency
- Reusability: scenarios outside test suite
- Adversarial: injection, scope escape, stale reuse
- Operations: shadow parity, rollback path

## Output formats

**Gap delta:**

```yaml
gap_analysis:
  plan_ref: "<section or phase>"
  grounded: []
  partial: []
  missing: []
  defects: []
  risks: []
  recommended_next: []   # DAG-respecting order
```

**When blocked:** emit numbered questions before proceeding.
