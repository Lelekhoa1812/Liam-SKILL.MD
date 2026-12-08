# Fan-out: subagents in a research programme

Parallel subagents pay off for independent, read-heavy or embarrassingly parallel work: literature scouting, running separate preregistered experiments, independent replication and red-teaming. They pay off poorly for work that needs one shared, evolving context, such as a single tightly coupled codebase change. Multi-agent runs cost far more tokens than a single agent (one published system reported about fifteen times a chat session), so spend them where independence is real.

## Roles

| Role | Gets | Returns | Writes to the ledger |
| --- | --- | --- | --- |
| Scout | a sub-question, the indexes to search, the source tiers | a short list of sources with passages, each verified with `scholar.py` | `source add` |
| Experimenter | one locked `plan.md` and the code paths | run.json paths, exit codes, the preregistered analysis output | nothing, or `result` if delegated |
| Red-teamer | the plan, the diff and the logs, never your conclusion | findings, each with evidence | nothing; you record `Audit` and `claim audit` |
| Replicator | the plan alone, not the original code | an independent implementation and its runs | `prereg` of the replication experiment, runs |
| Reviewer panel | competing research directions | one view per direction (or use `elicitation-judgement`) | nothing |

The lead agent owns the stage records, claims and decisions. Subagents may append sources and results; `lab.py` locks the ledger so concurrent appends do not interleave.

## Sizing

- A focused sub-question: one scout with a modest tool-call allowance.
- A comparison of a few options: one scout per option.
- A broad landscape: more scouts, each with a disjoint slice (by subtopic, index or time window).
- Experiments: one experimenter per preregistered experiment that can run in parallel on the available hardware.
- Every high-stakes claim: one red-teamer and one replicator before it can be `established`.

There is no budget on the programme, but each subagent gets a clear scope and a summary length. Ask for summaries of a few hundred words with file paths; put bulk output in files and pass paths back, because many detailed subagent reports fill the lead's context.

## Writing a brief

A subagent knows only its brief. Include: the goal in one sentence; the files to read (the plan, the charter section, the code); what is already ruled out; the exact output format and where to save it; what it must not do (edit frozen files, change plans, contact anyone, spend money); and how to verify its own output before returning. For red-teamers and replicators, withhold your conclusion so their check is independent.

## Model choice

Use the strongest available model for the lead and for red-teaming, where judgement matters most. Scouting and running well-specified experiments can use a smaller, cheaper model when the host lets you choose. If the human named a model for subagents, use it.

## Calibrating judges

LLM reviewers and rankers are proxies. Published reviewer agents have been both far harsher and far more lenient than human reviewers on the same papers. Before relying on a judge to filter results, check it against a few cases with known answers (a planted bug, a known-good result) and record what it caught.
