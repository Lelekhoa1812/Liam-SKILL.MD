# Consolidation

Read this before writing the decision. Consolidation turns the panel's verdicts into a decision a human can check. It must keep every dissent visible and must not turn verdicts into a single number.

## What the ledger is

`ledger.md` is written by `python3 scripts/panel.py ledger <panel>`. For each option it lists every hat's final verdict, the round it came from, the claim, the falsifier, what is missing, and the sources. Then it lists the open disagreements, the round-two challenges and the findings.

The ledger never ranks options, counts verdicts, sums anything or averages anything. Its line "no hat disagreed" does not mean an option is sound. It means only that the hats which spoke did not differ.

## The disagreement block

Each option where final verdicts differ is written in this shape:

```
**O2: hats disagree**
- black says `issue`: Redis adds an on-call dependency
- green says `no_issue`: the existing queue can absorb cache load
- What would settle it (black): the on-call rota for the cache, once it exists
- What would settle it (green): a load test against the queue at peak
```

The "what would settle it" line is the falsifier or the missing evidence each hat gave. It tells the decision owner what to find out, which is more useful than a count.

## What consolidation may do

- Group the same claim across hats, and say which hats made it.
- Set each option's trade-offs against the criteria in the frame.
- State each option's reversibility and who bears its risk, using the frame.
- List every open disagreement, with the evidence that would settle it.
- Recommend one option. The recommendation is labelled as the orchestrator's, names the criteria it meets, and states what would change it.

## What consolidation may not do

- Average, sum, count, rank or weight verdicts. No scores, ratings or fusion values.
- Say that the panel agreed, reached consensus, was unanimous, or took a majority vote.
- Drop a dissenting hat because the others outnumber it.
- Mark a decision accepted. Only a human writes `Accepted: true` or `Accepted: false`.
- Turn a panel finding into a general rule without one recent concrete example from the human. Until then, record it as a hypothesis with the example still needed.

## The decision file

`decision.md` starts from `assets/decision.md` and must contain these sections, in this order:

- `## Frame`: owner, reversibility, criteria and mode. If the mode is sequential, say what that weakens.
- `## Options`: each option id and its text.
- `## Open disagreements`: every disagreement from the ledger, with its option id. Write `none` only when the ledger shows no disagreement.
- `## Recommendation`: labelled as the orchestrator's, with `Recommended option:` naming an option id or `none`, the reasons, and what would change it.
- `## Human decision`: a line `Accepted: pending`, plus space for the chosen option and notes.

## Wording the checker refuses

The checker halts on these words in `decision.md`: consensus, unanimous, panel agreed, majority, weighted score, weighted sum, weighted average, fusion score, averaged verdicts or scores, vote, votes and voted.

They are refused because each one says that a count or an average settled the question. That claim hides which hat found the defect. Paraphrase any quoted claim that contains one of these words.

## Why the rules are this strict

Majority rules and averaging are the obvious way to "combine" several judgements, and they are the reason this skill exists to avoid them. A majority rule would drop the one hat that found the real defect, and an average would blend a risk into a benefit. Sources and the reasoning are in [sources.md](sources.md).
