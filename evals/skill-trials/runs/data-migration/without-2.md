# Review of the order status migration plan

My recommendation is not to run this against production tonight. The plan has three problems that would each be serious on their own: the migration file name collides with an open pull request, the migration drops the `status` column in the same step that introduces `status_id`, and the claim that the v1 billing worker is safe once its lease expires does not hold. The rollback in step 3 also does not work as written. The fix is a staged expand-and-contract change, with the contract step (dropping `status`) held back for a later release.

## What is wrong with the plan

**The file name.** Main is at `0041_add_refund_reason.sql`, and a teammate's open pull request already claims `0042_add_invoice_index.sql`. If we also name our file `0042_`, whichever merges second will fail or be renumbered in the middle of a release. I would name ours `0043_order_status_reference.sql` and rebase it onto whatever has merged by the time it ships.

**Dropping `status` in the same file.** The plan drops the old column in the same migration that adds `status_id`. The moment that migration runs, anything still reading or writing `status` breaks. API v1 is still live during the rollout, and so is billing worker v1. Rolling back then means restoring a column that has been dropped, which is not a rollback at all. The drop has to wait until nothing running reads `status`, which is a separate release.

**The single backfill `UPDATE`.** One statement over the whole `orders` table holds row locks for the duration, runs as one long transaction, and can stall the API and the billing worker. It also silently assumes every free-text value maps cleanly. Real data almost always has case variants, trailing spaces, typos and nulls. A backfill should be a resumable job in small committed batches, with explicit mapping and a check for unmapped values that fails loudly rather than leaving nulls behind.

**The lease argument.** The plan assumes that once v1's 30-second lease has expired, v1 can no longer write. That is not guaranteed. The lease is taken before each batch, so a v1 batch that started just before expiry can still be writing. A process pause (garbage collection, a slow network call, a VM stall) can stretch that past 30 seconds. Clocks on different machines also disagree. More fundamentally, v2 taking a lease with a new token does nothing to stop v1, because v1 does not check tokens. Only a check at the point of write, in the database, can fence a writer, and v1's code does not do that. So the only reliable way to stop v1 is to stop v1.

**The rollback.** "Redeploy v1 of both services" fails if the schema has already changed. v1 expects `status` to exist and be populated. Once step 1 has dropped it, v1 cannot run. Also, rows written by v2 during the window would have `status_id` set and `status` empty, so v1 would read garbage even if it could start.

**API v2 and the lease.** The plan treats the API as if it were covered by the lease, but the lease belongs only to the billing worker. API v1 keeps writing `status` text for as long as it runs, and that has to be handled too.

## Rewritten plan

**Before anything touches production.** Confirm the row count and the distinct values in `orders.status`, including case, whitespace and nulls. Build the mapping from each observed value to an `order_statuses` row, and get the payments team to sign off on it. Take a snapshot or confirm point-in-time recovery works. Rehearse the whole sequence on a copy of production with realistic volume and measure how long the backfill takes. Agree a rollback owner, a go/no-go point, and a freeze on other `orders` changes.

**Step 1: expand (`0043_order_status_reference.sql`).** This migration only adds things. It creates `order_statuses` with a unique code and a label, and seeds it from the reviewed mapping. It adds `orders.status_id` as nullable with a foreign key added as `NOT VALIDATE` so it does not scan the table. It adds a trigger that keeps `status` and `status_id` in step in both directions, so v1 writes of text populate the id and v2 writes of the id populate the text. The trigger means v1 does not need to change to stay correct during the transition. Nothing is dropped and nothing is made `NOT NULL`. The file should be small and quick to run.

**Step 2: backfill as a separate job.** Run a resumable script that updates `status_id` in primary-key ranges, a few thousand rows per batch, committing each one and only touching rows where `status_id IS NULL`. It should be safe to re-run. It finishes by counting rows where `status_id` is still null or where the mapping disagrees with `status`, and it must report zero before we move on.

**Step 3: deploy API v2 with a canary.** v2 reads `status_id` and writes both columns through the trigger. Watch error rates and a mismatch query comparing `status` with the mapped `status_id` for a day or so, since that is the evidence the transition is clean.

**Step 4: cut over the billing worker by draining, not by waiting.** Scale billing worker v1 to zero. Confirm there is no in-flight batch by checking logs and the Redis lease key, then wait comfortably longer than the 30-second lease before starting v2. Only then start billing worker v2. v2 should make its writes conditional on its own lease token (`UPDATE ... WHERE id = ... AND lease_token = $token`) so that any future stale writer is rejected by the database. Accept that this is a short pause in billing, and schedule it for a low-traffic window.

**Step 5: contract, in a later release.** Once v1 is gone from every environment and the rollback window has closed (a week is a reasonable starting point), a further migration sets `status_id` to `NOT NULL`, validates the foreign key, drops the trigger and drops `status`. Only at that point is there no rollback except restoring from backup, which is why it should not be bundled with the expand step.

**Rollback during the expand phase.** Revert the API and billing worker to v1, after stopping v2 billing and confirming its lease has expired. The trigger keeps `status` correct for anything v2 wrote, so v1 reads valid data. The schema does not need to change to roll back.

## Recommendation to the release manager

Tell them the production run is not safe tonight. The reasons are the file name clash, the destructive step, the lease assumption, and a rollback that is not available. Propose a staged run, starting with step 1 and the rehearsal, with the billing drain in a scheduled window. If there is pressure to move tonight, the only part I would consider is step 1 after the mapping is signed off and a snapshot has been taken, because it is additive and quick to reverse by dropping the new objects.

## What I would do next

First, I would collect the facts that determine the mapping and timing: the distinct status values and their counts, the row count of `orders`, how long one billing batch takes, and the lease configuration in Redis. Second, I would ask the teammate whether `0042_add_invoice_index.sql` is about to merge, and rename our file to match. Third, I would write the expand migration and the backfill job, and run both against a production copy. Only after those pass would I put a date on the production change.
