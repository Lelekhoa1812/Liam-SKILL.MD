# Execution Preservation

Protect baseline integrity before and during implementation.

## Deep scan (mandatory first step)

Before planning or modifying:

1. Read project entry orientation docs (README, AGENTS.md, CONTRIBUTING, or equivalent)
2. Map affected modules via codebase graph/search — trace real execution flow end-to-end
3. Inventory contracts, prompts, migrations, and docs in scope
4. Record current topology and what must be preserved

"Deeply scan and analyse code comprehensively" before substantial work — not drive-by grep.

## Pre-flight

Before modifying anything:

1. Inspect VCS state; record current commit hash
2. List/hash every dirty file → **preservation ledger**
3. Assign pre-existing user changes to `preserve` in execution directive
4. Do not reset, replace, reformat, or "clean up" outside implementation surface

## Preservation ledger

```yaml
preservation_ledger:
  baseline_commit: "<sha>"
  dirty_files:
    - path: ...
      owner: pre_existing | current_task
      action: preserve | intersect | quarantine
  quarantined_failures: []
```

## Baseline test discipline

Never claim improvement against a moving baseline.

1. Run relevant test suites; record pass/fail/skip counts
2. Classify every failure:
   - `pre_existing` — before this task
   - `regression` — introduced by current work
   - `environment` — infra/config dependent
   - `overlap` — same surface as current task
3. Fix `overlap` and `regression` before feature attribution
4. Quarantine unrelated failures: test ID, commit/diff fingerprint, owner, justification
5. Repair contract drift on overlapping surface **before** introducing new schema versions

## Phase acceptance boundaries

Do not start phase Pn+1 until Pn passes:

```yaml
P0_baseline:
  - worktree preserved
  - validator parity restored or drift documented
  - unrelated failures quarantined
P1_contracts:
  - cross-language validators agree
  - contract census clean
```

Adapt to task DAG; always explicit pass/fail gates.

## Version refactor protocol

When consolidating schema/prompt/migration versions:

1. Plan all renames/merges before editing
2. Retire dead duplicates — one baseline per concept
3. Grep extensively for legacy references
4. Verify no orphaned readers if predecessor retired

## Branch policy (when applicable)

Large features may use a dedicated branch; keep default branch clean until merge-ready. State policy in execution directive.
