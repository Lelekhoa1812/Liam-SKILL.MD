# Sources

Each claim in the skill traces to one of these. Checked on 2026-12-09.

| Source | What it supported |
| --- | --- |
| Michael Nygard, "Documenting Architecture Decisions", 2011-11-15: https://cognitect.com/blog/2011/11/15/documenting-architecture-decisions | The original short-record sections (title, status, context, decision, consequences); the status values proposed and accepted, with deprecated and superseded added later; records kept sequentially numbered in the project repository; numbers never reused; a reversed decision kept but marked superseded; the test of "architecturally significant" decisions; listing every consequence, good and bad. The post as read does not mention alternatives or a date field. |
| MADR 4.0.0 full template: https://raw.githubusercontent.com/adr/madr/4.0.0/template/adr-template.md | The MADR heading names (Context and Problem Statement, Decision Drivers, Considered Options, Decision Outcome, Consequences and Confirmation under it, Pros and Cons of the Options, More Information); the optional status metadata with the values proposed, rejected, accepted and deprecated, and the "superseded by ADR-NNNN" form. |
| MADR 4.0.0 minimal template: https://raw.githubusercontent.com/adr/madr/4.0.0/template/adr-template-minimal.md | The minimal heading set (Context and Problem Statement, Considered Options, Decision Outcome, Consequences). |
| MADR project site, version 4.0.0: https://adr.github.io/madr/ | Release date of 4.0.0 (2024-09-17); the file naming convention NNNN-title-with-dashes.md, with a consecutive number and a lowercase dashed title; the suggested decisions/ subfolder. The site does not show the link syntax for superseded records, so the script's `superseded by NNNN` form follows the template text instead. |
| ADR community site: https://adr.github.io/ | Credits Nygard's post with popularising the concept, and points to several templates and tools. Used only for that orientation. |
| git log documentation: https://git-scm.com/docs/git-log | The `--follow` option for one file's history across renames, and the pickaxe options `-S` (change in the number of occurrences of a string) and `-G` (added or removed lines matching a regular expression) used in recover-rationale.md. |

Not used: a 2015 comparison of templates that the community site links to was not read, so no claim depends on it.

Library practice, no source cited: eliminating options on hard requirements before scoring, writing `unknown` instead of an estimate, the now, next and later horizons with a revisit trigger, treating a move or sync commit as a carrier, and reporting mechanism as confirmed and motivation as inferred.
