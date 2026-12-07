# Sources

Each part of the design, what it contributes, and what was deliberately left out. Figures quoted here were checked against the listed source; where a source was read only through secondary summaries, that is stated.

## Structured angles

- **Six thinking hats.** Edward de Bono, *Six Thinking Hats* (1985). Adopted: one angle per hat, so each perspective is argued in turn rather than blended. Rejected: treating a hat as a standing personality, and any hat that argues for a fixed outcome.
- **Points of view.** The frontline, cost, adversary, maintainer and precedent roles are written for this skill. They name who lives with a decision, which the six hats do not cover on their own.

## Pre-mortem

- **Gary Klein, "Performing a Project Premortem"**, *Harvard Business Review* 85(9), 18–19 (2007). Adopted: prospective hindsight, where the team assumes the failure has happened and writes its causes. The article was checked through secondary summaries and copies, not the original page; check the original before quoting its figures.

## Elicitation passes

- **Advanced elicitation menu.** A published method menu for challenging one draft one named method at a time, with reshuffle, list-all and apply-on-yes steps. Adopted: the one-method-per-pass loop, applying changes only on a human yes, re-offering the menu, and refusing repeated runs. The method list in [methods.md](methods.md) is written from scratch and is not a copy of any published list.

## Why not a vote, a debate or a convergence round

- **Multi-agent debate.** Yilun Du et al., "Improving Factuality and Reasoning in Language Models through Multiagent Debate", arXiv:2305.14325, published at ICML 2024 (PMLR 235). Adopted: several independent first drafts before any exchange. Rejected: debating until the agents share an answer. The paper's own method runs rounds until the drafts converge, and convergence can drop a minority finding that was right. This skill caps rounds at two and never reports agreement as the result.
- **Self-consistency.** Xuezhi Wang et al., "Self-Consistency Improves Chain of Thought Reasoning in Language Models", arXiv:2203.11171, published at ICLR 2023. The method samples several reasoning paths and keeps the most common final answer. Rejected for panels: a majority rule would drop the one hat that found a real defect, and the paper's gains are measured on tasks with a single correct answer, which design decisions rarely have.
- **Delphi method.** Dalkey and Helmer, "An Experimental Application of the Delphi Method to the Use of Experts", *Management Science* (1963). The method repeats anonymous rounds until the answers converge. Rejected: convergence is the opposite of what this skill needs. Disagreement is the output.
- **Groupthink.** Irving Janis, *Groupthink* (1982, second edition, after the 1972 article "Victims of Groupthink"). Basis for round-one isolation: people who hear the group's view first tend to adjust toward it. Rule that follows: a dropped dissent is a halt, not a tidy-up.

## What the checker enforces, and where it comes from

- Verdict vocabulary (`issue`, `needs_evidence`, `no_issue`) and the rule that `no_issue` names a falsifier: written for this skill, so each verdict says what it checked.
- The three-finding limit per hat: a limit on attention, so the strongest concern is kept rather than a long list.
- The two-round cap: a cost and a discipline limit. Round two exists to test disagreement, not to repeat round one.
