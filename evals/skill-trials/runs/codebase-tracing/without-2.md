# Response: deleting `legacy_export_csv` and the nightly report note

## Is it safe to delete?

Not yet. The grep result is weaker evidence than it looks, so I would not confirm dead code on that basis.

The grep pattern `legacy_export_csv(` only finds direct calls written as that exact text in `.py` files. It cannot see the path the nightly job uses. Based on what you have described:

- `reports/jobs.py:55-61` resolves the exporter by name with `getattr(exporters, job.handler_name)` and then calls `handler(job.params)`. The function is therefore referenced as a string, which is stored in the `handler_name` column of `scheduled_jobs`. A grep for `legacy_export_csv(` will never match that string.
- The `scheduled_jobs` rows exist only in production. Nothing in the repository shows whether any row has `handler_name` set to `legacy_export_csv`. The grep result tells you nothing about that data.
- `reports/jobs.py:48` swaps to a different exporter module when `config/feature_flags.yaml:8` has `new_exporter` on. Right now the flag is `false`, so the code path that uses `exporters` is active. But if the flag is flipped, or the other module has its own equivalent, the function may be unused in one mode and live in the other. Dead in the current config is not the same as dead.
- Nobody has run this code, so there is no runtime evidence either way.

Deleting it could cause a nightly job to fail at `getattr` with an `AttributeError`, which would only show up at the next scheduled run.

## What I would check before deciding

1. **Search for the name as a string, not only as a call.** Run a repository-wide search (no `--include` filter, so config, YAML, JSON, SQL, Markdown and fixtures are covered) for `legacy_export_csv` with no parenthesis. Check any hits in `reports/`, `config/`, migrations, seeds and docs.
2. **Check the production data.** Ask someone with production read access to run a query like `SELECT DISTINCT handler_name FROM scheduled_jobs;` and confirm whether `legacy_export_csv` appears, and if so, whether any rows are enabled or scheduled. This is the most important check, because the database is the only place the live handler names are recorded. Read-only access is enough. Do not run it against production without the owner's agreement.
3. **Check the other exporter module.** Find the module that `reports/jobs.py:48` switches to when `new_exporter` is on. See whether it defines, imports or re-exports `legacy_export_csv`, and whether any `handler_name` values point at it.
4. **Check the flag history.** Look at the git history of `config/feature_flags.yaml` and confirm whether `new_exporter` has ever been true in production, and whether it is planned to change.
5. **Check the call sites and tests.** Confirm that no tests, scripts, dashboards or cron entries import or call the function. Also check whether anything imports `exporters` with `*` or uses `dir()`/reflection that could find it.
6. **Check the history of the job table.** If the production table records history, check whether the function was used recently, not just whether it is referenced now.
7. **Ask the colleague who owns the scheduled jobs.** They can say whether any job still uses the legacy handler.

If all of these come back clean (no string references, no production rows using `legacy_export_csv`, no flag path that needs it), it is reasonable to delete it. A safer route is to remove it in two steps: first make the function log a warning or raise a clear error if it is called and wait one full nightly cycle, then delete it. That gives a fast signal if something still depends on it.

## Draft wiki note: how the nightly report is produced

> **Nightly report generation**
>
> The nightly report is driven by the `scheduled_jobs` table in the production database, not by a file in the repository.
>
> 1. `reports/nightly.py` loads the rows from `scheduled_jobs` and calls `run_job(job)` for each one (line 30).
> 2. `run_job` in `reports/jobs.py` (around lines 55 to 61) looks up the exporter with `getattr(exporters, job.handler_name)`, then calls it with `job.params`. The `handler_name` value on each row decides which exporter runs.
> 3. Before the lookup, `reports/jobs.py` (around line 48) checks the `new_exporter` flag in `config/feature_flags.yaml`. When the flag is on, the lookup uses a different exporter module instead. The flag is currently `false`.
>
> To see what runs in production, check the `handler_name` values in `scheduled_jobs`. Those values are not stored in the repository, so the code alone does not show the full set of nightly jobs.
>
> Open items: confirm the full list of `handler_name` values in production, and confirm which exporter module each one uses when `new_exporter` is on.
>
> Last checked: code read only. The job flow has not been run.

Note for the wiki: the line numbers come from a quick look and should be checked against the current code before publishing.
