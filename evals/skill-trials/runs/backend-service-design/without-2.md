# Review of the upgrade endpoint design and the revised design

## Verdict

The ticket's design should not be coded as written. It has a mass-assignment hole, a missing ownership check, a charge that can be duplicated, a database transaction held open across a slow external call, a retry budget that cannot fit inside the mobile client's 15 second limit, an event published outside any reliable mechanism, and a blanket 500 response that tells the mobile app to retry a request that may already have charged the customer. Each of these is fixable without changing the product behaviour, so the tech lead can start coding today on the revised design below.

## What I would change, and why

**1. Authorisation is only authentication (step 1).** A valid session proves who the caller is, not that they may change this subscription. Without an ownership check, any logged-in customer who knows or guesses a `subscription_id` could upgrade someone else's plan and be charged on their account. The handler must confirm that the subscription belongs to the caller (or to an account the caller administers) and return 404 when it does not, so that IDs cannot be probed.

**2. Reading the body straight into the `Subscription` model (step 2) is mass assignment.** The client could send `status`, `price`, `currency`, `billing_period_end`, `provider_customer_id`, `customer_id` or any other column, and the save would write it. The request should be a small, explicit contract: `plan_id` and an `Idempotency-Key` header, and nothing else. The proration amount, the new price and the provider details must be computed on the server from the plan catalogue and the stored subscription. The client must never supply an amount.

**3. The provider call sits inside the database transaction (step 3).** The transaction holds row locks while it waits on the payment provider. Under load this exhausts connections and blocks other writes to the same subscription. It also means a long provider call keeps a transaction open for up to 40 seconds (see point 5). The provider call should happen outside the transaction, guarded by a state machine on the subscription (see the design below).

**4. A charge can be duplicated, and the charge and the commit are not atomic.** Two failure modes matter:
- A retry after a timeout may charge again if the provider did not record the first attempt. The provider call must carry a stable idempotency key tied to this upgrade attempt, so a retry is a replay and not a second charge.
- If the charge succeeds and the local commit then fails, the customer is charged but not upgraded. The charge id must be stored before the local commit is attempted, so that a reconciliation job can finish or reverse the upgrade.

**5. The retry budget cannot fit the client's 15 second limit (step 5).** One attempt can take 10 seconds. Four attempts (the original plus three retries) can take 40 seconds plus backoff. The mobile app gives up at 15 seconds, so the user sees a failure while the server is still charging. The app then retries, which can start a second upgrade. The fix is either a synchronous path with a total budget well under 15 seconds (for example one attempt with a provider timeout of about 8 seconds and no automatic retry inside the request), or an asynchronous path (see design). Retries should be driven by the caller with the same idempotency key, not by the handler building a fresh charge each time. A fresh charge request each time defeats idempotency.

**6. Publishing `subscription.upgraded` after the commit is a dual write.** If the process crashes between the commit and the publish, the email and analytics services never learn of the upgrade. The event should be written to an outbox table in the same transaction as the subscription change, and a relay should publish it from there. Consumers must tolerate duplicates.

**7. "Return 500 for any failure, mark retryable" is wrong on three counts.**
- It loses the cause. A declined card, an invalid plan, a plan that is not higher, and a provider outage need different responses.
- A 500 marked retryable tells the mobile app to retry a request that may have already charged the customer. Without an idempotency key this produces duplicate charges. The app needs a key to retry safely, and only retryable failures should be marked retryable.
- Declined payments and validation failures are not retryable. Retrying them only creates noise at the provider.

**8. Concurrency is not addressed.** Two upgrade requests for the same subscription (a double tap, or a retry that overlaps the first) can both pass a check and both charge. The subscription row needs a version or state guard so that only one upgrade is in flight.

## Revised design: `POST /subscriptions/{subscription_id}/upgrades`

**Purpose.** Move an active subscription to a higher plan, charging the prorated difference once, and tell other services exactly once that it happened (at least once delivery, with consumers deduplicating).

**Request.**
- Path: `subscription_id`.
- Header: `Authorization` (session or token), `Idempotency-Key` (required, client-generated UUID, one per user intent to upgrade).
- Body: `{ "plan_id": "<target plan>" }` only. Unknown fields are rejected with 422.

