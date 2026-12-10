# Review of the subscription upgrade endpoint

## Verdict

Do not start coding from this ticket as written. Four of its six steps would cause real harm in production:

1. **Double charge.** Step 5 builds a fresh charge request on each retry. If the provider applied the first charge and only the reply was lost, the retries charge the customer again. Retries must reuse one idempotency key, and a timeout must leave the outcome unknown, not trigger a new charge.
2. **Money moved inside a database transaction.** Step 3 calls the payment provider while the transaction is open. The transaction holds row locks and a pooled connection for as long as the provider takes, and the commit can still fail after the charge has succeeded.
3. **Publish after commit.** Step 4 publishes to the broker after commit. If the publish fails, email and analytics never hear of a real upgrade. If the process dies between commit and publish, the message is lost. The message should leave through an outbox written in the same transaction.
4. **Mass assignment and missing object checks.** Step 2 binds the whole body to the `Subscription` model and saves it. The client could then set `price`, `status`, `account_id` or `version`. Step 1 checks only that the caller is logged in; it does not check that the caller may act on this subscription. A valid session for any customer would let them upgrade someone else's subscription by id.

Smaller problems that also need changing:

- **Retry budget does not fit the mobile timeout.** The mobile app gives up at 15 s. Four attempts at 10 s each is up to 40 s, so the app will always time out first, retry on its own, and create a second upgrade attempt while the first is still running.
- **`500` marked retryable with no idempotency.** A `500` on a `POST` with no key tells the client to apply the upgrade again. The API docs must not say that.
- **No concurrency control.** Two upgrade requests for the same subscription can both read the current plan and both charge the prorated difference.
- **No rule for what "upgrade" means.** Nothing stops a request to a lower or unavailable plan, or to the plan the customer already has.

## What to change, and why

| Ticket step | Change | Reason |
| --- | --- | --- |
| 1 Auth | Bearer token with scope `subscriptions:write`, validated by the server on every request. Caller must be an owner or billing admin of the account that owns the subscription. | "Logged in" is not an authorisation decision. The object check is what stops one customer upgrading another's subscription. |
| 2 Input | Body is `CreateUpgradeBody { plan_id }` only. Unknown fields rejected with `422`. Price, proration, amount, currency and status are computed on the server. | Stops mass assignment and stops the client setting the price. |
| 3 Transaction | Split into three steps: a short transaction that records the intent, the provider charge with no transaction open, and a short transaction that changes the plan and writes the outbox row. | No network call inside a transaction. The plan changes only after the charge is confirmed. |
| 3 Concurrency | At most one unfinished upgrade per subscription (partial unique index). The plan change is a conditional update on the subscription's `version`. | Stops two upgrades racing each other and stops a plan change made against a stale read. |
| 4 Publish | `subscription.upgraded` written to the outbox in the second transaction. A relay publishes it after commit. | Message and plan change succeed or fail together. Duplicate delivery is handled by consumer deduplication. |
| 5 Retries | One retry at most, with the same idempotency key (the upgrade id). Per-attempt timeout 3 s, not 10 s. On a timeout, the upgrade becomes `pending_unknown` and a reconciler looks it up at the provider by that id. | A retry with the same key cannot charge twice. A fresh key on retry is exactly the bug. |
| 6 Errors | Return `202 Accepted` with the upgrade id and a status URL when the outcome is unknown. Never `500` for an unknown outcome. Only real validation, state and payment errors get codes, each with a correct retryable flag. | The client learns the truth and polls, instead of being told to retry a charge. |

## Operation design (for the developer)

### `create-subscription-upgrade`

| Field | Decision |
| --- | --- |
| Method and path | `POST /subscriptions/{subscription_id}/upgrades` |
| Auth | Bearer token with scope `subscriptions:write`. |
| Object rule | Caller is an owner or billing admin on the account that owns `subscription_id`. Load with `WHERE id = $1 AND account_id IN (accounts where the caller holds that role)`. Anything else returns `404 subscription_not_found`, so ids cannot be probed. |
| Body | `CreateUpgradeBody { plan_id: string, required }`. Nothing else is accepted. |
| Unknown fields | Reject, `422 validation_failed` with the field path. |
| Idempotency | `Idempotency-Key` header required (missing: `400 idempotency_key_required`). Scope is subscription plus caller. Retention 24 hours, stated in the API docs. Same key and same body returns the stored response. Same key with a different body returns `422 idempotency_key_reused`. A key from one caller never returns another caller's response. The upgrade id is sent to the provider as its idempotency key. |
| Concurrency | Partial unique index on `subscription_upgrades (subscription_id) WHERE status IN ('pending_charge', 'pending_unknown')`. Plan change is `UPDATE subscriptions SET plan_id = $target, version = version + 1 WHERE id = $1 AND version = $v AND plan_id = $from`. Zero rows affected: mark the upgrade `needs_review`, alert, and do not change the plan. |

**Transaction steps**

1. **Transaction 1 (no network).** Validate `plan_id`. Load the subscription with its version. Check the target plan is higher-priced than the current plan and is available to this customer. Compute the prorated amount from the server's price book. Insert the `subscription_upgrades` row with status `pending_charge`, the from and to plans, the amount and the version read. Insert the idempotency record as `in_progress`. Commit.
2. **Provider charge (no transaction open).** Charge the amount with the upgrade id as the provider's idempotency key. Timeout 3 s per attempt, one retry with exponential backoff and full jitter, capped at 500 ms.
   - Success: go to step 3.
   - Definitive decline: set the upgrade to `failed`, store the `402` in the idempotency record, go to the response.
   - Timeout, connection error or `5xx`: set the upgrade to `pending_unknown`. Do not create a new charge.
