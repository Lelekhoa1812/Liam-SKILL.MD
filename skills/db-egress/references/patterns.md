# Avoid-it patterns for database egress

Contents

1. Name the wide columns a statement can see
2. Per-item loops return one item
3. Change one key on the server
4. Do not read a column back to confirm a write
5. ORM whole-object loads and deferred columns
6. Polls and schedules select counters, not ledgers
7. Keep a written list of wide columns
8. Fix the sibling callers, not one caller
9. `jsonb_set` and missing intermediate keys
10. Rolling-deploy safety

All table and column names below are illustrative. Sizes are examples, not measurements.

## 1. Name the wide columns a statement can see

A statement "sees" a column when it selects it, when `SELECT *` or a whole-entity ORM load includes it, or when a `RETURNING` clause returns it. Before merging a change, write down the wide columns each new or changed statement can see. If the answer is "I did not check", assume it sees all of them.

Why: the database sends every selected column to the client in full, even if the code ignores it. Nothing in the driver or the ORM trims it.

Signs of a wide column: JSON or JSONB documents that hold per-item state, text that holds crawled pages or generated output, bytea blobs, and any column that grows with the number of items in a job. Measure, do not guess (see `incident-playbook.md`, step 3).

## 2. Per-item loops return one item

A statement that runs once per item (record, person, company, message) returns what that item needs: its id, the idempotency or generation fields used to skip duplicates, and the item itself. It does not return the parent document that contains all items.

Avoid:

```sql
-- runs once per item; returns the whole document each time
SELECT id, progress_json FROM step_runs WHERE id = :step_id;
```

Prefer:

```sql
-- returns only the one item's entry and the small fields needed
SELECT id, generation, progress_json -> 'items' -> :item_key AS item
FROM step_runs
WHERE id = :step_id;
```

The same applies to `UPDATE ... RETURNING`. Return the one value you need, or nothing.

Why: N items times the document size is quadratic when the document grows with N. The one-item form is constant per call.

## 3. Change one key on the server

Do not load a document, edit it in application code and write it back. Send the one change and let the server merge it.

Avoid (read-edit-write, moves the document out and back in):

```python
row = session.get(StepRun, step_id)
doc = dict(row.progress_json)
doc["items"][item_key] = result
row.progress_json = doc
session.commit()
```

Prefer a single statement that merges at a top-level key that already exists:

```sql
UPDATE step_runs
SET progress_json = COALESCE(progress_json, '{}'::jsonb)
      || jsonb_build_object(
           'items',
           COALESCE(progress_json -> 'items', '{}'::jsonb)
             || jsonb_build_object(:item_key, CAST(:item AS jsonb))
         )
WHERE id = :step_id;
```

Notes on documented behaviour:

- `jsonb || jsonb` concatenates objects at the top level. If both sides have the same key, the right-hand value replaces the left-hand one as a whole (it is not a deep merge). That is why the example rebuilds the `items` object itself and merges inside it.
- `jsonb_build_object` builds a new object from key and value pairs.
- A NULL column makes `col || x` NULL, so wrap the column in `COALESCE(col, '{}'::jsonb)`.
- The server still rewrites the changed value when it stores the row. A server-side merge removes network transfer, not write cost. If write volume is the problem, the document is too large to keep as one value; that is a schema question.

Serialise concurrent writers with a narrow row lock (`SELECT id FROM step_runs WHERE id = :step_id FOR UPDATE`), which returns no wide column, when the merge needs a read-then-decide step.

## 4. Do not read a column back to confirm a write

Avoid `SELECT progress_json ...` after the `UPDATE` to check it worked, and avoid ORM `refresh()` of a wide attribute for the same reason. The `UPDATE` reports how many rows it matched; check that count.

If an in-memory object already holds the column, mark that attribute stale on the object that holds it (in SQLAlchemy, `session.expire(obj, ["progress_json"])`) so a later flush does not write an old copy over what the server-side merge just stored. Expiring marks the attribute for reload; the reload happens only if some code touches it later, so make sure nothing does in a loop.

Why: a confirmation read costs the full document, and a stale in-memory copy flushed later silently undoes the server-side change.

## 5. ORM whole-object loads and deferred columns

`session.get(Model, id)`, `select(Model)` and `query(Model)` select every column that is not deferred. Deferred columns (SQLAlchemy `defer()`, `deferred()`, `load_only()`) are not fetched up front, but they are fetched by a separate statement the first time code touches the attribute. A deferred column that later code reads inside a loop is a wide read with extra round trips.

