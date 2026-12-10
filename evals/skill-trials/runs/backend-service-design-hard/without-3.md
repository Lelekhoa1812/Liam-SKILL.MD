# Review of the wallet transfer and history design

## Verdict

The design is not sound as written. The lead's three claims do not hold:

- **Concurrent transfers cannot overdraw.** Not under Postgres's default READ COMMITTED isolation. The balance is read with a plain SELECT and the new balance is computed in the application (`balance - amount`). Two transfers from the same wallet can both read 100, both approve an 80 transfer, and both write 20. Money leaves twice while the balance shows one debit. A single transaction does not prevent this. Locking or an atomic conditional update does.
- **Idempotency keys handle retries.** The key is checked, then written only after the transfer completes. Two requests with the same key that arrive close together both pass the check and both move money. A key row written after the work also does nothing for the 8 second timeout case, where the first request is still running when the app retries.
- **Token auth and the ownership check are enough.** The ownership check is right for Operation 1. Operation 2 has a real access-control bug (below).

The retry design also multiplies load and latency. Under the 8 second app timeout it cannot work.

## Findings on Operation 1 (transfer), most serious first

1. **Lost update and overdraw (step 4).** Replace the read-then-write with locks taken in a fixed order, or an atomic conditional update. Use relative updates, never values computed in the app. Add `CHECK (balance >= 0)` on `wallets` as a last line of defence. Lock both wallets in ascending id order (`SELECT ... WHERE id IN ($from, $to) ORDER BY id FOR UPDATE`). Without the ordering, A-to-B and B-to-A transfers deadlock.

2. **Risk call inside the transaction (step 4).** A 3 second HTTP call runs while the transaction is open, and if the rows are locked, the locks are held for that time. Move scoring before `BEGIN`. The transaction should contain only database work.

3. **Retries multiply (steps 4, 5).** The shared client already retries 3 times. The handler adds 3 more attempts. The gateway retries POST on 502, 503 and 504 twice. One risk request can reach the vendor as many as 12 times, and at 3 seconds each that is far beyond 8 seconds. The gateway's retries also resend the whole POST. Remove the handler loop. Use one retry layer with a total deadline, and set the server's total budget to about 6 seconds so it finishes before the app gives up. Stop the gateway retrying POST, or retry only when the key is in place.

4. **Idempotency is racy and is written too late (step 3).** Make the key insert part of the transfer transaction, and make it the guard:
   - `BEGIN`
   - `INSERT INTO idempotency_keys (caller_id, key, request_fingerprint, status) ... ON CONFLICT DO NOTHING`. If there is no conflict, this request owns the key.
   - If there is a conflict, the second insert blocks until the first transaction commits or rolls back. It then reads the stored response and returns it, or retries the insert if the first rolled back. This needs no separate in-progress state.
   - Scope the key to the caller, not to the whole table. The primary key is currently global.
   - Store a fingerprint of the request body. Same key with a different body returns `422 idempotency_key_reused`.
   - Cache only outcomes that are final: success, and business rejections such as insufficient funds. Do not cache 503 `risk_unavailable` or 403 `wallet_frozen`. A frozen wallet that is later unfrozen must be able to succeed on retry.
   - Keep the key for at least as long as the app can retry. 24 hours is fine if the app's retry window is far shorter.

5. **Client timeout and unknown outcome.** The app gives up at 8 seconds, but the server keeps working. The app must reuse the same key on retry, and it needs a way to learn the outcome. Add `GET /wallets/{wallet_id}/transfers/{transfer_id}` or a lookup by key, so the app can show "pending" instead of "failed". Without this, users see errors for payments that succeeded.

6. **Error semantics (step 6).**
   - `403 wallet_frozen` marked retryable: true means the app retries forever. Use `423 Locked` or `403` with `retryable: false` and a stable code. The app should show a message and stop.
   - `403 wallet belongs to another customer` confirms that the wallet exists. Return `404 wallet_not_found` for wallets the caller does not own.
   - Add an error for a risk decline. The design has no code for "declined", so it will end up as one of the others.
   - Keep `422` for validation and pick one code for insufficient funds. Do not mix `400` and `422` for similar failures.

