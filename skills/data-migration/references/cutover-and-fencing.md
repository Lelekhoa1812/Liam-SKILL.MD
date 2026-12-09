# Cutover and fencing

Read this when choosing what enforces a phase, writing a fencing condition for a particular store, or designing the rehearsal.

## The five questions, answered well

| Question | A weak answer | A checkable answer |
| --- | --- | --- |
| Who may write? | "the app" | Every path by name and running version: API v2.3, invoice worker v1.8 (two pods), nightly import, support console, the reporting user with write grants. Unknown paths listed as unknown. |
| What may each write? | "new format" | Per writer: which columns or fields, old shape or new, whether it may create, update or delete, and any translation it applies. |
| What enforces it? | "a lock", "deploy v2" | The mechanism, the place the store checks it, and the paths that bypass it, for example "conditional update on `writer_epoch`; the support console writes through the API so it is covered; the reporting user's write grant is revoked in the same change". |
| What proves readiness? | "tests pass" | Deployed versions from the deploy system, the rehearsal result (stale write rejected, data unchanged, current writer succeeds), mismatch query at zero in a copy. |
| What if it fails? | "roll back" | The stop condition, what is kept (checkpoint, originals), who decides, and the route back that does not restart old writers on the new format. |

When a writer cannot be listed or excluded, say the phase is not ready. That blocks conversion and retirement; it does not block discovery, compatibility work or rehearsal.

## Ways to enforce a phase

Pick the smallest one that reaches every writer.

| Mechanism | Reaches | Does not reach |
| --- | --- | --- |
| Conditional write on an epoch or version column | Any writer that goes through statements you control | A writer with its own unconditional statements, unless the column has a check or trigger too |
| Database trigger or check constraint that rejects the old shape | Every writer, including direct clients | Writers to a different store; bulk loaders that disable triggers |
| Revoking write grants from the old writer's database role | Every session using that role, once existing sessions end | Writers sharing a role with the new code |
| Stopping and draining the old writer in a maintenance window | Everything, if admission is closed and queues, schedules and retries are paused | Processes that restart automatically, delayed retries released later |
| Single process doing the whole conversion with writes closed | Small datasets that fit a window | Anything with an availability requirement during the window |

An application-level lock (advisory lock, distributed lock, feature flag) only constrains code that asks for it. A legacy worker or a direct client that never asks is untouched. Treat it as coordination, not enforcement.

A row version stops two current writers overwriting each other. A writer epoch stops an old generation of writers. They solve different problems; a cutover usually needs the epoch.

## Fencing conditions by store

The pattern is the same everywhere: the write carries the token, the store compares it in the same step, and the caller checks whether the write happened.

Relational database:

```sql
UPDATE orders
SET status_id = $1, writer_epoch = $2
WHERE id = $3 AND writer_epoch <= $2;
-- rows affected = 0 means a newer epoch owns this row: stop, do not retry blindly
```

For a whole-table cutover, keep the current epoch in a one-row control table and have a trigger reject writes whose session epoch is lower. Raise it in the same transaction that switches the readers.

Document or key-value stores: use the store's conditional write (a condition expression, an `if-match` on an entity tag, a compare-and-set on a revision). Object storage: use generation or entity-tag preconditions on put and delete. Queues and streams: carry the epoch in the message and have the consumer's write be conditional, because the queue itself does not know about epochs.

Rules for the token:

- It only increases and is stored durably, so a restart cannot hand out an old value.
- The store, or a single coordinator writing to the store, assigns it. A caller-supplied epoch proves nothing.
- Issuing a new token does nothing until the store compares against it. "We issued epoch 7" is not readiness; "the store rejected an epoch-6 write" is.

## Why a lease is not enough

A lease says "you may act until time T". The holder's clock and the holder's process are not under the lease's control. A worker that starts a write, stalls in a long garbage-collection pause or a suspended VM, and wakes after T still believes it holds the lease, and its write lands after the new writer started. Only a check at the store, at write time, catches that. Leases are useful to decide who should try; fencing decides whose write counts.

## Rehearsal script outline

Run in a disposable copy with representative data.

1. Snapshot a checksum of the rows the old writer will touch.
2. Start the old writer and stop it just before its write: a breakpoint, a test hook that waits on a barrier, or `kill -STOP <pid>` on the process.
3. Advance the cutover: raise the epoch, switch readers, run a backfill batch.
4. Resume the old writer (`kill -CONT <pid>` or release the barrier).
5. Assert: its write was rejected (rows affected 0, or an error), the checksum is unchanged, and no partial side effect happened (no event emitted, no cache entry written).
6. Control: a current writer writes the same row and succeeds.
7. Repeat for any bypass path you found (direct client, delayed retry, scheduled job).
8. Record the commands, versions and results in the plan's `rehearsal` object.

Do not use sleeps to create the interleaving; a sleep makes the test pass or fail by timing, not by design.
