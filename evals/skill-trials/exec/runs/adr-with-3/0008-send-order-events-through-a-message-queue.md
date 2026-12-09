# 0008. Send order events through a message queue

- Status: accepted
- Date: 2026-12-09
- Deciders: payments lead
- Supersedes: [0003](0003-store-order-events-in-postgresql.md)

## Context

Record 0003 stored order events in the `orders_events` table in PostgreSQL. The payments lead has decided to replace that store with a message queue for order events.

No benchmark or load test supports this decision yet. The decision was not accompanied by performance figures, and this record contains none. Open questions the evidence should answer before the change is built:

- What throughput, latency and retention do order-event consumers need, and does PostgreSQL meet them today?
- Which consumers read `orders_events` directly, and what would each need to change?
- How will events already in `orders_events` be migrated, replayed or archived?

Record 0005 ("Pick a queue vendor shortlist") is accepted in the folder, but its body does not name a shortlist or a vendor. The queue product is therefore not chosen in this record.

## Decision

We will send order events through a message queue in place of storing them in the `orders_events` table in PostgreSQL.

## Options considered

The material provided for this record does not list the alternatives that were weighed. The deciders should add them here, with the reason each one lost. The known option is the one this record supersedes:

### Keep order events in PostgreSQL (record 0003)

- Good: no migration; existing consumers keep working; one fewer system to run.
- Bad: the decision to leave it was reversed, so the reason it lost must be recorded by the deciders.

## Consequences

### Good

- Order events move to a store designed for event delivery to several consumers. (Confirm the intended benefit with the deciders.)

### Bad

- Consumers that read `orders_events` must move to the queue. The scope of that work is not yet known.
- Events already in `orders_events` need a migration, replay or archive plan.
- A new system to run, monitor and pay for. The queue product has not been selected in this record.
- Delivery semantics (ordering, duplicates, retries) must be designed into every consumer. This record does not yet state which guarantees the queue must give.

## Links

- Evidence: none yet. No benchmark has been run. Add the spike or benchmark, with its date, when it exists.
- Supersedes: [0003](0003-store-order-events-in-postgresql.md)
