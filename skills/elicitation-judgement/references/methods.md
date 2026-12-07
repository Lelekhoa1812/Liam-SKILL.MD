# Elicitation-pass menu

Use these passes to challenge one draft, one named method at a time, after or between panels. They are written for this skill. Each pass takes the current draft, produces what it changed, and waits for a human yes before the change is kept.

## The methods

| # | Method | How to run it | Output pattern |
|---|---|---|---|
| 1 | Pre-mortem | Assume the chosen option failed in a year. Write the post-mortem: the three likeliest causes, each with a check that would catch it early. (See [sources.md](sources.md).) | cause -> check -> decision it would change |
| 2 | Inversion | Ask how to guarantee the option fails. Check whether the design blocks each route. | failure route -> blocked or open |
| 3 | Steelman | Build the strongest case for the option that was rejected, then the strongest case against the chosen one. | case -> evidence it rests on |
| 4 | Assumption audit | List each assumption the option needs. Mark whether the frame's evidence covers it. State what breaks if it is false. | assumption -> evidence id or UNSUPPORTED -> break condition |
| 5 | Socratic questions | Write five questions the option cannot answer yet. Name who can answer each. | question -> owner -> answer that would change the choice |
| 6 | Red team, blue team | One pass attacks the option, another defends it, using only the frame's evidence. Say which argument holds. | strongest attack -> strongest defence -> what holds |
| 7 | Subtraction | Remove one component and check whether the goal still holds. | smallest version that meets the criteria, or none |
| 8 | Constraint removal | Drop one stated constraint. List the options it was hiding. Then say whether the constraint is real and where it comes from. | options unlocked -> constraint source |
| 9 | Morphological box | List the design dimensions (for example storage, timing, location). Combine values across them. | combinations worth a second look (no ranking) |
| 10 | Reference check | Find how comparable teams solved the problem, from public write-ups. Cite each one. If there are none, say so. | case -> source -> outcome, or `needs_evidence` |

## Presenting the menu

Show five numbered methods drawn from the list, then:

- `r` reshuffles the five, choosing across different categories;
- `a` lists all ten with their one-line descriptions;
- `x` ends the elicitation and returns the draft.

After any pick, show what the method changed, then ask: *apply these changes to the draft? (y/n/other)*. Apply only on `y`. On `n`, discard the proposed change. On anything else, follow the instruction given. Re-offer the menu after every pass.

## Rules for the passes

- One method per pass. Do not stack two methods in one reply.
- Refuse a method already run on the same text. The output would repeat, so halt with `HASH_REPEAT` and offer another.
- Tie every output to the frame's options and evidence. A pass that cites nothing from the frame has not elicited anything.
- The passes do not vote, rank or agree. Their output goes into the draft as text, with its sources.

## Not allowed as passes

These do not belong in this menu, for the reasons in [sources.md](sources.md):

- a panel of voters, or any round whose purpose is a single shared answer;
- a convergence round that repeats until the views match;
- sampling several answers and keeping the most common one;
- a persona that stays in the conversation and speaks in later passes. Use a fresh panel instead.

For a panel of independent hats, use [protocol.md](protocol.md).
