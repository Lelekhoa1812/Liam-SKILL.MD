---
name: backend-service-design
description: "Designs and builds the behaviour of an endpoint, RPC method, webhook receiver or queue consumer in the project's own stack, before and during coding. For each operation it decides and records: parsing at the trust boundary with unknown fields rejected, authentication and object-level authorisation on every request, the transaction boundary, concurrency control (versions, ETags, unique constraints, row locks), idempotency keys and an outbox for unsafe writes, a stable RFC 9457 error contract with retryable flags, timeouts, jittered retries and deadlines for downstream calls, page limits, logs, metrics and the tests that prove each. Includes an operations-design checker. Use when the user asks to build, add, design or change an endpoint, handler, route or service operation, or asks how to make a write safe to retry or race. To review an existing API or spec read-only use api-audit; to change stored data or schemas use data-migration; for system-level design and failure behaviour review use architecture-audit."
---

# Backend service design

Most backend bugs that reach production are not wrong business logic. They are decisions nobody made: a handler that binds the whole body to the model, an id that is checked for shape but not for ownership, a write that loses a concurrent update, a `POST` the client retries after a timeout, a message published after a commit that then failed, a downstream call with no timeout. This skill makes those decisions explicit for every operation before the handler is written, records them in an operations design that `scripts/operation_check.py` can check, and turns each into a test.

## When to use

- Adding or changing an HTTP route, RPC method, command handler, webhook receiver or queue consumer.
- Designing a new service's operations before writing code.
- A write that must be safe to retry, safe under concurrent requests, or must send a message exactly when it commits.
- Choosing error codes, timeouts, retry policy or page limits for an operation.

## When not to use

- Reviewing an existing API, an OpenAPI or proto file, or a pull request's endpoints without building anything: use [api-audit](../api-audit/SKILL.md). This skill is its build-side pair.
- Changing the shape of data already stored (a column, a document layout, an event schema), backfilling, or moving writers: use [data-migration](../data-migration/SKILL.md). Design the operation here and hand the stored-format change there.
- Deciding which service owns which data, how services fail together, or whether the system design holds up: use [architecture-audit](../architecture-audit/SKILL.md). Settle ownership first; an operation designed against an unsettled owner gets designed twice.
- A one-line fix inside an existing handler that changes none of the decisions below. Say so in one line and carry on.

## Before you design

1. **Read how the project already does it.** Find two or three existing handlers and note the validation library, the error envelope, the auth middleware, how object access is checked, the transaction helper, the HTTP client wrapper and its defaults, the logger and the test style. Reuse them. Reason: a second validation library or error format is a maintenance cost and a source of inconsistency that clients feel.
2. **Find the owner.** Which module or service owns the data this operation changes? If nobody can say, or two services both write it, stop and settle that first (with the user, and architecture-audit if it needs a review). Business rules belong in the owner, not in the transport layer, so they can be tested without HTTP.
3. **Ask only what the code cannot tell you.** Who may call it, what counts as a duplicate, and what the client does on failure are product decisions. Ask them together with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat.

## Decide these for every operation

Write the answers down, one entry per operation, in the format in [references/operations-format.md](references/operations-format.md). Keep the file next to the code or in the pull request.

1. **Input at the trust boundary.** Parse the request into a typed value with a schema at the edge, then pass the typed value inward; do not re-validate the same fields in every layer. Reject unknown fields on writes, and never bind a request body straight onto a persistence model. Reason: allow-listing fields is what stops a caller setting `role`, `tenant_id` or `price` (mass assignment). Bound sizes, lengths, array lengths and nesting at the same place.
2. **Who may call it.** The credential and the scope or role, enforced by the server on every request. A hidden button or a client-side flag is not a check.
3. **Who may do this to which object.** Load the object scoped to the caller's tenant or ownership, or load it and check ownership or role on it, on every request. A valid id and a valid session prove nothing about access. Return `404` for objects in other tenants so ids cannot be probed. Reason: broken object-level authorisation is the most common serious API flaw.
4. **The transaction.** What changes together, in one short transaction, with no network calls inside it. Details in [references/concurrency-and-transactions.md](references/concurrency-and-transactions.md).
5. **Concurrency control.** The mechanism the store checks atomically with the write: a version or `ETag` with `If-Match`, a unique constraint, a conditional state transition, an atomic counter update, or a row lock. "It runs in a transaction" is not an answer; at the default isolation level a read-modify-write in a transaction still loses updates.
6. **Idempotency.** For `POST` and `PATCH`: an idempotency key with scope, retention window and the answer to a reused key with a different body, or a natural key, or a written reason it is not needed. For external effects: record intent first, pass the same id to the provider, treat a timeout as unknown and reconcile. For messages: an outbox in the same transaction, and consumers that skip duplicates. Details in [references/idempotency-and-effects.md](references/idempotency-and-effects.md).
7. **The error contract.** Every error with a stable code, a status and a retryable flag; problem details (RFC 9457) or the project's envelope; a request id in the body; no stack traces, SQL or internal names. Details in [references/error-contract.md](references/error-contract.md).
8. **Downstream calls.** For each: timeout, retries (zero is an answer), backoff with jitter, whether it is idempotent, and what the operation returns when it keeps failing. An overall deadline that the timeouts and retries fit inside. Details in [references/downstream-calls.md](references/downstream-calls.md).
9. **Lists and limits.** A default and a maximum page size, a total order ending in a unique key, cursors treated as untrusted input, authorisation on every page. Details in [references/pagination-and-limits.md](references/pagination-and-limits.md).
10. **Observability.** Request id on every log line and outbound call, structured logs with the route template and error code, rate, errors and duration per operation, nothing secret or personal in logs.
11. **Tests.** One test per decision above, including an authorisation matrix per role and tenant and a concurrency test with barriers. The list is in [references/observability-and-tests.md](references/observability-and-tests.md).

