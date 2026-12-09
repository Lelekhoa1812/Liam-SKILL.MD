# Writing, evidencing and reviewing records

Read this when deciding whether a choice needs a record, when writing the Context and Consequences of one, or when a new change may make an old record wrong.

## Contents

- When a decision needs a record
- Writing from evidence
- Recording who decided
- Writing the context and consequences
- Keeping accepted records honest
- Reviewing old records when a superseding change lands
- Worked example
- When not to use

## When a decision needs a record

Write a record for a decision that is costly to reverse and that a future reader would need to understand. Nygard's test is "architecturally significant": the decision shapes the structure, a quality attribute (speed, security, cost, operability), a dependency, an interface, or the way the code is built.

Apply the test in order:

1. Would reversing it later cost days or weeks, or force a data migration, a public API break or a contract change? If no, skip the record.
2. Does it lock in a dependency, a platform, a protocol or a data shape that other teams build on? If yes, write the record.
3. Would a new joiner ask "why is it like this?" and find no answer in the code? If yes, write the record.

The reason for the bar: records for every small choice bury the few that matter, and they go stale faster than anyone reads them. A choice that fails all three tests belongs in a code comment, a commit message or a ticket.

## Writing from evidence

A record says why. Its Context should rest on something a reader can check, and its Links section should point to it:

- a benchmark or load test, with the environment and the numbers;
- an incident review or postmortem, with its identifier;
- an audit, a security review or an architecture review;
- a spike or prototype, with what it did and did not prove;
- a vendor or standards document, for a claim about a product or protocol.

Write the number, its source and its date in the Context, not only "it was faster". Where the evidence is weak, say so: "one benchmark, one machine, not repeated" is an honest context. Do not invent figures, incident numbers or dates; if a figure is missing, write the question it would answer and leave it open.

The reason: a record that a reader cannot check is an opinion, and an opinion is hard to revisit when the facts change.

## Recording who decided

Every accepted record names its deciders in the `Deciders:` line, as names or roles (for example "payments lead, platform architect"). Use the roles that exist in the team's own documents; do not guess who was in a meeting. Lint warns while the placeholder is still there.

The reason: when a decision is questioned, the first question is who owns it and who can reverse it. An unnamed decision cannot be reopened properly.

## Writing the context and consequences

- **Context** states forces: the constraints, the pressures and the facts that made the choice necessary. It does not state the decision. Include the alternatives in the options section, not in the context.
- **Decision** is one or two sentences in active voice: "We will store order events in a queue with at-least-once delivery."
- **Consequences** lists the good and the bad, including the work the decision creates and the risks it accepts. Nygard asks for every consequence, not only the favourable ones. A record with no bad consequences has not been thought through.
- **Options considered** names each alternative with a short good and bad list, and states why it lost. A decision with one option is allowed, but say that nothing else was considered and why.

## Keeping accepted records honest

An accepted record's Decision and Context describe what was known and decided on that date. Do not rewrite them when circumstances change. Instead:

- correct a plain typo or a broken link in place, and say so in the commit message;
- when the decision changes, write a new record that supersedes it (see below);
- when the decision simply no longer applies and nothing replaces it, set the status to `deprecated` and say why in the Consequences.

The reason: a record that changes silently after acceptance makes every earlier conversation about it unreadable. Git history can show edits, but readers rarely check it.

## Reviewing old records when a superseding change lands

A change that reverses or narrows an old decision is a trigger. When it lands, do this:

1. Search the folder for the old record's number and title, and for the component it covered. `adr.py index` gives the list.
2. Decide: does the change replace the whole decision (supersede), part of it (write a new record and supersede the part, noting the rest is still in force), or only the details (no record, or a Consequences note)?
3. Run `adr.py new --dir <folder> --title "<title>" --supersedes <N> --status accepted` when the new decision is final. The script edits only the old status line and adds one link line.
4. Run `adr.py lint --dir <folder>` and confirm both directions of the link resolve.
5. Check the new record's Context links to the evidence for the change.

If the decision is not yet final, keep the new record as `proposed` and leave the old one `accepted` until it is. The script marks the old record as superseded as soon as it runs, so running it before acceptance hides a decision that is still in force; the script warns about this.

## Worked example

A team accepted record 0003, "Store order events in PostgreSQL", on 2026-03-02, with a load test as evidence. Six months later a new consumer needs replay of order events at 10 times the volume, and a spike shows the table is the bottleneck.

1. The change is a new queue for order events, which replaces the table as the event store. That is a reversal of the data decision, so a record is needed.
2. The team confirms the queue and runs the spike, then decides at a review meeting that the decision is final.
3. Run:

   ```bash
   python3 <skill-folder>/scripts/adr.py new --dir docs/decisions --title "Store order events in a queue" --status accepted --supersedes 3
   ```

4. The new record 0007 gets a `Supersedes:` line that names 0003 and links to its file. Record 0003's status becomes `superseded by 0007`, and its Links section gains one `Superseded by` line that links to 0007. Its Context and Decision are unchanged.
5. The team fills in the Deciders line and the spike link on 0007, then runs lint. It is clean, with no warnings.

## When not to use

- A bug fix, a refactor, a dependency patch or a naming choice inside one module: these are commits or code comments, not records.
- A plan for a project, its milestones, or the list of tasks: that is a planning document. Use `project-planner` for the plan; record only the design decisions it depends on.
- A review that asks whether existing records and architecture are sound: use `architecture-audit`, which reads records and challenges them without writing new ones.
