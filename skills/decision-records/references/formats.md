# Record formats, headings and lifecycle

Read this before writing a record by hand, before changing a record's status, or when `adr.py lint` reports a heading or status it does not recognise.

## Contents

- Accepted layouts: Nygard-style and MADR-style
- Heading mapping (what `adr.py` accepts)
- The record the script writes
- Status lifecycle
- Supersession links, both ways
- Lint rules and their reasons
- Exit codes

## Accepted layouts

Two layouts are in common use. `adr.py` accepts both, so a folder can mix them, but one folder should pick one style for its own new records.

- **Nygard-style.** Michael Nygard's 2011 post sets out a short record with a title, status, context, decision and consequences. He asks for records that are numbered in order, never renumbered, kept in version control, and superseded rather than edited when a decision is reversed. The post as read does not describe a date field or a list of alternatives, so a Nygard-style record needs a `Date:` line added to pass lint.
- **MADR-style.** The MADR project (Markdown Architectural Decision Records) extends that shape with decision drivers, considered options, pros and cons of each option, and a confirmation step. Its 4.0.0 full template is the reference for the optional sections. Its files are named `NNNN-title-with-dashes.md`.

The reason the script accepts both: teams already have records in either style, and forcing a rename of headings would make a diff that hides the real change.

## Heading mapping

Headings are matched case-insensitively at level 2 or 3. Level 1 is the title.

| Canonical section | Nygard heading | MADR heading | What lint requires |
| --- | --- | --- | --- |
| Title | `# Title` | `# short title` | Required: one H1 |
| Status | `## Status` section, or a `Status:` line | `status:` metadata | Required |
| Date | not in the original | not in the template | Required as a `Date:` line in ISO format |
| Context | `## Context` | `## Context and Problem Statement` | Required |
| Decision drivers | not in the original | `## Decision Drivers` | Optional; accepted and not checked |
| Options considered | not in the original | `## Considered Options` | Warning if missing |
| Decision | `## Decision` | `## Decision Outcome` | Required |
| Consequences | `## Consequences` | `### Consequences` under Decision Outcome | Required, at level 2 or 3 |
| Pros and cons of options | not in the original | `## Pros and Cons of the Options` | Read as options |
| Confirmation | not in the original | `### Confirmation` | Optional |
| Links | not in the original | `## More Information` | Read as links; used for the "Superseded by" line |

Headings outside this table are allowed and ignored. A heading such as `## Consequences (revised)` is not recognised, so use the plain name.

## The record the script writes

`adr.py new` writes this shape. It is a Nygard-style record with the MADR options and links sections added.

```markdown
# 0002. Move order events to a queue

- Status: proposed
- Date: 2026-12-09
- Deciders: <names or roles of the people who made the decision>
- Supersedes: [0001](0001-use-postgresql-for-orders.md)

## Context
## Decision
## Options considered
### <Option one>
## Consequences
### Good
### Bad
## Links
```

The metadata lines sit before the first `##` heading. Keep them there: lint reads Status, Date, Deciders and Supersedes only from that block, so a line such as `Status: accepted` inside a paragraph is ignored on purpose.

## Status lifecycle

Allowed status values are `proposed`, `accepted`, `rejected`, `deprecated`, and `superseded by NNNN`. A bare `superseded` is an error, because the reader cannot find the replacement.

```text
proposed --accepted--> accepted --superseded by NNNN--> (stays, read-only decision)
proposed --rejected--> rejected
accepted --deprecated--> deprecated   (no replacement; the decision no longer applies)
```

- `proposed`: under discussion. The Decision section may still change.
- `accepted`: the decision is in force. Its Decision and Context are not edited afterwards (see [practice.md](practice.md)).
- `rejected`: considered and turned down. Keep the record; the rejected options are useful later.
- `deprecated`: no longer applies and nothing replaces it. Use this when the system that the decision covered is removed.
- `superseded by NNNN`: a later accepted record replaces it. Only the status line and the link line change.

## Supersession links, both ways

A link must be mirrored. Lint checks each direction:

1. The old record's status reads `superseded by NNNN`. The new record must exist and its `Supersedes:` line must name the old number.
2. The new record's `Supersedes:` line names the old number. The old record must exist and its status must read `superseded by <new number>`.

`adr.py new --supersedes N` makes both changes at once, in this order: it checks the old record is `accepted`, writes the new file exclusively, then rewrites the old file through a temporary file in the same folder. If the rewrite fails, the new file is removed. Records that are already superseded, rejected or proposed cannot be superseded by this command.

Use a plain number or a Markdown link in `Supersedes:`. The reader ignores link targets, so a slug that contains four digits (such as `0003-use-2024-api.md`) is not read as a record number.

## Lint rules and their reasons

Errors make lint exit 1. Warnings do not, unless `--strict` is given.

| Rule | Level | Reason |
| --- | --- | --- |
| File name matches `NNNN-slug.md` | error | Numbers must be sortable and unique; a stray name breaks the index. `README.md` is exempt. |
| Each number is used once | error | Two records with one number cannot be linked unambiguously. |
| Gaps in the numbering | warning | A gap can mean a deleted record. Numbers are never reused, so a gap should be explained, not filled. |
| H1 title, Status, Date present | error | The index and the reader need them. |
| Date is a real ISO date | error | Dates are compared and sorted as text; `2026-13-01` would sort wrongly. |
| Status is in the allowed set | error | Unknown values hide the record's state from the index. |
| Context, Decision, Consequences present | error | The three parts that make a record useful later. |
| Options considered present | warning | A decision without alternatives looks like the only option was ever considered. |
| Accepted record names a decider | warning | Ownership of a decision must be traceable. Placeholder text counts as missing. |
| Accepted record links evidence | warning | A decision should point to the benchmark, incident or audit it rests on. |
| Supersession mirrored both ways | error | A one-way link sends readers to a record that does not point back. |

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Clean. Warnings allowed unless `--strict` is given. |
| 1 | Findings: at least one error, or any warning with `--strict`. |
| 2 | Usage error: unknown option, missing folder, a refused `new` (overwrite, wrong status, record not accepted), or an unreadable file. |

`lint --json` and `index --json` print machine-readable output with the same exit codes. Run `python3 <skill-folder>/scripts/adr.py <subcommand> --help` for the options.
