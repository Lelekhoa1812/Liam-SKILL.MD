# Review of the upgrade endpoint design and revised handler design

## Review

The ticket has a sound goal, but as written it would charge customers twice, let users edit fields they should not touch, and tell the mobile app to retry a non-idempotent operation. I would not start coding from this version. The main problems, in order of risk:

1. **Duplicate charges from client retries.** The mobile app gives up at 15 seconds, but the server keeps working. The provider call can take up to 10 seconds, and step 5 adds up to three more attempts, so the server can run for roughly 40 seconds or more. When the app gives up, it retries (step 6), and the first request may still complete and charge the customer. Nothing in the design lets the server recognise the second request as the same upgrade.

2. **Provider retries are not safe.** A timeout is an unknown outcome: the provider may have charged the card before the response was lost. Step 5 says to "build a fresh charge request each time", which generates a new charge each time and removes any chance of de-duplication. Retries must reuse one idempotency key for the same logical charge.

3. **Mass assignment (step 2).** Reading the JSON body "straight into the `Subscription` model" and saving it lets the client set any column: status, price, currency, customer or owner ID, billing period, and so on. The only input the endpoint needs is the target plan. Bind a small request type with `plan_id` and nothing else, and do not save the body directly.

4. **Authorisation is incomplete (step 1).** A valid session proves who the caller is, not that they own the subscription in the path. Without an ownership check, any logged-in user can upgrade any subscription by ID (broken object-level authorisation). The handler must check that the subscription belongs to the caller and return 404 (or 403) otherwise.

5. **Database transaction held across a remote call (step 3).** Opening a transaction, locking the subscription row, and then calling a payment provider with a 10-second timeout and retries holds a connection and a row lock for the whole call. Under load this exhausts the connection pool and blocks other writes to the same subscription. The external call should happen outside the transaction.

6. **Event published after commit with no guarantee (step 4).** If the process crashes between the commit and the publish, the upgrade happens but `subscription.upgraded` is never sent, so email and analytics miss it. This is the dual-write problem. A transactional outbox fixes it: write the event in the same transaction as the state change, and let a relay publish it.

7. **Blanket 500 responses marked retryable (step 6).** A 500 means "server bug" and is not a good signal for retry logic. Validation errors, an unknown plan, a declined card, a duplicate upgrade, and a provider outage each need a different status code and a different client action. Marking all 500s retryable makes the app retry declined payments and invalid requests, which is wrong, and retrying the POST without a key repeats the charge.

8. **Missing business rules.** The design does not say what happens when the target plan is not higher than the current one, when the subscription is cancelled, past due, or already on that plan, when a second upgrade is requested while one is in progress, or which currency and proration rules apply. Two concurrent upgrade requests can both pass the checks and both charge.

## Recommended design

### Client contract

- The mobile app sends an `Idempotency-Key` header (a UUID generated once per user action and reused on every retry).
- The API documents that the same key with the same body returns the same result, and the same key with a different body returns 422.
- Retry guidance is explicit: retry only on 502, 503 or 504, or on a network error, always with the same key, and honour `Retry-After` when present.

### Server handler

Request body: `{ "plan_id": "<target plan>" }`. Nothing else is accepted. Unknown fields are rejected.

1. **Authenticate.** Validate the session. Return 401 if it is missing or invalid.
2. **Authorise.** Load the subscription and confirm it belongs to the caller. Return 404 if it does not exist or is not theirs, so IDs cannot be probed.
3. **Validate the request.** Return 422 if `plan_id` is unknown, malformed, or not a higher tier than the current plan. Return 409 if the subscription is cancelled, past due, or already on the target plan.
4. **Check idempotency.** Look up the key in an `idempotency_keys` table (scoped to the caller and endpoint, storing a hash of the request body and the stored response):
   - Same key, same body, completed: return the stored response.
   - Same key, different body: return 422.
   - Same key, still in progress: return 409 with `Retry-After`.
5. **Create the upgrade record (short transaction).** Lock the subscription row, confirm no other upgrade is pending for it, insert an `upgrade` row with state `pending` and the idempotency key, and commit. The unique constraint on pending upgrades per subscription also protects against races.
6. **Charge the prorated difference (no transaction open).** Call the payment provider with the upgrade ID as its idempotency key and a 5-second timeout. Do not retry inside the request. If the timeout hits, the upgrade stays `pending` and the response is 202 or 504 (see below).
7. **Complete the upgrade (short transaction).** Lock the subscription, set the new plan, mark the upgrade `completed`, write the `subscription.upgraded` event to the outbox table, and store the response against the idempotency key. Commit.
8. **Respond.** Return 200 with the subscription and upgrade status on success. Return 402 with a stable error code if the provider declines. Return 504 with `Retry-After` if the provider timed out and the outcome is unknown; the client retries with the same key, and the server resolves the charge using the provider's idempotency key.

Total server budget: the provider timeout (5 seconds) plus database work, comfortably under the app's 15 seconds.

### Background reconciliation

- A job finds upgrades stuck in `pending` for longer than a threshold, queries the provider with the upgrade's idempotency key, and either completes the upgrade (charge succeeded) or marks it failed (no charge). This closes the gap where the process dies mid-charge.
- An outbox relay publishes pending events to the broker and marks them sent. Consumers must tolerate duplicates, keyed on the event ID.

### Error responses

| Situation | Status | Retry? |
|---|---|---|
| No or invalid session | 401 | No |
| Not the owner, or subscription not found | 404 | No |
| Unknown plan, not an upgrade, bad body | 422 | No |
| Cancelled, past due, already on plan, upgrade in progress | 409 | No (or after the other finishes) |
| Same key, different body | 422 | No |
| Card declined | 402 | No, unless the user changes the payment method |
| Provider timeout or unavailable | 503 or 504 with `Retry-After` | Yes, same key |
| Unexpected bug | 500 | Not automatically; report it |

### Open questions to resolve before coding

- Does the payment provider support idempotency keys, and what is the retention window? The design depends on this.
- What are the proration and currency rules, and is an upgrade effective immediately or at the next billing date?
- Should the endpoint return synchronously, or return 202 and let the app poll `GET /subscriptions/{id}/upgrades/{upgrade_id}`? If the provider is usually fast, synchronous with a 5-second timeout is acceptable; if it is slow, use 202.
- Who owns the event schema for `subscription.upgraded`?

### Tests the developer should write first

- Two identical requests with the same key: one charge, same response both times.
- Same key with a different body: 422.
- Provider timeout: upgrade stays pending, retry with the same key completes it without a second charge.
- Process crash after the charge and before completion: reconciliation completes or fails the upgrade correctly.
- Concurrent upgrades on one subscription: only one succeeds.
- Caller who does not own the subscription: 404, and no provider call is made.
- Body containing `status` or `price`: rejected, subscription unchanged.
- Event published exactly once per completed upgrade, even after a broker outage.

### Summary of changes from the ticket

- Bind only `plan_id`, and add an ownership check.
- Require a client `Idempotency-Key`, and reuse one provider idempotency key across retries.
- Keep the provider call outside the database transaction, and shorten its timeout; no retries inside the request.
- Use an outbox for the event instead of publishing after commit.
- Replace blanket 500s with specific status codes, and make retry rules explicit.
