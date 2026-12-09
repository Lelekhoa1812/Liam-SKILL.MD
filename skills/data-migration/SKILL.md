---
name: data-migration
description: "Plans and carries out migrations of stored data, schemas and the services that write them, as checkable gates: a cutover table per phase (who may write, what, what enforces it, readiness evidence, failure plan), writer fencing checked atomically at the write, a rehearsal where a paused old writer resumes and is rejected, expand-migrate-contract order, idempotent resumable backfill with a checkpoint, count and checksum verification per partition, and a rollback or forward-fix decision recorded first. Includes plan and migration-number checkers. Use when the user changes a column, table, document shape, file or event format that already holds data, backfills, moves writers to a new service or format, numbers a new migration, or plans a cutover. Never runs a production migration without the user's explicit yes. Not for in-memory refactors, query transfer costs (db-egress), engine or library upgrades (dependency-upgrade-safety), or writing up the chosen approach (decision-records)."
---

# Data migration

Stored data outlives the code that wrote it. A migration rarely fails because the SQL was wrong; it fails because a writer nobody listed kept writing the old shape, because a backfill could not be restarted halfway, or because "roll back" meant starting old code against data it cannot read. This skill turns those failure modes into gates that someone else can check, and `scripts/migration_plan_check.py` checks a plan file for them.

## When to use

- Changing the shape of data that already exists: a column type, splitting or merging tables, a document or JSON layout, a serialised payload, an event or message schema, a file or object layout.
- Backfilling or rewriting existing records.
- Moving which service, worker or version writes a dataset, or retiring an old writer.
- Adding a numbered migration while other branches are open.
- Reviewing someone else's migration plan or runbook.

## When not to use

- A refactor of in-memory types with no change to what is stored or sent. Say in one line why the cutover gates do not apply and carry on.
- Bytes the database sends to clients, or a transfer bill: use [db-egress](../db-egress/SKILL.md).
- Bumping the database engine, ORM or driver: use [dependency-upgrade-safety](../dependency-upgrade-safety/SKILL.md); come back here if the upgrade changes the stored format.
- Recording the chosen strategy as a decision record: use [decision-records](../decision-records/SKILL.md). This skill tells you which decision must be recorded and when.

## Authority

- Discovery, reading schemas and deploy state, writing the plan, and rehearsing in a local or disposable copy need no extra permission.
- Running any migration, backfill, fence change or contract step against production or shared data needs the user's explicit yes **each time**, naming the command, the target and the recorded rollback or forward-fix decision. Ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if there is none, ask in chat and wait. A yes for one phase does not cover the next. Reason: each phase changes what can be undone.
- Never drop a column, delete originals or lower a fence as "clean-up" without that yes.

## Workflow

1. **List every writer and reader.** API handlers, workers, scheduled jobs, queue consumers and their retries, imports, admin scripts, direct database clients, released mobile or desktop clients, replayed events. Take the running versions from deploy evidence, not from the branch you are on. An unlisted writer means conversion is not ready; keep doing discovery and compatible work.
2. **Define the change.** Old shape, new shape, the invariant both must satisfy, and the translation. If the translation loses information, keep the originals until the contract phase.
3. **Record the rollback or forward-fix decision before starting.** Rollback is only honest when the old code can read everything the new code may have written by then; otherwise choose forward-fix and say what makes it safe. Write it in the plan (and as a decision record if the team keeps them).
4. **Order the phases expand, migrate, contract.** Add the new shape alongside the old, move writers and data, and remove the old shape last. Details in [references/phases-and-backfill.md](references/phases-and-backfill.md).
5. **Fill the cutover table** below for every phase that changes what may be stored.
6. **Fence writers at the write** (next section).
7. **Rehearse the dangerous case** in a disposable copy and record the result.
8. **Backfill in idempotent, resumable batches** with a stored checkpoint.
9. **Verify with counts and checksums per partition** before switching reads and again before contract.
10. **Contract last**, after verification and an agreed soak period, with the user's yes.
11. **Number the migration** with `scripts/migration_numbers.py`, then run `scripts/migration_plan_check.py` until it exits 0 before asking for any production yes.

