# Hats and points of view

A panel is made of hats and points of view. Each one answers one question and nothing else. Choose three to six per decision.

## The six hats

The hats come from Edward de Bono's *Six Thinking Hats* (see [sources.md](sources.md)). In this skill each hat is a single angle, not a standing personality, and it is called only when a panel names it.

| Hat | Angle | The question it answers | A good finding looks like | Falsifier to look for |
|---|---|---|---|---|
| white | facts | What is known, what is assumed, and what is missing? | a claim the frame does not support, or a number with no source | the cited evidence says otherwise |
| red | feelings | How will people react, and who is worried? | a reaction this option will cause, and the group it affects | that group has already accepted this shape |
| black | risks | What could go wrong, and what does it leave exposed? | a specific failure with a trigger the frame allows | the failure cannot happen under the stated constraints |
| yellow | benefits | What does this gain, and for whom? | a benefit tied to one of the criteria | the benefit is already available, or disappears under the criteria |
| green | ideas | Is there a variant that meets the criteria better? | a named variant and what it changes | the variant already fails a criterion |
| blue | process | Who decides, owns and reverses this, and how? | a missing owner, step or rollback | the owner and the rollback already appear in the frame |

## Points-of-view roster

These are roles rather than hats. Use them when the decision depends on who lives with the result.

| Point of view | Speaks for | The question it answers | Falsifier to look for |
|---|---|---|---|
| frontline | people who use or run it every day | what they see on a bad day, and who gets paged or confused | operators have already run this shape without trouble |
| cost-owner | the budget and the staff hours | what it costs to build and keep running | the cost sits inside the budget in the frame |
| adversary | misuse and attack | which input an attacker controls, and how it fails under misuse | the input is validated and the path is closed |
| maintainer | the person who reads this in six months | what they will not understand, and what breaks when the owner leaves | the design is documented where they will look |
| precedent | earlier attempts | what comparable teams tried and what happened | none exists; then the verdict is `needs_evidence`, not `no_issue` |

## Choosing the panel

- Name the weakest part of the decision first, then add the hat or role that tests it: contested facts take white, a risk question takes black, a benefit claim takes yellow, stuck options take green, stakeholder reaction takes red, and ownership or rollback takes blue.
- Spend-heavy decisions add cost-owner. Anything that handles outside input adds adversary. Anything the team will run for years adds maintainer or frontline.
- Use three to six hats. Each hat appears once. More hats make the ledger longer without making it more honest.
- A hat with nothing to add says so with `skipped: true` and a reason. Do not invent a concern to fill the slot.
