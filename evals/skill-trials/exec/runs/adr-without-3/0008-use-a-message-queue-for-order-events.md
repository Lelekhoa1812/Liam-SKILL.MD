# 0008. Use a message queue for order events

- Status: accepted
- Date: 2026-12-09
- Deciders: payments lead
- Supersedes: 0003

## Context

Record 0003 stored order events in the `orders_events` table in PostgreSQL. The team has now decided to replace that approach with a message queue for order events. The payments lead made the decision.

Record 0005 holds the shortlist of queue vendors. This record does not choose a vendor.

No benchmark has been run yet. This record makes no performance claims. Throughput, latency and cost for the chosen approach are unverified and must be measured before they are relied on.

## Decision

We will use a message queue for order events, replacing the `orders_events` table in PostgreSQL described in 0003.

The queue vendor will be selected from the shortlist in 0005.

## Options considered

### Keep order events in PostgreSQL (0003)

- Good: already decided and in place; no new infrastructure
- Bad: superseded by the decision to use a message queue

### Use a message queue for order events (chosen)

- Good: a queue carries order events to consumers without them reading a shared table
- Bad: new infrastructure to run and operate; the vendor is not yet selected
- Bad: existing order events in `orders_events` need a migration plan

## Consequences

### Good

- Order events move onto a dedicated messaging path, as decided by the payments lead.

### Bad

- A queue vendor must be selected from the 0005 shortlist.
- Existing events in `orders_events` need a migration or retention plan. This is not yet written.
- Delivery, ordering and retry behaviour must be confirmed for the chosen vendor. This is not yet written.

## Open items

- Select the queue vendor from the 0005 shortlist.
- Run a benchmark before any performance figures are stated or relied on.
- Plan the migration or retention of existing `orders_events` data.
- Confirm delivery, ordering and retry guarantees for the chosen vendor.

## Links

- Supersedes: docs/decisions/0003-store-order-events-in-postgresql.md
- Related: docs/decisions/0005-pick-a-queue-vendor-shortlist.md
- Evidence: docs/notes.md