7. **Body validation (step 2).** "Unknown fields are ignored" is acceptable for backward compatibility, but the money fields need strict checks:
   - `amount_minor` is a positive integer within a set maximum. Reject floats and strings.
   - `to_wallet_id` exists, is not frozen or closed, and is not the sending wallet.
   - Memo has a length limit and control characters are removed. The memo is pushed to the recipient's phone.
   - Currency: the body has no currency, and the design does not say how wallets handle it. Decide whether a transfer between different currencies is allowed. If it is not, enforce that the two wallets share a currency.

8. **Risk service side effects.** Confirm whether `POST /score` records anything at the vendor, and whether it has rate limits or charges. This matters for the test plan.

9. **Outbox (step 4).** The outbox row is correctly in the same transaction. Give the event a stable id (the transfer id), a schema version, and a minimal payload. Leave out the memo, as it may be personal.

## Findings on Operation 2 (history)

1. **Cross-wallet access (serious).** The ownership check runs on the path `wallet_id`, but the query uses `cursor.wallet_id`. A caller who owns wallet W can send a cursor that names another customer's wallet V, and the query returns V's transfers. The query must use the path `wallet_id`, and the handler must reject any cursor whose `wallet_id` differs from it. Also sign the cursor (HMAC) so clients cannot forge it.

2. **Unstable pagination.** `created_at` is not unique. Transfers created in the same instant are skipped or duplicated across pages. Use keyset pagination on `(created_at, id)`:
   `WHERE (created_at, id) < ($ts, $id) ORDER BY created_at DESC, id DESC LIMIT $n + 1`.
   The extra row tells you whether there is a next page. Serialise timestamps with full precision and a time zone.

3. **Indexes.** The query needs an index on `(wallet_id, created_at DESC, id DESC)`. If transfers are stored with `from_wallet_id` and `to_wallet_id`, a query for both directions needs an index on each column, and a `UNION ALL` of two keyset queries merged in the app is usually faster than an `OR`.

4. **Undefined scope.** The design does not say whether incoming transfers appear in the history. The balance changes for both, so they should. Confirm this with the lead, and add a `direction` field to each item.

5. **Limits and response shape.** Default 50 is fine, but set a maximum (for example 100) and reject values outside 1 to 100 with `422`. The response shape is not defined. Use `{ "items": [...], "next_cursor": null | "..." }`.

6. **Data exposure.** Return only the fields the app needs. Frozen wallets should still have readable history.

7. **Read consistency.** If reads go to a replica, the app may not show a transfer it has just made. Read from the primary, or use a read-your-writes route, for the first page.

## Downstream: notifications

Delivery is at least once, so duplicates will happen. The consumer must record processed `event_id`s in a table with a unique constraint, and send the push with the event id as its dedupe key. Ack only after the record is stored. A push cannot be part of a database transaction, so the dedupe key is the protection. Ordering is not guaranteed, and push notifications do not need it.

## The design as I would hand it to the developer

### Operation 1: `POST /wallets/{wallet_id}/transfers`

Target: p95 under 2 seconds, total server budget 6 seconds.

1. Require `Idempotency-Key` (1 to 255 characters, UUID recommended). Missing key returns `400 idempotency_key_required`.
2. Authenticate the bearer token. Require scope `wallets:write`.
3. Parse the body. Validate `amount_minor` (positive integer, under the maximum), `to_wallet_id` (exists, active, not the sender) and `memo` (length limit, control characters removed). Compute the request fingerprint from `wallet_id` and the canonical body.
4. Check ownership with `SELECT id, owner_id FROM wallets WHERE id = $1`. If the caller does not own it, return `404 wallet_not_found`.
5. Fast path: if a completed key exists for this caller, compare fingerprints. Match returns the stored response. Mismatch returns `422 idempotency_key_reused`.
6. Call the risk service once, with a 2 second timeout and no handler loop. Pass the sender, recipient and amount. Outside any transaction. Unavailable returns `503 risk_unavailable` with no state change and no cached result.
7. `BEGIN`.
   - Insert the key row with `ON CONFLICT DO NOTHING`. On conflict, read the stored response and return it.
   - Lock both wallets in ascending id order with `FOR UPDATE`.
   - If either wallet is frozen, return `423 wallet_frozen` (`retryable: false`) and roll back.
   - If the balance is below the amount, return `422 insufficient_funds`, and record that outcome as final.
   - Debit with `balance = balance - $amount` and credit with `balance = balance + $amount`.
   - Insert the transfer row and the `transfer.completed` outbox row.
   - Store the response in the key row and mark it complete.
8. `COMMIT`. Return `201` with the transfer resource.

