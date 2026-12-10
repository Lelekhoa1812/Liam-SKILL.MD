# Pagination and limits

Read this when an operation returns a collection, accepts a batch, or lets the caller influence how much work the server does.

## Every list has a maximum

A list without a maximum page size is a request for the whole table. It works in development and takes the database down when one tenant has a million rows. Set a default page size and a maximum, reject (or clamp, and say so) a `limit` above the maximum, and write both in the design. Apply the same thinking to batch endpoints (maximum items per batch), request body size, string lengths, array lengths, nesting depth and expensive filters.

## Cursor or offset

- **Cursor (keyset)**: the next page starts after the last row seen, by comparing the full sort key (`WHERE (issued_at, id) < ($1, $2) ORDER BY issued_at DESC, id DESC LIMIT $3`). It stays fast at any depth and does not skip or repeat rows when rows are inserted earlier in the list. Use it for feeds, large or changing collections, and anything an integration walks to the end.
- **Offset**: `LIMIT n OFFSET m`. Simple and allows "jump to page 7", but each page scans every skipped row, and an insert shifts rows so the next page repeats or skips one. Acceptable for small, slowly changing lists shown to people.

## Stable order

The order must be total: end it with a unique column (normally the id) as a tie-breaker. Without one, rows with equal sort values can appear on two pages or none. The index must match the order, including the tie-breaker, or every page is a sort.

## Cursors are untrusted input

- Encode the cursor opaquely (base64 of the sort key values plus a filter fingerprint and a format version), and parse it with the same rigour as any other input.
- Bind a cursor to the query it came from: a cursor from `status=paid` used with `status=draft` should be rejected with a clear error, not produce a strange page.
- Never take the tenant, user or permissions from the cursor. Apply the caller's current authorisation on every page; access revoked between pages must take effect on the next one. Signing a cursor protects it from tampering, but it is still not a permission.

## Snapshot or live

Say which the list promises. Keyset pagination over a live table is a live view: new rows before the cursor appear only on a fresh walk, deleted rows vanish. If a caller needs a consistent snapshot (an export, a reconciliation), design that explicitly: a snapshot table, a point-in-time read, or an asynchronous export job.

## Totals are expensive

An exact `total_count` on a large filtered table is a full count on every page. Offer it only when needed, make it optional, or return an estimate labelled as one.

## What to write down per list

- Style, default and maximum page size.
- The order, ending with a unique tie-breaker, and the index that serves it.
- How the cursor is encoded, validated and bound to the filter.
- That authorisation is applied on every page.
- Live or snapshot.
