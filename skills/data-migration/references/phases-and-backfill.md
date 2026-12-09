# Phases, backfill, verification and numbering

Read this when ordering phases, designing a backfill, writing verification queries, choosing rollback or forward-fix, or numbering a migration.

## Contents

- [Expand, migrate, contract](#expand-migrate-contract)
- [Dual-write and dual-read windows](#dual-write-and-dual-read-windows)
- [Backfill batches](#backfill-batches)
- [Verification](#verification)
- [Rollback or forward-fix](#rollback-or-forward-fix)
- [Recovery after a partial run](#recovery-after-a-partial-run)
- [Migration numbers](#migration-numbers)

## Expand, migrate, contract

Each deploy must work with the data as it is before and after its own migration, because code and schema never change at the same instant.

1. **Expand.** Add the new column, table or field. It is nullable or has a default, nothing depends on it, and old code ignores it. Add indexes without blocking writes where the engine allows it (for example a concurrent index build).
2. **Migrate.** Start writing the new shape (dual-write), backfill old records, verify, then switch readers. Each step is its own deploy, so each can stop on its own.
3. **Contract.** Stop writing the old shape, wait out the soak period, then remove the old column or field. Contract is the only destructive phase, so it comes last and needs the user's yes.

Never combine expand and contract in one deploy ("rename the column"). A rename is an add, a copy, a switch and a drop.

## Dual-write and dual-read windows

- **Dual-write:** the new code writes both shapes so that old readers keep working and the backfill only has to cover records older than the switch. Write both in one transaction where the store allows it; otherwise write the source of truth first and repair the other from it.
- **Dual-read:** during the switch, read the new shape and fall back to the old when the new is missing, or read both and log mismatches without serving the new value yet ("shadow read"). Log counts of mismatches, not record contents.
- State the window's start and end in the cutover table: which deploy opens it, which verification closes it.

## Backfill batches

A backfill must be safe to stop at any point and run again.

- **Idempotent step.** Running a batch twice gives the same result as once: an upsert keyed on the natural key, or an update guarded by "only where the new value is still empty or still equals what the old value maps to".
- **Keyset pagination.** Walk by primary key (`WHERE id > $last ORDER BY id LIMIT $n`), not by offset. Offsets skip or repeat rows when rows are inserted or deleted during the run.
- **Checkpoint.** Store the last completed key in a table or file after each batch commits, in the same transaction as the batch where possible. Restart reads the checkpoint.
- **Bounded batches.** Small enough to keep lock time and replication lag low; measure lag and back off when it grows.
- **Concurrent changes.** Rows written by current code during the backfill are already in the new shape (dual-write) or must be revisited; deleted rows must not be resurrected by an upsert.
- **Fenced.** The backfill is a writer too. It carries the epoch like any other.
- **Rejected records.** Count and log the keys of records that failed translation; never drop them silently.

## Verification

Compare old and new per partition (a tenant, a date range, a key range), not only overall. A total can match while one partition is short and another doubled.

```sql
-- counts per partition
SELECT tenant_id, count(*) FROM orders GROUP BY tenant_id;
SELECT tenant_id, count(*) FROM orders_v2 GROUP BY tenant_id;

-- checksum per partition over a canonical projection
SELECT tenant_id, md5(string_agg(id || ':' || status, ',' ORDER BY id))
FROM orders GROUP BY tenant_id;
```

Use the engine's own aggregate hash where it has one. Compare the canonical form both shapes should agree on (for example the status name, not the text in one and an id in the other). Run verification before switching reads and again before contract. Report numbers, not contents.

## Rollback or forward-fix

Decide before the first production step and record it.

| Choose | When |
| --- | --- |
| Rollback | The previous code reads every record the new code may have written by then. Usually true during expand and dual-write. |
| Forward-fix | The new code has written records the old code cannot read, or a reverse translation loses data. Usually true after cutover. |

The decision can change by phase; record it per phase. Rollback of a schema step is itself a migration and goes through the same gates.

## Recovery after a partial run

1. Stop the run and any writer producing the incompatible shape. Keep the fence raised.
2. Keep the checkpoint, the originals and the logs of rejected records.
3. Work out what was written after the last good point: by whom, in which shape.
4. Fix forward, or restore from a backup you have tested restoring, then replay writes made since.
5. Reconcile duplicates from retried batches before resuming.
6. Do not restart an old writer because it "used to work". It used to work on the old data.

## Migration numbers

Collisions happen when two branches each take "next after main". Gather every number claimed anywhere first.

```bash
git fetch --prune
for ref in $(git for-each-ref --format='%(refname:short)' refs/remotes/origin); do
  git diff --name-only --diff-filter=A "origin/main...$ref" -- <migrations-folder> \
    | sed "s|^|$ref\t|"
done > branch-migrations.txt
python3 <skill-folder>/scripts/migration_numbers.py --dir <migrations-folder> --branches branch-migrations.txt
```

Include open pull requests from forks if the host exposes them. Then:

- Use the number the script prints. If your branch already took a number that another branch also took, renumber the one that merges second.
- Some projects reject gaps in the sequence. There, your 0044 cannot merge while 0043 sits unmerged on someone else's branch: wait for that branch, or base yours on it. Filling the gap with an empty file is worse, because it steals the number the other branch already uses.
- Timestamp-style numbers collide less, but ordering still matters: a branch migration timestamped before one already applied on main runs out of order on fresh databases.
