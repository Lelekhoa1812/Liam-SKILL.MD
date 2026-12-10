---
name: technology-selection
description: "Chooses or reassesses a language, framework, library, database, runtime, host or vendor, or decides build versus buy, from the project's real constraints and current primary evidence. Asks first whether a change is needed (keeping the established stack is the default; a change must pay for its migration), writes must-haves and weighted criteria before naming options, compares two to four including the baseline, dates every fact from official docs, pricing pages, licence files and release history, spikes the riskiest unknown, counts total and exit cost, checks licence and viability, and tests the winner's sensitivity with option_matrix.py. Use when the user asks which database, framework, queue, host or vendor to pick, whether to switch stacks, or whether to build or buy. Never quotes versions, prices or limits from memory. To record a decision already made use decision-records instead; to audit an existing design use architecture-audit; to upgrade a dependency already in use use dependency-upgrade-safety."
---

# Technology selection

A technology choice is usually made once and paid for for years. The common failures are not picking the "wrong" tool from a fair comparison; they are changing a working stack for a new release nobody needed, writing criteria after falling for an option, scoring from memory of last year's prices, and adopting something with no idea how to leave it. This skill makes the choice in an order that prevents those failures, and `scripts/option_matrix.py` checks the matrix for the mistakes that slip through.

## When to use

- The user asks which language, framework, library, database, queue, runtime, host, cloud service or vendor to use for a new need.
- The user proposes replacing part of the current stack, or asks whether a newer tool would be better.
- The user asks whether to build something in-house or buy or adopt an existing product.
- A hard constraint has changed (a licence change, an end-of-support date, a residency rule, a cost or load ceiling) and the current choice may no longer meet it.
- Reviewing someone else's comparison, scorecard or vendor recommendation before it is accepted.

## When not to use

- The decision is already made and needs writing down: use `decision-records`. This skill hands its result there.
- Reviewing whether an existing design holds up (coupling, failure behaviour, quality attributes): use `architecture-audit`.
- Moving a dependency you already use to a newer version: use `dependency-upgrade-safety`. A major version with a new licence or a rewrite may bring you back here.
- Routine work inside the established stack. Use what the project already uses and say so in one line; no matrix is needed.

## Authority

- Reading the repository, official documentation, pricing pages, licence files and issue trackers, and running a spike in a scratch folder or disposable environment, need no extra permission.
- Creating accounts, starting trials, accepting terms, spending money, adding a dependency to the project, or touching production or real data needs the user's explicit yes first. Reason: a comparison is not a purchase, and a trial sign-up can bind the user to terms.
- The user makes the decision. Present the recommendation and ask with your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat. Do not adopt the winner on your own.

## Workflow

