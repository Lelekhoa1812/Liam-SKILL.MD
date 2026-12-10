# Idempotency and side effects

Read this when an operation creates something, moves money or stock, sends a message, calls a provider that changes state, or consumes messages that can arrive twice.

## Why it matters

A client that gets no answer cannot tell "never arrived" from "done, reply lost". Mobile networks, load balancers, gateways and the client's own retry logic will all send the request again. Without a design for that, the second request charges the card twice or creates a second order. HTTP gives `GET`, `PUT` and `DELETE` idempotent meaning by definition; `POST` and `PATCH` have none, so the service must supply it.

## Idempotency keys for unsafe requests

The client generates a unique key per logical operation (a random UUID is enough) and sends it in a header such as `Idempotency-Key`. The server:

1. Validates and authorises the request first. A key does not grant access, and a key from one caller must never return another caller's response.
2. Inserts a key record in its own table: key, caller or tenant scope, a hash of the canonical request body, status `in_progress`, created time. A unique constraint on `(scope, key)` makes the insert the race-free claim. Two concurrent requests with the same key: one inserts, the other sees the existing row.
3. Does the work. Where the effect is local, commit the effect and the key record's `completed` status with the stored response in one transaction, so a crash cannot leave one without the other.
4. Answers a repeat from the record:
   - same key, same body hash, completed: return the stored status and body without doing the work again;
   - same key, still in progress: return `409` with a code such as `request_in_progress` and a `Retry-After`;
   - same key, different body hash: return `422` (or `409`) with `idempotency_key_reused`. Never run the new body under an old key.
5. Expires records after a stated retention window (24 hours is common; match it to how long clients retry). Write the window into the API contract so clients know when a key may be reused.

Store the response, not only "done": the client that lost the first reply needs the created id. Do not store secrets from the response body in the key table.

## Natural idempotency

Sometimes the request itself identifies the effect, and no key table is needed:

- a `PUT` that replaces a whole resource at a client-chosen id;
- a create with a client-supplied unique reference, enforced by a unique constraint (`INSERT ... ON CONFLICT DO NOTHING` then read back);
- a state transition written as a conditional update (`UPDATE ... SET status = 'sent' WHERE id = $1 AND status = 'draft'`): the second call changes zero rows and the handler returns the current state or a `409`.

Write which of these applies in the design. "It's a PUT" is not enough when the handler also sends an email on every call.

## External effects and unknown outcomes

A provider call that times out may have succeeded. Treat the result as unknown, not failed.

- Record the intent before the call: a row with an operation id, the target and status `pending`, committed in its own transaction. Do not hold a database transaction open across a network call; it holds locks and connections for as long as the provider takes.
- Pass the same operation id to the provider as its idempotency key when it supports one. Check its documentation for the window and the behaviour on mismatch; do not assume.
- On timeout, leave the record `unknown`. A retry or a reconciliation job looks the operation up at the provider by that id before trying again. Never generate a fresh key for a retry of the same logical operation; that is how duplicates happen.
- Return a truthful status to the client: `202 Accepted` with the operation id and a status URL is honest when the outcome is not yet known. A `500` invites a retry with no key.

## Publishing messages: the outbox

Writing to the database and then publishing to a broker are two systems. A crash between them loses the message; publishing first and then failing the commit announces something that never happened.

- Write the message into an `outbox` table in the same transaction as the business change.
- A relay process reads unsent outbox rows in order, publishes them, and marks them sent. It may publish a row twice after a crash, so delivery is at least once.
- Give each message a unique id. Consumers keep a processed-ids table (or a unique constraint on the effect) inside the same transaction as their own effect, so a duplicate is recognised and skipped.
- Clean sent rows after a retention period; keep enough to debug.

Change data capture from the database log is an alternative to a relay. Either way, the rule is the same: the message is part of the commit.

## Consumers and deduplication windows

Queues and webhooks redeliver. Every consumer needs a rule for a message it has already seen: a processed-message table keyed by message id, a unique constraint on the effect, or a version check that makes the second apply a no-op. Keep processed ids at least as long as the longest redelivery the broker or sender can produce. State that window in the design; a deduplication table cleared after an hour does not protect against a sender that retries for three days.

## What to write down per operation

- The mechanism: key, natural key, conditional transition, or "not required" with the reason.
- Key scope, retention window and the response for a reused key with a different body.
- Which effects are local (inside the transaction) and which are external (pending, unknown, reconciled).
- How messages leave: outbox or same transaction, never "publish after commit".