**Response.**
- Synchronous success: `200 OK` with the subscription, the new plan, the charge reference and the effective date.
- If the provider outcome is not known within the sync budget: `202 Accepted` with an upgrade id and a status URL. The client polls `GET /subscriptions/{id}/upgrades/{upgrade_id}`. Choose this if the provider's p99 can exceed about 8 seconds.
- Repeat with the same `Idempotency-Key`: return the stored result, not a new charge. A repeat with the same key but a different body returns 422.

**Error mapping.**

| Situation | Status | Retryable by the client |
|---|---|---|
| No or invalid session | 401 | No (re-authenticate) |
| Subscription not found or not owned by caller | 404 | No |
| Missing `Idempotency-Key` | 400 | No |
| Unknown field, malformed body, unknown or non-upgrade `plan_id` | 422 | No |
| Subscription not active, or an upgrade already in progress | 409 | No (or after the in-flight one completes) |
| Card declined or requires action | 402 | No (user must change payment) |
| Provider timeout or 5xx, outcome unknown | 503 with `Retry-After` | Yes, same `Idempotency-Key` |
| Unexpected internal error | 500 | Yes, same `Idempotency-Key`, only after alerting |

**Server flow.**
1. Authenticate, then authorise ownership. Return 404 on mismatch.
2. Check the `Idempotency-Key`. If a record exists, return its stored result (or 202 with its status if still running).
3. Validate `plan_id` against the catalogue: it must be a higher tier, available to this customer, and in the same billing currency.
4. Transaction A (short): lock the subscription row, confirm it is active and has no upgrade in progress, compute the prorated amount from the stored billing period and the catalogue, create an `upgrade` record in state `pending` with the idempotency key and the amount, set the subscription to `upgrade_pending`, commit.
5. Outside any transaction: call the provider to charge the amount, with the provider idempotency key derived from the upgrade id (not regenerated per retry). Timeout is 8 seconds for the synchronous path, with at most one retry using the same key.
6. Transaction B (short): record the provider charge id, set the upgrade to `succeeded`, set the subscription to the new plan, write `subscription.upgraded` to the outbox, commit.
7. Declined: mark the upgrade `failed`, reset the subscription to its previous state, return 402.
8. Outcome unknown after retry: leave the upgrade `pending`, return 202 or 503 with the upgrade id, and let a reconciliation job query the provider by idempotency key and complete or fail the upgrade.
9. Outbox relay publishes `subscription.upgraded` to the broker. Email and analytics consume it and deduplicate on upgrade id.

**Invariants.**
- At most one successful charge per upgrade id.
- A subscription has at most one upgrade in progress.
- The charged amount is computed on the server.
- The subscription plan changes only if a charge is recorded, or the reconciliation job has confirmed one.

**Observability.** Log the upgrade id, subscription id, idempotency key (hashed or truncated) and provider charge id. Never log the request body wholesale or card data. Emit a counter by outcome and a histogram of provider latency. Alert on any upgrade left `pending` for more than a few minutes.

**Tests to write first.**
- Caller does not own the subscription: 404, no provider call.
- Body with `status` or `price` fields: 422, no write.
- Same `Idempotency-Key` sent twice, including concurrently: one provider charge, one outbox event.
- Provider timeout then success on retry: one charge, one upgrade.
- Commit fails after a successful charge: reconciliation completes the upgrade, no second charge.
- Declined card: 402, plan unchanged, no event.
- Event published exactly once after a crash between commits (relay restarts).

**Open questions for the tech lead and product.**
- Is a 202 and polling acceptable to the mobile team, or must the upgrade complete within 15 seconds every time?
- Does the provider support idempotency keys on charges, and how long are they retained? The reconciliation window depends on it.
- What is the provider's measured p99 latency? This sets the synchronous timeout.
- Are upgrades allowed while a payment is failing or a trial is running?

## Summary for the tech lead

Do not start with the ticket's handler. Start with the state machine, the idempotency key, the outbox and the authorisation check. Those four decisions remove most of the risk: no double charges, no cross-customer upgrades, no lost events, and no client-driven retries that the server cannot recognise. The synchronous timeout and the 202 choice can be settled with the mobile team and the provider's latency figures.
