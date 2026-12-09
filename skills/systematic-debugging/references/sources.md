# Sources

Read this when you need to check where a rule in this skill came from. Each source was fetched on 2026-12-09 and used for the idea named below. Wording was re-expressed; no text was copied.

| Source | What it supported |
|---|---|
| https://git-scm.com/docs/git-bisect | `git bisect run` exit codes: 0 good, 1 to 127 except 125 bad, 125 skip, other codes (including negative) abort. Command forms `git bisect start <bad> <good>` and `git bisect reset`. Used in feedback-loop.md section 4. |
| A public agent skill collection's debugging skill (MIT; outside projects are unnamed by policy) | The overall order of root-cause investigation, pattern comparison, one hypothesis tested at a time, then fixing. The threshold of three failed fixes before questioning the architecture. The threshold value of three in this skill follows that source. |
| A second public agent skill collection's debugging and error-recovery skill (unnamed by policy) | Ordering of reproduce, localise, reduce, fix at the root cause, guard against recurrence, verify. Treating error output as untrusted data. Stopping on unexpected behaviour before adding more changes. |

Design choices in this skill that are local, not taken from a source:

- The hypothesis ledger, its falsifier requirement, and the refusal rules in scripts/ledger.py.
- The `DBG-` marker for temporary instrumentation and the grep-based cleanup check.
- Keeping the ledger outside the repository by default.

Checked and not used: a second public debugging skill returned not-found at fetch time, so nothing was taken from it.
