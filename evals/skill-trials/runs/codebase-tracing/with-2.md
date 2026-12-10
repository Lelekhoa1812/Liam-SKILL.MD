# Whether `legacy_export_csv` is safe to delete, and how the nightly report is produced

Revision: not recorded. This trial allows no commands, so `git rev-parse --short HEAD` has not been run. Every anchor below stays unpinned until someone records the revision. The anchors come from your quick look; I have not reopened those files, so each one needs a read before it goes in the wiki.

## Answer

No, it is not safe to delete today. The grep shows that no source line contains the call form `legacy_export_csv(`. It does not show that nothing reaches the function. The nightly job calls exporters by a name read from a database row, and that row is not visible in the repository. Which handler names exist in production decides the question, and that is the first thing to check.

## Why the grep does not settle it

- [inferred] `reports/jobs.py:55-61` resolves the handler with `getattr(exporters, job.handler_name)`, so the function that runs is chosen by a string. A text search for `legacy_export_csv(` would miss a row whose `handler_name` is `legacy_export_csv`, because the name never appears next to a parenthesis in source. Confirm by reading `reports/jobs.py:55-61` at the pinned revision.
- [open] The distinct `handler_name` values in `scheduled_jobs`. The rows exist only in production and there is no fixture or seed file, so no search of the repository can rule the function in or out.
- [inferred] `--include='*.py'` skips YAML, JSON, SQL and template files. A name could appear in a config or a job definition and the grep would never see it.
- [inferred] `reports/jobs.py:48` switches to another exporter module when `new_exporter` is on, and `config/feature_flags.yaml:8` sets it to `false`. If `legacy_export_csv` sits in the module used when the flag is off, it may run every night. The file default is not necessarily what production runs, because each environment may override the flag.

## Checks before deciding

1. Search the bare name in every file type, from the repository root: `git grep -n 'legacy_export_csv'` and `git grep -n 'legacy_export'` to catch variants, and `git log -S 'legacy_export_csv' --oneline` to see its history. Record each search in the ticket, since an absence claim is only as good as the search behind it.
2. Read `reports/jobs.py:40-61` in full. Confirm which module `exporters` is bound to on each flag branch, and whether the legacy path is the one taken when the flag is off.
3. Read `reports/exporters.py` for dynamic registration: a `__getattr__` hook, a handler map, a decorator registry or aliases. Any of these would mean a name in the module is reachable without a direct call.
4. Ask for the distinct handler names in production, using a read-only query such as `SELECT DISTINCT handler_name FROM scheduled_jobs;`. This reads production data, so it needs your yes, and someone with database access should run it. If `legacy_export_csv`, or any name that resolves to it, appears, the function is live.
5. Check the value of `new_exporter` in each deployed environment, not only in the file. Reading a shared environment's configuration needs your yes.
6. Search other repositories, cron files, CLI entry points and deploy config for `reports.exporters` and for the function name. A consumer outside this repository would not show up here.
7. If the checks still leave doubt, observe before deleting. Add a counter or log line inside the function, ship it, and wait a full business cycle that includes month-end, since rare jobs run then. Shipping a probe to production needs your yes. Delete only if the counter stays at zero for the whole window.

Until steps 1 to 4 are done, the right move is to leave the function in place, or at most mark it deprecated and add a warning log, which is reversible. The colleague should not remove it today.

## Edges that break static reading

| Edge | Kind | Evidence | Mark | What it means for deletion |
| --- | --- | --- | --- | --- |
| `reports/jobs.py:55-61` looks up the handler by name | string dispatch | the `getattr` call, to be read | inferred | the name can come from data, so text search misses it |
| `scheduled_jobs.handler_name` | data that picks the handler | production only | open | decides whether the function is called |
| `reports/jobs.py:48` and `config/feature_flags.yaml:8` | feature flag | the flag file default | inferred | the branch taken depends on the environment |
| other repositories, cron and deploy config | external callers | not searched | open | not ruled out |

## Wiki note draft: how the nightly report is produced

Revision: `<record with git rev-parse --short HEAD before publishing>`
Entry: `reports/nightly.py`, run on a nightly schedule (trigger not confirmed).

- [inferred] `reports/nightly.py:30` calls `run_job(job)` for each row loaded from the `scheduled_jobs` table. Read the lines at the revision before publishing.
- [inferred] `reports/jobs.py:55-61` resolves the exporter with `getattr(exporters, job.handler_name)` and calls it with `job.params`. The handler and its parameters come from each row, so what runs is decided by data, not by code.
- [inferred] `config/feature_flags.yaml:8` sets `new_exporter: false`. `reports/jobs.py:48` switches to a different exporter module when the flag is on. Which module each environment uses is open.
- [open] Which jobs run each night, and their handler names. The rows exist only in production; ask the team that owns the database.
- [open] What starts `reports/nightly.py`: cron, a scheduler table or the platform. The deploy config is not in what I read.

Before this goes on the wiki, run the anchor checker from the repository root: `python3 <skill-dir>/scripts/anchor_check.py <notes-file> --root .`. It has not been run here. The wiki page should keep the open items visible, so readers do not take the handler list for a complete one.