## Worked example

`POST /accounts/{account_id}/refunds` creates a refund and calls a payment provider.

| Decision | Answer |
| --- | --- |
| Input | `CreateRefundBody`: `payment_id`, `amount_minor` (positive integer, at most the captured amount), `reason` (enum). Unknown fields rejected with `422`. |
| Auth | Bearer token with scope `refunds:write`. |
| Object rule | Caller has the `finance` role on `account_id`, and the payment is loaded with `WHERE account_id = $1`; another account's payment is `404`. |
| Transaction | Refund row (`pending`), idempotency record and outbox row commit together; the provider call happens after commit. |
| Concurrency | `UPDATE payments SET refunded_minor = refunded_minor + $n WHERE id = $1 AND refunded_minor + $n <= captured_minor`; zero rows is `409 refund_exceeds_capture`. |
| Idempotency | `Idempotency-Key` header, scoped to account and caller, kept 48 hours, reused key with a different body is `422 idempotency_key_reused`. The refund id is sent to the provider as its key. |
| Provider timeout | Refund stays `pending_unknown`; a reconciler looks it up by refund id. The client gets `202` with the refund id and a status URL, not a `500`. |
| Errors | `validation_failed 422`, `payment_not_found 404`, `refund_exceeds_capture 409`, `idempotency_key_reused 422`, `request_in_progress 409` (retryable). |
| Downstream | Provider: timeout 2 s, retries 1 with jittered backoff, idempotent through the key; deadline 5 s. |
| Message | `refund.requested` through the outbox. |

Without the skill, the usual design retries the provider call with a fresh key on timeout and marks `500` retryable, which refunds twice.

## Rules that are easy to get wrong

- **Authorise the object, not just the caller.** Every operation with an id in the path or body checks access to that object. Reason: authentication middleware cannot know which object the handler will load.
- **A retryable error needs an idempotent operation.** Marking `500` or `503` retryable on a `POST` without a key tells clients to apply the effect twice.
- **Never mark `400`, `401`, `403`, `404` or `422` retryable.** The same request cannot succeed.
- **Never publish after commit, or before it.** Either can lose or invent a message; use the outbox.
- **Never hold a transaction open across a network call.** It holds locks and a pooled connection for as long as the remote side takes.
- **Retry at one layer.** Retries at every layer multiply into a storm on the failing dependency.
- **Do not trust a cursor or an id for authority.** They are input; access is checked against the current caller each time.
- **Do not change the stored format here.** A new column, an index on a large table or a changed message schema goes through data-migration, so existing data and old writers are handled.

## Authority

Designing, writing code and running tests against local or disposable resources need no extra permission. Calling a live third-party provider, running anything against shared or production data, or changing production configuration needs the user's explicit yes for that action, asked with your agent's structured question tool or in chat. Reason: a test refund against a live provider is a real refund.

## Check the design

```bash
python3 <skill-folder>/scripts/operation_check.py <operations.json|design.md> [--strict] [--json]
```

It reports missing decisions and contradictions: an unsafe operation with no idempotency, a write with no or a vague concurrency mechanism, an object rule that only restates authentication, unknown fields accepted on a write, a retryable error on a non-idempotent operation or on a status a retry cannot change, a list with no maximum, a downstream call with no timeout or with retries that do not fit the deadline, and a message published outside the transaction. Exit 0 means nothing fails, 1 lists findings, 2 means the file could not be read. `--strict` also fails on warnings (no jitter, no tie-breaker, no conflict error declared). `<skill-folder>` is the folder this SKILL.md is in. A pass means each decision has an answer, not that the answer is right; the tests prove that.

## References

- [references/operations-format.md](references/operations-format.md): read when writing the operations design or fixing a checker finding.
- [references/concurrency-and-transactions.md](references/concurrency-and-transactions.md): read when choosing a concurrency mechanism or deciding what one transaction covers.
- [references/idempotency-and-effects.md](references/idempotency-and-effects.md): read when an operation creates, charges, sends or calls a provider, or consumes redelivered messages.
- [references/error-contract.md](references/error-contract.md): read when choosing codes, statuses, the error body or which errors are retryable.
- [references/downstream-calls.md](references/downstream-calls.md): read when an operation calls another service and needs timeouts, retries, backoff and a deadline.
- [references/pagination-and-limits.md](references/pagination-and-limits.md): read when an operation returns a collection or accepts a batch.
- [references/observability-and-tests.md](references/observability-and-tests.md): read when deciding what to log and measure, and when writing the tests for each decision.
- [references/sources.md](references/sources.md): read to see which standard backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
