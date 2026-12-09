# 0008. Use a message queue for order events

- Status: accepted
- Date: 2026-12-09
- Deciders: payments lead
- Supersedes: [0003](0003-store-order-events-in-postgresql.md)

## Context

Record 0003 stored order events in the `orders_events` table in PostgreSQL. This record replaces it. The payments lead made the decision and it is final.

No benchmark or load test has been run for this decision, so this record cites no performance figures. Open questions for the payments lead to answer before the record is relied on:

- What forces made the PostgreSQL table unsuitable? The reasons are not recorded here.
- Is there a date or a measure that would show the decision was needed?

## Decision

We will publish order events to a message queue instead of storing them in the `orders_events` table in PostgreSQL. The queue product is not named in this record; see [0005](0005-pick-a-queue-vendor-shortlist.md) for the vendor shortlist.

## Options considered

### Keep order events in the PostgreSQL table (record 0003)

- Good: already built and in use; no migration of producers or consumers.
- Bad: the decision to replace it was made, so this option lost. The payments lead should record why.

### Use a message queue for order events (chosen)

- Good: the payments lead has decided on it.
- Bad: the queue product is not yet named in this record; see 0005.

## Consequences

### Good

- Order events move to a queue, which is the decided event path from this date.

### Bad

- Producers and consumers that read or write `orders_events` must change. The work has not been scoped in this record.
- Existing events in `orders_events` need a plan: keep, migrate or archive. This is not decided here.
- The vendor and its operating model are not chosen in this record.

## Links

- Supersedes: [0003](0003-store-order-events-in-postgresql.md)
