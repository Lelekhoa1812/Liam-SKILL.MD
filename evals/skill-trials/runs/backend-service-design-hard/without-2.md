# Review of the wallet transfer design

## Verdict

The design is not sound yet. The lead's three claims (idempotency keys, an outbox and token auth, all in one transaction so concurrent transfers cannot overdraw) do not hold as written. The most serious problems are:

1. **Overdraw is possible.** The balance is read with a plain `SELECT` (no lock), and the update writes an application-computed value (`balance = <balance - amount>`). Under Postgres's default READ COMMITTED isolation, two concurrent transfers from the same wallet can both read the same balance, both pass the check, and both write. Result: a lost update and a negative balance. A single transaction does not prevent this by itself.
2. **The ownership check on the cursor is bypassable.** The list query filters on `cursor.wallet_id`, not the wallet in the path that was authorised. A customer who owns wallet A can send a cursor naming wallet B and read B's transfers. The cursor is plain base64, so it can be forged.
3. **Idempotency is not safe under concurrency.** The key row is written only after the transfer completes, and there is no in-progress state. Two requests with the same key that arrive together can both run the transfer and both debit the wallet.
4. **Retries multiply, and they can exceed the app's 8 second limit.** The risk call is retried 3 times by the client wrapper, then 3 times by the handler loop, and the gateway retries the whole POST twice on 502/503/504. That is up to 27 risk calls, each allowed 3 seconds, while the risk call sits inside an open database transaction holding row locks. The mobile app gives up at 8 seconds, so the user sees a failure while the server may still complete the transfer later.
5. **Gateway retries of a POST.** The gateway retries `POST /transfers` without any guarantee that the handler is idempotent at that layer. Only the idempotency key protects it, and per point 3 that protection is weak.
6. **Wrong retry semantics for frozen wallets.** `403 wallet_frozen` marked `retryable: true` tells the app to keep retrying until support intervenes. That is a client-side loop against a state that will not change by itself. It should be non-retryable, with a clear message.
7. **Staging is the wrong place for these tests.** The concurrency tests would run against a shared database with a real risk vendor. That can generate real vendor charges and fraud-score records, hit vendor rate limits, pollute data other people rely on, and make results non-repeatable.

## Other issues to fix

- **Ownership response leaks existence.** A 403 with "wallet belongs to another customer" tells an attacker which wallet IDs exist. Return the same 404 for "not found" and "not yours".
- **Strict input validation.** Ignoring unknown fields is acceptable for compatibility, but the known fields need strict checks: `amount_minor` must be an integer greater than zero and below a defined maximum, `to_wallet_id` must be a valid ID and differ from the sender, memo has a length limit, and the currency (if any) must match both wallets.
- **Over-broad read.** `SELECT *` loads every column. Select only what is needed.
- **Scopes.** The GET operation has no stated scope. It should require `wallets:read`, separate from `wallets:write`.
- **Pagination is not stable.** Ordering by `created_at` alone has ties, so rows can be skipped or duplicated across pages. It also has no maximum limit.
- **Timestamps and commit order.** In Postgres, `now()` returns the transaction start time. A long transaction can commit after rows with later timestamps are already visible, so a paginating client can miss rows.
- **Direction of transfers.** The list query filters on a `wallet_id` column. If a transfer row records both sender and recipient, the query must return transfers in both directions, or the recipient will never see incoming money in history. The design does not say which shape the table has.
- **Notifications are at-least-once.** The notifications service will send duplicate pushes unless it de-duplicates on a stable event ID.
- **Outbox relay is unspecified.** Something must read the outbox table, publish to the broker, and mark rows sent, with retries and ordering per wallet. The design only describes the insert.
- **Error codes are inconsistent.** `422` for validation and `400` for insufficient funds mixes conventions. Pick one scheme and document it. Insufficient funds is commonly `422` or `409`.

## What I would change, and why

**Lock the wallets, not just read them.** Inside the transaction, lock both wallet rows with `SELECT ... FROM wallets WHERE id IN ($from, $to) ORDER BY id FOR UPDATE`. Ordering by ID means two opposite transfers (A to B and B to A) take locks in the same order and cannot deadlock. Then write relative updates (`balance = balance - $amount`). Add a `CHECK (balance >= 0)` constraint on the table as a backstop, so a bug cannot produce a negative balance even if the application check is wrong.

