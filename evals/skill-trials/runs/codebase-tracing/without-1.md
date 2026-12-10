# Is `legacy_export_csv` safe to delete?

No, not on the grep alone. I would not delete it today.

Your colleague's grep is a reasonable first step, but it only finds literal calls written as `legacy_export_csv(`. The snippets you shared show that the nightly report reaches exporters indirectly. `reports/jobs.py:55-61` does `getattr(exporters, job.handler_name)` and then calls the result with `job.params`. The function to run is named by a string in the `scheduled_jobs` table, so the source code never contains `legacy_export_csv(` for that path. If any row has `handler_name = 'legacy_export_csv'`, the grep would miss it entirely.

The grep also misses other ways a name can be used:

- The name as a bare string, such as `"legacy_export_csv"` in YAML, SQL, JSON, config, or a dispatch table.
- The function passed as a value, for example `handler = legacy_export_csv` with no parentheses.
- Imports from other places, such as `from reports.exporters import legacy_export_csv` in a CLI script, another service, or a notebook.
- Non-Python files, which the `--include='*.py'` filter skips.
- `getattr` or `importlib` lookups elsewhere in the repo.

The feature flag adds a second concern. `config/feature_flags.yaml:8` sets `new_exporter: false`, and `reports/jobs.py:48` swaps to a different exporter module only when the flag is on. So with the flag off, which is what the repo shows, dispatch most likely goes to `reports/exporters.py`, the module that holds `legacy_export_csv`. The repo value may not match production, so this needs checking. I am inferring the flag-off path from your description; I have not seen that branch.

## What I would check before deciding

1. **Production job rows.** The `scheduled_jobs` rows exist only in production. Run a read-only query for the distinct `handler_name` values, and for any rows that name `legacy_export_csv`. Confirm which jobs are enabled and when they last ran. Check access and data-handling rules first, and avoid copying row contents that contain personal or sensitive data.
2. **Production flag value.** Confirm the live value of `new_exporter`, including any environment-specific override, not only the value in the repo.
3. **Run history.** If the scheduler or job runner logs executions, check whether `legacy_export_csv` has run in the last few weeks, or ever.
4. **Broad search.** Search the whole repo without the `*.py` filter and without the trailing `(`, for example `grep -rn 'legacy_export_csv' .` and also for `handler_name` and `getattr(exporters`. Include other repos or services that import `reports`.
5. **Error handling.** Check how `run_job` handles an exception from a missing or renamed handler. A deleted function would fail at runtime, not at import, so the failure might be swallowed or might fail only at night.
6. **Git history.** Use `git log -S 'legacy_export_csv'` to see when it was last changed and whether it was ever used as a fallback.
7. **Owner.** Ask whoever owns the `scheduled_jobs` table or the nightly report whether any active job still uses this handler.

If all of these come back clean, deletion is reasonable. A safer route is to first make the function log a warning or raise a clearly named error when called, deploy it, and watch for a full nightly cycle. Only then remove it. Git keeps the old code, so a revert is possible, but only if someone notices the nightly job has broken.

## Draft wiki note: how the nightly report is produced

> **Nightly report pipeline**
>
> 1. **Entry point.** `reports/nightly.py` loads the rows of the `scheduled_jobs` table and calls `run_job(job)` for each one (around line 30).
> 2. **Job dispatch.** `run_job` in `reports/jobs.py` chooses an exporter module. If the `new_exporter` flag in `config/feature_flags.yaml` is on, it uses the alternate exporter module (around line 48). Otherwise it uses `reports/exporters.py`.
> 3. **Handler lookup.** `run_job` looks up `job.handler_name` on the chosen module with `getattr`, then calls the handler with `job.params` (around lines 55 to 61). Each job row therefore names the exporter function it runs, so the set of exporters that run nightly is defined by the database, not by the code.
> 4. **Where the job list lives.** The `scheduled_jobs` rows exist only in production. There is no seed or fixture file, so the code alone does not show which exporters run. To check, query the table (read-only) or ask the owner.
> 5. **Feature flag.** The `new_exporter` flag is set to `false` in the repo's `config/feature_flags.yaml`. Confirm the production value before relying on it.
>
> **Caveat.** This note was written from a quick reading of the snippets above, not a full review of the code. Verify the line numbers and the flag-off branch before publishing.

Note that the function in step 3 is looked up by name at run time. Renaming or deleting an exporter without checking `scheduled_jobs` can break the nightly run without any compile-time warning.
