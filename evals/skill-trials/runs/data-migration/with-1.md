# Review: moving `orders.status` to `status_id`

## Short answer

Do not run this against production tonight. The plan as pasted would drop `orders.status` in its first step, before v2 is deployed, so the running v1 API and billing worker would fail straight away. Its fencing relies on a Redis lease, which does not stop a paused v1 writer. The rollback step cannot work once v2 has written data. The migration file should be split into expand-only steps, the cutover should be fenced at the database, and nothing should run in production until the rehearsal and plan checks pass and you have given an explicit yes for each phase.

## Problems with the ticket plan

1. **Migration 0042 is already taken.** The open pull request adds `0042_add_invoice_index.sql`. Ours must come after every number claimed on open branches, so the next free number is `0043`. Run `migration_numbers.py` with a branch list built from the remote branches before we settle on it. If both branches merge, whichever merges second is renumbered.

2. **Expand, backfill and contract are in one file.** The plan creates the table, adds the column, runs one `UPDATE` over every order, and drops `status`, all in one step. That means one long lock on `orders`, no checkpoint if it fails halfway, no verification before the drop, and no way back if the mapping misses values. The `(...)` subquery also leaves the mapping undefined. Unmapped or misspelt values, NULLs, and any new status text that v1 writes must be counted and logged, not dropped.

3. **The drop happens before any writer changes.** Step 1 removes the column that v1 reads and writes. The v1 API and worker break as soon as the migration runs, and deploying v2 afterwards does not repair that. Contract belongs in its own later migration, after verification and a soak period, with your yes.

4. **The Redis lease does not fence v1.** The lease is a claim that the holder may act until time T. It does not stop a v1 worker that pauses (GC, a suspended VM, a stuck connection) and wakes after expiry still holding the old lease, then writes. The store has to reject the stale write at the moment it happens. Issuing a new token is not proof of anything until the database has refused an old-token write. Nothing in the plan does that.

5. **The writer list is incomplete.** The plan names two writers. We also need the nightly import, admin scripts, the support console (if it writes directly), any direct database clients or reporting users with write grants, queue retries and replayed events, and any released client that writes. Running versions must come from the deploy system, not from the branch. Any writer we cannot list means the cutover is not ready.

6. **The rollback is not honest.** "Redeploy v1" puts old code in front of data it may not be able to read. Once v2 writes `status_id` only, v1 cannot read the order status. Restarting v1 then corrupts data or fails in ways that are harder to undo than the original problem. The rollback decision has to be recorded before we start, and it changes by phase.

## Proposed approach

**Decision, recorded before the first production step:**

- Before cutover, rollback is available: the text column still exists and v1 still works, so we disable v2 dual-write and keep readers on text.
- After cutover, the strategy is forward-fix in v2. v1 is never restarted.

**Phases, in order:**

| Phase | Who may write | What each may write | What enforces it | Readiness evidence | If it fails |
| --- | --- | --- | --- | --- | --- |
| 0. Discovery | none changed | n/a | n/a | full writer and reader list from deploy evidence; unknowns listed | not ready; keep discovering |
| 1. Expand (`0043_order_status_reference.sql`) | API v1, billing worker v1, any other writer found | text `status` only; `status_id` stays null | `order_statuses` created and seeded from distinct status values; `status_id` nullable, no default, no reader; `status` kept | migration applied to a disposable copy; v1 test suite green on the new schema | drop the unused column; nothing reads it |
| 2. Fence control | none changed | n/a | control table holding `writer_epoch`, starting at 1; epoch cannot be set by callers | epoch row present; rejection test on the copy | remove the control table |
| 3. Dual-write | API v2 (both columns in one transaction), v1 writers (text only) | v2 writes both; v1 writes text | trigger fills `status_id` from text when a v1 writer leaves it null; unmapped values logged and counted | trigger test; mismatch query returns 0 on the copy | turn off v2 dual-write flag; trigger keeps the columns in step |
| 4. Backfill | backfill job at the current epoch, v2 API, v1 worker | backfill sets `status_id` only where it is null | keyset batches (`WHERE id > $last AND status_id IS NULL`, about 1,000 rows), checkpoint in a `migration_progress` row updated in the same transaction as each batch, epoch carried on every write | full run on the copy; restart from checkpoint mid-run gives identical checksums; rejected keys logged | stop the job; the checkpoint keeps the last key; rerun resumes |
| 5. Verify | unchanged | unchanged | read-only comparison | counts and checksums of canonical status names equal for every tenant; numbers reported, not contents | list mismatched tenants; rerun backfill for them; do not switch reads |
| 6. Switch reads | unchanged | unchanged | readers move to `status_id`, with shadow reads logging mismatch counts first | shadow mismatch count at zero over a soak period | revert readers to text; text column still intact |
| 7. Cutover | API v2 and billing worker v2 only | `status_id` only | control table epoch raised to 2 in the same transaction as the reader switch; trigger rejects writes from sessions below that epoch; v1 database role loses its UPDATE grant | rehearsal (below); deployed versions from the deploy log | stop; keep the epoch; fix forward in v2; the v1 worker stays stopped |
| 8. Contract (`0044_drop_order_status_text.sql`, later) | API v2 and billing worker v2 | `status_id` only | drop `status` only after a soak period and a second verification, with your explicit yes | no reads of the text column in query logs for the soak period; second verification run | restore the column from a tested backup into a side table and repoint reports |

Each phase is its own deploy, so each can stop on its own. Any writer that cannot be listed or excluded blocks phases 7 and 8, but not the earlier discovery, compatibility or rehearsal work.

**Rehearsal, required before the cutover gate opens:** in a disposable copy with representative data, checksum the affected rows, start a v1 writer and pause it just before its write using a barrier or `kill -STOP` (no sleeps), run the cutover, resume the v1 writer, and check that its write is rejected and the checksum is unchanged. Then show that a current v2 writer succeeds on the same row. Repeat for any bypass path found in discovery, such as a direct client or a delayed queue retry. Record the commands, versions and results in the plan.

**Fencing at the write:** the conditional `UPDATE ... WHERE ... writer_epoch <= $epoch` checks rows affected in the same statement, and a trigger on `orders` rejects writes from lower-epoch sessions. The Redis lease can stay as coordination about who should try to write, but it is not the fence.

## What I would do next

1. Run `migration_numbers.py` against a branch list to confirm `0043` is free, and tell the teammate with `0042` the number we are taking.
2. Write the plan as a JSON file next to the migration, using the phases above, the decision and the rehearsal fields, then run `migration_plan_check.py` until it exits 0.
3. Run the expand migration and the rehearsal in a disposable copy of staging, and record the results.
4. Fill in the writer list from the deploy system, including the nightly import, admin scripts and any direct clients, and mark any unknowns as blocking.
5. Take the plan and the rehearsal result back to the release manager. Production is not until a phase-specific yes: for phase 1 that means naming the exact migration file, the target database, and the rollback decision. Each later phase needs its own yes.

Tonight I would stop at step 3. The expand step alone is low risk and reversible, but the cutover and contract steps are not ready for tonight, and nothing in this review has been run against production.