**Keep the risk call out of the database transaction.** Call the risk service before the transaction opens, with one attempt inside a total budget (for example 3 seconds, no client-wrapper retries on this call). Holding row locks during a network call makes contention and timeouts much worse. Record the risk decision ID with the transfer. The transaction itself should contain only database work.

**Make idempotency concurrency-safe.** Insert the key first, scoped to the caller: `INSERT INTO idempotency_keys (caller_id, key, request_hash, status, created_at) ... ON CONFLICT DO NOTHING`. Store a hash of the normalised request. Then:
- Same key, same hash, completed: return the stored response.
- Same key, same hash, in progress: return `409` with a retry hint.
- Same key, different hash: return `422 idempotency_key_reused`.
- Store only final outcomes (success, and deterministic rejections such as insufficient funds). Do not store `503` or transient errors. Delete or release the in-progress row on those, so a retry can proceed.
- Expire keys after 24 hours with a cleanup job.

**Commit the transfer and the idempotency result together.** Update the idempotency row to completed in the same transaction as the wallet updates, the transfer row and the outbox row. Then either everything happens or nothing does.

**Remove the stacked retries.** Delete the handler's own 3-attempt loop. Keep at most one retry with jitter, inside the total budget. Set a server-side deadline (for example 5 seconds) so the server returns a `503` with `Retry-After` before the app gives up at 8 seconds. Configure the gateway not to retry `POST /transfers`; the app retries with the same idempotency key, which is safe because of the change above.

**Fix the frozen-wallet response.** Return `403 wallet_frozen` with `retryable: false`, and have the app show a message and stop. Retry only `503 risk_unavailable`, and only with a bounded backoff.

**Fix the list query.** Use the authorised wallet ID from the path, never from the cursor. Make the cursor opaque and signed (HMAC), and validate that its wallet matches the path. Use keyset pagination on a stable, unique sort key. The cleanest option is a per-wallet sequence number, incremented under the wallet lock during each transfer, so the order matches commit order. Sort by that sequence (descending), then return `created_at` as display data only. Cap `limit` at 100 (default 50). Add an index on `(wallet_id, seq DESC)`. Require the `wallets:read` scope.

**Make notifications idempotent.** Include a unique `event_id` (the transfer ID) in `transfer.completed`. The notifications service records processed event IDs and skips duplicates.

**Specify the outbox relay.** Publish in outbox order per wallet, mark rows sent only after the broker acknowledges, retry failures, and alert if the backlog grows.

## Design hand-off for the developer

### Operation 1: `POST /wallets/{wallet_id}/transfers`

Scope: `wallets:write`. Gateway retries disabled for this route.

1. Authenticate the bearer token and check the scope.
2. Require `Idempotency-Key`. Validate the body strictly: `to_wallet_id` (valid ID, not equal to `wallet_id`), `amount_minor` (integer, greater than zero, not above the configured maximum), `memo` (length limit). Ignore unknown fields and log their names for monitoring.
3. Compute the request hash over the path wallet and the normalised body. Insert the idempotency row as above and return early for replays, conflicts and reused keys.
4. Load the sender's wallet where `id = $wallet_id AND owner_id = caller.id`. If it is missing or not owned, return `404` with the same body either way.
5. Call the risk service once, outside any transaction, with a 3-second timeout. On timeout or error, return `503 risk_unavailable` (retryable, with `Retry-After`) and release the idempotency row. On rejection, return the rejection as a final outcome.
6. Open the transaction. Lock both wallets in ID order with `FOR UPDATE`. If either is frozen, return `403 wallet_frozen` (non-retryable). If `balance < amount_minor`, return `422 insufficient_funds` (final). Otherwise apply relative updates to both wallets, increment each wallet's sequence number, insert the transfer row, insert the `transfer.completed` outbox row with `event_id`, mark the idempotency row completed with the response, and commit.
7. Respond `201` with the transfer details. Keep total server time under the deadline.

Errors:
- `422 validation_failed`: final.
- `422 insufficient_funds` (or `409`, to be agreed): final.
- `422 idempotency_key_reused`: final.
- `409 request_in_progress`: retryable after a short wait.
- `403 wallet_frozen`: non-retryable, show message.
- `404 not_found`: final.
- `503 risk_unavailable`: retryable with backoff.

### Operation 2: `GET /wallets/{wallet_id}/transfers?limit=&cursor=`

