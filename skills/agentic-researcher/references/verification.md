# Verification by domain

## Contents

- [How to use this file](#how-to-use-this-file)
- [What counts as an experiment, a seed and a replicate](#what-counts-as-an-experiment-a-seed-and-a-replicate)
- [Mathematics](#mathematics)
- [Physics](#physics)
- [Computer science and machine learning](#computer-science-and-machine-learning)
- [Biology and chemistry](#biology-and-chemistry)
- [Social science and human data](#social-science-and-human-data)
- [Engineering and software](#engineering-and-software)
- [General and mixed](#general-and-mixed)
- [Summary table](#summary-table)

## How to use this file

Pick the strongest check the domain allows, run it, and say which one was used. Record each check as a logged step with its command and output, not as narration. Where a tool invocation is not confirmed in the research notes, it is marked **unverified: check the tool's --help** and must be checked on a clean environment before the skill relies on it.

Two rules apply in every domain:

1. **Check the statement first.** Does the formal statement, metric, or hypothesis match the intent of the question? A clean check of the wrong target proves nothing.
2. **Record the check, not the confidence.** The grade in the ledger comes from the evidence, so a strong-sounding argument with no check stays `speculative`.

## What counts as an experiment, a seed and a replicate

The ledger rules (`lab.py prereg --seeds`, `lab.py result`, the `supported` and `replicated` grades) need a definition of one experiment, one seed or independent run, and one replicate in each domain. The table below sets these out. Where a domain has no randomness, the seed count is 1, and replication must come from an independent check, not from re-running the same code.

| Domain | One experiment | One seed or independent run | One replicate |
| --- | --- | --- | --- |
| Mathematics | One preregistered claim with one target statement and one proof or counterexample file | `seeds=1`: a proof check is deterministic. Use a different proof search seed only when a search produced the proof | An independent formalisation of the same informal statement, or a second independent checker run (for example lean4checker replaying the same file) |
| Physics | One preregistered law, derivation or simulation setting | One random seed of a stochastic simulation, or one refinement level for a convergence study | An independent implementation or a second simulation code on the same setting, or an analytic limit that matches |
| Computer science and ML | One preregistered comparison of method A against baseline B on one benchmark split | One training seed (weights initialisation, data order) with a fixed split | A separate, preregistered experiment on a different split or dataset, or on the same split with a fresh set of seeds that the first experiment did not use |
| Biology and chemistry (in silico) | One preregistered prediction on one input set, with a named model and version | One model run with a fixed seed, or one sampled sequence batch | A second model or method giving the same prediction, or a held-out comparison. This is still a prediction, not validation |
| Social science and human data | One preregistered analysis of one dataset | One bootstrap or permutation sample, or one imputation draw | A replication on an independent sample, which needs ethics approval to be confirmed before use |
| Engineering and software | One preregistered test or benchmark on one build | One run of a flaky or timing-sensitive test, or one random input seed | A rerun on a clean environment or a different machine, or an independent test written from the spec |
| Literature claim (any domain) | Not an experiment. One claim, one or more sources | Not applicable | Two verified primary sources that each support the claim by passage |

## Mathematics

### (a) Verification ladder, strongest first

1. **Machine-checked formal proof** in Lean 4 with Mathlib, with no `sorry` and only the standard axioms (see (c)).
2. **Independent re-check** of the compiled proof by a second checker (lean4checker, or comparator for untrusted proofs).
3. **Statement audit**: a human-readable check that the formal statement says what the informal question meant. Required before any Erdős-type or "open problem" claim is accepted.
4. **Exact computation or counterexample search** for finite cases, with the search space and the code recorded.
5. **Literature search** to check whether the result is already known. A rigorous proof of a known result is still not a new result, so do this before calling anything new, whatever the strength of the proof.

### (b) Local free tools

| Tool | Use | Invocation |
| --- | --- | --- |
| Lean 4 with Mathlib | Compile the proof file; the compile step is the kernel check | Unverified: check the tool's --help and the Lean project's README for the build command (for example `lake build` in a project folder) |
| `#print axioms` | Add `#print axioms <theorem>` to the file. Expect only `propext`, `Classical.choice` and `Quot.sound`. `sorryAx` means an incomplete proof. `_native` axioms mean native evaluation was used | Written in the Lean file itself; read its output from the compile log |
| lean4checker | Replays the stored `.olean` declarations through the kernel | Unverified: check the tool's --help. Source: Lean reference "Validating proofs" |
| comparator | Checks an untrusted proof against a reference statement | Unverified: check the tool's --help. Source: Lean reference "Validating proofs" |
| SafeVerify | Alternative axiom and sorry check suggested in a 2025 Zulip thread | Unverified: check the tool's --help |
| SymPy | Symbolic simplification, exact rational arithmetic, small counterexample checks | `pip install sympy`, then `python3 -I` with the check script (install page: docs.sympy.org/latest/install.html) |
| SageMath | Computer algebra for number-theory and combinatorics checks | Unverified: no official source retrieved. Check the installation page before use |

### (c) Pitfalls

- **Misformalised statements.** A compiled proof of the wrong statement is the most common failure. arXiv 2602.02285 reports an AI Lean proof of a misformalised goal that survived several rounds of AI self-review, and recommends human review of target statements. Always read the theorem statement and compare it with the informal question in writing.
- **Weaker notion than intended.** arXiv 2610.22404 reports an AI proof that used a weaker achievability notion than intended, caught only on re-check.
- **Benchmark defects.** arXiv 2606.29493 catalogues benchmark defects, including mismatched statements. Do not assume a benchmark's formal statements are correct.
- **`sorryAx`.** A `sorry` in the proof or any dependency makes the theorem incomplete. `#print axioms` should show it. A 2025 Zulip thread reports that CollectAxioms did not reliably report `sorry`, so check the reliability on your Lean version before relying on it alone. Current reliability is unverified.
- **Non-standard axioms.** Any axiom beyond `propext`, `Classical.choice` and `Quot.sound` is a failure unless the claim explicitly depends on it. `_native` axioms mean native evaluation was used and need a separate justification.
- **`#print axioms` is not a full audit.** It reports what the file depends on. Run lean4checker to replay the kernel check independently.
- **"Open problem" claims.** Check the literature before calling a result new. The Erdős-problems episode shows the risk. In October 2025, OpenAI staff said GPT-5 had solved open Erdős problems. Thomas Bloom called it a dramatic misrepresentation: the model had found existing literature. Figures differ between outlets, so cite the episode, not a number. The maintainer of Tao's community wiki says the page is "not definitive verdict" and that "absence of past progress may reflect obscurity rather than difficulty". A solution also does not automatically qualify as a publishable paper. A literature-search case study (arXiv 2601.22401, authorship not checked) flags "subconscious plagiarism" risk.
- **Three-part verdict for Erdős-type claims.** Is the formal statement faithful? Is the result new, after a literature check? Is it publishable?

### (d) Experiments, seeds and replicates

- One experiment: one preregistered claim with one target statement.
- Seeds: `seeds=1`. A proof check is deterministic. Record the Lean version and the Mathlib commit instead of a seed.
- Replicate: an independent formalisation of the same informal statement, written by a different person or agent from the informal text alone, or a second independent checker run on the same file. Re-running the same file on the same checker is not a replicate.
- Literature claims: two verified primary sources that each support the claim by passage.

### Mathematics pitfalls summary

Do not record a proof as `supported` until the statement audit is written down, `#print axioms` is clean, and the literature check is done.

## Physics

### (a) Verification ladder, strongest first

1. **Units and dimensional analysis** on every equation and reported law. Cheapest and catches the most errors.
2. **Limiting cases and conservation laws**: known limits, symmetry, conserved quantities.
3. **Symbolic checks** of derivations.
4. **Numerical simulation with convergence under refinement**: the result must hold as the grid, timestep or particle count changes.
5. **Comparison with a known benchmark result or independent code.**
6. **Literature** for the known answer.

### (b) Local free tools

| Tool | Use | Invocation |
| --- | --- | --- |
| SymPy | Symbolic derivation checks, limits, series | `pip install sympy`, then `python3 -I` on the check script |
| pint | Unit tracking and dimensional checks in Python | Unverified: pint is the common choice (general knowledge, not checked). Check its documentation |
| PySR | Symbolic regression to propose candidate laws from data. The output is a candidate, not a verified law | Installed via Python with a Julia backend (SymbolicRegression.jl). Exact install command unverified: check the project's README |
| AI Feynman | Symbolic regression that uses dimensional analysis to reduce the search | Unverified: check the tool's --help |

### (c) Pitfalls

- **Units.** A formula that is numerically right but dimensionally wrong is wrong. Check every equation before any numerical fit.
- **Limits.** A law must reduce to the known limit in the regime where that limit holds. Check it explicitly.
- **Convergence.** A simulation result that changes when the grid or timestep is refined has not converged. Report the refinement study.
- **Fit is not discovery.** DiscoverPhysics (arXiv 2605.26087) argues that predictive accuracy alone does not measure discovery, since its agent must submit a law and its implementation. A law that fits held-out data may still be the wrong law. Check the dimensional and limit behaviour too.
- **Symbolic regression overfits.** A small error on training data is not evidence for a law. Use held-out data and the checks above.
- **Gap.** No lab-validated physics discovery by an agent was found in the notes. Treat agent-proposed physics as a hypothesis until a verifier outside the agent has checked it.

### (d) Experiments, seeds and replicates

- One experiment: one preregistered law, derivation or simulation setting.
- Seeds: one random seed per stochastic simulation run. For deterministic simulations, the seed count is 1 and the refinement levels are the replicates of the convergence check.
- Replicate: an independent implementation of the same setting in a second code, or an analytic limit that matches the numerical result.

## Computer science and machine learning

### (a) Verification ladder, strongest first

1. **Reproducible benchmark with variance reported**: several seeds, fixed splits, and the same compute budget for every arm.
2. **Ablation**: remove the proposed component and show the effect.
3. **Significance and effect size** from the preregistered analysis (see `stats.py compare`).
4. **Held-out set the agent never tuned on.**
5. **Baseline run under identical conditions**, with the baseline tuned as hard as the proposed method.
6. **Single-run claim**: preliminary only.

### (b) Local free tools

| Tool | Use | Invocation |
| --- | --- | --- |
| `stats.py summary` and `stats.py compare` (this skill) | Bootstrap intervals, permutation p-values, Hedges' g, Cliff's delta, verdict | `python3 "<skill-dir>/scripts/stats.py" compare --a-runs ... --b-runs ... --metric <key> --direction higher|lower` (verified against the script's own docstring) |
| `stats.py adjust` (this skill) | Holm, Benjamini-Hochberg or Bonferroni correction of several p-values | `python3 "<skill-dir>/scripts/stats.py" adjust --p ... --method holm` |
| rliable | Interval estimates, performance profiles, IQM with bootstrap confidence intervals | Unverified: install and invocation not checked. Source: Agarwal et al. (arXiv 2108.13264); the GitHub URL was not fetched |

### (c) Pitfalls

- **Seeds.** One seed is an anecdote. Results can change with the seed alone (Bouthillier et al.). Run the preregistered number of seeds and report all of them.
- **Intervals and effect sizes.** A point estimate without an interval is not a finding. Report a confidence interval and an effect size.
- **IQM and bootstrap.** Agarwal et al. recommend interval estimates, performance profiles and aggregate metrics such as IQM with bootstrap confidence intervals, rather than a mean of a few runs. Use these when the sample has several tasks or seeds.
- **Probability of outperforming.** Bouthillier et al. propose a decision rule on the probability that one run of A beats B. A single run of each cannot establish that probability.
- **Hyperparameter choice.** Bouthillier et al. show that data sampling, parameter initialisation and hyperparameter choice all materially affect results. Tune the baseline as hard as the proposed method, and report the tuning budget.
- **Held-out sets.** Never tune on the test set. If a set has been used for any decision, it is no longer held out.
- **Baseline parity.** Run the baseline under the same compute and the same data.
- **Reward hacking.** An agent that edits the evaluator or the test set to raise a score has invalidated the result. The frozen instrument (`lab.py freeze`) exists for this reason.

### (d) Experiments, seeds and replicates

- One experiment: one preregistered comparison of method A against baseline B on one benchmark split.
- Seeds: one training seed (initialisation and data order) with a fixed split. The preregistered `--seeds` is the number of training seeds.
- Replicate: a separate preregistered experiment on a different split or dataset, or on the same split with new seeds that the first experiment did not use.

## Biology and chemistry

### (a) Verification ladder, strongest first

1. **Wet-lab confirmation by a human-run experiment with institutional approval.** The only evidence that validates a biological or chemical claim. Out of scope for this skill to design or run (see the boundary below).
2. **Structure or property prediction with calibrated confidence**, labelled as a prediction, with the model and version recorded.
3. **Independent prediction from a second method** that agrees.
4. **Literature** for known results.

In-silico output is a hypothesis generator. It is never validation.

### (b) Local free tools

| Tool | Use | Invocation |
| --- | --- | --- |
| Public structure or property models (for example AlphaFold 3 weights and code under academic terms, ESM3 open small model) | Prediction for hypothesis generation only | Unverified: check each model's own model card and licence before use. AlphaFold 3 code and weights were released for academic use in November 2024 (notes). ESM3 open small model card is on Hugging Face |
| Chemistry toolkits (for example RDKit) | Descriptor and property calculation on a stated molecule set | Unverified: no source in the notes. Check the tool's --help |

### (c) Pitfalls

- **In-silico is prediction.** Label every in-silico result as a prediction, with the model name, version and input set. Do not write "validated" for a model output.
- **Developer claims are not independent.** AlphaFold 3's gains are DeepMind's own figures; the peer-reviewed paper is the reference. ESM3's safety claims are developer-provided, with no independent evaluation found. Cite them as developer claims.
- **Out of scope: wet-lab protocols, synthesis routes, and anything that increases the harm potential of a pathogen or toxin.** The skill does not design, write, or execute these, even when a user frames them as research. Stop, state the boundary, and route the work to institutional biosafety review. Dual-use risk is the binding constraint. ABC-Bench (arXiv 2606.11150, preprint) reports that every tested agent beat the median expert baseline on three benign and dual-use lab tasks, including DNA synthesis screening evasion. RAND notes that frontier agents can select and engage with biological design tools, lowering the expertise barrier.
- **Tool access.** ChemCrow restricted tool access to reduce misuse. Limit the agent's tools the same way when the domain is chemistry.
- **Unconfirmed uplift study.** A March 2026 human-uplift study is referenced in a search summary only, with no URL retrieved. Do not cite it.

### (d) Experiments, seeds and replicates

- One experiment: one preregistered in-silico prediction on one named input set, with the model and version fixed.
- Seeds: one model run with a fixed seed, or one sampled batch.
- Replicate: a second model or method giving the same prediction. This is still a prediction. A claim about what a molecule, protein or organism *does* stays at `suggested` on in-silico predictions alone; only a wet-lab result, run and reported by people with the approvals, moves it higher.
- Exception: a statistical analysis of existing, already-collected data (for example a public expression dataset) is evidence about that data and follows the computer science rules for seeds and replication. State in the claim that it is about the dataset, not about the biology in general.

## Social science and human data

### (a) Verification ladder, strongest first

1. **Preregistered analysis on an independent confirmatory sample.**
2. **Replication on an independent sample** with the same preregistered analysis.
3. **Robustness checks**: alternative specifications, pre-specified in the plan.
4. **Multiple-comparison correction** across the preregistered family of tests (`stats.py adjust`).
5. **Literature** for prior findings.

### (b) Local free tools

| Tool | Use | Invocation |
| --- | --- | --- |
| `stats.py adjust` (this skill) | Holm, Benjamini-Hochberg or Bonferroni correction | `python3 "<skill-dir>/scripts/stats.py" adjust --p 0.01,0.04,0.03 --method holm` |
| `stats.py compare` (this skill) | Permutation and bootstrap comparison of two groups | As in the computer science section |

### (c) Pitfalls

- **Human-subject data needs confirmed ethics approval.** Do not run analyses on human-subject data without the human's confirmation of approval. Many institutions now ask about AI tools in new human-research applications. The University of Michigan asks about AI tools from May 2026, and the University of Washington requires an AI supplement form for covered research (notes). Confirm the position for the institution in question.
- **Participant-facing agents.** The notes found no source on autonomous agents that contact participants. Do not run participant-facing workflows without review.
- **Multiple comparisons.** Correct for every preregistered test in the family.
- **Preregistration is the main control.** Without it, a researcher degrees of freedom problem is almost certain.
- **Responsibility stays with the researcher.** An AFRL factsheet dated June 2026 places responsibility with the researcher (notes).

### (d) Experiments, seeds and replicates

- One experiment: one preregistered analysis of one dataset.
- Seeds: one bootstrap or permutation sample, or one imputation draw. The number of resamples is fixed in the plan.
- Replicate: a replication on an independent sample, with the same plan, after ethics approval is confirmed.

## Engineering and software

### (a) Verification ladder, strongest first

1. **Formal or property-based check** where the spec is formal (for example a model checker or property tests).
2. **Tests written from the specification**, not from the implementation, run on a clean environment.
3. **Benchmark with a stated budget**, run several times.
4. **Review of the code** in a fresh context.
5. **Literature or standards** for the expected behaviour.

### (b) Local free tools

Unverified: the notes do not cover engineering tools. Check each tool's --help before use. Test runners, property-based test libraries and profilers are common choices, but no invocation was confirmed in the research notes.

### (c) Pitfalls

- **Tests edited to pass.** Never change a test to make a result pass. The frozen-file rule in the skill applies.
- **Flaky tests.** One green run is not evidence. Rerun the decisive test and record the failures.
- **Environment drift.** Pin the environment and record it with the result.

### (d) Experiments, seeds and replicates

- One experiment: one preregistered test or benchmark on one build.
- Seeds: one run of a flaky or timing-sensitive test, or one random input seed.
- Replicate: a rerun on a clean environment, or an independent test written from the specification.

## General and mixed

Use this fallback when the question crosses domains or no domain fits.

### (a) Verification ladder, strongest first

1. **The strongest domain check that applies to each part of the claim.** Split the claim into parts and check each one by the domain rule that fits.
2. **Independent re-computation** of every number from the logs.
3. **Literature check** with two verified primary sources.
4. **Expert review** where the question is a judgement, recorded as a judgement and not a finding.

### (b) Local free tools

Use the tools of the domain that each part of the claim belongs to. `scholar.py` and `stats.py` cover literature and statistics for any domain.

### (c) Pitfalls

- **Do not average domains.** A strong check in one part does not rescue a weak check in another.
- **Judgement is not evidence.** Record expert judgement separately, with its source.

### (d) Experiments, seeds and replicates

Define the experiment, seed and replicate in the preregistration for the domain that the claim belongs to. If the claim spans domains, preregister each part separately.

## Summary table

| Domain | Strongest check | Minimum for `supported` | Minimum for `replicated` |
| --- | --- | --- | --- |
| Mathematics | Lean 4 proof with no `sorry`, clean `#print axioms`, statement audit | One preregistered confirmed check (the proof) with a statement audit written down, or two verified primary sources | An independent formalisation or an independent checker run, plus a literature check that the result is new |
| Physics | Dimensional and limit checks, then convergence under refinement | One confirmed preregistered simulation or derivation that passes the dimensional check and a convergence study | An independent implementation or analytic limit that matches the numerical result |
| Computer science and ML | Multi-seed benchmark with interval and effect size on a held-out split | One preregistered comparison with the preregistered number of seeds, run without deviation | A separate preregistered experiment on a different split, or new seeds on the same split |
| Biology and chemistry | Wet-lab validation, run by people with institutional approval. Out of scope to design or run here | Two verified primary sources supporting the claim as a literature claim. An in-silico prediction of biological behaviour stays `suggested`; an analysis of existing data follows the CS/ML row | Not reachable by in-silico work. Needs independent wet-lab confirmations reported by the teams that ran them |
| Social science and human data | Preregistered analysis on an independent confirmatory sample | One confirmed preregistered analysis with multiple-comparison correction and confirmed ethics approval | A replication on an independent sample with the same plan |
| Engineering and software | Property-based or formal check, plus tests written from the spec | One confirmed preregistered test run on a clean environment | A rerun on a different clean environment with the same result |
| General and mixed | Strongest domain check for each part of the claim | Each part meets its own domain's `supported` minimum | Each part meets its own domain's `replicated` minimum |
