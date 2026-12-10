# Review: wallet transfer and history design

This is a desk review. I have not run any commands, tests, the operations checker, or anything against shared staging or the risk vendor.

## Verdict

The design is not sound as written, and the concurrency tests should not run tonight against the shared staging database. Each of the lead's three claims fails on the design as written:

- **"One transaction means concurrent transfers cannot overdraw."** It does not. The balance is read with a plain `SELECT`, then the debit writes `balance - amount` computed from that stale value. At Postgres's default isolation level (READ COMMITTED), two transfers from the same wallet can both read 100 and both debit 80. The wallet ends at 20 with 160 sent. This is a lost update. A transaction groups writes; it does not make a read-then-write safe.
- **"Idempotency keys handle retries."** The key is global rather than scoped to the caller. It has no request hash, no in-progress state, and is written only after the work. Two concurrent requests with the same key both run the transfer, and a crash between the transfer and the key write sends the money twice on retry.
- **"Retries are safe."** The retry layers multiply. The risk call can be attempted 36 times per tap (4 tries in the HTTP wrapper, 3 in the handler, 3 at the gateway), each allowed 3 seconds. That is up to 108 seconds of waiting against an 8-second client limit.

There is also a critical authorisation flaw in the history endpoint. The query uses `cursor.wallet_id` rather than the path wallet that was checked. Base64 JSON is trivially editable, so any authenticated customer can forge a cursor naming another customer's wallet and read that wallet's transfer history.

## What I would change, in priority order

1. **Fix the history cursor (critical).** The query must use only the path `wallet_id`, which has already passed the ownership check. The cursor carries only the sort position (`created_at`, `id`), a version and a fingerprint of the filter and path wallet. It is input, never authority. A cursor whose fingerprint does not match the path wallet is rejected.
2. **Make the balance change one conditional statement, with rows locked in a fixed order.** Lock both wallets with `SELECT ... WHERE id IN ($from, $to) ORDER BY id FOR UPDATE`. The fixed order prevents deadlocks between A-to-B and B-to-A transfers. Then debit with `UPDATE wallets SET balance = balance - $amt WHERE id = $from AND status = 'active' AND balance >= $amt` and require one row. Credit with `UPDATE wallets SET balance = balance + $amt WHERE id = $to AND status = 'active'` and require one row, otherwise roll back. As written, a credit to a non-existent `to_wallet_id` updates zero rows while the debit commits, so the money disappears.
3. **Take the risk call out of the database transaction.** The design holds a transaction open across a call that can take 3 seconds per attempt, pinning a pooled connection for the whole wait. It also means `now()` records the transaction start time rather than the commit time, which affects the history ordering (see Operation 2). Split the work into three phases, described below.
4. **Rebuild idempotency.** Scope keys to (caller, key). Store a hash of the canonical body. Add an `in_progress` state with a lease. Claim the key with `INSERT ... ON CONFLICT DO NOTHING` before any work starts. Store only final outcomes (success, insufficient funds, risk declined). Release the claim on transient failures (risk unavailable, 5xx, frozen) so the same key can run again. Return `422 idempotency_key_reused` for the same key with a different body. Commit the key's completed state in the same transaction as the money movement, so a crash cannot separate them.
5. **Keep one retry layer, and make it fit the budget.** The shared HTTP wrapper retries the risk call once, with full jitter. Remove the handler's own loop. Stop the gateway retrying `POST /transfers`: the app already retries with the same key, and a gateway retry multiplies attempts without the key's protection being fully proven. The operation deadline is 6 seconds, inside the app's 8 seconds. Budget: risk timeout 1.5 s times 2 attempts, plus at most 0.3 s of backoff, is 3.3 s. That leaves about 2.7 s for the database phases and network overhead.
6. **Frozen wallets and ownership failures.** `403 wallet_frozen` marked retryable makes the app hammer the API until support acts. Use `409 wallet_frozen`, not retryable, show the customer a message, and re-check wallet state on next open. A wallet owned by someone else is `404`, not `403` with the message "wallet belongs to another customer", because that message confirms the wallet exists.
7. **Reject unknown fields on the transfer body.** Silently ignoring fields on a money write means a client that sends `fee_minor` or `currency` gets a transfer that does not match what it asked for. Allow-list the fields the oldest supported app sends, reject the rest with a field-path error, and check the real payloads from that app version against the list before release.
8. **Make the history list pageable.** The design has a default limit but no maximum, and its order (`created_at DESC`) has no unique tie-breaker. The table also has only one wallet column, so it cannot show incoming transfers. Operation 2 covers the fix.
9. **Make the notification consumer tolerate redelivery.** At-least-once delivery means a redelivered `transfer.completed` sends a second push. Dedupe on the event id inside the same transaction that records the notification intent, and give the push vendor call its own idempotency key.
10. **Other points to fix in the design.** Store the response for the 201 path, not the 503 path (a stored 503 replays failure for 24 hours). Do not log the memo, balances or the request body. Use `SELECT id, status` rather than `SELECT *` for ownership checks. State whether both wallets must share a currency.

