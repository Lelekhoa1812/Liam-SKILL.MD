# Error contract

Read this when deciding the errors an operation returns, how they are shaped, which a client may retry, and what must never appear in them.

## Stable codes, not messages

Clients branch on errors. Give each distinct failure a stable machine code (`invoice_not_found`, `version_mismatch`, `insufficient_stock`) that never changes once released, plus a human message that may change. One code means one thing in every operation; the same code must not map to `404` in one place and `409` in another. Keep the list of codes in one place in the code base (an enum or a constants module) so a new one is a deliberate addition.

## Shape: problem details

Use the project's existing error envelope when it has one; consistency beats a better format. For a new service, use problem details (RFC 9457), media type `application/problem+json`:

```json
{
  "type": "https://<api-host>/problems/version-mismatch",
  "title": "The invoice changed since you read it",
  "status": 412,
  "detail": "Reload the invoice and apply your change again.",
  "instance": "/invoices/inv_123",
  "code": "version_mismatch",
  "request_id": "req_01HV..."
}
```

`type` is the stable identifier (a URI); an extra `code` member is a convenience for clients that prefer short strings. Add a `request_id` so support can find the log line. For validation failures, add an `errors` array with one entry per field: the field path (a JSON Pointer such as `/lines/2/quantity`) and a short reason.

## Status choices

| Situation | Status |
| --- | --- |
| Body or query does not parse or fails the schema | `400` for syntax, `422` for well-formed but invalid; pick one convention and keep it |
| No or invalid credentials | `401` with a `WWW-Authenticate` header |
| Authenticated but not allowed this operation | `403` |
| Object does not exist, or the caller may not know it exists | `404` (return this for another tenant's object, so ids cannot be probed) |
| Unique constraint, invalid state transition, idempotency key in progress | `409` |
| `If-Match` version is stale | `412` |
| `If-Match` required but absent | `428` |
| Rate or quota exceeded | `429` with `Retry-After` |
| A dependency is down or overloaded | `503` with `Retry-After`, or `502`/`504` when it answered badly or timed out |
| A bug | `500` with a generic body |

## Retryable or not

Mark each error retryable or not in the design, and tell clients in the documentation. The rule:

- Retryable: `429`, `503`, `502`, `504`, and `409 request_in_progress`, after the time in `Retry-After` or with backoff. A `500` is retryable only when the operation is idempotent.
- Not retryable as the same request: `400`, `401`, `403`, `404`, `412`, `413`, `415`, `422`, and most `409`s. Repeating them cannot change the result; the client must change the request, re-read, or ask a person.
- Never mark an error retryable on a `POST` or `PATCH` that has no idempotency mechanism. The client cannot tell whether the first attempt applied, so the retry may apply it twice.

## Never leak internals

Error bodies go to callers, including hostile ones. Never return stack traces, exception class names, SQL text, table or column names, file paths, internal host names, dependency error bodies, or anything from configuration. Log those server-side under the request id and return the generic problem. Do not distinguish "wrong password" from "no such user" on authentication endpoints. Do not echo the rejected input back unescaped; it becomes a reflection vector in any client that renders it.

## Partial success

A response that succeeds while part of the data could not be fetched must say so in the body (a `warnings` or `unavailable` field naming what is missing), so clients do not render "nothing here" for "could not load". Test it with the dependency failing.

## What to write down per operation

- Every error code with its status and retryable flag.
- Which code a conflict, a missing object and a validation failure each produce.
- That the body follows the project's envelope or problem details, and carries the request id.
