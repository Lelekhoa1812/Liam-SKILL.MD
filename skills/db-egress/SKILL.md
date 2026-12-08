---
name: db-egress
description: >-
  Troubleshoot and prevent database network-egress costs: bytes the database server sends to clients, billed by managed Postgres providers as data transfer. Use before adding or changing any query, poll, scheduler, worker, progress write, ORM load or JSON document column, especially when per-item state lives on a parent row or the database is called once per item in a loop. Also use when a transfer or bandwidth bill jumps, when a usage console shows gigabytes an hour, or when someone says egress, data transfer, wide row, or large JSON column. Skip it for index or seq-scan work that returns almost no rows (that is compute).
---

# Database egress

Egress is the bytes the database server sends to clients over the network. It is not compute, not buffer-cache hits, and not ingress (data sent to the database). Managed Postgres providers typically meter it per project or per month, include an allowance, and bill the excess per GB. The exact plan terms vary, so read them from the provider, never from memory.

The cost pattern is always the same: a column that is wide (tens of KB to MB) or that grows with the job gets selected or rewritten whole, inside something that repeats (a per-item loop, a poll, a schedule, a page click). Size multiplied by repeat count is the bill. Example numbers only (decimal units). Case A: one 80 KB document read 60 times a minute in total, shared by all 50 items. That is 80 KB × 60 = 4.8 MB a minute, about 288 MB an hour. Case B: each of the 50 items reads its own 80 KB document 60 times a minute. That is 50 × 4.8 MB = 240 MB a minute, about 14.4 GB an hour, per poller. Which case applies is a question for the measurement, not an assumption. Neither figure counts a second poller or a restart loop, which multiply it.

## Before you write the feature

Run this checklist before adding or changing any statement, poll, worker, ORM load or JSON column. Details and code are in `references/patterns.md`.

1. Name the wide columns the statement can see (JSON, JSONB, text, bytea, anything that grows with items or crawled text). A whole-object ORM load or `SELECT *` sees all of them.
2. A per-item statement returns one item: its id, the idempotency or generation fields it needs, and that item. It does not return the parent document, and its `UPDATE` has no `RETURNING` of the document.
3. Change one key on the server (`col || jsonb_build_object(...)`). Do not read the document, edit it in application code, and write it back.
4. Do not read a column back to confirm a write. Mark the in-memory copy stale instead.
5. Polls and schedules select counters or small status columns, never the ledger.
6. Check every sibling caller of the same row (poll, scheduler, tick, worker restart, retry path), not only the one you are editing.
7. Add any new wide column to the written list of wide columns in the same change that adds it.
8. Add a test that asserts on the compiled SQL text (`references/proof-tests.md`).

## When NOT to use this skill

- A statement that does an index or sequential scan but returns almost no rows is compute and I/O, not egress. Indexing it will not change a transfer bill. Confirm with the triage step below before dismissing a spike either way.
- Slow queries, lock contention, connection limits and storage growth are separate problems.
- A bill for ingress, storage, or compute hours. Egress is only server-to-client bytes.

## Troubleshooting a spike

Follow `references/incident-playbook.md` in order. Short version:

1. Confirm it is transfer. Compare the transfer metric with compute and with scan statistics. Many rows scanned and few returned means compute.
2. Rank statements by rows returned times row width. `pg_stat_statements` records calls and rows but not bytes, so estimate width separately.
3. Find the wide columns by measured size, not by guessing.
4. Map each top statement to the loop or poller that issues it.
5. Fix the shared root cause, then the sibling callers.
6. Prove it with the call counts and the next full hour of the transfer metric.

Do not run `pg_stat_statements_reset()` to "clean up". It deletes the before-and-after evidence and does not reduce a bill. Judge a fix on the next full clock hour after the old code is gone, not on a partial hour.

## Measuring without changing anything

To quantify a bill, take a baseline reading with a timestamp, take a second reading later, and compute a daily rate and a projected exhaustion date. The method, formulas and honest limits are in `references/measurement.md`. Measurement is read-only: never change settings or data while measuring, never enter credentials, and stop and report if a sign-in screen appears.

## Rules and why

- Measure column sizes before deciding what is "wide". Intuition misses columns that grow slowly into megabytes.
- Fix the shared cause. A single patched caller leaves the siblings reading the same document, and the next feature reads it again under a new key.
- Merge on the server, because a client round trip moves the whole document twice (once out, once in) and can overwrite a concurrent writer with a stale copy.
- Keep a written list of wide columns next to the schema or in the repository docs. It is the cheapest control there is: the next author checks it before writing a query.
- Be honest about evidence. One day is a short window, consoles often show only month-to-date totals, and a projection is an estimate. State both.
- Do not widen the scope of a fix. Leave low-volume readers alone unless a measurement shows they are the hour's transfer.

## References

- `references/patterns.md`: read when designing or reviewing any query, ORM load, JSON write, poll or schedule. It holds the avoid-it patterns with SQL and ORM examples, and rolling-deploy safety.
- `references/incident-playbook.md`: read when a transfer metric or bill has already spiked and you need step-by-step triage queries and a fix order.
- `references/measurement.md`: read when you must report numbers, such as a daily rate, a comparison with the month-to-date average, or the date an included allowance runs out.
- `references/proof-tests.md`: read when writing the test that proves a statement no longer touches wide columns.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
