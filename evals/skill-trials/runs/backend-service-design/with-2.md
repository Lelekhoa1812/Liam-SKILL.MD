# Review and design: `POST /subscriptions/{subscription_id}/upgrades`

## Verdict

Do not start coding from the ticket as written. It has five problems that would cause real harm in production, and two of them (a double charge on retry and a charge with no matching upgrade) are money errors that customers will notice. The fixes below are standard and do not slow the feature down much.

## What is wrong, and what changes

**1. Authentication is not authorisation (step 1).** A valid session proves who the caller is, not that they may upgrade this subscription. Without an object check, any logged-in customer who learns another subscription id can upgrade it and be charged to that account. Change: require scope `subscriptions:write`, load the subscription scoped to the caller's account or tenant (`WHERE id = $1 AND account_id = $2`), and return `404 subscription_not_found` for anything else so ids cannot be probed.

**2. Binding the body to the `Subscription` model (step 2) is mass assignment.** The client could send `price`, `status`, `account_id`, `billing_cycle_anchor` or a discount, and "save" would write them. Change: parse the body into a typed `UpgradeSubscriptionBody` containing only `plan_id` (and an `Idempotency-Key` header), reject unknown fields with `422`, and never persist the request onto the model. An upgrade is an action, not an update of the whole record.

The server must also decide the things the client should not: the target plan must exist, be sellable to this customer, be a higher tier than the current plan, and use the same currency. The prorated amount is calculated on the server from the current plan's price, the new plan's price and the remaining days in the billing period. The client never supplies an amount.

**3. The provider charge sits inside the database transaction (step 3).** This holds row locks and a pooled connection for the full length of the provider call, and the design has no way to make the charge and the state change agree. If the commit fails after a successful charge, the customer is charged and not upgraded. Also, "load, call, update" is a read-modify-write: two concurrent upgrades both read the old plan, both charge a proration, and one overwrites the other. Change the flow to three steps:

- **Transaction A (short, no network):** check the caller's access, check that no other upgrade for this subscription is pending, and insert an `subscription_upgrades` row with status `pending`, the target plan, the server-calculated amount and the operation id. A partial unique index on `(subscription_id) WHERE status IN ('pending', 'pending_unknown')` makes a second concurrent upgrade fail cleanly (`409 upgrade_in_progress`, retryable). Store the `Idempotency-Key` record in the same transaction.
- **Provider call (no transaction open):** charge the prorated amount, passing the upgrade id as the provider's idempotency key. The key is generated once per logical upgrade and is never regenerated on retry.
- **Transaction B:** make the state change conditional, `UPDATE subscriptions SET plan_id = $new, version = version + 1 WHERE id = $1 AND plan_id = $old AND version = $v`, check rows affected, mark the upgrade `completed` with the provider reference, write the `subscription.upgraded` outbox row, and store the idempotency response. All in one commit.

If the provider times out, the upgrade stays `pending_unknown`. A reconciler looks the charge up by upgrade id and either completes or fails the upgrade. The customer is never charged without an upgrade record, and an upgrade is never applied without a charge.

**4. Publishing after commit (step 4) can lose or invent messages.** If the broker publish fails, the email and analytics services never hear about a real upgrade. If the commit fails after publishing, they hear about one that did not happen. Change: write `subscription.upgraded` into the outbox in Transaction B and let the relay publish it. Give the event a unique id. Email and analytics consumers skip ids they have already processed, and the processed-id window must be at least as long as the broker's redelivery window.

**5. Retries are wrong on three counts (steps 5 and 6).**

- A fresh charge request on each retry is how a customer is charged twice. Retries must reuse the same provider idempotency key. Done that way, a retry is safe.
- Three retries at 10 s each is up to 40 s of work, but the mobile app gives up at 15 s. The server would keep charging after the client has gone, and the client's own retry would start a second operation. The whole operation needs a deadline that fits inside the client's wait.
- Returning `500` and marking it retryable on the API docs is the worst option. A `500` on a `POST` with no key tells the app to apply the effect again. A declined card, a plan that is not an upgrade and a missing subscription are not server errors at all, and none of them may be retryable.

## Downstream and deadline budget

The client waits 15 s, so the server budget should leave margin: an overall deadline of **9 s**.

