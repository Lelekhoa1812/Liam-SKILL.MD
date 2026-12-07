# Incident playbook: a database egress spike

Contents

1. Confirm it is transfer, not compute
2. Find the top statements
3. Find the wide columns by size
4. Map statements to loops
5. Fix at the shared root cause
6. Prove it
7. Things not to do

This playbook is read-only until step 5. Run the queries as a role that is allowed to read the statistics views, on the database that shows the spike. Statistics views are per database and per server, so check that you are on the right project, branch or replica.

## 1. Confirm it is transfer, not compute

Egress means bytes returned to clients. A sequential scan that touches millions of rows and returns a handful costs compute and I/O, and returns almost nothing over the network.

Check scan activity (tuples read are not tuples returned):

```sql
SELECT relname, seq_scan, seq_tup_read, idx_scan, idx_tup_fetch
FROM pg_stat_user_tables
ORDER BY seq_tup_read DESC
LIMIT 10;
```

Compare with what statements return:

```sql
SELECT queryid, calls, rows, rows::numeric / NULLIF(calls, 0) AS rows_per_call,
       left(query, 100) AS query
FROM pg_stat_statements
ORDER BY rows DESC
LIMIT 10;
```

Reading the result: a statement with a huge scan count and a `rows_per_call` near 0 or 1 is compute work. Do not index it to fix a transfer bill. A statement with modest scans but many calls that each return a wide row is the egress suspect.

Also compare the provider's transfer graph with its compute graph over the same hours. If transfer is flat and compute spikes, stop here: this is not an egress incident.

## 2. Find the top statements

`pg_stat_statements` must be installed (`CREATE EXTENSION pg_stat_statements`) and enabled on the server. Some managed setups restrict it; if the view is missing, use the provider's query-insight tool or statement logging instead.

It records `calls` and `rows` per statement shape, and execution time columns (`total_exec_time` from PostgreSQL 13; older versions use `total_time`). It does not record bytes returned. So rank by rows, then multiply by row width.

```sql
SELECT queryid, calls, rows,
       rows::numeric / NULLIF(calls, 0) AS rows_per_call,
       left(query, 160) AS query
FROM pg_stat_statements
ORDER BY calls DESC
LIMIT 20;
```

Read both orderings: by `rows` for big result sets, and by `calls` for a small wide row repeated very often. The suspects are statements that select a wide table's columns without a narrow column list, and `UPDATE ... RETURNING` on wide rows.

Record the `calls` figures with a timestamp. Counters are cumulative since the last reset, so only the difference between two readings means anything.

## 3. Find the wide columns by size

Catalogue columns that can be wide:

```sql
SELECT table_schema, table_name, column_name, data_type
FROM information_schema.columns
WHERE data_type IN ('json', 'jsonb', 'text', 'bytea')
  AND table_schema NOT IN ('pg_catalog', 'information_schema')
ORDER BY table_schema, table_name;
```

Cheap first look, from planner statistics (after `ANALYZE`, `avg_width` is the average width in bytes of the column's entries):

```sql
SELECT schemaname, tablename, attname, avg_width
FROM pg_stats
WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
ORDER BY avg_width DESC
LIMIT 20;
```

Measure the real candidates directly. `pg_column_size(col)` is the stored size (it can be smaller than what is sent, because stored values may be compressed). What crosses the network in the default text protocol is the text form, so also measure that:

```sql
SELECT avg(pg_column_size(progress_json)) AS avg_stored,
       max(pg_column_size(progress_json)) AS max_stored,
       avg(octet_length(progress_json::text)) AS avg_sent,
       max(octet_length(progress_json::text)) AS max_sent
FROM step_runs;
```

On a very large table, sample (`TABLESAMPLE SYSTEM (1)`) or restrict by a recent time range, because this scans the table. Run it off-peak on big tables.

`octet_length` is defined for text, bytea and bit values, which is why the JSON column is cast to text above.

Write the result in the written list of wide columns (`patterns.md`, section 7).

## 4. Map statements to loops

For each top statement from step 2:

1. Find the code that issues it. Search by table and column names, and for ORM code by the model name. Match the SQL text to the call site; enabling statement logging in a test run shows the exact SQL.
2. Name what repeats it: a per-item loop, a poll interval, a scheduler tick, a page click, a retry, a worker restart.
3. Estimate cost: calls per hour times typical row width from step 3. If the arithmetic roughly reproduces the metered transfer, you have the cause. If it is off by a factor of ten, keep looking.
4. List the sibling readers of the same wide columns (`patterns.md`, section 8).

## 5. Fix at the shared root cause

Apply the patterns in `patterns.md`. Order of preference:

1. Stop selecting the wide columns where the code does not need them (narrow column lists, `load_only`, no whole-entity loads).
2. Make per-item statements return one item, not the parent document.
3. Replace read-edit-write with a one-key server-side merge.
4. Remove confirmation reads.
5. Narrow polls and schedules to counters.

Fix the shared helper, query builder or base loader if one exists, so every caller benefits. Add the compiled-SQL test (`proof-tests.md`) in the same change. Update the written list of wide columns.

Leave low-volume readers alone unless a measurement shows they are meaningful. A reader that runs once per finished node and returns a document is cheap compared with one inside a per-item loop, and "fixing" it can cause worse lazy-loading elsewhere.

## 6. Prove it

Take the evidence from the database rather than from a hunch.

1. Record `calls` for the old whole-document statement and the new narrow statement, with timestamps, before and after the deploy.
2. After the last process running the old code is replaced, the old statement's `calls` must stay flat and the new statement's must climb.
3. Judge the provider's hourly transfer metric on the next full clock hour after the old code is gone (a partial hour mixes both). Compare with the baseline hour. A fix is proven by a drop of the order of the old per-hour figure, not by a small wobble.
4. Use `measurement.md` for the daily rate and projection if you must report a number.

Do not call `pg_stat_statements_reset()`. The cumulative counters are the baseline, and resetting deletes the proof of before and after. It also does not reduce the bill. If the counters look empty, check that the extension is loaded and that you are on the right database, instead of resetting.

A worker restart that resumes by walking already-finished items from the start can read one item per finished item once. That produces a small known blip (megabytes, not gigabytes). Do not mistake it for a failed fix, and do not "fix" it by reintroducing a wide read.

## 7. Things not to do

- Do not index tables whose statements return almost no rows to cut a transfer bill.
- Do not reset statistics.
- Do not declare success on a partial hour.
- Do not patch one caller and close the incident.
- Do not strip keys out of a stored document to make it smaller unless you have checked every reader of that key. Readers may depend on an envelope.
- Do not drop the fallback that recomputes a missing counter; make sure the counter is always written.
