# 0008. Use a message queue for order events

- Status: accepted
- Date: 2026-12-09
- Deciders: payments lead
- Supersedes: 0003

## Context

Record 0003 stored order events in the `orders_events` table in PostgreSQL. The team has now decided to replace that approach with a message queue for order events.

The payments lead made this decision. No benchmark has been run yet, so this record contains no performance figures. Any performance claims should be added only once a benchmark exists.

The rationale beyond the decision itself was not supplied when this record was written. Add it here if it is available.

## Decision

We will use a message queue for order events in place of the `orders_events` table in PostgreSQL described in record 0003.

The queue vendor is not chosen by this record. Vendor selection is covered by record 0005 (Pick a queue vendor shortlist).

## Options considered

### Keep order events in PostgreSQL (record 0003)

- Good: already decided and recorded; no migration needed.
- Bad: superseded by the decision in this record.

### Use a message queue for order events (chosen)

- Good: decided by the payments lead.
- Bad: not yet benchmarked; vendor not yet selected.

## Consequences

### Good

- Order events move to a dedicated messaging path, as decided by the payments lead.

### Bad

- The queue vendor still needs to be selected (see record 0005).
- Work is needed to define delivery and ordering guarantees, and what happens to existing `orders_events` data.
- Any consumers of `orders_events` will need to change. The affected consumers have not been identified in this record.
- No benchmark exists yet, so the expected performance impact is unknown.

## Links

- Supersedes: docs/decisions/0003-store-order-events-in-postgresql.md
- Related: docs/decisions/0005-pick-a-queue-vendor-shortlist.md
- Evidence: docs/notes.md
