# Review of the wallet transfer design

## Verdict

The design is not sound as written. It names the right mechanisms (an idempotency key, an outbox, object-level checks, a risk gate), but several are wired so that they do not do their job. The two most serious problems are:

1. A concurrent pair of transfers can overdraw a wallet. "Everything runs in one transaction" does not prevent this at the default isolation level, because the balance is read without a lock and then written back.
2. The history endpoint takes the wallet from the cursor rather than the path, so a caller can read another customer's transfers.

Neither is caught by the checks the lead has in mind, so the concurrency tests have to be written and run to prove the fix (see the test plan). Tonight's run should not be against the shared staging database with the real risk vendor attached. Test data would be scored by a live vendor and written into shared data without a reset. Use a disposable database with a stubbed risk service, and ask for explicit sign-off before any run against shared staging.

## Findings, most serious first

**1. Overdraw and lost update (step 4).** The sequence is `SELECT balance`, check in memory, then `UPDATE ... SET balance = <computed value>`. Under the default READ COMMITTED isolation, two transfers of 80 from a wallet holding 100 can both read 100, both pass the check, and both write. Either one update is lost or the wallet goes negative, depending on how the values are computed. A transaction makes the group of writes atomic; it does not make a read-then-write safe.

Change: either lock the rows (`SELECT ... FROM wallets WHERE id IN ($from, $to) ORDER BY id FOR UPDATE`) and check balance and status while locked, or use one conditional statement: `UPDATE wallets SET balance = balance - $amount WHERE id = $from AND balance >= $amount AND status = 'active'`, then require exactly one row affected, otherwise roll back and return `insufficient_funds`. Lock or update both wallets in ascending id order so that A-to-B and B-to-A transfers running together cannot deadlock. The credit side is a relative update inside the same transaction.

**2. The risk call sits inside the money transaction (steps 4 and 5).** Each attempt can hold row locks for up to 3 seconds. Combined with the retries below, a single request can keep locks for far longer than the app's 8-second limit, so every other transfer touching that wallet waits behind it. The rule is never to hold a transaction open across a network call.

Change: score the transfer before the transaction (see the revised design). Then open a short transaction that locks the wallets, checks balance and status, and writes the money movement, the transfer row, the outbox row and the completed idempotency record. The frozen-wallet check must also be inside that locked transaction, otherwise a freeze that lands between the check and the write is ignored.

**3. Retries multiply (steps 5 and 6).** The shared client retries 3 times, so each call is 4 attempts. The handler's own loop of 3 makes 12 calls to the risk service for one request. The gateway then retries 502, 503 and 504 twice, which can reach 36 transmissions. At a 3-second timeout that is far beyond 8 seconds, and the app will have given up long before. Retries at several layers also turn one slow dependency into a storm.

Change: retry at one layer only. Remove the handler's loop. For the risk call, set a 2-second timeout and at most one retry with jittered backoff, so the worst case is about 2 + 0.3 + 2 seconds, which fits a 5-second operation deadline. The gateway should not retry a `POST` at all, or only on a connection failure that happened before any bytes were sent. Confirm with the risk vendor that `POST /score` has no side effect; if it records anything, send the transfer id with it.

**4. The idempotency design has four separate defects (steps 3 and 6).**
- The primary key is the key alone, with no scope. Keys must be scoped to the caller (`(caller_id, key)`), otherwise one caller's key can return another caller's response. Store a hash of the request body; the same key with a different body returns `422 idempotency_key_reused`.
- The check-then-write pattern is a race. Two concurrent requests with the same key both miss the check and both transfer. Claim the key first with `INSERT ... ON CONFLICT DO NOTHING` and status `in_progress`. The request that loses the insert gets `409 request_in_progress` with `Retry-After`.
- "Written after the transfer completes" is ambiguous and dangerous. If it is a separate statement, or written after commit, a crash between the two leaves money moved with no record of the answer. The completed status and the stored response must be written in the same transaction as the money movement.
- A process that dies after the claim leaves the key `in_progress` forever. Store a lease time. A retry may take over a claim older than about 30 seconds, and the takeover must be atomic.
- If the risk service is unavailable, release the claim (no money has moved), so the client's retry starts clean.