1. **Ask whether a choice is needed at all.** See the next section. If not, stop and say why.
2. **Read what exists.** Manifests, lockfiles, deploy and infrastructure config, existing decision records, and who on the team knows what. Take versions from the files, not from memory. Reason: the baseline is the option every other one must beat, so it has to be described accurately.
3. **Write the constraints before naming any option.** Must-haves (pass or fail) and weighted criteria, each with what the bottom and top of the scale mean. See [criteria before options](#criteria-before-options).
4. **Choose two to four options.** Always include the baseline: keep the current stack, or build in-house when nothing exists (and buy when the proposal is to build). More than four spreads the evidence too thin; one is not a comparison.
5. **Gather primary evidence, dated.** Official docs, changelogs, pricing and limits pages, licence files at the release tag, advisories, release and issue history. Record what you saw, where and the date you read it. Details in [references/evidence-and-cost.md](references/evidence-and-cost.md).
6. **Apply the must-haves first.** An option that fails one is out, whatever it would score. An unverified must-have is a question to answer, not a pass.
7. **Spike the riskiest unknown.** The fact that would change the winner if it went the other way, tested in a time box with thresholds set beforehand. See [references/spike-and-exit.md](references/spike-and-exit.md).
8. **Count the total cost and the exit cost** over a stated horizon, for every option including the baseline, and check licence compatibility and viability.
9. **Score and check the matrix** with the script, including the sensitivity analysis.
10. **Write the recommendation** with a reversibility label, exit plan and review trigger; ask the user to decide; then hand the decision to `decision-records`.

## Is a choice needed?

Keeping the established stack is the default. A change must beat the baseline by more than the cost of migrating to it, running both during the move, retraining, and the risk of the move itself.

Real reasons to open a selection:

- a must-have the current choice cannot meet, shown with evidence (a load test, a residency rule, a missing platform);
- end of support, an unfixed security advisory, or a licence change that conflicts with policy;
- measured cost or performance outside the budget, after the cheap fixes;
- a new capability with nothing in place to provide it.

Not reasons on their own: a new major release, popularity, a conference talk, a vendor's outreach, or "it is more modern". Say so plainly and recommend staying, with the trigger that would reopen the question.

## Criteria before options

Write must-haves and weighted criteria before you name or research any option, and fix the weights before you score. Reason: once you have a favourite, criteria drift towards its strengths and weights towards its scores, and the matrix becomes a justification instead of a decision.

- **Must-haves** are binary and come from real constraints: platform and runtime targets, data residency, licence policy, compliance, budget ceiling, support lifetime, required integrations. Give them no weight; they veto.
- **Weighted criteria** cover the trade-offs: operating effort, fit for the measured workload, team skills, total cost, exit cost, maturity. Weights sum to 1 or 100. Say for each what a 0 and a 5 look like, so two people would score the same evidence the same way.
- State each criterion as the need, never as a product feature ("survives a zone outage", not "has the X replication mode"). A criterion that names an option was written with an answer in mind.
- Confirm the must-haves and weights with the user when they are not obvious from the repository or the request.

## Score and check

Write the matrix as JSON or CSV ([references/matrix-format.md](references/matrix-format.md)), then run:

```bash
python3 <skill-folder>/scripts/option_matrix.py <matrix.json>
python3 <skill-folder>/scripts/option_matrix.py <matrix.json> --swing 30 --max-age-days 90 --json
```

`<skill-folder>` is the folder this SKILL.md is in. Exit 0 means no errors, 1 lists problems (`--strict` makes warnings count), 2 means the file could not be read. It vetoes options failing a must-have, rejects scores without an evidence note and date or with "from memory" evidence, warns on stale evidence, flags straw men and a matrix with one real option, flags ties, and reports for each weight whether the winner survives a swing and the smallest change that flips it.

Read the result, do not just pass it:

- **Fragile winner.** If a plausible change to one weight flips the result, the decision rests on that judgement. Say so, defend the weight with a constraint, or gather the evidence that removes the doubt.
- **Tie.** The matrix does not decide. Spike the difference between the top two, or let reversibility and exit cost break the tie.
- **Straw men.** An option scored at the bottom on everything was never a candidate. Score it on evidence or drop it and admit there was no real comparison.
- **One survivor.** The must-haves decided, not the weights. That is a fine answer; say it that way.

A passing run shows the matrix is complete and dated. It does not show the evidence is true or the weights are right.

## Rules

- Never state a version, price, quota, limit, region list or support date from memory. Read it from the primary source and date it, or mark it unverified. Reason: these change often, and a confident stale number misleads more than an admitted gap.
- Score the baseline as honestly as the challengers, including its known pain. Reason: a baseline marked down to make room for change hides the real cost of changing.
- Count the bill you will get, not the list price: usage, transfer, support, the tier you will need in a year, and the people who run it.
- Label every recommendation easy to reverse, costly to reverse or practically irreversible, and scale the effort to the label. Reason: a quick choice of a small library is fine; a quick choice of a primary database is a gamble.
- Give an exit plan and a measurable review trigger with every recommendation. Reason: the time to plan leaving is before you depend on it.
- Be honest about uncertainty. List what is unverified and how it will be checked; make the recommendation provisional when it rests on unverified facts.
- When working offline, say so first and mark all moving facts unverified.

## References

- [references/matrix-format.md](references/matrix-format.md): read when writing or fixing the matrix file, or interpreting a finding or the sensitivity table.
- [references/evidence-and-cost.md](references/evidence-and-cost.md): read when gathering evidence, estimating total cost, deciding build versus buy, checking a licence or judging project or vendor viability.
- [references/spike-and-exit.md](references/spike-and-exit.md): read when planning a spike, labelling reversibility, writing the exit plan and review trigger, or writing the final recommendation.
- [references/sources.md](references/sources.md): read to see which documentation backs a rule.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
