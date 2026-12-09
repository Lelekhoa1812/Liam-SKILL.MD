# 0006. Use a message queue for order events

- Status: accepted
- Date: 2026-12-09
- Deciders: payments lead
- Supersedes: 0003

## Context

Record 0003 stores order events in the `orders_events` table in PostgreSQL. The team has now decided to replace that approach with a message queue for order events.

No benchmark has been run for this change. This record makes no performance claims. Throughput, latency and capacity against the current PostgreSQL approach are unmeasured and need to be established before rollout.

## Decision

We will publish order events to a message queue instead of storing them in the `orders_events` table in PostgreSQL. Record 0003 is superseded by this decision.

Choice of queue vendor is not settled by this record. See record 0005 for the queue vendor shortlist.

## Options considered

### Keep storing order events in PostgreSQL (record 0003)

- Good: no migration; existing approach is in place
- Bad: the decision has been made to move away from it

### Use a message queue for order events (chosen)

- Good: order events move off the PostgreSQL table, as decided
- Bad: existing consumers of `orders_events` must move to the queue
- Bad: performance impact is unknown until a benchmark is completed

## Consequences

### Good

- Order events have a dedicated transport decoupled from the orders table.

### Bad

- The `orders_events` table and its readers need a migration plan.
- Operational ownership of the queue (monitoring, retention, replay) must be defined.
- No benchmark yet, so no evidence on throughput or latency.

## Links

- Supersedes: docs/decisions/0003-store-order-events-in-postgresql.md
- Related: docs/decisions/0005-pick-a-queue-vendor-shortlist.md
- Evidence: none recorded yet; benchmark pending
