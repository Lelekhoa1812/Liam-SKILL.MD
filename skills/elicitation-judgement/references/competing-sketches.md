# Competing sketches

Read this when the panel cannot settle a choice by argument, because the deciding fact is an unknown that only running code can show: how fast it is, how much code it takes, whether a library really supports the case, or how the result feels to use.

## When a sketch beats another round of debate

- Two or more hats disagree, and each cites a fact the other cannot check without building something.
- The cost of a wrong choice is high and the cost of a sketch is low (hours, not days).
- The question is about this codebase and these constraints, so general experience does not answer it.

If the disagreement is about values (which risk the team prefers to carry), a sketch will not settle it. Record it in the ledger instead.

## How to run one

1. **Write the question first.** One sentence each sketch must answer, and the measurement that answers it: a benchmark number, a line count, a passing test against the real edge case, or a short task a person completes with each option. Decide what result would make you pick each option before building either. Deciding afterwards lets the preferred option win by a moved goalpost.
2. **Box the time.** Give each sketch the same budget. Stop when it runs out and report how far each got. Running out of time is a result.
3. **Keep the sketches apart.** Build each in its own branch or folder, from the same starting commit and against the same data. With sub-agents, give each one sketch and the same brief. Without them, build one after the other and reset between them.
4. **Build only what the question needs.** Skip error handling, styling and tests that do not touch the question. A sketch is evidence, not a first draft.
5. **Measure the same way.** Use the same machine, data, command and number of runs for every sketch. Report the spread, not only the best run.
6. **Throw the sketches away.** Delete the branches or mark them as not for merging. The winner gets rebuilt properly with tests. Sketch code that slips into the product brings the shortcuts with it.

## Recording the result

Add the result to the ledger as evidence for the hats that cited the unknown: the question, the measurement for each option, the commit or folder each sketch came from, and what the sketches did not cover. If the result decides a costly-to-reverse choice, hand it to `decision-records` with the measurements as the Context.