## Operation 1: create transfer (handover to the developer)

`POST /wallets/{wallet_id}/transfers`

| Decision | Answer |
| --- | --- |
| Auth | Bearer token, scope `wallets:write`, enforced on every request. |
| Object rule | `SELECT id, status FROM wallets WHERE id = $1 AND owner_id = $caller`. No row returns `404 wallet_not_found`, with the same body whether the wallet exists or not. Frozen status is checked under lock in phase C. |
| Input | `TransferBody`: `to_wallet_id` (UUID, required, must differ from the path wallet), `amount_minor` (integer, at least 1, at most the product's per-transfer maximum), `memo` (string, optional, maximum length set by product). Unknown fields rejected with `422 validation_failed` and a JSON Pointer per field. |
| Idempotency | `Idempotency-Key` header, required, UUID format. Missing or malformed returns `400 idempotency_key_required`. Table `idempotency_keys` with primary key (`caller_id`, `key`), `request_hash`, `state` (`in_progress` or `completed`), `lease_expires_at`, `response_status`, `response_body`, `created_at`, `expires_at`. Retention 24 hours, stated in the API contract. |
| Concurrency | Row locks in id order, then a conditional debit (`balance >= $amt`) that must affect one row. No read-modify-write. |
| Transaction | Three phases, below. No network call inside a database transaction. |
| Downstream: risk | `POST /score`, timeout 1.5 s (set from the vendor's measured p99 plus margin), one retry with full jitter capped at 300 ms, honour `Retry-After`. Pass the transfer id as the vendor's reference or idempotency key, after confirming the vendor supports it. On persistent failure: `503 risk_unavailable`. |
| Deadline | 6 s for the whole operation. |
| Publishes | `transfer.completed` through the outbox, written in phase C in the same transaction as the balance change. |
| Logs and metrics | Request id, route template, error code, duration. Retries and idempotent replays counted separately from first attempts. No memo, balance or body. |

**Flow**

- **Phase A (short transaction).** Check ownership. Check that `to_wallet_id` exists and is active. Claim the idempotency key: insert `in_progress` with a lease of about 15 seconds. If a row exists: `completed` with the same hash returns the stored response; `completed` with a different hash returns `422 idempotency_key_reused`; `in_progress` with a live lease returns `409 request_in_progress` with `Retry-After: 1`; an expired lease may be taken over, but the existing pending transfer row is reused, so no second transfer is created. Insert the transfer row with state `pending` and its id. Commit.
- **Phase B (no transaction).** Call the risk service with the transfer id. If declined, go to phase C to record the decline. If the call fails after its retry, leave the transfer `pending`, release the key claim, and return `503 risk_unavailable` with `Retry-After: 2`. No money has moved, so a retry is safe.
- **Phase C (short transaction).** Lock both wallets in id order. If either is not active, release the claim and return `409 wallet_frozen`. Run the conditional debit; zero rows means `insufficient_funds`. Run the credit; zero rows means `recipient_not_found` and rolls back. Set the transfer to `completed` (or `declined`). Insert two ledger rows (Operation 2) and the outbox row. Set the key to `completed` with the response body (201 with transfer id, status, amount, recipient, created time). Commit.

**Failure points**

- Crash before phase C: the transfer is `pending` with no money moved. A retry with the same key takes over the lease and continues from phase B with the same transfer id. A reconciler marks pending transfers older than the deadline as `expired` and releases their keys.
- Commit succeeds but the response is lost: the retry returns the stored 201 without a second debit.
- Two concurrent requests with the same key: one wins the claim; the other gets `409 request_in_progress`, or the stored response if the first has already finished.

**Errors**

| Code | Status | Retryable | Notes |
| --- | --- | --- | --- |
| `validation_failed` | 422 | No | Field paths in `errors`. |
| `idempotency_key_required` | 400 | No | Header missing or not a UUID. |
| `idempotency_key_reused` | 422 | No | Same key, different body. |
| `request_in_progress` | 409 | Yes, after `Retry-After` | Same key, live lease. |
| `wallet_not_found` | 404 | No | Same response for another customer's wallet and for no wallet. |
| `recipient_not_found` | 422 | No | Enforced in phase A and again by the credit update. Rate-limit to slow enumeration. |
| `self_transfer` | 422 | No | |
| `insufficient_funds` | 422 | No | Stored. Replays return the same error; a new user action uses a new key. |
| `transfer_declined` | 422 | No | Risk decline. Stored. Give no reasons. |
| `wallet_frozen` | 409 | No | Not stored. The app shows a message and stops. |
| `risk_unavailable` | 503 | Yes, with `Retry-After` | Same key; key released; not stored. |
| `rate_limited` | 429 | Yes, with `Retry-After` | |
| `internal_error` | 500 | Yes, with the same key only | Generic body with request id. |

The lead's `400 insufficient_funds` should become `422`, so that `400` means a syntax failure throughout the API. Either convention works; pick one.

## Operation 2: list transfers

`GET /wallets/{wallet_id}/transfers?limit=&cursor=`

| Decision | Answer |
| --- | --- |
| Auth | Bearer token, scope `wallets:read`. Read history should not need the write scope. This is a decision to confirm with the lead. |
| Object rule | The same ownership query as Operation 1, on the path `wallet_id`, on every page. |
| Input | `limit`: integer, default 50, maximum 100. Out of range returns `422`, not a silent clamp, so the client knows. `cursor`: opaque, maximum 512 characters. |
| Data | One row per wallet per transfer in a `wallet_entries` table (`wallet_id`, `transfer_id`, `direction`, `amount_minor`, `counterparty_wallet_id`, `created_at`), written in phase C. The original `transfers` table has one wallet column, so a recipient's incoming transfers cannot be listed, and `from_wallet_id = $1 OR to_wallet_id = $1` cannot be served by one keyset index. The new table and its index go to data-migration. |
| Order | `created_at DESC, id DESC`. The index is `(wallet_id, created_at DESC, id DESC)`. |
| Query | `WHERE wallet_id = $path AND (created_at, id) < ($ts, $id) ORDER BY created_at DESC, id DESC LIMIT $limit + 1`. The extra row tells the server whether a next page exists. |
| Cursor | Base64url of JSON: version, `ts` as a string at microsecond precision (a JavaScript number loses precision), `id`, and a fingerprint of the path wallet and filter. Validate the version and fingerprint. Any mismatch or tampering returns `400 invalid_cursor`. The cursor never supplies the wallet. |
| Timestamps | Set `created_at` with `clock_timestamp()` at insert in phase C, not `now()`, which is the transaction start time. Phase C is short, so the window where a commit lands behind a cursor already passed is small but not zero. |
| Snapshot | Live. New transfers appear on a fresh walk, not in a walk already in progress. A row committed behind the cursor during a walk may not appear. Acceptable for a history screen; say so in the API documentation. |
| Totals | No total count. |
| Downstream | Database only. Statement timeout 1 s; operation deadline 2 s. |
| Errors | `wallet_not_found` 404; `invalid_cursor` 400, not retryable; `validation_failed` 422, not retryable; 401 and 403 as usual. |
| Logs | Route template, request id, row count returned. Not the cursor contents. |

## Downstream: notifications consumer

- The message `transfer.completed` carries the outbox event id, transfer id, from and to wallet ids, amount, currency and created time. It carries no memo and no balances.
- In one database transaction: insert the event id into `processed_events` with `ON CONFLICT DO NOTHING`; if the insert took effect, insert a notification intent row for the recipient. Commit, then send the push with the notification id as the vendor's idempotency key (confirm vendor support) and mark it sent.
- Keep `processed_events` for at least the broker's maximum redelivery window. Check the broker's configured retention and keep a margin beyond it. A one-hour table does not protect against a three-day redelivery.
- Dead-letter a message after a fixed number of failed attempts, and keep the push retry policy separate from the database path.

## Test plan

Run the suite against a disposable Postgres container at the production version, not in-memory and not shared. Replace the risk client with a fake that can delay, return 503 and decline. Use barriers or latches, not sleeps. Create every tenant, wallet and key inside each test. The concurrency and idempotency tests should fail against the current design. That failure is the evidence that the redesign is needed.

**Validation and authentication**
- Malformed, oversized (413), wrong-type and zero or negative amounts return `422` with field paths.
- An unknown field is rejected and cannot set a protected field.
- A missing or malformed `Idempotency-Key` returns `400`.
- No token returns `401`; an expired or wrong-audience token returns `401`; a token without `wallets:write` returns `403`.

**Object-level authorisation matrix**
- The owner's transfer returns `201`.
- Another customer's wallet returns `404` with the same body as a non-existent wallet, and no balance changes.
- A forged cursor naming another wallet returns `400`, and the other wallet's rows are never returned.
- A cursor from one wallet used on another wallet's path returns `400`.
- Access revoked between pages stops the next page.

**Concurrency**
- Two debits of 80 from a balance of 100, started together by a barrier: exactly one returns `201`, one returns `422 insufficient_funds`, the balance is 20, and one transfer exists. This test fails on the current design.
- Twenty concurrent transfers across a small set of wallets: the total balance is conserved and no balance goes negative.
- A-to-B and B-to-A transfers together: both finish within the deadline, with no deadlock error.
- A freeze committed between phase A and phase C: `409 wallet_frozen` and no debit.

**Idempotency**
- Same key, same body, sequentially: one transfer and identical responses.
- Same key, concurrently: one effect; the other gets `409 request_in_progress` or the stored response.
- Same key, different body: `422 idempotency_key_reused`.
- Same key from a different caller: no stored response is returned, and the request does not read the other caller's record.
- Same key after 24 hours: a new effect is allowed.
- Risk returns 503, then the retry with the same key succeeds: exactly one transfer, and the key was released between attempts.
- Kill the process after phase A, then retry: exactly one transfer, reusing the same transfer id.
- Commit succeeds but the response is dropped: the retry replays the 201 with no second debit.
- Insufficient funds is stored and replayed; a new key succeeds after a top-up.

**Risk and deadline**
- Risk slower than 1.5 s: at most two calls, and the operation returns within 6 s.
- Risk persistently failing: `503` within 6 s, no money moved, key released.
- Risk declined: `422 transfer_declined`, no money moved, transfer `declined`.
- An instrumented connection pool proves that no database transaction is open during any HTTP call.
- A gateway test shows that an upstream 503 on `POST /transfers` is not retried.

**Outbox and notifications**
- Phase C rolls back: no outbox row and no event.
- The relay publishes, then crashes before marking sent: the consumer receives a duplicate and sends one push.
- Two different events for one transfer produce two pushes.
- A redelivery after the retention window is processed again, and the window is documented.

**History pagination**
- Default 50 and maximum 100; 101 returns `422`.
- Seed 120 rows with identical `created_at`: a full walk returns each id exactly once.
- Microsecond timestamps round-trip through the cursor without changing order.
- A transfer inserted during a walk appears on a fresh walk only.
- An invalid cursor returns `400`.

**Error contract, logs and contract**
- Each declared code is reachable with its declared status and body shape.
- A forced internal error returns a generic problem body with a request id and no SQL, stack trace or table names.
- Logs contain the request id, route template and error code. A known memo marker and known balances do not appear in any log line.
- Retries and idempotent replays are counted separately in metrics.
- Responses validate against the OpenAPI schema. Captured payloads from the oldest supported app version are accepted.

## Shared staging tonight

Do not run these tests against the shared staging database. Three reasons:

1. The database is shared. The tests create and change balances and could disturb colleagues' data, and if staging holds any real customer data, that is a privacy issue too.
2. Staging is wired to the real risk vendor. The concurrency tests would make live scoring calls to a third party, which could create real decisions. Calling a live provider needs an explicit yes from you, not just a run plan.
3. The tests need to inject failures and control state (barriers, kill points, a fake risk client). A shared environment cannot do that reliably.

Run the suite now against a disposable Postgres container with the risk client faked. If the lead wants a smoke test against the vendor, use the vendor's sandbox with sandbox credentials only, and only after an explicit yes.

## Questions to settle before build

- Does the app send one `Idempotency-Key` per user tap, and reuse it on every retry of that tap? The design depends on this.
- Which fields does the oldest supported app send on `POST /transfers`?
- What is the per-transfer maximum, and do both wallets have to share a currency?
- Does the risk vendor accept an idempotency key or reference, and what is its measured p99 latency?
- What is the broker's configured retention? That sets the consumer's dedupe window.
- Can any authenticated caller look up a `to_wallet_id`? If so, rate-limit recipient lookups to slow enumeration.
- Should history use `wallets:read` rather than `wallets:write`?
- Does shared staging hold any real customer data?