| Call | Timeout | Retries | Backoff | Idempotent | On persistent failure |
| --- | --- | --- | --- | --- | --- |
| Payment provider charge | 4 s (starting value; confirm against the provider's measured p99) | 1 | exponential with full jitter, cap 500 ms, honour `Retry-After` | yes, by upgrade id as idempotency key | upgrade stays `pending_unknown`, respond `202` with upgrade id and status URL |

Budget check: 4 s × (1 + 1) = 8 s, plus at most 500 ms of backoff, is 8.5 s, which fits inside the 9 s deadline. If the deadline passes before the charge is confirmed, the response is `202 Accepted`, not `500`. The reconciler finishes the job. Confirm the provider's idempotency-key window covers the reconciler's lookup delay, and do not assume it; check its documentation.

## Operation design (for the developer)

```json
{
  "id": "upgrade-subscription",
  "method": "POST",
  "path": "/subscriptions/{subscription_id}/upgrades",
  "auth": "bearer token with scope subscriptions:write; 401 with WWW-Authenticate when missing or invalid",
  "object_authz": "subscription loaded WHERE id = $1 AND account_id = caller's account, with the caller holding the billing role on that account; another account's subscription returns 404",
  "validation": "UpgradeSubscriptionBody {plan_id}; plan must exist, be sellable to the customer, be a higher tier and share the subscription's currency (checked server-side)",
  "unknown_fields": "reject",
  "idempotency": {
    "mechanism": "Idempotency-Key header (client-generated UUID, required); the upgrade id is also the provider idempotency key",
    "scope": "per account and caller",
    "retention": "48h, written into the API contract",
    "on_mismatch": "422 idempotency_key_reused"
  },
  "concurrency": "partial unique index on upgrades(subscription_id) WHERE status IN ('pending','pending_unknown'); state change is UPDATE subscriptions ... WHERE id = $1 AND plan_id = $old AND version = $v; zero rows is 409 plan_changed",
  "transaction": "Tx A: upgrade row (pending) + idempotency record. Provider call outside any transaction. Tx B: subscription update + upgrade completed + outbox row + stored response, one commit. No network calls inside either transaction.",
  "deadline_ms": 9000,
  "downstream": [
    {"name": "payment-provider", "timeout_ms": 4000, "retries": 1, "backoff": "exponential with full jitter, cap 500ms, honour Retry-After", "idempotent": true}
  ],
  "publishes": [{"topic": "subscription.upgraded", "delivery": "outbox"}],
  "errors": [
    {"code": "validation_failed", "status": 422, "retryable": false},
    {"code": "unknown_field", "status": 422, "retryable": false},
    {"code": "subscription_not_found", "status": 404, "retryable": false},
    {"code": "invalid_plan_change", "status": 422, "retryable": false},
    {"code": "subscription_not_active", "status": 409, "retryable": false},
    {"code": "plan_changed", "status": 409, "retryable": false},
    {"code": "upgrade_in_progress", "status": 409, "retryable": true},
    {"code": "idempotency_key_reused", "status": 422, "retryable": false},
    {"code": "request_in_progress", "status": 409, "retryable": true},
    {"code": "payment_declined", "status": 402, "retryable": false},
    {"code": "upgrade_pending", "status": 202, "retryable": false, "note": "not an error: outcome unknown, poll the status URL"}
  ]
}
```

Notes on the table:

- `upgrade_in_progress` and `request_in_progress` are the only retryable conflicts, and both are safe because the key or the partial index makes the retry a no-op or a clean rejection.
- `payment_declined` is not retryable as the same request. The customer must change the payment method. Do not retry a declined charge automatically.
- The `500` response is reserved for bugs, with a generic body and a request id. It is not retryable on this operation, because the design now has an idempotency key, but the client should still treat it as "check status" rather than "charge again".
- The `202` response carries the upgrade id and a status URL, `GET /subscriptions/{subscription_id}/upgrades/{upgrade_id}`. That status URL must also check object access.

## Pagination and limits

Not applicable: this is a single action. The status URL is a read, not a list.

## Observability

- Request id on every log line, including the provider call and the outbox write.
- Structured logs with the route template (`/subscriptions/{subscription_id}/upgrades`), the upgrade id, the error code and the provider outcome (`succeeded`, `declined`, `timeout`).
- Metrics per operation: rate, error rate by code, duration, and a count of upgrades in `pending_unknown`. Alert when that count does not fall.
- Never log card data, full provider payloads or the caller's personal details. Log the subscription and upgrade ids only.

## Tests that prove each decision

1. **Authorisation matrix:** caller from another account gets `404`; caller without the billing role gets `403`; no token gets `401`; each role on the owning account is tested.
2. **Mass assignment:** a body with `price`, `status` or `account_id` is rejected with `422`, and the stored subscription is unchanged.
3. **Plan validation:** a downgrade, a plan in another currency and a non-sellable plan are each rejected; the proration amount comes from the server, not from the request.
4. **Concurrency:** two simultaneous upgrades on one subscription with barriers produce one charge and one completed upgrade; the other gets `409`.
5. **Idempotency:** the same key and body returns the stored response with no second charge; the same key with a different body returns `422 idempotency_key_reused`.
6. **Provider timeout:** the first attempt times out, the retry uses the same idempotency key, and the provider sees one effective charge. If the deadline passes, the response is `202` with the upgrade id and the upgrade is `pending_unknown`.
7. **Reconciler:** a `pending_unknown` upgrade whose charge succeeded at the provider is completed without a second charge; one whose charge never happened is failed cleanly.
8. **Atomicity:** a forced failure in Transaction B leaves no outbox row and no state change; the provider reference is recorded for reconciliation.
9. **Outbox:** `subscription.upgraded` is published exactly once per completed upgrade, and never for a failed or pending one.
10. **Error contract:** a declined card returns `402` and is not marked retryable; no response body contains a stack trace, SQL or provider error text.
11. **Deadline:** with the provider stalled, the response arrives within 9 s, well inside the mobile app's 15 s.

## Things to confirm before coding

- The provider's real timeout, idempotency-key window and behaviour on key mismatch. The values above are starting points.
- Whether the mobile app should send `Idempotency-Key` on every attempt, including its own retries after 15 s. It must, or the client retry can still double-charge.
- The `subscription_upgrades` table and the outbox table are new schema. A new table is low risk, but if the project routes all schema changes through the data-migration process, follow it.
- Live provider testing needs explicit approval. Use the provider's test mode and test cards for development.
