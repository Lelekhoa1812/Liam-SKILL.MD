# Comparing options and planning past the decision

Read this when a record compares two or more options, especially a technology, vendor or platform choice, or when the user asks for a scored comparison or a recommendation in the record.

## Contents

- Eliminate before you score
- Unknowns stay unknown
- Now, next and later
- Worked example

## Eliminate before you score

List the hard requirements first: the things an option must satisfy or it cannot be used at all. Typical ones are a platform the system must run on, a data residency or licence condition, an interface other teams already depend on, a recovery or consistency guarantee, and a budget ceiling the user stated. Each hard requirement cites where it comes from (a contract, a policy, a document the user gave, or the user's own statement).

Then, for each option, check the hard requirements before anything else. An option that fails one is eliminated, and the record says which requirement it failed and the evidence. Only the options that pass every hard requirement go into the scored or weighed comparison.

Reason: a scoring table adds up strengths. An option that is excellent on six criteria and cannot meet the seventh, mandatory one can still top the total, and a reader skimming the table will take the top row as the answer. Eliminating first means no score can rescue an option that was never allowed.

Keep the current approach (or "do nothing") in the candidate list unless a hard requirement rules it out. It is the baseline every other option has to beat, and leaving it out hides the cost of change.

In the record, put eliminated options under `## Options considered` with a one-line reason, for example `### Option C: hosted search service (eliminated: stores data outside the required region, see the data policy link)`.

## Unknowns stay unknown

A comparison table invites a value in every cell. When the evidence does not give one, write `unknown`, and add the question that would settle it to the record (or to the project's open questions). Do not fill a cell with an estimate that reads like a measurement.

- A vendor's list price is not the bill the team will pay, and a published benchmark is not a measurement of this workload. Name the source and its date beside every figure, and say which kind of figure it is.
- If an unknown could change the outcome, say so in the Decision or the Consequences, and keep the record `proposed` until the user decides whether to accept with the unknown open.
- If a spike or trial would settle it, write what it must show to count as settled before it is run.

Reason: an invented figure in a decision record is quoted later as if it had been measured. The "use only the evidence you have" rule in SKILL.md applies to every cell of a comparison.

## Now, next and later

A decision record usually stops at the choice. For a choice that will take more than one step to live with, add a short subsection under Consequences:

```markdown
### Now, next and later
- Now: the smallest change that puts the decision into effect, and who owns it.
- Next: what running it adds: operations, capacity, support, security updates, recovery drills.
- Later: the cost and path to leave it (migration, data export, compatibility).
- Revisit when: <a measurable trigger>, for example "write volume passes 5,000 per second for a week" or "the licence terms change".
```

The revisit trigger must be something someone can observe, not "if it stops working well". Reason: without a trigger, a decision is revisited only after it has already hurt; with one, the record says in advance which evidence would reopen it, and a later reader can check whether that point has been reached.

## Worked example

A team must choose a search engine for an internal catalogue. Hard requirements from the user: data stays in the EU region, and the licence permits self-hosting. Three options plus the current database's built-in text search.

- A hosted search service stores indexes in a US region only, per its documentation. Eliminated on the first requirement, with the documentation link.
- The two self-hosted engines and the current built-in search pass both requirements and go into the comparison.
- Query latency under the team's real load is `unknown` for both engines; the record lists a spike with its pass condition ("95th percentile under 200 ms on the 2 million row fixture") instead of quoting a vendor's benchmark.
- The record stays `proposed` until the spike runs. Its Consequences close with Now (index the catalogue behind a feature switch), Next (backup and reindex procedure), Later (export path if the licence changes) and Revisit when (catalogue passes 20 million rows).