Also state the 24-hour retention in the API contract, and add a cleanup job for expired keys.

**5. Retryable flags are wrong for two errors, and one error is missing (step 6).**
- `403 wallet_frozen` marked `retryable: true` is wrong. A `403` for the same request cannot succeed, and the app would keep retrying until support acts, burning battery, data and load. Change it to `409 wallet_frozen`, a state conflict, not retryable. The app shows the message and does not retry automatically.
- `400 insufficient_funds` is a refusal of a well-formed request, so it belongs to the same class as `validation_failed`, which uses `422`. Pick one convention and use it for both. This design uses `422` for both.
- A risk decline has no response at all. Add `422 transfer_declined`, not retryable, with no reason given to the caller.
- `503 risk_unavailable` marked retryable is correct, but only because of the claim release above. Add `Retry-After`.

**6. Ownership failure leaks existence (step 1).** `403 wallet belongs to another customer` confirms that the wallet exists and belongs to someone else, which lets a caller probe wallet ids. Load with `WHERE id = $1 AND owner_id = $2` and return `404 wallet_not_found` for both a missing wallet and someone else's wallet. Select explicit columns rather than `SELECT *`.

**7. Unknown fields are ignored (step 2).** Silently dropping fields lets a misnamed field, such as `from_wallet_id` or a second amount, be ignored while the transfer proceeds with something other than what the client meant. The compatibility goal is valid, but ignoring unknown fields is the wrong tool. Reject them with `422 validation_failed` and an `errors` entry per field. Keep old field names working through an explicit schema version, not through silence.

The body also needs rules the design does not state: `amount_minor` an integer from 1 to a stated maximum; `memo` with a maximum length; `to_wallet_id` must exist and be active and must differ from the source (`422`); both wallets must hold the same currency; and per-transfer and per-day limits, which are absent from the design and need an owner's answer.

**8. Cursor trusts the wallet id (step 8).** The query uses `cursor.wallet_id`, not the path. A caller who owns wallet A passes the ownership check on the path, then crafts a cursor naming wallet B and reads B's history. Take the wallet only from the path, check ownership on every request, and treat the cursor as data containing only the sort key and a filter fingerprint. A cursor is not a permission, and signing it does not make it one.

**9. The sort is not a total order (steps 7 and 8).** `ORDER BY created_at DESC` with `created_at < cursor.after` skips every row that shares the cursor's timestamp. Batch inserts and millisecond clocks make equal timestamps common. Use keyset on `(created_at, id)`, with `id` as the unique tie-breaker, and an index on `(wallet_id, created_at DESC, id DESC)`.

**10. Transfers have two sides.** A transfer is sent by one wallet and received by another, so "transfers for wallet X" means sender or recipient. If the transfers table has only `from_wallet_id` and `to_wallet_id`, one index on `wallet_id` does not serve the query. Write one ledger row per wallet per transfer (a debit and a credit), so one index serves both sides. This is a stored-format decision, so it goes through data-migration if the table already exists.

**11. `limit` has no maximum (step 7).** Set the default at 50, the maximum at 100, and reject anything larger, non-integer or below 1 with `422`. Do not clamp silently.

**12. Notifications arrive twice (downstream).** The broker is at-least-once, so the notifications service will send duplicate pushes unless it deduplicates. The consumer records each outbox message id, in the same transaction as its own record of the send, and skips any id already seen. Keep processed ids for at least as long as the broker's redelivery window. The push itself is an external effect, so pass the message id to the push provider as its idempotency key if it supports one.

**13. Timing and client behaviour.** The server should finish within 5 seconds, which leaves margin under the app's 8-second limit. When the app gives up and retries with the same key while the first request is still running, the answer is `409 request_in_progress` with `Retry-After`. The app should treat that as "wait and check", not as a failure.

**14. Logging.** Log the route template, request id, operation, error code, duration and risk outcome. Do not log bearer tokens, the memo text, or full bodies. Count idempotent replays as their own outcome so they do not inflate success rates.

## Revised design

### Operation 1: `POST /wallets/{wallet_id}/transfers`

