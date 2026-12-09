# Sources

Read this to see which documentation backs a rule. Rules not listed here are the skill's own practice.

| Source | Backs |
| --- | --- |
| [PostgreSQL documentation: Explicit Locking, advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html) | Advisory locks are application-defined and only constrain sessions that ask for them, so they coordinate rather than enforce. |
| [PostgreSQL documentation: UPDATE](https://www.postgresql.org/docs/current/sql-update.html) | A conditional `UPDATE ... WHERE` reports the rows it changed, which is how a fenced write is detected as rejected. |
| [PostgreSQL documentation: CREATE INDEX, building indexes concurrently](https://www.postgresql.org/docs/current/sql-createindex.html#SQL-CREATEINDEX-CONCURRENTLY) | Building an index without blocking writes during the expand phase. |
| [PostgreSQL documentation: CREATE TRIGGER](https://www.postgresql.org/docs/current/sql-createtrigger.html) | A trigger runs for every writer of the table, including direct clients, which is why it can enforce a phase. |
| [The Chubby lock service for loosely-coupled distributed systems (Burrows, OSDI 2006)](https://research.google/pubs/the-chubby-lock-service-for-loosely-coupled-distributed-systems/) | Lock holders can be delayed past the lock's loss; the paper's sequencers let the resource reject requests from an old holder, which is the fencing-token idea. |
| [Ensuring rollback safety during deployments (Amazon Builders' Library)](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/) | Deploy changes in steps so the previous version can still read what the new version writes; a two-phase change of serialisation format. |
| [Git documentation: git for-each-ref](https://git-scm.com/docs/git-for-each-ref) and [git diff](https://git-scm.com/docs/git-diff) | Listing remote branches and the files each adds, to gather migration numbers claimed on open branches. |
