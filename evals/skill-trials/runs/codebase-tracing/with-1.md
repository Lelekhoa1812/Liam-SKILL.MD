# Deleting `legacy_export_csv`, and a wiki note for the nightly report

## Short answer

Not safe to delete today. The grep shows that no line in the `.py` files calls `legacy_export_csv(` directly. It does not show that nothing reaches the function. The nightly report looks up handlers by name from a database table, and the function's own module is switched by a feature flag, so both of those paths could reach it without a direct call. Nothing has been run yet, and I have not opened the files myself. The claims below come from your quick look, and I have marked them as such.

## Why the grep does not settle it

- **String dispatch.** `reports/jobs.py:55-61` does `getattr(exporters, job.handler_name)` and calls `handler(job.params)`. The function is reached by its name stored in `scheduled_jobs`, not by a call the grep can find. If any row has `handler_name` set to `legacy_export_csv`, the function is live, and the grep would never show it. [inferred] until someone reads that table.
- **Data you cannot see.** The `scheduled_jobs` rows exist only in production. There is no seed or fixture, so the code alone cannot tell us which handlers run each night. This is an [open] edge: the answer lives in production data.
- **Flag-dependent module.** `reports/jobs.py:48` switches to a different exporter module when `new_exporter` is on, and `config/feature_flags.yaml:8` sets it to `false` in the file. We do not know the value production runs. It matters for two reasons. First, `getattr(exporters, ...)` at line 55 may resolve against a different module depending on the flag, so `reports/exporters.py:212` may only be reachable when the flag is off. Second, the file default may not be what production runs. [open] until the effective flag value is known.
- **The grep itself was narrow.** `--include='*.py'` skips YAML, JSON, SQL, templates and docs. A handler name in the job config or a seed would not match. A reference without an opening parenthesis (an import, a dict entry, `handler = legacy_export_csv`) would not match either. The only hit being the definition is consistent with a dead function, but it is not proof of one.
- **Other consumers.** Other repositories, scripts run by hand, and workers still on an older release are not covered by this repository's grep.

## What I would check before deciding

Each check below is cheap, and I have marked which ones need your yes.

1. **Search the bare name everywhere.** Run `git grep -n legacy_export_csv` (no parenthesis, all file types) from the repository root, and check other repositories that depend on `reports/`. Record the search in the decision: "no direct callers found with `git grep -n legacy_export_csv` across all file types; dispatch by name in `reports/jobs.py:55` not ruled out."
2. **Read the `exporters` module in both branches.** Open `reports/jobs.py:40-61` and see which module `exporters` is bound to when the flag is on and off. Check whether `legacy_export_csv` exists in the module used when the flag is on, and whether `reports/exporters.py` has an `__all__` or a registry dict that exposes it.
3. **Check the handler names in use.** Run a read-only query such as `SELECT DISTINCT handler_name FROM scheduled_jobs` against production, and compare with the names in `reports/exporters.py`. This reads production data, so it needs your yes, or you run it yourself. Reason: the table decides the question and no file in the repository can answer it.
4. **Check the effective flag value.** Ask whoever owns the deployment what `new_exporter` is set to in production, and whether it has changed recently. This needs your yes to query a shared environment.
5. **Observe before deleting, if step 3 cannot be run.** Add a log line or counter on the path into `legacy_export_csv`, deploy it to production (this needs your yes), and wait a full business cycle, including any month-end or other rare jobs. Delete only if the counter stays at zero. Remove the probe in the same change.

**Decision rule.** Delete if (a) the bare-name search finds nothing outside the definition, (b) no `scheduled_jobs` row names it, and (c) the flag value in production means the function is not reached. If any of the three is unknown, do not delete. Mark the deletion as blocked on the unknown and say which check would settle it.

## Draft wiki note: how the nightly report is produced

Revision: as at the time of writing. Marks: every fact below was reported in the quick look and has not been re-read in code, so each is `[inferred]` until someone checks the anchor. Run `anchor_check.py` against the pinned revision before this goes on the wiki.

**Entry point.** The nightly run starts in `reports/nightly.py`. [inferred] The trigger that starts it each night (cron file, scheduler table or platform schedule) was not seen. [open] Find it in the deploy or CI configuration.

**Loading jobs.** `reports/nightly.py:30` loads one row per job from the `scheduled_jobs` table and calls `run_job(job)` for each. [inferred] Production holds the rows; there is no seed file for them in the repository.

**Running a job.** `reports/jobs.py:55-61` resolves the job's `handler_name` with `getattr` on the exporters module, then calls the handler with `job.params`. [inferred] The handler names are whatever the table holds, so the set of exporters that run each night is not visible in code. [open] Which handlers the production table names.

**Choosing the exporter module.** `reports/jobs.py:48` picks a different exporter module when the `new_exporter` flag is on. The flag defaults to `false` in `config/feature_flags.yaml:8`. [inferred] Production may not use that default. [open] The production value of `new_exporter`.

**Where the output goes.** [open] The destination of each report (file, warehouse, email) was not traced.

**Failure.** [open] What happens when a handler raises, and whether a failed job is retried or skipped, was not traced. Check `reports/nightly.py` and `reports/jobs.py` around the call sites.

**Open questions for the team.** Which handlers run in production each night; the production value of `new_exporter`; what triggers the run; where the output goes; and whether `legacy_export_csv` is still in use.

## Summary

Do not delete `legacy_export_csv` today. The grep is one piece of evidence, and the two dynamic edges (name-based dispatch from `scheduled_jobs`, and the flag-selected module) can each reach the function without a direct call. Two checks settle most of it: the handler names in production, and the production flag value. The wiki note above is a draft with every claim marked as unverified until the anchors are checked against the code.