3. **Transaction 2 (no network).** Conditional plan update (version check). Set the upgrade to `completed`. Complete the idempotency record with the stored response. Insert the outbox row `subscription.upgraded`. Commit.
4. **Reconciler (background job).** For upgrades in `pending_unknown` older than 2 minutes, look up the charge by upgrade id at the provider. If charged, run step 3 with no second charge. If not charged, set `failed`. Run it with a bounded number of attempts and alert on rows that stay unresolved.

**Responses**

| Outcome | Status | Body |
| --- | --- | --- |
| Completed within the deadline | `201 Created` with `Location` for the upgrade | Upgrade with status `completed` |
| Outcome unknown | `202 Accepted` | Upgrade id, status `pending_unknown`, status URL |
| Declined | `402` (problem details) | `payment_declined`, not retryable |

Also provide `GET /subscriptions/{subscription_id}/upgrades/{upgrade_id}` with the same auth and object rule. The mobile app polls it after a `202`.

**Downstream: payment provider**

| Field | Decision |
| --- | --- |
| Timeout | 3 s per attempt. Confirm against the provider's measured p99 before shipping; 3 s is the starting value, not a measured one. |
| Retries | 1, with exponential backoff and full jitter, cap 500 ms. |
| Idempotent | Yes, through the upgrade id as the provider key. Check the provider's key window and mismatch behaviour in its documentation. |
| On persistent failure | `202` with `pending_unknown`, reconciled later. |

**Deadline and budget**

- Operation deadline: 8 s.
- Provider budget: 2 attempts × 3 s = 6 s, plus at most 0.5 s backoff = 6.5 s.
- Database work: well under 1 s in total.
- The budget fits inside 8 s, and the deadline sits well inside the mobile app's 15 s. Pass the remaining deadline to the provider client so no attempt starts after the deadline.

**Errors**

| Code | Status | Retryable | Note |
| --- | --- | --- | --- |
| `validation_failed` | 422 | no | Unknown field, bad or missing `plan_id`. |
| `idempotency_key_required` | 400 | no | Header missing. |
| `idempotency_key_reused` | 422 | no | Same key, different body. |
| `subscription_not_found` | 404 | no | Also for another customer's subscription. |
| `plan_not_eligible` | 422 | no | Target not available to this customer. |
| `not_an_upgrade` | 409 | no | Target is the same or lower price. |
| `upgrade_in_progress` | 409 | yes, after `Retry-After` | Another upgrade for this subscription is unfinished. |
| `request_in_progress` | 409 | yes, after `Retry-After` | Same key still being processed. |
| `payment_declined` | 402 | no | Customer must change payment method. |
| `internal_error` | 500 | only with the same `Idempotency-Key` | Generic body with request id. Never used for an unknown provider outcome. |

Each error body is problem details (RFC 9457) with a `request_id`, or the project's existing envelope if it has one. No stack traces, SQL, provider error bodies or internal names.

**Observability**

- Request id on every log line, the provider call and the outbox relay.
- Structured logs with the route template, `subscription_id`, `upgrade_id`, error code and provider latency. No card or payment details in logs.
- Metrics: upgrade outcomes by status, provider latency and error rate, count and oldest age of `pending_unknown`, outbox lag.
- Alert on `pending_unknown` older than the reconciler window, and on any `needs_review`.

**Tests (each decision has one)**

- Authorisation matrix: owner, billing admin, member without the role, another customer's subscription (must be `404`), no token (`401`), wrong scope (`403`).
- Mass assignment: body with `price`, `status` or `version` returns `422` and changes nothing.
- Server-side proration: the amount charged matches the server's price book whatever the client sends.
- Concurrency with barriers: two parallel requests with different keys create one upgrade, the other gets `409 upgrade_in_progress`. A version change between transactions 1 and 2 leaves the plan unchanged and marks `needs_review`.
- Idempotency: same key twice produces one provider charge (count calls on a fake provider) and the same response. Same key with a different body returns `422`. Caller A's key is not replayed to caller B.
- Provider timeout: a fake provider that sleeps 30 s gets a response in under 8 s, which is `202`. The row is `pending_unknown`. No second charge is made with a new key.
- Reconciler: a charge that succeeded while the reply was lost is completed once, without a second charge.
- Crash between provider success and transaction 2: the reconciler completes the plan change, and `subscription.upgraded` appears exactly once.
- Outbox: the message exists only after commit; a rollback in transaction 2 leaves no message.
- Decline returns `402`, changes no plan and is not retryable.
- Downgrade and unavailable plans are rejected before any charge.

Run these against a fake provider. Any test against the live provider needs the team's explicit yes first, because a test charge there is a real charge.

## Open questions for the team

These are product decisions, not design gaps. The design above assumes the answers shown.

- Who may upgrade: owner only, or any billing admin? (Assumed: owner or billing admin.)
- Is the upgrade immediate with a prorated charge, as the ticket says? (Assumed: yes.)
- Who owns the reconciler and the `needs_review` queue?
- What is the provider's measured p99 latency, and does its idempotency key window cover the reconciler's lookup period?