## The cutover table

Answer five questions for each phase. Example for moving order status from free text to a reference table:

| Phase | Who may write | What each may write | What enforces it | Evidence it is ready | If it fails |
| --- | --- | --- | --- | --- | --- |
| expand | API v1, billing worker v1 | `status` text only; new `status_id` stays null | schema: `status_id` nullable, no reader uses it | migration applied in a copy; v1 test suite green on the new schema | drop the unused column; nothing reads it |
| dual-write | API v2 (both columns), worker v1 (text) | v2 writes both; v1 text only | insert/update trigger fills `status_id` from text for v1 rows | trigger test; mismatch query returns 0 in a copy | disable v2 dual-write; trigger keeps columns in step |
| cutover | API v2 and worker v2 only | `status_id` only | conditional update `... WHERE writer_epoch = $epoch`, epoch raised in the same transaction as the switch | rehearsal: paused v1 resumed, write rejected, rows unchanged; deployed versions listed | stop, keep checkpoint, forward-fix in v2; never restart v1 |

"Use a lock", "deploy v2" and "fence the writers" do not answer the enforcement column. Name the mechanism, where the store checks it, and which writer paths could go around it. More options in [references/cutover-and-fencing.md](references/cutover-and-fencing.md).

## Fencing at the write

- The store compares the writer's token, epoch or row version **in the same atomic step** as the write: a conditional update that checks rows affected, a compare-and-set, or a conditional put. Checking in application code and then writing unconditionally leaves a window for the stale write.
- A lease expiring, or a new token being issued, is not proof that the old writer has stopped. A process frozen by a long pause, a suspended VM or a stuck connection wakes up still holding its old token and writes. Only a store that rejects that token stops it.
- Tokens only increase, persist across restarts, and are never chosen by the caller.

## Rehearse the dangerous case

In a disposable copy: start an old writer and pause it just before its write (a breakpoint, a test barrier or `kill -STOP`), advance the cutover, resume the old writer, and assert that its write is rejected and the stored data is unchanged (compare a checksum of the affected rows). Then show that a current writer's write succeeds, as the control. Use barriers, not sleeps. Record the result in the plan; without it the cutover gate is open.

## Migration numbers

Take the next number after every number claimed on open branches, not only on main: two branches that both add `0042` collide when the second merges. Never add an empty placeholder migration to reserve a number. List branch migrations, then run:

```bash
python3 <skill-folder>/scripts/migration_numbers.py --dir <migrations-folder> --branches <branch-list.txt>
```

It exits 1 on duplicates, out-of-order branch numbers or placeholders, and prints the next free number. How to build the list from git is in [references/phases-and-backfill.md](references/phases-and-backfill.md#migration-numbers).

## Recovery

- Never restart old writers against the new format to "roll back". Old code that meets data it cannot read corrupts it or fails in ways harder to undo than the original problem.
- After a partial failure: stop further incompatible writes, keep the checkpoint and the originals, reconcile writes made since, then resume or forward-fix. Do not lower a fence to clear an error.

## Check the plan

```bash
python3 <skill-folder>/scripts/migration_plan_check.py <plan.json>
```

Exit 0 means every gate has an answer; 1 lists what is missing; 2 means the file could not be read. The format and a full example are in [references/plan-format.md](references/plan-format.md). `<skill-folder>` is the folder this SKILL.md is in. A passing check is a necessary condition, not proof: it checks that answers exist, not that they are true.

## References

- [references/cutover-and-fencing.md](references/cutover-and-fencing.md): read when choosing what enforces a phase, writing a fencing condition for a particular store, or designing the rehearsal.
- [references/phases-and-backfill.md](references/phases-and-backfill.md): read when ordering phases, designing a backfill, writing verification queries, choosing rollback or forward-fix, or numbering a migration.
- [references/plan-format.md](references/plan-format.md): read when writing or fixing the plan file for the checker.
- [references/sources.md](references/sources.md): read to see which documentation backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
