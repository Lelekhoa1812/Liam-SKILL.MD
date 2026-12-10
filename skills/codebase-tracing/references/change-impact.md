# Estimating the impact of a change

Read this when the user asks what a change would break, whether something is safe to delete or rename, or before changing a function, field, endpoint, message or config key that other code depends on.

An impact estimate answers one question: if this changes, what else behaves differently, and how do we know? The answer is a short table of edges with evidence, not a list of every file that mentions the name.

## Steps

1. **Name the change precisely.** "Rename `customer_tier` on `Account` to `plan_tier`", not "refactor accounts". Different changes have different reach: a rename breaks every reader, a new optional field breaks almost nothing.
2. **Walk the edges in both directions.**
   - Who calls it: direct callers from find-references or `git grep -n`, plus the dynamic edges in [dynamic-edges.md](dynamic-edges.md) (string dispatch, injection, registries, templates that render the field by name).
   - What it writes: tables and columns, files, caches, queues and events, external APIs. Then who reads each of those, including other services, reports, analytics exports and backups.
   - What contract it is part of: a public or internal API, an event or message schema, a CLI flag, a config key, a stored format, a generated client.
   - Who consumes the contract and at which version: other repositories, released mobile or desktop apps, workers still running the previous release, customers' integrations.
3. **Grade each edge** read, run or inferred, as in the notes format. An edge you could not check is listed as unverified, not dropped.
4. **Stop when the decision is supported.** Follow a branch further only if the answer could change the decision (ship, guard, stage, or do not do it).

## The table

| Edge | Kind | Evidence | Mark | If it breaks |
| --- | --- | --- | --- | --- |
| `billing/invoice.py:88` reads `customer_tier` | caller | `git grep -n customer_tier` | read | invoices price at the default tier |
| `templates/account.html:14` renders `account.customer_tier` | template, by name | text search in templates | read | the field shows blank, no error |
| `accounts` table column `customer_tier` | data written | migration `0031` | read | old rows keep the old column until migrated |
| nightly export to the finance warehouse | external reader | export job config `jobs/export.yaml:7` names the column | read | warehouse load fails overnight |
| mobile app 4.x sends `customer_tier` in profile updates | deployed consumer | API logs not available | inferred | old app versions get a 400; check request logs for the field |

## Absence is not proof

A search that finds no callers shows only that the search found nothing. Before saying "unused" or "safe to delete":

- Search for the name as a string, in every file type (templates, config, SQL, YAML, JSON fixtures), not only as a call.
- Check whether the code is reached by a registry, reflection, a route table, a scheduler or a plugin system.
- Check other repositories and deployed clients that use the contract.
- When the answer still depends on data or traffic you cannot see, observe before deleting: add a log line or counter on the path, ship it, and wait one full business cycle (including month-end or other rare jobs). Deploying that probe to production needs the user's yes. Delete only when the observation stays at zero.

Record the search in the claim: "no callers found with `git grep -n legacy_export` across all files; dispatch by name in `jobs.py:55` not ruled out".

## After the change

Compare the diff with the estimate. List anything the diff touched that the estimate missed, and anything the estimate predicted that the diff never touched. In the pull request description, list each consumer nobody could check, labelled unverified, so the reviewer knows what is still a risk. An estimate that was never compared with the result teaches nothing about the next one.