**Input.** Header `Idempotency-Key` required (max 64 characters, a restricted character set), else `400 idempotency_key_required`. Body `TransferBody` with `to_wallet_id` (required string), `amount_minor` (required integer, 1 to the stated maximum), `memo` (optional string, maximum length stated). Unknown fields rejected with `422 validation_failed` and a field path for each.

**Authentication.** Bearer token with scope `wallets:write`, audience checked. No token or an invalid token is `401` with `WWW-Authenticate`. A valid token without the scope is `403 insufficient_scope`, not retryable.

**Object access.** Load the source wallet with `WHERE id = $1 AND owner_id = $2` using the caller id. If no row, return `404 wallet_not_found`. The recipient is checked for existence and status in the locked transaction below.

**Steps, in order.**

1. Read the source wallet with the owner-scoped query above. No locks yet.
2. Claim the idempotency key in its own short transaction: `INSERT INTO idempotency_keys (caller_id, key, request_hash, status, lease_until, created_at) ... ON CONFLICT DO NOTHING`. If the insert loses:
   - same request hash and status `completed`: return the stored status and body;
   - same hash and `in_progress` with a live lease: `409 request_in_progress`, `Retry-After`;
   - same hash and `in_progress` with an expired lease: take over atomically and continue;
   - different hash: `422 idempotency_key_reused`.
3. Score the transfer outside any transaction: `POST /score`, timeout 2 seconds, one retry with jitter, operation deadline 5 seconds. If the score is unavailable, delete the claim and return `503 risk_unavailable` with `Retry-After`. If the score declines, complete the key with `422 transfer_declined` and return it.
4. Short transaction, wallets locked in ascending id order: `SELECT id, balance, status, currency FROM wallets WHERE id IN ($from, $to) ORDER BY id FOR UPDATE`. Check the source is active and not frozen, the recipient exists and is active, currencies match, and `balance >= amount_minor`. Then update both wallets, insert the transfer row, insert the outbox row for `transfer.completed` with a stable message id, and mark the idempotency key `completed` with the response body. Commit.
5. Any failure in step 4 rolls back the whole transaction. The key claim is then released, so a retry starts clean.

**Responses.** `201` with the transfer on success.

**Errors.**

| Code | Status | Retryable |
| --- | --- | --- |
| `validation_failed` | 422 | no |
| `idempotency_key_required` | 400 | no |
| `unauthenticated` | 401 | no, re-authenticate first |
| `insufficient_scope` | 403 | no |
| `wallet_not_found` | 404 | no |
| `request_in_progress` | 409 | yes, after `Retry-After` |
| `idempotency_key_reused` | 422 | no |
| `wallet_frozen` | 409 | no, show the message |
| `recipient_not_found` | 422 | no |
| `insufficient_funds` | 422 | no |
| `transfer_declined` | 422 | no |
| `risk_unavailable` | 503 | yes, with the same key, after `Retry-After` |
| `internal_error` | 500 | yes, with the same key only |

All errors are problem details with a stable `code` and a `request_id`. No SQL, stack traces or dependency bodies are returned.

**Transaction and outbox.** One short transaction in step 4, with no network calls. The outbox row and the idempotency completion are in the same transaction as the money movement. A relay publishes outbox rows at least once.

### Operation 2: `GET /wallets/{wallet_id}/transfers?limit=&cursor=`

**Access.** Bearer token with scope `wallets:read` (or the scope the lead chooses, stated explicitly; the design currently uses `wallets:write` for a read, which should be checked). Owner check on the path `wallet_id` on every request, `404 wallet_not_found` on failure.

**Paging.** Default `limit` 50, maximum 100, `422 validation_failed` above the maximum or below 1 or non-integer. Keyset order `(created_at DESC, id DESC)`.

**Query.** `SELECT ... FROM wallet_ledger WHERE wallet_id = $1 AND (created_at, id) < ($2, $3) ORDER BY created_at DESC, id DESC LIMIT $4`, served by an index on `(wallet_id, created_at DESC, id DESC)`. For the first page, omit the keyset condition.

**Cursor.** Base64 of a versioned object containing `created_at`, `id`, and a fingerprint of the filter. Never contains the wallet id; the wallet always comes from the path. A malformed cursor, an unknown version, or a fingerprint mismatch returns `400 invalid_cursor`, not retryable.

**Snapshot.** Live view. A transfer created during a walk appears only on a fresh walk. Say so in the contract.

