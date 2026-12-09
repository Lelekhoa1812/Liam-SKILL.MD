# Plan file format

Read this when writing or fixing the plan file that `scripts/migration_plan_check.py` checks.

The plan is one JSON object. Keep it next to the migration (for example `<migrations-folder>/<number>_<name>.plan.json`) so review sees both.

## Fields

| Field | Type | Meaning |
| --- | --- | --- |
| `migration` | string | Name of the migration. |
| `decision.strategy` | `"rollback"` or `"forward-fix"` | What happens if a production step fails. |
| `decision.reason` | string | Why that strategy is safe for this change. |
| `decision.recorded_before_start` | `true` | Confirms it was agreed before the first production step. |
| `rehearsal.environment` | string | Where the rehearsal ran; must not be production. |
| `rehearsal.stale_writer_rejected` | `true` | A paused old writer was resumed after the cutover and its write was rejected. |
| `rehearsal.data_unchanged` | `true` | The stored data was unchanged by that write (checksum compared). |
| `rehearsal.current_writer_control` | `true` | A current writer's write succeeded in the same rehearsal. |
| `phases[]` | list | In execution order. |
| `phases[].name` | string | Short label. |
| `phases[].kind` | string | One of `expand`, `dual-write`, `backfill`, `verify`, `switch-reads`, `cutover`, `contract`. |
| `phases[].writers` | string | Who may write. |
| `phases[].allowed_writes` | string | What each writer may write. |
| `phases[].enforcement` | string | What enforces it. A bare "lock" or "deploy v2" is rejected. |
| `phases[].readiness_evidence` | string | What proves the phase is ready. |
| `phases[].on_failure` | string | Stop condition and route back. Restarting old writers is rejected. |
| `phases[].batch` | object | Backfill only: `idempotent: true`, `resumable: true`, `checkpoint` (where progress is stored). |
| `phases[].verification` | object | Verify only: `counts: true`, `checksums: true`, `per_partition: true`. |

Placeholders such as `TBD`, `TODO`, `n/a`, `?` or an empty string count as missing.

## What the checker enforces

- Every phase answers all five questions.
- Phase kinds never go backwards in the order expand, dual-write, backfill, verify, switch-reads or cutover, contract.
- A plan with a backfill or cutover starts with expand; a contract has a verify before it; every plan has a verify.
- The decision and rehearsal objects are complete.

It cannot check that the answers are true. Review them against deploy evidence and the rehearsal log.

## Example

```json
{
  "migration": "0043_order_status_reference",
  "decision": {
    "strategy": "forward-fix",
    "reason": "After cutover v2 writes status_id only, which v1 cannot read; before cutover v1 still works, so earlier phases fall back by disabling v2 dual-write.",
    "recorded_before_start": true
  },
  "rehearsal": {
    "environment": "disposable copy of staging restored from last night's snapshot",
    "stale_writer_rejected": true,
    "data_unchanged": true,
    "current_writer_control": true
  },
  "phases": [
    {
      "name": "add status_id",
      "kind": "expand",
      "writers": "API v1, billing worker v1, nightly import",
      "allowed_writes": "status text only; status_id stays null",
      "enforcement": "status_id is nullable with no default and no reader; v1 statements do not name it",
      "readiness_evidence": "migration applied to a copy; v1 suite green against the new schema",
      "on_failure": "drop the unused column; nothing reads it"
    },
    {
      "name": "dual-write",
      "kind": "dual-write",
      "writers": "API v2 (both columns), billing worker v1 (text), nightly import (text)",
      "allowed_writes": "v2 writes text and status_id in one transaction; v1 writers text only",
      "enforcement": "insert and update trigger sets status_id from text when a v1 writer leaves it null",
      "readiness_evidence": "trigger unit test; mismatch query returns 0 on the copy",
      "on_failure": "turn off v2 dual-write flag; trigger keeps both columns in step"
    },
    {
      "name": "backfill old rows",
      "kind": "backfill",
      "writers": "backfill job at epoch 2, API v2, billing worker v1",
      "allowed_writes": "backfill sets status_id only where it is null",
      "enforcement": "UPDATE ... WHERE id > $last AND status_id IS NULL, carrying writer_epoch",
      "readiness_evidence": "full run on the copy; restart from checkpoint mid-run gave identical checksums",
      "on_failure": "stop the job; checkpoint row keeps the last key; rerun resumes",
      "batch": {"idempotent": true, "resumable": true, "checkpoint": "migration_progress row keyed by migration name", "size": 1000}
    },
    {
      "name": "verify",
      "kind": "verify",
      "writers": "unchanged from dual-write",
      "allowed_writes": "unchanged from dual-write",
      "enforcement": "unchanged from dual-write",
      "readiness_evidence": "counts and status checksums equal for every tenant",
      "on_failure": "list mismatched tenants; re-run backfill for them; do not switch reads",
      "verification": {"counts": true, "checksums": true, "per_partition": true}
    },
    {
      "name": "cutover to v2 writers",
      "kind": "cutover",
      "writers": "API v2 and billing worker v2 only",
      "allowed_writes": "status_id only",
      "enforcement": "control table epoch raised to 3 in the switch transaction; trigger rejects writes from sessions below epoch 3; v1 role loses UPDATE grant",
      "readiness_evidence": "deployed versions from the deploy log; rehearsal recorded above",
      "on_failure": "stop; keep epoch 3; fix forward in v2; the v1 worker stays stopped"
    },
    {
      "name": "drop status text",
      "kind": "contract",
      "writers": "API v2 and billing worker v2",
      "allowed_writes": "status_id only",
      "enforcement": "column removed after two-week soak with the user's yes",
      "readiness_evidence": "no reads of the text column in two weeks of query logs; second verification run",
      "on_failure": "restore the column from the pre-contract backup into a side table and repoint reports"
    }
  ]
}
```