Rules:

- For per-item and polling paths, select the specific columns or use `load_only(...)`, and run a column-only statement for updates.
- After deferring a column, search the codebase for every access to that attribute (including serialisers, `__repr__`, logging, `to_dict`, and validation hooks). One touch reintroduces the read.
- Relationship loads count. Loading a parent can load children whose rows carry wide columns. Defer or avoid them on hot paths.
- Check the SQL that the ORM actually emits, not the Python you wrote. Turn on statement logging in a test or use `str(stmt.compile(dialect=...))`.

## 6. Polls and schedules select counters, not ledgers

A poll that runs every second or two, and a scheduler that runs per finished node, multiply any wide column by a very large count. They should select the counters and flags they need (a count, a status, a timestamp, a small summary key), not the document that holds the ledger.

Ways to keep a poll narrow:

- Select a single key: `progress_json -> 'summary'`.
- Select the document minus the ledger key: `progress_json - 'ledger'` (the `-` operator removes a key). Note this still computes the rest on the server and sends whatever remains, so confirm what remains is small.
- Store counters in their own small columns or a small side table that the writer updates in the same transaction.

If a counter is missing and the code falls back to reading the whole document to recompute it, that fallback becomes the hot path the moment the counter is dropped. Keep the counters populated.

## 7. Keep a written list of wide columns

Keep a short list in the repository (next to the schema, or in the agent instructions file) with, for each wide column: table, column, typical and maximum size from a measurement, who writes it and how often, who reads it and by what path (by primary key, in a loop, in a listing). Add a column to the list in the same change that adds the column. Review the list when a new reader is added.

Why: authors cannot avoid a column they do not know is wide, and the next feature will otherwise read the same row again under a new key.

Mark exceptions explicitly. A column written once per job and read once by primary key is fine; write that down so nobody "fixes" it.

## 8. Fix the sibling callers, not one caller

When a wide row causes a spike, search for every code path that touches it: pollers, schedulers, ticks, workers, restart and recovery code, admin and export endpoints, listing endpoints. Fixing the top statement often moves the cost to the next one, because the next one reads the same document.

A typical history: a first fix stops two wide columns being selected, but a third column keeps being selected; later, per-item state is moved into that third column, and every remaining reader ships the new, larger document. Search by column name (`grep -rn progress_json`) and by model name, not only by the function in the stack trace.

## 9. `jsonb_set` and missing intermediate keys

`jsonb_set(target, path, new_value [, create_if_missing])` creates a missing key only at the last element of the path. The PostgreSQL documentation states that all but the last element of the path must exist; if an intermediate key is absent, the document is returned unchanged, so the write does nothing and gives no error. A NULL target returns NULL.

So when the structure may not exist yet, do not rely on `jsonb_set` with a deep path. Merge with top-level `||` at a key that already exists (as in section 3), and create the first level explicitly with `COALESCE`.

Verify on your own server version with a throwaway `SELECT` before relying on the shape:

```sql
SELECT jsonb_set('{}'::jsonb, '{a,b}', '1'::jsonb);   -- expect {} : 'a' is missing
SELECT '{"a": {}}'::jsonb || jsonb_build_object('a', '{"b": 1}'::jsonb);  -- {"a": {"b": 1}}
```

## 10. Rolling-deploy safety

During a rolling deploy, old and new code run against the same rows. A change of storage shape can lose data if old code writes the whole document back.

- Make readers tolerant first: deploy code that reads both the old and the new shape, then switch writers.
- Keep old and new writers taking the same row lock (the same narrow `SELECT ... FOR UPDATE` on the same row) so their writes serialise instead of interleaving.
- Do not introduce a "generation" or shape marker that old code ignores unless the new code replaces, rather than merges into, a shape it does not recognise. When the new generation sees an old-generation document, define explicitly whether it replaces the document with only the key being written or migrates it, and test both.
- Do not drop the fallback reads in the same release that stops writing the old shape.
- After the old code is gone, watch the statement call counts (`incident-playbook.md`, step 6): the whole-document statement's count must stop rising and the narrow statement's count must climb.

A restarted worker that resumes by walking already-finished items from the start reads one item each. That is a small, bounded blip and not a failed fix. Judge it by size, not by its existence.
