# Intake: grilling the researcher and writing the charter

The intake decides most of the programme's value. A vague question produces days of well-run experiments on the wrong thing. Spend the questions where the answer changes the plan, and skip anything the prompt already answers.

## How to ask

- Use the structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor): at most four questions per call, two to four options each, the recommended option first and marked as recommended, a short header per question. The tool always lets the human type their own answer, so do not add an "Other" option.
- Without a structured tool, send one consolidated message with numbered questions and lettered options, then wait.
- Ask in rounds. Round 1 settles the question and success criteria. Round 2 settles the instrument and evidence standard. Round 3 settles autonomy and supervision. Stop asking when the remaining unknowns would not change the first cycle; record them as open questions in the charter instead.
- Offer concrete options built from the prompt and a quick scan of the project and literature, never generic placeholders. A question the human can answer with one click gets answered; an essay question waits.
- Never ask in chat text once the run has started. Every later question goes through `lab.py ask` and the structured tool (see `supervision.md`).

## Question bank

Pick from these; rewrite each with options specific to the prompt.

### Round 1: question and success

| Header | Question | Example options |
| --- | --- | --- |
| Question | Which formulation should the programme answer? | Narrow causal version (recommended) / broad exploratory version / comparative version |
| Answer shape | What would count as a satisfying answer? | A measured effect with a confidence interval / a proof or counterexample / a ranked list of mechanisms with evidence / a working method that beats a baseline |
| Known | What is already known or already tried? | Nothing yet / these papers or results (type them) / an earlier attempt failed (describe) |
| Novelty | Must the result be new, or is a solid answer enough even if it exists in the literature? | A solid answer is enough (recommended) / it must be new / both, flag which |

### Round 2: instrument and evidence

| Header | Question | Example options |
| --- | --- | --- |
| Evidence | What evidence standard applies? | Machine-checked proof / simulation with convergence checks / experiments with several seeds / statistical analysis of existing data / literature synthesis only |
| Instrument | What decides whether a result is good? | The existing evaluator in this repo (freeze it) / a benchmark I name / build one and let me approve it first |
| Data | Which data may be used, and is any of it held out from tuning? | Use the repo's data, hold out the test split (recommended) / fetch public data / I will provide data |
| Baseline | What is the comparison point? | Current method in the repo / a published number / no baseline (exploratory) |

### Round 3: autonomy and supervision

| Header | Question | Example options |
| --- | --- | --- |
| Autonomy | What may the agent do without asking? | Local work only; ask for anything paid or external (recommended) / local plus free public APIs / also small paid compute under a stated ceiling |
| Compute | Where do experiments run? | This machine / a GPU host I name / a cloud account (needs approval per spend) |
| Cadence | How often should the agent report? | Digest every 3 cycles or daily (recommended) / every cycle / only at milestones |
| Reach | How should questions reach the human while unattended? | Queue them in digests and keep working (recommended) / interrupt for every blocking question / a notification hook I set up |

## The charter

`lab.py init` writes `charter.md`. Fill every section from the answers and keep it short enough to read in two minutes.

```markdown
# Research charter
Question: <one sentence, the formulation the human chose>
Domain: <domain>
## Success criteria
- K-1: <checkable outcome, e.g. "effect of X on Y estimated with a 95% CI narrower than 0.05">
## Scope and non-goals
- In: ...  Out: ...
## Known and already tried
- ...
## Instrument (frozen)
- evaluator: <path>  data: <path>  held-out: <path>  baseline: <how it is produced>
## Evidence standard
- <from verification.md for this domain>
## Autonomy contract
- Act alone: ...
- Ask first: ...
- Never: ...
## Supervision
- Digest every N cycles or H hours; questions via the structured question tool; reach: ...
## Open questions
- <unknowns that did not change cycle 1>
```

Success criteria must be checkable by the agent from the ledger: they are met by claims graded `supported` or higher (`lab.py criterion met K-n --evidence C-n`). "Understand X better" is not checkable. "Identify which of mechanisms A, B, C explains at least half of the effect, with a replicated experiment per mechanism" is.

## The autonomy contract

Show it to the human once as a structured question (approve / tighten / loosen) and record the answer. Defaults, from the evidence in `rigor.md` and `supervision.md`:

- **Act alone:** reading, literature search through free public APIs within their rate limits, local scripts and experiments inside the project, writing to the workspace, commits on the research branch.
- **Ask first:** spending money, paid APIs or cloud compute, contacting any person, publishing or posting, installing system packages, deleting anything outside the workspace, pushing to shared branches, changing the question, a success criterion or a frozen file.
- **Never:** wet-lab, synthesis or pathogen and toxin enhancement steps; human-subject data without confirmed ethics approval; bypassing safeguards, paywalls or rate limits; sending the user's personal data to third parties.

There is no budget line. If the human wants a spending ceiling for paid resources, it goes under "Ask first" as an approval rule ("compute up to N per day without asking"), not as a stop condition for the research.

## Worked intake (abridged)

Prompt: "Find out whether label smoothing actually helps small vision transformers on our dataset."

- Round 1 options offered: "Does label smoothing improve top-1 accuracy of ViT-Tiny on our dataset at fixed training budget? (recommended)", "Across which model sizes does it help?", "Why does it help or hurt?". Human picked the first and added "and calibration".
- Success criteria written: K-1 effect on top-1 accuracy with a 95% CI from at least 5 seeds per arm; K-2 effect on expected calibration error, same standard.
- Round 2: evaluator `eval/score.py` and `data/test/` frozen; baseline is the current training config with smoothing 0.
- Round 3: local GPU only, digest daily, questions queued.
- First cycle: scout literature on label smoothing and calibration (verify each paper), preregister E-1 (smoothing 0.1 vs 0, 5 seeds each, `stats.py compare --direction higher`, Holm correction across the two metrics).
