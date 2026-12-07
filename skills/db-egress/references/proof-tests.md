# Proof tests: assert on the compiled SQL

Contents

1. What counts as proof
2. Compile the statement against the dialect
3. Example: no wide columns in a per-item statement
4. Example: one-key merge is present
5. Plain SQL regression checks
6. What does not count

## 1. What counts as proof

A fix that removes wide columns from a statement is only durable if a test fails when someone puts them back. The reliable way is to build the statement, compile it against the real database dialect, and assert on the SQL text.

Why compile against the dialect: the `||` and `jsonb_build_object` forms are dialect-specific, and the generic compile can render different SQL than what reaches the server.

## 2. Compile the statement against the dialect

In SQLAlchemy-style Python, build the statement without a session and without a connection, then compile it:

```python
from sqlalchemy.dialects import postgresql

def sql_text(stmt) -> str:
    compiled = stmt.compile(dialect=postgresql.dialect())
    return str(compiled)
```

`str(compiled)` renders bind parameters as placeholders. That is what you want: the assertions are about columns and operators, not values. Use `compile_kwargs={"literal_binds": True}` only for simple values, because some types cannot render literals.

Structure the code so the statement is built by a function that takes ids and returns a statement (for example `build_item_update(step_id, item_key)`). Tests call that function; the production code calls the same function. A test that re-implements the statement proves nothing.

## 3. Example: no wide columns in a per-item statement

```python
WIDE_COLUMNS = ("input_json", "output_json", "progress_json")

def test_item_read_names_no_wide_columns():
    sql = sql_text(build_item_read(step_id=1, item_key="a"))

    assert "FROM step_runs" in sql
    for column in WIDE_COLUMNS:
        # the one-key extraction is allowed; the whole column is not
        assert f"step_runs.{column} " not in sql.replace("->", " -> ")
    assert "step_runs.progress_json ->" in sql
```

If the statement selects a key out of a document (`progress_json -> 'items' -> :k`), the column name still appears, so assert on the shape: the column appears only as the left operand of `->` or `->>`, never bare in the select list. Adjust the string matching to what your SQL renders, and print `sql` once while writing the test so the assertion matches reality.

For `SELECT` statements built from an entity, also assert on the select list of columns, not just the text, if your ORM offers it:

```python
stmt = build_item_read(step_id=1, item_key="a")
selected = [c.name for c in stmt.selected_columns]
assert not set(selected) & set(WIDE_COLUMNS)
```

## 4. Example: one-key merge is present

```python
def test_item_update_merges_one_key_on_the_server():
    sql = sql_text(build_item_update(step_id=1, item_key="a"))

    assert "||" in sql                      # server-side concatenation
    assert "jsonb_build_object" in sql      # builds the one-key object
    assert "RETURNING" not in sql           # no document returned
    assert "SELECT step_runs.progress_json" not in sql
```

Add one assertion per behaviour the fix depends on: a recount that uses a small field instead of the document, a row lock that selects only the id, a `COALESCE` for a NULL column.

## 5. Plain SQL regression checks

When there is no ORM, keep the statements as named constants and test the strings:

```python
MERGE_ITEM_SQL = """
UPDATE step_runs
SET progress_json = COALESCE(progress_json, '{}'::jsonb)
      || jsonb_build_object('items',
           COALESCE(progress_json -> 'items', '{}'::jsonb)
             || jsonb_build_object(:item_key, CAST(:item AS jsonb)))
WHERE id = :step_id
"""

def test_merge_statement_shape():
    assert "||" in MERGE_ITEM_SQL
    assert "RETURNING" not in MERGE_ITEM_SQL
    assert "SELECT progress_json" not in MERGE_ITEM_SQL
```

Optionally add one integration test against a disposable database: run the merge on a large document, and assert the result row count and the stored value. Use `EXPLAIN` only to confirm the plan; transfer is a property of the select list, not the plan.

Keep a short test that fails when a new column from the written list of wide columns appears in a statement marked "per item" or "poll". That ties the list to the code.

## 6. What does not count

- A test that loads the ORM object, edits an attribute and saves it. It passes whether or not the statement ships the document.
- A test that checks only the returned Python value. The values can be right while the statement is wasteful.
- Asserting on a mock of the session. The compiled text is what the server receives.
- A one-off manual look at the console. Without a test, the next change brings the wide columns back.
