# Observability and tests

Read this when deciding what an operation logs and measures, and which tests prove its validation, authorisation, concurrency, idempotency and error behaviour.

## Contents

- [Request id and structured logs](#request-id-and-structured-logs)
- [Metrics](#metrics)
- [What never goes in a log](#what-never-goes-in-a-log)
- [Tests that prove the design](#tests-that-prove-the-design)
- [Test data and isolation](#test-data-and-isolation)

## Request id and structured logs

- Accept an incoming request id or trace context (the W3C `traceparent` header) at the edge, or generate one. Put it in every log line for the request, in outbound calls, in messages written to the outbox, and in error bodies. One id then joins the client's report, the service log and the downstream calls.
- Log in a structured format (JSON lines or the platform's equivalent) with fixed field names: time, level, request id, operation id, route template (`/invoices/{invoice_id}`, not the raw path), status, duration in milliseconds, error code.
- Log once per failure, at the boundary that handles it, with the cause. A failure logged at every layer it passes through looks like five failures.
- For operations with phases (accepted, committed, published, delivered), log each phase with the operation id so a stuck operation can be found.
- Keep logging off the critical path: a failing log exporter must not fail the request or block a worker.

## Metrics

Per operation, record rate, errors (by error code) and duration (a histogram, not an average). Per downstream call, the same plus retries and circuit-breaker state. Label by route template and error code; never by user id, raw path or anything else unbounded, because each distinct label value is a new time series.

Count retries separately from first attempts. Record idempotent replays (a repeated key answered from the store) as their own outcome so they do not inflate the success rate.

## What never goes in a log

Credentials, tokens, session cookies, API keys, full request or response bodies, payment data, government ids, passwords (even wrong ones), and personal data beyond what the policy allows. Log the field names that failed validation, not their values. Redact at the logger, not at each call site, so a new call site cannot forget.

## Tests that prove the design

Write these before or alongside the handler. Each maps to a decision in the operations design.

| Decision | Test |
| --- | --- |
| Validation at the boundary | Malformed, oversized and wrong-type inputs return the validation error with field paths; an unknown field is rejected (or stripped, as designed) and cannot set a protected field such as `role`, `tenant_id` or `price`. |
| Authentication | No credential returns `401`; an expired or wrong-audience token returns `401`. |
| Object-level authorisation | A matrix: for each role, and for a user of another tenant, call every operation on an object they own, one they share, and one they must not see. The other tenant gets `404` (or `403` as designed) and nothing changes. Parsing succeeds for a well-formed foreign id; only the authorisation check stops it. |
| Function-level authorisation | Each role calls each admin or privileged operation; only the allowed roles succeed. |
| Concurrency | Two writers race on the same version using a barrier (both read, then both write): exactly one succeeds, the other gets the conflict code, and the stored row reflects only the winner. Use barriers or latches, not sleeps. |
| Unique constraints | Two concurrent creates with the same natural key: one `201`, one `409`, one row. |
| Idempotency | Same key, same body twice: one effect, identical responses. Same key, different body: the mismatch error. Same key sent concurrently: one effect, the other gets the in-progress answer. |
| Unknown outcome | The downstream accepts the request and then the connection drops: the retry reconciles instead of producing a second external effect. |
| Outbox | The transaction rolls back: no message is published. The relay crashes after publishing: the consumer sees a duplicate and skips it. |
| Downstream failure | The dependency is slow beyond the timeout, returns `503`, or refuses connections: the operation returns its declared error within the deadline and retries only as designed. |
| Pagination | Equal sort keys across a page boundary are neither skipped nor repeated; `limit` above the maximum is rejected or clamped; a cursor from another filter is rejected; revoked access stops the next page. |
| Error contract | Each declared code is reachable and has the declared status and shape; a forced internal error returns a generic body with a request id and no internals. |
| Contract | The handler's real responses validate against the published schema (OpenAPI, proto or the project's equivalent), in both directions: what the server sends and what the client library parses. |

## Test data and isolation

Run concurrency and authorisation tests against the real database engine the service uses (a disposable container or a test database), not an in-memory fake: isolation levels, unique constraints and row locks behave differently. Mock only external providers, and add one test per provider against its sandbox where one exists. Create the tenants, users and roles each test needs inside the test so the authorisation matrix does not depend on shared fixtures.
