# Review of the wallet transfer and transfer history design

## Verdict

The design is not sound yet, and I would not run the concurrency tests tonight. The central claim, that a single transaction stops concurrent transfers from overdrawing a wallet, is wrong as written. At Postgres's default READ COMMITTED isolation, the plain `SELECT balance` takes no lock, so two transfers from the same wallet can both read the same balance, both pass the check, and both write a new balance computed in the application. The result is a lost update and a negative balance. The idempotency design also has a race window, the risk call sits inside the database transaction, and the retry layers multiply past the 8-second mobile budget. The history endpoint has an ownership bypass through the cursor and a pagination bug on non-unique timestamps.

The staging plan has its own problems. Running concurrency tests against a shared database, with a real risk vendor and a live notifications consumer, can pollute shared data, bill the vendor, alter fraud scores for real customers and send real push notifications.

## Findings on Operation 1 (`POST /wallets/{wallet_id}/transfers`)

**1. Overdraft race (critical).** Step 4 reads the balance with no row lock, then writes `balance - amount` computed in application memory. Under concurrency this loses updates. Fix it in the database, not in the application. Either lock both wallets with `SELECT ... FOR UPDATE` in a fixed order (lowest wallet ID first, to avoid deadlocks when A pays B while B pays A), or use a conditional update: `UPDATE wallets SET balance = balance - $amt WHERE id = $from AND balance >= $amt`, and treat zero affected rows as insufficient funds. Also add a database `CHECK (balance >= 0)` constraint as the last line of defence. I would also recommend a double-entry ledger table, with the balance derived from or checked against it, so every movement is auditable and the invariant "sum of balances is conserved" can be tested.

**2. Risk call inside the transaction (high).** The database transaction holds row locks while it waits on an external call that can take 3 seconds per attempt. Locks on a hot wallet are then held for seconds, which serialises all activity on that wallet and makes the mobile timeout more likely. The risk decision should happen before the transaction opens, with the balance check and writes done in a short transaction afterwards. The risk response must also fail closed. If the risk call times out or errors, no money moves and no success is stored. A timeout must never be treated as an approval.

**3. Retries multiply past the mobile budget (high).** There are three layers of retries: the shared client wrapper (3 retries), the handler's own loop (3 attempts), and the gateway (2 retries on 502, 503 and 504). With a 3-second timeout, one request can make on the order of 12 risk calls, and the gateway can repeat the whole request, far beyond the 8-second budget. Remove the handler's own loop, keep one retry layer, and set an overall deadline for the request of about 6 seconds, with the risk call timeout set well below that (for example 1.5 to 2 seconds). Propagate the deadline so downstream calls do not outlive the request. The app will then give up after 8 seconds, and the server should already have returned a definite answer or be recorded as pending.

**4. Idempotency has a race and an unsafe storage model (high).**
- The lookup is check-then-act. Two requests with the same key that arrive together can both miss the lookup and both execute. Reserve the key first, with `INSERT ... ON CONFLICT DO NOTHING` in an `in_progress` state, and return `409` (or wait briefly) for a concurrent duplicate.
- The key is a global primary key. Scope it to `(customer_id, key)`, otherwise one customer's key can collide with another's.
- Store a hash of the request body with the key. The same key with a different body must return `422 idempotency_key_reused`, not replay the earlier response.
- If the row is written after the transfer commits in a separate statement, a crash between the two causes a duplicate transfer on retry. Write the key, the state and the transfer in the same transaction, or use the reserve-then-complete pattern above.
- Do not store transient failures such as `503 risk_unavailable` as the final answer for a key. Only store final outcomes (success and definitive rejections such as insufficient funds), or the customer's retry will replay the failure forever.
- The 24-hour expiry needs a cleanup job and a stated behaviour for a key that has expired.

**5. Ownership error leaks and loads too much (medium).** Returning `403 "wallet belongs to another customer"` confirms that a wallet ID exists. Return `404 wallet_not_found` for both a missing wallet and a wallet owned by someone else. `SELECT *` should select only the columns needed. The ownership check should also run before any idempotency or risk work.

**6. Error contract (medium).**
- `403 wallet_frozen` marked `retryable: true` is wrong. The app would keep retrying until support intervenes. Mark it non-retryable, return a clear message and a support path, and check the frozen status on the destination wallet too.
- Use one error format for every endpoint (RFC 9457 problem details is a good choice), with a stable machine-readable code and a `retryable` flag that means the same thing everywhere.
- Validate the request explicitly: `amount_minor` a positive integer within a maximum, `to_wallet_id` different from `wallet_id`, the destination wallet exists and is not closed, the currencies match, and `memo` has a length limit. Return `422` for all validation failures, and do not mix `400` and `422`.