Do not cancel the transaction when the client disconnects. Add `GET /wallets/{wallet_id}/transfers/{transfer_id}` so the app can resolve an unknown outcome.

### Operation 2: `GET /wallets/{wallet_id}/transfers?limit=&cursor=`

1. Authenticate and check ownership as above, using the path `wallet_id` only.
2. `limit` defaults to 50, must be 1 to 100. Otherwise `422`.
3. Decode the cursor. It is opaque and HMAC-signed, and holds `wallet_id`, `created_at` (microsecond precision) and `id`. Any failure returns `422 invalid_cursor`. A `wallet_id` in the cursor that differs from the path is rejected.
4. Query with keyset pagination on `(created_at, id)`, fetching `limit + 1` rows. Return `next_cursor` as null on the last page.
5. Return `direction`, counterparty, `amount_minor`, memo, `created_at` and `id`.

### Notification consumer

Record each `event_id` in a processed-events table before sending. Skip events already recorded. Use the event id as the push dedupe key.

## Test plan

### Where to run it

Do not run the concurrency tests on the shared staging database with the real risk vendor wired in. Reasons:

- The tests move balances and create transfers that other testers rely on. They cannot be cleaned up safely, and results are not reproducible.
- The vendor may charge per call, count against quota, or record and act on each scoring request. Concurrency tests send many.
- Fault injection (killing connections mid-transaction, delaying the risk service, returning 502) is not possible on shared infrastructure.

Instead, run against an ephemeral Postgres for each test run, with the same major version and the default READ COMMITTED isolation as production. Use a fake risk service with configurable latency and status codes. Run a small contract test against the vendor's sandbox, if one exists, a few times, not in the concurrency suite.

### Tests

**Money integrity**
- N parallel transfers from one wallet, where the balance covers only some of them. Assert total debited is at most the starting balance, and the final balance equals the start minus the sum of successful transfers.
- Random sequences of transfers across many wallets. Assert the sum of all balances never changes.
- A-to-B and B-to-A at the same time. Assert no deadlock errors reach the client.
- Use barriers or injected delays to force the interleaving, rather than relying on timing.
- `CHECK (balance >= 0)` rejects a direct write that would go negative.

**Idempotency**
- 20 concurrent requests with the same key and body. Assert exactly one transfer and identical responses.
- Same key, different body returns `422 idempotency_key_reused`.
- Client timeout at 8 seconds, then a retry with the same key while the first request is still running. Assert one transfer.
- Key reused after 24 hours is a new request, and the app's retry window is shorter than that.
- Retryable errors (503, 423) are not cached. The same key succeeds after the risk service recovers or the wallet is unfrozen.

**Failure and atomicity**
- Kill the database connection after the debit and before commit. Assert no debit, no transfer row, no outbox row and no key row.
- Risk service times out or returns 502. Assert no state change, `503 risk_unavailable`, and total latency under 6 seconds.
- Risk service slow at its p99, with the gateway retrying. Assert no duplicate transfer and total latency under 8 seconds.
- Crash after commit before the response. A retry returns the stored response.

**Access control**
- Another customer's wallet returns `404` on both operations, with the same body as a wallet that does not exist.
- A cursor from wallet V used on wallet W (both owned by different customers) returns `422`. Test this specifically, as it is the cross-wallet bug above.
- Tampered cursor (edited payload, wrong signature) returns `422`.
- Frozen wallet returns `423` for transfers and history still readable.

**History pagination**
- Transfers with identical `created_at` values: no duplicates or gaps across pages.
- Transfers inserted between page requests: no duplicates, and new items do not shift older pages.
- Empty history, exact page boundary, `limit` of 0, 1, 100 and 101.
- Both directions appear, with the correct `direction` field.

**Outbox and notifications**
- Relay publishes the same event twice. The consumer sends one push.
- Consumer crashes after the push and before the ack. On redelivery, no second push.
- Memo does not appear in the event payload.

**Performance**
- Load at expected peak with the risk service at its p99. Assert p95 under 2 seconds and p99 under 6 seconds server-side.
- Measure lock wait time on hot wallets, since many transfers from one wallet will queue.

### Open questions for the lead

1. Does `POST /score` have side effects or cost at the vendor?
2. Are wallets single-currency, and is a cross-currency transfer allowed?
3. Should incoming transfers appear in the history?
4. Is there a `GET` endpoint for a single transfer or a lookup by key, or does one need to be added?
5. Which replica or read routing is used for history?