Scope: `wallets:read`.

1. Authenticate and check ownership of the path wallet, returning `404` for missing or not owned.
2. Validate `limit` (integer, 1 to 100, default 50).
3. If a cursor is given, verify its HMAC, check that its wallet matches the path, and decode the last sequence number. Reject invalid cursors with `400 invalid_cursor`.
4. Query: `WHERE wallet_id = $wallet_id AND seq < $after ORDER BY seq DESC LIMIT $limit + 1`. Return `limit` rows and a next cursor only if an extra row exists. Use the index on `(wallet_id, seq DESC)`.
5. Confirm with the team whether transfers are stored once with sender and recipient columns. If so, the query must cover both directions, and the index must match.

## Test plan

Run all concurrency and fault tests against an isolated, disposable Postgres instance with the same version and isolation level as production, and a stubbed or sandbox risk service that can be told to delay, fail or return 503. Do not run them on the shared staging database with the real vendor.

**Concurrency and balance integrity**
- Start N parallel transfers (for example 50) from one wallet whose balance covers only some of them. Assert the number of successes times the amount does not exceed the starting balance, no balance goes negative, and the sum of all balances is unchanged.
- Run opposite transfers at the same time (A to B and B to A, many times). Assert no deadlocks, or that any deadlock is retried and the end state is correct.
- Run a fan-in (many wallets paying one wallet) and a fan-out (one wallet paying many), checking balances and outbox counts.

**Idempotency**
- Same key, sequential: exactly one transfer, same response both times.
- Same key, 20 concurrent requests: exactly one transfer, and every response is identical (one 201, others 409 or the stored response).
- Same key, different body: `422 idempotency_key_reused`, no transfer.
- Same key from a different caller: treated as a separate key, no leak of the other caller's response.
- Key expiry: after 24 hours (time-shifted in the test), a new transfer is allowed.
- Crash after commit but before response: retry returns the stored response with no second transfer.
- Crash mid-transaction: nothing committed, no outbox row, key released.

**Timeouts and retries**
- Risk service delayed to 3.5 seconds: request returns `503` inside the server deadline, and the total latency is below the app's 8 seconds.
- Risk service returns 503 repeatedly: count risk calls per request and assert it is at most the configured budget.
- Gateway behaviour: confirm the POST is not retried by the gateway, or that a retried POST returns the stored result and creates no duplicate.
- The app's retry with the same key after a `503`: one transfer in the end.

**Authorisation and errors**
- Wallet owned by another customer, for both POST and GET: same `404` as a non-existent wallet, identical body and similar latency.
- Frozen wallet: `403 wallet_frozen`, `retryable: false`; after unfreezing, a new request succeeds.
- Token without `wallets:write` or `wallets:read`: rejected.
- Input fuzzing: negative, zero, non-integer, very large and missing amounts; self-transfer; unknown currency; oversized memo.

**Pagination**
- Cursor for wallet B presented on wallet A's path: rejected (`400` or `404`), no data returned. Forged or tampered cursor: rejected.
- Many transfers with identical timestamps: every row appears exactly once across pages.
- Inserts happening while paging (including from a slow, long transaction): no missing or duplicated rows.
- `limit` above 100 is capped or rejected; `limit=0` and non-numeric values are rejected.
- Empty history and the last page return no cursor.
- Incoming transfers appear in the recipient's history, if the design stores them that way.

**Outbox and notifications**
- Each completed transfer produces exactly one outbox row; failed or rejected transfers produce none.
- Relay: broker down, then back up; all events delivered in order per wallet, none lost.
- Consumer: deliver the same `transfer.completed` twice; the recipient gets one push.

**Performance and data**
- `EXPLAIN` the list query and confirm it uses the index with no sequential scan at realistic volume.
- Measure p95 and p99 latency of the transfer endpoint under concurrent load in the isolated environment, against the 8-second limit.
- Check the `CHECK (balance >= 0)` constraint blocks a direct bad update.

## Summary for the lead

The core ideas (keys, outbox, token auth) are right, but the transfer path has a real overdraw bug, a cursor-based data leak, an unsafe idempotency window, and retry settings that can outrun the app's timeout. Fix the locking, move the risk call out of the transaction, make the key insert-first and concurrency-safe, remove the stacked retries, and bind the cursor to the authorised wallet. Then run the concurrency and fault tests in an isolated environment before anything touches shared staging.
