---
name: ai-dev-skills
description: Orchestrates AI feature development — deep scan, A2A planning, system invariants, contract-first implementation, prompt releases, MAC coordination, runtime orchestration, gap analysis, layered validation, evaluation loops, and rollout discipline. Use when planning features, implementing AI/LLM pipelines, writing schemas/prompts, designing retrieval/orchestration, pressure-testing designs, running eval iterations, or declaring work complete.
---

# AI Development Skills

Master catalog for consistent, high-reasoning AI project development. Load sub-documents on demand; do not load all at once.

## When to use

- New feature, architectural change, or multi-file AI pipeline work
- Schema/prompt/validator or capability-release work
- Multi-source context, retrieval, federation, or multi-agent coordination
- Plan review, gap-analysis passes, or "is this done?" validation
- Evaluation failures needing root-cause classification
- Release promotion (shadow → canary → GA)

## Workflow router

```text
User request
  → execution-preservation.md (deep scan + baseline + ledger)
  → a2a-planning.md (dense plan + DAG + acceptance)
  → system-invariants.md (authority, scope tiers, prohibitions)
  → [optional] project auditor skill, if installed; hold coding until it returns a clear go or stop
  → contract-first.md + prompt-releases.md (if contracts/models touched)
  → runtime-orchestration.md (if pipeline/runtime design)
  → engineering-principles.md + mac-coordination.md
  → tool-approvals.md (if tools can cause effects)
  → failure-degradation.md (degraded paths)
  → [implement]
  → evaluation-loop.md
  → validation-live.md
  → gap-analysis.md (plan vs reality — also mid-flight)
  → rollout-operations.md (when promoting)
```

## Request routing

When the user asks for one of these, read the listed files first:

| Request | Read |
|---|---|
| Baseline or version refactor | `execution-preservation.md`, `contract-first.md` |
| Document and user-input intelligence | `mac-coordination.md`, `system-invariants.md`, `prompt-releases.md` |
| Plan review and gap analysis | `gap-analysis.md`, `a2a-planning.md` |
| Further improvements or stress testing of an existing system | `gap-analysis.md`, `evaluation-loop.md`, `validation-live.md` |

## Sub-skills

| File | Purpose |
|---|---|
| [system-invariants.md](system-invariants.md) | Authority boundaries, scope tiers, prohibitions, coverage semantics |
| [engineering-principles.md](engineering-principles.md) | Generalization, trust split, reproducibility, quality ordering |
| [a2a-planning.md](a2a-planning.md) | A2A plan format, topology, benchmark hypotheses, DAG |
| [contract-first.md](contract-first.md) | Schema authority, versioning, validator parity |
| [prompt-releases.md](prompt-releases.md) | Model routes, prompt constraints, release attribution |
| [runtime-orchestration.md](runtime-orchestration.md) | End-to-end pipeline, transactions, context assembly |
| [execution-preservation.md](execution-preservation.md) | Deep scan, preservation ledger, version refactor |
| [mac-coordination.md](mac-coordination.md) | Multi-agent roles, source fusion, collaborative intelligence |
| [tool-approvals.md](tool-approvals.md) | Read when a model can request writes, sends, payments or privileged routes: approvals bound to actor, target, arguments and version, re-checked at the effect; deny lists are not a boundary |
| [failure-degradation.md](failure-degradation.md) | Full failure contract, typed degrade states |
| [gap-analysis.md](gap-analysis.md) | Pressure-test, root-cause table, grill-me-first |
| [evaluation-loop.md](evaluation-loop.md) | Iteration loop, trace grading, ablations, non-promotion |
| [validation-live.md](validation-live.md) | Live validation, actor simulation, done definition |
| [rollout-operations.md](rollout-operations.md) | Capability releases, shadow/canary/GA, telemetry |

## Related skills (when present in project)

| Skill | When |
|---|---|
| Project auditor (`auditor/SKILL.md` or equivalent) | Post-plan hardening, high blast-radius |
| Codebase graph or code-search tool | Mandatory deep scan before substantial plans |
| [`comment-insight`](../comment-insight/SKILL.md) | Non-trivial feature additions and bug fixes |
| [`db-egress`](../db-egress/SKILL.md) | Step documents, progress writes, polls, or any per-item database call |
| [`lean-engineering`](../lean-engineering/SKILL.md) | Choosing the smallest correct implementation |
| [`ask-before-deciding`](../ask-before-deciding/SKILL.md) | Any decision that is the user's to make |
| [`code-review-fix-discipline`](../code-review-fix-discipline/SKILL.md) | Review and fix loops on a batch of changes |
| [`handoff`](../handoff/SKILL.md) | Ending a session or passing work to another agent |

## Output contract

Handoffs target **downstream coding agents**, not human readers:

- YAML/JSON with stable IDs (`CA-NN`, `P0`, `MOD_NNN`)
- `mission` / `preserve` / `prohibit` execution directive
- Phase acceptance boundaries + final acceptance checklist
- Trace-backed failure classification before patches
- Non-promotion report at iteration cap or fatal gate miss

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