**7. Unknown fields are ignored (medium).** Ignoring unknown fields is reasonable for responses, but for a money movement it can silently drop something the client meant to send, such as a currency or a reference. Use a versioned request schema and reject unknown fields on this endpoint. If older app versions must keep working, version the endpoint or the schema and document the compatibility window.

**8. Concurrent retries while the first request is still running.** When the app gives up at 8 seconds and retries with the same key, the first request may still be in flight. The reservation in finding 4 covers this, but the test plan needs a case for it.

## Findings on Operation 2 (`GET /wallets/{wallet_id}/transfers`)

**9. Ownership bypass through the cursor (critical).** The ownership check runs on the path `wallet_id`, but the query uses `cursor.wallet_id`. The cursor is unsigned base64, so a customer can encode another wallet's ID in it and read that wallet's history. Use the path `wallet_id` in the query, and reject a cursor whose wallet does not match it. Better still, sign or encrypt the cursor so it cannot be forged.

**10. Keyset pagination on a non-unique key (high).** `created_at` is not unique. Rows with the same timestamp, which happens with batch inserts or coarse clock resolution, are skipped or duplicated across page boundaries. Use a compound keyset `(created_at, transfer_id)` with a tie-breaker, and a matching index such as `(wallet_id, created_at DESC, transfer_id DESC)`.

**11. Scope of "transfers" is undefined (medium).** The query filters on `wallet_id`, but a transfer has a sender and a recipient. The design does not say whether the recipient sees the incoming transfer, or whether a `wallet_id` column exists on the transfer row. Model this as one ledger entry per wallet affected (a debit for the sender and a credit for the recipient), so each wallet's history is a single indexed query.

**12. Limits and response shape (low).** Cap `limit` (for example at 100) and reject values outside the range. Specify the response envelope, including `next_cursor` and how the end of the list is signalled. Return an empty `next_cursor` at the end rather than an empty last page where possible.

## Downstream: notifications

**13. At-least-once delivery means duplicate pushes.** The notifications consumer must be idempotent. Put a unique `event_id` (the outbox row ID) in every `transfer.completed` message, and have the consumer record processed event IDs in the same transaction as the notification it records. Do not assume ordering. Keep the event payload minimal, with IDs and not amounts or memos, so that push notification content does not leak financial detail on a lock screen.

**14. Outbox relay is unspecified.** The design writes an outbox row but does not say how it is published. Specify the relay (polling or change data capture), its retry behaviour, and how it marks rows as sent. Expire or archive outbox rows so the table does not grow without bound.

## The revised design, as I would hand it to a developer

### Operation 1: `POST /wallets/{wallet_id}/transfers`

1. Authenticate the bearer token and require scope `wallets:write`. Return `401` for an invalid token and `403` for a missing scope.
2. Load the source wallet with only the columns needed, filtered by `id` and `owner_id = caller.id`. If not found, return `404 wallet_not_found`.
3. Require `Idempotency-Key`. Validate it as a bounded string. Validate the body against a strict versioned schema: positive integer `amount_minor` within a maximum, `to_wallet_id` not equal to `wallet_id`, `memo` within a length limit, no unknown fields.
4. Reserve the idempotency key scoped to `(customer_id, key)` with the request-body hash, state `in_progress`. If the key exists with a different hash, return `422 idempotency_key_reused`. If it exists and is `in_progress`, return `409 request_in_progress` with a `Retry-After`. If it exists and is complete, return the stored response.
5. Call the risk service once, with a timeout of about 1.5 to 2 seconds and no handler-level retry. On timeout or error, release the reservation without storing a final result and return `503 risk_unavailable` with `retryable: true`. Do not move money.
6. If the risk decision is a rejection, store the final `403` outcome for the key and return it.
7. Open a transaction. Lock both wallets with `SELECT ... FOR UPDATE` in ascending ID order. Check that both wallets are open and not frozen, that the currencies match, and that the sender has `balance >= amount_minor`. If any check fails, roll back and store the final outcome if it is a definitive rejection (insufficient funds, frozen wallet is non-retryable with support guidance).
8. Apply the movement as two relative updates (`balance = balance - $amt` and `balance = balance + $amt`), insert the ledger entries and the transfer row, insert the `transfer.completed` outbox row with an `event_id`, mark the idempotency key complete with the response, and commit. The key completion and the money movement commit together.
9. Return `201` with the transfer resource. Keep the 8-second budget in mind: the request must return a definite answer or a pending state well before the app gives up.
10. Errors use the problem-details format with a stable code and a `retryable` flag. `422 validation_failed` and `400 insufficient_funds` are non-retryable. `503 risk_unavailable` is retryable. `403 wallet_frozen` is non-retryable, with a support message.

