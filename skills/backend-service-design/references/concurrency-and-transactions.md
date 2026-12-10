# Concurrency and transactions

Read this when choosing how a write stays correct while other requests, workers or retries touch the same data, or when deciding what one transaction should cover.

## The failure to design against

Two requests read the same row, each changes a different field in memory, each writes the whole row back. The second write silently erases the first. This lost update happens under the default isolation level of most relational databases, inside transactions, with no error. A transaction makes a group of writes atomic; it does not make a read-then-write safe unless the isolation level or a lock says so.

## Pick a mechanism

| Situation | Mechanism | What the client sees on conflict |
| --- | --- | --- |
| Editing a resource people or clients read first | Optimistic version: a `version` column or an `ETag`; the client sends `If-Match`; the write is `UPDATE ... WHERE id = $1 AND version = $2`, then checks rows affected | `412 Precondition Failed`; `428 Precondition Required` when `If-Match` is missing and required |
| Creating something that must exist once (one account per email, one invoice per external reference) | Unique constraint in the database, with the handler mapping the violation to a clean error | `409 Conflict` with a stable code |
| A state machine step (draft to sent, pending to paid) | Conditional update on the current state: `WHERE status = 'draft'` | `409` with the current state |
| Counters, balances, stock | Atomic update in the statement (`SET qty = qty - $n WHERE qty >= $n`) or a row lock | `409` or a domain error such as `insufficient_stock` |
| A read-check-write over several rows that must stay consistent | Row locks (`SELECT ... FOR UPDATE`) in a short transaction, in a fixed lock order to avoid deadlocks; or the serialisable isolation level with a retry on serialisation failure | Usually invisible; a bounded internal retry, then `409` or `503` |
| One logical writer per key (a queue partition, a single worker per account) | Ownership plus a fencing token checked at the write | Not client-facing |

Prefer the mechanism the project already uses. If the codebase has a version column on every table, use it; do not add a second scheme.

Application-level checks ("load, compare, then save") are not enough on their own. The comparison and the write must be one atomic step in the store, or another request can write in between.

## Partial reads and whole-set writes

When a read returns a cut-down view (the first 50 members of a group, a truncated text body) and the client sends that view back as the full new value, the write deletes everything the read left out. Either make such endpoints accept changes (add, remove) instead of whole sets, or require the version from that read in an `If-Match` and reject the replacement when the stored collection holds items the client never saw.

## Transaction boundaries

- One transaction per command, covering the rows that must change together and the idempotency record and outbox row for that command.
- Keep it short. No network calls, no user think time, no large file processing inside it: each holds locks and a connection.
- Decide what happens at each failure point: before commit (nothing happened), after commit but before the response (the client may retry; idempotency handles it), after commit but before an external call (the pending record and a reconciler handle it).
- Do not span a transaction across services. Use the outbox and idempotent consumers, or a saga with explicit compensating steps when a later step can fail for business reasons.

## Retrying inside the service

Serialisation failures and deadlocks are safe to retry when the whole transaction is retried from the beginning, including the reads. Bound the retries (three is common) and add jitter. Do not retry a transaction that already made an external call.

## What to write down per write

- The mechanism and the exact condition the store checks.
- The conflict error code and status the client gets.
- What one transaction covers, and that it makes no network calls.
- Whether the client must send a precondition (`If-Match`) and what happens if it does not.
