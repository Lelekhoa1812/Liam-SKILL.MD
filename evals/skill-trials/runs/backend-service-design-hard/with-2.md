# Review: wallet transfer and transfer history design

## Verdict

The design is not sound yet. Your three building blocks are right in principle, but the design as written does not deliver what they are meant to do:

- **Idempotency keys**: the key row is written only after the transfer completes, so two concurrent requests with the same key both run the transfer. Retries can also double-debit.
- **"One transaction, so no overdraw"**: false. The balance is read, the new balance is computed in the application, and the write uses that computed value. At Postgres's default READ COMMITTED isolation, two concurrent transfers from the same wallet both read the same balance and both succeed. A transaction makes the writes atomic; it does not stop a read-then-write race.
- **Token auth**: the scope check is fine, but the history endpoint takes the wallet from the cursor rather than from the path, which is an object-level authorisation hole.
- **Outbox**: this part is right. Keep it.

I would not run the concurrency tests tonight against the shared staging database (see the last section).

## Findings, most serious first

### Critical

1. **Overdraft and lost updates (operation 1, step 4).** `SELECT balance` followed by `UPDATE ... SET balance = <balance - amount>` is a lost-update pattern. Fix: lock the two wallet rows with `SELECT ... FOR UPDATE` in ascending id order, check status and balance while holding the lock, then use relative SQL (`SET balance = balance - $amount`). A single conditional update (`WHERE id = $from AND status = 'active' AND balance >= $amount`) is an acceptable alternative. Either way, the check and the write must be one atomic step in the store.

2. **Risk call inside the transaction (steps 4 and 5).** A remote call with a 3 s timeout and up to 12 attempts holds an open transaction, a pooled connection and any locks for as long as the vendor takes. Fix: move the risk call out of the transaction. Order the work as: claim the idempotency key (committed), call risk (no transaction open), then run the short transaction that moves the money, writes the transfer and outbox rows, and completes the key. Money only moves inside that transaction, so a crash before it leaves nothing debited.

3. **Retry multiplication against an 8 s client (steps 5 and 6).** The shared client retries 3 times (up to 4 calls), the handler loops 3 times (up to 12 calls per attempt), and the gateway retries POST on 502/503/504 twice (up to 36 risk calls for one tap). A single risk call at 3 s with retries can take 12 s on its own, which is longer than the app waits. Fix: one retry layer for the risk call only (timeout 2 s, one retry, jittered backoff capped at 300 ms, so at most about 4.3 s), an operation deadline of 6 s, and no gateway retry on this POST. The app retries with the same key, which is the one retry layer for the user action.

4. **Cross-customer history read (operation 2, step 8).** The handler checks ownership of `wallet_id` from the path, then queries `WHERE wallet_id = cursor.wallet_id`. A caller who owns wallet B can pass a cursor for wallet A and read A's transfers. Fix: query using the path wallet only, after the ownership check. A cursor whose embedded wallet does not match the path is rejected with `400 invalid_cursor`. Never take the wallet, tenant or permissions from the cursor.

5. **Retryable `403 wallet_frozen` (step 6).** A 403 is never retryable: the same request cannot succeed, and the app would retry until support intervenes. Fix: `409 wallet_frozen`, retryable false. The app shows a message to contact support and does not retry automatically. Also enforce `status = 'active'` inside the locked transaction, so a freeze that lands mid-transfer is respected.

6. **403 reveals existence (step 1).** Returning 403 for another customer's wallet tells the caller the id exists. Fix: return `404 wallet_not_found` for both "not yours" and "does not exist".

### High

