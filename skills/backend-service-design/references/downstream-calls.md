# Downstream calls: timeouts, retries and budgets

Read this when an operation calls another service, a third-party API, a queue, a cache or a database on another host, and you need to choose timeouts, retries and the overall deadline.

## Every call has a timeout

Many HTTP clients and database drivers default to no timeout or to minutes. One slow dependency then holds every worker thread or connection and the whole service stops answering. Set, per call:

- a connect timeout (short: hundreds of milliseconds);
- a total request timeout, chosen from the dependency's measured latency (for example its 99th percentile plus a margin), not a round number picked once;
- a pool limit and a timeout to acquire a connection from the pool.

## The operation has a deadline

Give the whole operation a budget derived from what the caller will wait (often its own timeout minus a margin). Each downstream call gets at most what is left. Pass the remaining deadline on (a header or the RPC framework's deadline) so the next service does not keep working on a request whose caller has gone.

Check the arithmetic: for each call, `timeout x (retries + 1)` plus backoff waits, summed over sequential calls, must fit inside the deadline. If it does not, the retries are fiction: the caller has already timed out and is retrying itself.

## Retry only what is safe and useful

- Retry only failures that a repeat can fix: connection errors, timeouts on idempotent calls, `429`, `503`, `502`, `504`. Never retry `400`, `401`, `403`, `404` or `422`.
- Retry a call that changes state only when it carries an idempotency key the dependency honours. Otherwise one retry after a timeout can apply the effect twice.
- Use exponential backoff with jitter: wait a random time between zero and `base x 2^attempt`, capped. Jitter spreads retries so a recovering dependency is not hit by every client at the same instant.
- Honour `Retry-After` when the dependency sends it.
- Keep the attempt count small (two or three). Retries at several layers multiply: three layers that each try three times send 27 requests to the bottom service for one user action. Retry at one layer, normally the one closest to the failing call, and make the others fail fast.
- Consider a retry budget for the client as a whole (retries may add at most a set fraction, such as 10%, of normal traffic), so a widespread failure does not triple the load.

## When the dependency keeps failing

- A circuit breaker stops calling a dependency after repeated failures and fails fast for a cool-down period, then lets a trial request through. Use one where the dependency is shared and failures are long-lived.
- Bound concurrency to each dependency (a bulkhead) so one slow dependency cannot use every worker.
- Decide the degraded answer in advance: serve a cached value with its age, return partial data flagged as partial, or fail with `503` and `Retry-After`. Write which one in the design.

## Unknown outcomes

A timeout on a call that changes state leaves the outcome unknown. Record it as unknown and reconcile (look it up by the operation id) before trying again. The idempotency reference covers this in detail: [idempotency-and-effects.md](idempotency-and-effects.md).

## What to write down per call

| Field | Example |
| --- | --- |
| name | `tax-quote` |
| timeout | `800ms` |
| retries | `1` |
| backoff | exponential with full jitter, cap 400 ms, honour `Retry-After` |
| idempotent | yes: read-only quote |
| on persistent failure | `503 tax_unavailable`, retryable |

Plus the operation deadline, and a check that the budget fits.
