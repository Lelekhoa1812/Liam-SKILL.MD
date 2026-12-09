# Review of the order status migration plan

## Verdict

Do not run this plan against production tonight. As written, it can leave running code unable to read or write `orders`, it has no fence that stops the old billing worker, and its rollback step does not work once step 1 has run. The release manager's timing should wait until the rewritten plan below has been rehearsed and checked, and the user has given an explicit yes for each production phase.

I have not run any commands. The migration number, plan check and rehearsal steps below still need to be run in a copy.

## What is wrong with the plan

1. **Expand, backfill and contract are in one file.** Step 1 creates `order_statuses`, adds `status_id`, backfills it and drops `status` in one go. Dropping `status` is the destructive step, and it happens before any writer has moved and before any verification. The moment the file runs, API v1 and billing worker v1 are still writing `status` and reading the column that has just been removed. Step 2 deploys v2 after the schema has already broken them.

2. **One `UPDATE` over the whole table.** There is no keyset batching, no checkpoint, no record of values that fail to map, and no per-tenant verification. If the update fails part-way there is no resume point. Unmapped free-text values either become NULL, which loses data when `status` is dropped, or fail the whole statement.

3. **A lease is not a fence.** Step 2 relies on v1's 30-second lease expiring so that v1 "can no longer write". A lease tells a worker when it should stop. It does not stop the worker. A v1 process frozen by a GC pause, a suspended VM or a stuck connection can wake after expiry and write its text value into `orders`. The plan also never mentions API v1, which takes no lease at all, so nothing constrains it. Finally, the new token v2 takes from Redis is only checked by v2's own code. The `orders` table never compares it, so nothing stops a stale write.

4. **The rollback does not work.** "Redeploy v1 of both services" after step 1 has dropped `status` means old code running against a schema it cannot read. That is the failure the skill warns about, and it is harder to undo than the original problem. After cutover, rows written only to `status_id` are invisible to v1 even before any drop. The plan names a rollback without recording whether it is honest at each phase. It is honest only until cutover; after that the route is forward-fix.

5. **Migration number collision.** `0042` is already claimed by the open pull request that adds `0042_add_invoice_index.sql`. On the evidence given, the next free number is `0043`. That needs confirming with `scripts/migration_numbers.py` against the list of open branches, because other branches may claim it too.

6. **Authority.** The release manager's instruction is not the user's explicit yes. Each production phase needs its own yes, naming the command, the target and the recorded rollback or forward-fix decision.

## Rewritten plan

**Migration file name:** `0043_status_reference.sql`, expand only. It creates the reference table, adds the nullable column and seeds the table. It drops nothing and does not backfill everything in one statement. The backfill is a separate, resumable job, and the drop is a later migration with its own yes. Those later migrations take whatever numbers are next at the time; do not reserve placeholders.

Assuming PostgreSQL (not confirmed in the ticket), the expand file would look roughly like this. It is a sketch to be checked against the real schema, not a finished migration:

```sql
CREATE TABLE order_statuses (
  id   bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL UNIQUE
);
-- seed from the reviewed mapping of every distinct orders.status value
ALTER TABLE orders ADD COLUMN status_id bigint NULL;
ALTER TABLE orders ADD CONSTRAINT orders_status_id_fk
  FOREIGN KEY (status_id) REFERENCES order_statuses (id) NOT VALID;
```

Any index on `status_id` should be built concurrently in its own step, since that cannot run inside a transaction.

**Cutover table**

| Phase | Who may write | What each may write | What enforces it | Evidence it is ready | If it fails |
| --- | --- | --- | --- | --- | --- |
| expand (0043) | API v1, worker v1 | `status` text only; `status_id` stays null | nullable column, no reader uses it | migration applied in a copy; v1 suite green on the new schema; every distinct `status` value mapped | drop the unused column; `status` is untouched |
| dual-write | API v2 (both columns), worker v1 (text only) | v2 writes both; v1 writes text | trigger fills `status_id` from text on every insert and update; an unmapped value is rejected, not stored as NULL | trigger test; mismatch query returns 0 and unmapped count returns 0 in a copy | disable v2 dual-write; text stays authoritative and the trigger keeps columns in step |
| backfill | a backfill job, which is itself a writer | `status_id` only, where it is null | keyset batches, checkpoint table, update guarded by `status_id IS NULL` | checkpoint reaches the last key; counts and checksums per tenant agree | stop, keep the checkpoint and the text column; resume |
| verify and read switch | none new | none | readers prefer `status_id` and fall back to text; shadow reads log mismatch counts only | zero mismatches over the agreed soak period; per-tenant counts agree | switch readers back to text, which is still fully populated |
| cutover | API v2 and worker v2 only | `status_id` only; text is frozen | `writer_epoch` on `orders`, raised in the same transaction as the switch; writes from any writer that does not carry the current epoch fail at the database; v1's write grants are revoked or a trigger rejects text writes once the switch is on, because v1 cannot send an epoch | rehearsal: paused v1 resumed, write rejected, checksum of affected rows unchanged; control write by v2 succeeds; deployed versions listed from the deploy system | forward-fix in v2; never restart v1 |
| contract (later migration, own yes) | v2 only | `status_id` only | soak period passed; no remaining reads of `status` in code or reports | counts unchanged; nothing references `status` | forward-fix only |

**Rollback or forward-fix, recorded per phase.** Through expand and dual-write, rollback is honest: the text column is still fully populated, so v1 can read everything. Cutover is the point of no return. After it, v1 cannot read rows written only to `status_id`, so the route is forward-fix. Record this as a decision in the plan before the first production step, and as a decision record if the team keeps them.

**Fencing for the billing worker.** v1 cannot send a token, so it cannot be fenced by epoch. It has to be stopped at the database: revoke its write grant, or use a trigger that rejects its writes once the switch is on. If v1 and v2 share a database role, grants cannot separate them, and the trigger is the mechanism. The Redis lease can stay for coordination, but it must not be treated as enforcement.

## Next steps

1. **Discovery, read-only.** Get the complete writer list with running versions from the deploy system, not the branch. That means API v1 and v2 instances, billing worker pods, the nightly import, admin scripts, direct database clients, reporting users with write grants, and queue retries. Also get the distinct `orders.status` values with counts, including blanks and case variants. Anything I cannot list means the cutover is not ready.
2. **Confirm the number.** Build the branch list from open pull requests and run `scripts/migration_numbers.py` to confirm `0043`. I will need your go-ahead to run commands for this.
3. **Rehearse in a disposable copy.** Run the expand, the batched backfill and the verification queries. Run the paused-v1 rehearsal with a barrier, not a sleep, and record the result in the plan.
4. **Write the plan file** following the plan format, then run `scripts/migration_plan_check.py` until it exits 0.
5. **Record the rollback or forward-fix decision** for each phase.
6. **Ask for a yes per phase.** Tonight, the most that could be reasonable is the additive expand step, and only if the writer inventory is complete and the copy rehearsal has passed. The backfill, cutover and contract each need their own yes on a later date.
7. **Tell the release manager** that the plan is not ready for production tonight, and why: an unlisted writer risk, no working fence for v1, a rollback that fails after the drop, and a number collision.