7. **Idempotency key is not a claim.** The primary key is `key` alone, so keys are not scoped to a caller (a key from one caller could return another caller's response). There is no body hash, so a reused key with a different body is not detected, and there is no `in_progress` state, so there is no `409 request_in_progress`. Fix: a key table keyed by `(caller_id, key)`, with `body_hash`, `status` (`in_progress` or `completed`), `response_json`, `created_at`, and a lease. Flow: insert the claim with a unique constraint and commit. A conflicting insert with the same body returns `409 request_in_progress` (with `Retry-After`) while in progress, or the stored response once completed. A different body returns `422 idempotency_key_reused`. Store the response in the same transaction that moves the money. Release the claim on `503 risk_unavailable` so the retry can run. Store the deterministic `422 transfer_declined` outcome. If a claim is still `in_progress` after the lease (for example 60 s), a retry may reclaim it, because no money moved unless the transaction committed. Keep the 24 h retention and state it in the API contract.

8. **Unknown fields are ignored on a write (step 2).** Ignoring unknown fields on writes is the mass-assignment pattern the skill warns against. The real need is compatibility with older app versions, and that is a narrower problem. An old app sends a subset of today's fields, so rejecting unknown fields does not break it. The risk is a field that was removed from the server but is still sent by old apps. Fix: reject unknown fields with `422 validation_failed`, and list any retired field (for example, a deprecated `client_build`) explicitly in the schema as accepted and ignored. Document it.

9. **Unbounded and unvalidated input (step 2).** `amount_minor` needs to be an integer from 1 to a stated maximum. `memo` needs a maximum length, and it should not be logged. `to_wallet_id` needs checks: it must not equal `from`, it must exist and be active, and its currency must match. The design has no error codes for any of these. Fix: `422 validation_failed` with a field path for syntax and bounds, and `422 recipient_unavailable` (non-retryable, generic so it does not confirm which ids exist) for a missing, frozen or mismatched recipient.

10. **Deadlocks on opposite-direction transfers.** A to B and B to A at the same time can deadlock unless locks are taken in a fixed order. Fix: lock in ascending id order. If the database reports a deadlock or serialisation failure, retry the whole transaction, bounded to three attempts with jitter. This is safe only because the transaction now makes no network call.

11. **History cursor is not total or bound.** `created_at` alone is not a unique sort key, so transfers with equal timestamps are skipped or repeated across pages. Fix: order by `created_at DESC, id DESC`, with cursor `WHERE (created_at, id) < ($c, $i)`. Index `(wallet_id, created_at DESC, id DESC)`. Encode the cursor with a format version and a fingerprint of the filter, and reject mismatches with `400 invalid_cursor` (non-retryable). Malformed base64 must be a 400, not a 500.

12. **No maximum page size (step 7).** `limit` defaults to 50 but has no maximum. Fix: maximum 100. Reject larger values with `422 validation_failed` (or clamp and say so). Authorisation is checked on every page, so access revoked between pages takes effect on the next one.

13. **The history query may not match the transfer model.** The design filters on a `wallet_id` column, but the transfer row is described with from and to wallets. Decide whether history shows incoming transfers as well as outgoing. If so, query `from_wallet_id = $1 OR to_wallet_id = $1` with indexes for both, or write a ledger row per party. Confirm the schema before building.

14. **Scope for a read (operation 2).** The history endpoint reuses `wallets:write`. Use `wallets:read` for the read route, so a read-only token does not gain write rights by accident.

### Medium

15. **Status codes.** `400 insufficient_funds` is a business-rule rejection of a well-formed request, so use `422`, in line with the project's convention. Pick one convention and apply it everywhere.

16. **Notifications are at-least-once.** A redelivered `transfer.completed` sends a second push. Fix: the notifications consumer records `(event_id, recipient)` with a unique constraint in the same transaction as its own effect, and skips duplicates. Pass the event id to the push provider as its idempotency key where supported. Keep processed ids at least as long as the broker's redelivery window, and state that window. The event carries ids and amounts only, never the memo.

17. **Logging and metrics.** Log the route template, request id, operation id, error code, status and duration, but never the memo, card-like data or tokens. Count replays of an idempotent request as their own outcome. Do not label metrics by wallet id.

## Revised design, as to hand to the developer

Both operations use the existing error envelope, or RFC 9457 if the project has none. Every error includes a `request_id`. Durations are in milliseconds.

### Operation 1: create transfer

```json
{
  "id": "create-transfer",
  "method": "POST",
  "path": "/wallets/{wallet_id}/transfers",
  "auth": "bearer token with scope wallets:write",
  "object_authz": "wallet loaded WHERE id = $1 AND owner_id = $caller; not found or not owned returns 404 wallet_not_found",
  "validation": "CreateTransferBody: to_wallet_id (wallet id format), amount_minor (integer 1..max_transfer_minor), memo (optional, max 140 characters)",
  "unknown_fields": "reject (retired fields listed in the schema as accepted and ignored)",
  "idempotency": {
    "mechanism": "Idempotency-Key header, required. Claim row (caller_id, key, body_hash, status, lease) committed before any work; completed with response_json in the money transaction",
    "scope": "per caller",
    "retention": "24h",
    "on_mismatch": "422 idempotency_key_reused"
  },
  "concurrency": "SELECT ... FOR UPDATE on both wallet rows in ascending id order; relative SQL updates; status and balance checked under lock",
  "transaction": "Money transaction: lock wallets, check active and currency and balance, debit, credit, insert transfer, insert outbox row, complete idempotency claim. No network calls.",
  "deadline_ms": 6000,
  "downstream": [
    {"name": "risk-score", "timeout_ms": 2000, "retries": 1, "backoff": "exponential with full jitter, cap 300ms", "idempotent": true}
  ],
  "publishes": [{"topic": "transfer.completed", "delivery": "outbox"}],
  "errors": [
    {"code": "idempotency_key_missing", "status": 400, "retryable": false},
    {"code": "validation_failed", "status": 422, "retryable": false},
    {"code": "idempotency_key_reused", "status": 422, "retryable": false},
    {"code": "request_in_progress", "status": 409, "retryable": true},
    {"code": "wallet_not_found", "status": 404, "retryable": false},
    {"code": "wallet_frozen", "status": 409, "retryable": false},
    {"code": "recipient_unavailable", "status": 422, "retryable": false},
    {"code": "insufficient_funds", "status": 422, "retryable": false},
    {"code": "transfer_declined", "status": 422, "retryable": false},
    {"code": "risk_unavailable", "status": 503, "retryable": true},
    {"code": "internal_error", "status": 500, "retryable": true}
  ]
}
```

Notes for the developer:

- The `internal_error` row is retryable only because the call is keyed. Without the key it would not be.
- Message payload for `transfer.completed`: message id (unique), transfer id, from and to wallet ids, amount, currency, completed time. No memo.
- Risk call: the operation's own id goes to the vendor as its request reference. Confirm with the vendor that scoring is side-effect free and whether it is billed per call. If it is not idempotent, set retries to 0.
- Gateway: no retry on this route. The app retries with the same key.
- Budget check: risk 2000 ms times 2 calls is 4000 ms, plus at most 300 ms of backoff, inside a 6000 ms deadline and inside the app's 8 s wait.

### Operation 2: list transfers

```json
{
  "id": "list-transfers",
  "method": "GET",
  "path": "/wallets/{wallet_id}/transfers",
  "auth": "bearer token with scope wallets:read",
  "object_authz": "wallet loaded WHERE id = $path_wallet AND owner_id = $caller, on every page; cursor wallet is never used",
  "validation": "limit (integer 1..100, default 50), cursor (opaque)",
  "pagination": {"style": "cursor", "default_limit": 50, "max_limit": 100, "order": ["created_at desc", "id desc"]},
  "cursor": "base64url of {version, filter_fingerprint, wallet_id, created_at, id}; rejected if version, filter or wallet does not match",
  "snapshot": "live: rows added after the first page appear only on a fresh walk",
  "errors": [
    {"code": "validation_failed", "status": 422, "retryable": false},
    {"code": "invalid_cursor", "status": 400, "retryable": false},
    {"code": "wallet_not_found", "status": 404, "retryable": false}
  ]
}
```

The response carries `items` and `next_cursor`, which is null on the last page. Index: `(wallet_id, created_at DESC, id DESC)`, or the equivalent for both directions if incoming transfers are included (see finding 13).

## Test plan the lead asked for

Run every concurrency test against the same Postgres version and isolation level as production, in a disposable container or test database, not an in-memory fake. Create tenants, wallets and users inside each test. Use barriers or latches, not sleeps.

**Concurrency**
- Two transfers of 60 each from a wallet holding 100, started together: exactly one succeeds, the balance is 40, and the ledger matches.
- Twenty concurrent transfers draining a wallet: the balance never goes negative, and the sum of successful transfers equals the debit.
- Transfers A to B and B to A at the same moment: no unhandled deadlock, totals conserved.
- A freeze committed while a transfer is between claim and money transaction: the transfer is rejected with `wallet_frozen` and nothing moves.

**Idempotency**
- Same key, same body, sent twice: one transfer, one debit, identical responses.
- Same key, sent concurrently: one transfer; the other gets `request_in_progress` or the stored response.
- Same key, different body: `422 idempotency_key_reused`.
- Same key from a different caller: no access to the first response; the caller gets `404` for the wallet.
- Connection dropped after commit: the retry returns the stored response and does not create a second transfer.
- Missing header: `400 idempotency_key_missing`.

**Downstream and deadlines**
- Risk call times out: `503 risk_unavailable`, no balance change, no outbox row, claim released, and the retry with the same key succeeds, and only one transfer is ever created.
- Risk call slower than the deadline: the response arrives within 6 s and never after the app's 8 s.
- Risk call count per request is at most three, not 36. Assert it with a counting stub.
- Gateway test: a 503 on this route is not retried.

**Outbox and consumers**
- Transaction rollback: no message published.
- Relay publishes and crashes before marking sent: the consumer sees a duplicate and sends one push.
- Redelivered `transfer.completed` to notifications: one push.
- Message payload contains no memo.

**Authorisation matrix**
- For each role and for a caller from another customer: the owner succeeds; another customer gets `404` for the wallet on both routes, and nothing changes.
- Path wallet B with a cursor from wallet A: rejected with `400 invalid_cursor`, and no rows from A are returned.
- Unknown wallet id returns the same `404` as another customer's wallet.
- Read token on the write route: `403`. Write token on the read route: depends on the chosen scope, so test both.
- No token: `401`; expired or wrong-audience token: `401`.

**Validation**
- Unknown field, including an attempt to set `balance`, `owner_id` or `status`: `422`, and no change.
- `amount_minor` of 0, negative, fractional, above the maximum, or a string: `422` with field paths.
- Memo over 140 characters: `422`.
- Self-transfer, unknown recipient, frozen recipient, currency mismatch: `422 recipient_unavailable` or `validation_failed` as designed.

**Pagination**
- Transfers sharing a timestamp across a page boundary: none skipped or repeated.
- `limit` 101: `422`. `limit` 0: `422`.
- Cursor from a different filter: `400`.
- Malformed base64 cursor: `400`, not `500`.
- Access revoked between pages: the next page is refused.
- End of list: `next_cursor` is null.

**Error contract and observability**
- Every declared code is reachable and has the declared status, shape and retryable flag.
- A forced database error returns a generic `500` with a request id and no SQL, table names or stack trace.
- Logs contain no memo, token or card-like value, and the request id appears on each line and on the outbox row.

**Contract**
- Real responses validate against the published OpenAPI schema, and the mobile client parses them.

## Before anyone runs these tonight

I have not run anything, and I would not run the concurrency suite against the shared staging database as planned. Three reasons:

- The risk vendor is live. Each test call would score a real transfer, may be billed, and may raise flags on real staging accounts. Use a stub for most tests, and one contract test against the vendor's sandbox if it exists.
- Concurrency and load tests against a shared database change balances and locks that other testers rely on. They need an isolated database.
- Running against the live vendor or shared staging needs an explicit yes from the owner of that environment, for that run.

Suggested next step: build the claim, lock and money transaction in a disposable Postgres container with a stubbed risk service, get the barrier tests passing there, then ask for approval for any run against shared staging.
