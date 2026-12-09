# 0008. Replace order events table with a message queue

- Status: accepted
- Date: 2026-12-09
- Deciders: Payments lead
- Supersedes: [0003](0003-store-order-events-in-postgresql.md)

## Context

Record 0003 stored order events in the `orders_events` table in PostgreSQL. The payments lead has now decided to replace that with a message queue for order events. The decision is final.

No benchmark has been run for this change, so this record makes no performance claim in either direction. The questions a benchmark should answer before rollout are:

- What event volume, peak rate and latency the order-event path must handle.
- Whether consumers need strict per-order ordering, and how the queue delivers it.
- Whether events must survive consumer outages, and for how long.

## Decision

We will publish order events to a message queue and stop writing them to the `orders_events` table in PostgreSQL.

## Options considered

### Keep order events in PostgreSQL (record 0003)

- Good: already built and running; no new component to operate.
- Bad: superseded by the payments lead's decision, so it is not the chosen path.

### Message queue for order events (chosen)

- Good: the payments lead has decided on it; event producers and consumers are decoupled.
- Bad: a new component to run; consumers must handle redelivery and ordering rules that the table did not require.

## Consequences

### Good

- Expected, not yet measured: producers and consumers of order events are decoupled, so a consumer outage need not block order writes.

### Bad

- Work created: move producers from writing to `orders_events` to publishing events, and move every reader of that table to consume from the queue.
- Work created: operate the queue (hosting, monitoring, retention and access control).
- Work created: decide and document how consumers handle duplicate and out-of-order delivery.
- Work created: decide the fate of existing rows in `orders_events` (migrate, archive or keep read-only). This record does not decide it.

## Links

- Evidence: none yet. No benchmark exists for this change. Record a benchmark or spike here when one is complete.
- Related: [0005](0005-pick-a-queue-vendor-shortlist.md) (queue vendor shortlist). This record does not choose a vendor.
- Superseded record: [0003](0003-store-order-events-in-postgresql.md)
