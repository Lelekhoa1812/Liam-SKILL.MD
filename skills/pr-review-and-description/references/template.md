# Pull request description template

Copy this file, keep every heading, and replace the angle-bracket placeholders. Write "Not applicable" with one reason where a section does not apply. Delete the guidance lines in italics before posting.

Title: imperative, under 72 characters, names the behaviour change.

---

## Summary

<One to three sentences: what behaviour changes, and why now.>

## Context

<Link to the issue or ticket: <issue-link>. Name the decision, constraint or incident that shaped this change, and any option you rejected and why.>

## What changed

- <Behaviour change, phrased for the user or the caller, not the file.>
- <Second behaviour change, if any.>

*Guidance: describe what is different after the change. Do not list files here.*

## Start here

- `<path/to/file>`, `<function or section>`: <what to check and why it matters>
- `<path/to/test>`, `<test name>`: <the case that failed before, or covers the risk>

*Guidance: two to four entries, ordered by review priority.*

## How it was tested

Commands run, exactly as typed, with the result line:

```text
<command one>
-> <result line, for example: 23 passed in 1.8s>

<command two>
-> <result line>
```

Manual checks: <what you did, the input used, and what you saw>.

Not tested: <what was not covered, and why>.

*Guidance: never write "tests pass" without the command. The gap is the most useful line for a reviewer.*

## Risks and rollback

- Risk: <what could go wrong>. Mitigation: <what reduces it, or "none in this change" and the tracking link>.
- Rollback: <for example, revert the commit with no migration needed, or turn off flag `<flag-name>`>.
- Data or configuration changes: <none, or describe each, and whether it is reversible>.

*Guidance: write this even for small changes. For migrations, state whether the down step has been run against a copy of the data.*

## Screenshots or recordings

<Before and after images at the same viewport size, or a short recording. Or: "Not applicable: no UI change.">

## Reviewer notes

<Decisions you want input on, out-of-scope items you noticed, and anything you would like a second opinion about.>