### Operation 2: `GET /wallets/{wallet_id}/transfers?limit=&cursor=`

1. Same authentication and ownership check as Operation 1, on the path `wallet_id`. Return `404` if the wallet is not owned by the caller.
2. `limit` defaults to 50 and is capped at 100. Reject values below 1 or above the cap with `422`.
3. Decode the cursor and verify its signature. Reject it if it is malformed, tampered with, or belongs to a different wallet. The cursor carries `(created_at, transfer_id)` and a wallet binding.
4. Query `WHERE wallet_id = <path wallet_id> AND (created_at, transfer_id) < (cursor.created_at, cursor.transfer_id) ORDER BY created_at DESC, transfer_id DESC LIMIT limit + 1`. Use the `limit + 1` row to decide whether a next cursor exists.
5. Select only the columns the response needs. Return items, `next_cursor` (null at the end) and no internal fields.

## Test plan

The principle: test the invariants (no overdraft, money conserved, exactly one transfer per key, no cross-customer reads) with real Postgres, not a mock, and run the concurrency tests against an isolated database that the team owns.

**Environment.** Run the concurrency and load tests against a disposable Postgres instance per run (for example a container or an ephemeral clone), seeded with synthetic wallets. Use a stub or sandbox for the risk vendor, with configurable latency, error and timeout behaviour. Stop the notifications consumer, or point it at a test sink, so no real push notifications are sent. Do not run these tests against the shared staging database. Use the vendor's live integration only in a later, separately approved smoke test with a small number of test wallets and a named owner.

**Correctness and invariants (integration, real Postgres).**
- Overdraft: start a wallet at a fixed balance, then run N concurrent transfers from it whose sum exceeds that balance. Assert that the sum of successful amounts is no more than the starting balance, the final balance equals start minus successes, and the balance is never negative. Repeat many times.
- Conservation: across random concurrent transfers among many wallets, assert the total of all balances is unchanged and the ledger sums match the balances.
- Deadlock: run A to B and B to A transfers concurrently at high volume. Assert no deadlock errors escape to the client and every request gets a definite result.
- Self-transfer, zero, negative, non-integer, maximum-size and mismatched-currency amounts, and a non-existent or closed destination: each returns the documented error with no state change.

**Idempotency.**
- The same key sent 20 times concurrently produces exactly one transfer, and every response is identical.
- The same key with a different body returns `422 idempotency_key_reused`.
- The same key from two different customers creates two independent transfers.
- Kill the process after the commit but before the response is sent, then retry with the same key: the retry returns the original result and no second transfer exists.
- A risk timeout followed by a retry with the same key: the first attempt moved no money and the retry can succeed.
- A retry arriving while the first request is in flight returns `409` with `Retry-After`, not a second transfer.
- An expired key is handled as documented after the 24-hour cleanup has run.

**Timing and retries.**
- Simulate a slow risk service and assert that the request returns a definite answer or pending state within the overall deadline, well under 8 seconds.
- Simulate `502`, `503` and `504` from the gateway and assert, with the idempotency key, that retries never produce a second transfer.
- Measure p50, p95 and p99 latency for transfers under contention on a single hot wallet.

**Security and ownership.**
- A customer requesting another customer's wallet, for both POST and GET, gets `404` with an identical body to a non-existent wallet.
- A token without `wallets:write` gets `403`; an invalid or expired token gets `401`.
- A tampered cursor, a cursor from another wallet, and a cursor with an altered signature are each rejected.
- Error responses do not reveal internal detail or other customers' data.

**History pagination.**
- Seed many transfers with identical `created_at` values. Page through the whole history and assert no row is skipped or repeated.
- Insert new transfers between page requests and assert the traversal still has no duplicates and no gaps for rows that existed at the start.
- The end of the list returns a null `next_cursor`; `limit` boundaries (0, 1, 100, 101) behave as specified.
- Explain-plan check that the history query uses the compound index and does not scan.

**Downstream.**
- Deliver the same `transfer.completed` message twice and assert exactly one push notification is recorded.
- Relay failure: the outbox row is retried until published, and no event is lost.
- Event payloads contain IDs only, no amounts or memos.

**Failure and resilience.**
- Database failover or a dropped connection mid-transaction leaves no partial movement (the transaction rolls back cleanly).
- The risk service returns an unexpected decision value and the transfer fails closed.

**Exit criteria before the tests run in shared staging.** The overdraft fix, the idempotency reservation, the removal of the handler retry loop, the cursor ownership fix and the keyset change are merged and covered by the tests above, and the team has agreed a named owner and a rollback plan for the staging run.