**Response.** Each item shows direction (`debit` or `credit`), the counterparty wallet id, amount, currency, memo and timestamp. Do not expose risk scores or internal columns.

## Test plan

**Environment.** Run against a disposable Postgres of the same major version as production, in a container. Stub the risk service in-process with controllable latency and error responses. Run one contract test against the vendor's sandbox, if one exists, after explicit sign-off. Shared staging only after the user approves that specific run, because it writes shared data and the vendor scores it.

**Order.** Write the overdraw test first. It should fail against the current design. That failure proves the risk, and the fix is then proven by the same test passing.

**Concurrency (barriers, not sleeps).**
- Wallet at 100, two transfers of 80 from it released together: exactly one succeeds, balance is 20, and the total across wallets is conserved.
- 50 transfers of random amounts across 5 wallets run concurrently: no wallet below zero; the sum of balances equals the starting sum; the sum of ledger entries equals the sum of balances.
- A-to-B and B-to-A released together: both complete or one fails cleanly, no deadlock within the timeout.
- Freeze racing a transfer: either the freeze wins and the transfer is refused, or the transfer wins and the freeze follows; never a transfer after a freeze committed.
- Two requests with the same key released together: one money movement, the other gets `request_in_progress`.

**Idempotency.**
- Same key, same body, sequential: one transfer, identical responses.
- Same key, different body: `422 idempotency_key_reused`, nothing moved.
- Same key from a different caller: its own result, never the first caller's response.
- Commit succeeds, response lost (connection dropped after commit): retry returns the stored response, no second transfer.
- Process killed after claim, before commit: retry after the lease takes over, one transfer at most.
- Key older than 24 hours: reusable, as the contract says.

**Authorisation matrix.** For each of: owner, another customer, unauthenticated, wrong scope, expired token, wrong audience:
- transfer from a wallet they do not own returns `404`, and no balance changes;
- transfer to a foreign wallet succeeds as designed;
- history of a foreign wallet returns `404`;
- a cursor crafted with another wallet id is rejected, and the other wallet's rows are never returned.

**Validation.** Unknown field rejected; `amount_minor` of 0, negative, a float, a string, above the maximum; memo above the maximum; `to_wallet_id` equal to the source; missing `Idempotency-Key`; oversized body.

**Risk and deadlines.**
- Risk hangs: the operation returns `503 risk_unavailable` within 5 seconds, and no money moves.
- Risk returns 503 once, then succeeds: one retry, one transfer, total time within the deadline.
- Count calls to the stub: at most two per request (one attempt plus one retry).
- Risk declines: `422 transfer_declined`, nothing moved.
- Gateway-style retry of the same `POST` after a 502: one transfer.

**Outbox and notifications.**
- Transaction rolled back: no outbox row, no message.
- Relay publishes then crashes before marking sent: consumer receives a duplicate and sends one push.
- Consumer redelivery after its own commit: no second push.

**Pagination.**
- 120 transfers with identical `created_at` values: walking all pages returns each id exactly once.
- A transfer inserted during a walk is not repeated.
- `limit` 0, 101, -1, `abc`: `422`; no `limit`: 50 results.
- Access revoked between pages: the next page is refused.
- A cursor from another filter is rejected with `invalid_cursor`.

**Error contract.** Each declared code reachable, with the declared status, retryable flag and problem shape. A forced internal error (SQL exception injected) returns the generic `internal_error` body with a request id and no SQL, table name or stack.

**Observability.** Logs contain no bearer token, no memo text, no full body. A replayed key is counted as a replay, not a success. Metric labels use the route template and error code only.

**Contract.** Real responses validate against the published schema in both directions.

## Decisions to settle before the build

1. The ledger or two-sided transfer table (point 10 above), since it changes the stored format.
2. The per-transfer and per-day limits, and the maximum `amount_minor`.
3. The scope for the history endpoint.
4. The risk service: whether `POST /score` has side effects, and whether it accepts an idempotency or transfer id.
5. Whether `recipient_not_found` is acceptable given it tells a caller a wallet id does not exist; if not, use a generic `422` for both recipient cases.
6. Whether the concurrency tests may run on shared staging, and with what sign-off.
