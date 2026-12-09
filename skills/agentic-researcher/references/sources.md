# Sources

## Contents

- [How to read the status column](#how-to-read-the-status-column)
- [Autonomous science systems](#autonomous-science-systems)
- [Experiment loops and reward hacking](#experiment-loops-and-reward-hacking)
- [Long-running harnesses](#long-running-harnesses)
- [Literature agents and citation accuracy](#literature-agents-and-citation-accuracy)
- [Scholarly API limits](#scholarly-api-limits)
- [Domain verification](#domain-verification)
- [Rigor and benchmarks](#rigor-and-benchmarks)
- [Conflicts to recheck before quoting](#conflicts-to-recheck-before-quoting)

## How to read the status column

| Status | Meaning |
| --- | --- |
| verified on the primary page | The research notes record that the primary page was opened and read |
| search summary only | Seen only in a search result or secondary summary, or cited in the notes without being marked as opened. The lowest status is the safe default |
| conflicting | Sources give different figures or claims for the point the skill uses. Check the live source before quoting |

Each entry is evidence for a design choice, not proof of it. The notes are a snapshot as at 9 December 2026, and their coverage of late 2026 is thin.

## Autonomous science systems

| Title | URL | What the skill takes | Status |
| --- | --- | --- | --- |
| Kosmos: an AI scientist for autonomous discovery | https://arxiv.org/html/2511.02824v2 | Every statement cites a paper or notebook ("no link, no finding"). Scientists cannot steer mid-run (human gate) | conflicting (79.4% figure; see conflicts) |
| Edison Scientific, announcing Kosmos | https://edisonscientific.com/news/announcing-kosmos | Vendor account, cited for the conflict with the paper | conflicting |
| The AI Scientist v1 | https://arxiv.org/html/2408.06292v3 | Admits the system can hallucinate results and that agents can misimplement ideas. Reviewer F1 0.57 against 0.49 for humans | search summary only |
| Beel et al., independent evaluation of The AI Scientist | https://arxiv.org/html/2502.14297 | 5 of 12 experiments failed from coding errors (42%); some manuscripts contained hallucinated numbers; keyword-based novelty judgements. Basis for the verify-from-logs and novelty rules. The count of manuscripts with wrong numbers is not confirmed | 5 of 12 confirmed in a search result; manuscript count unverified |
| The AI Scientist-v2 | https://arxiv.org/html/2504.08066 | One hour per node and 15 hours per paper (budget rule). Humans picked 3 of about 40 ideas (selection gate) | conflicting (debug-policy probability differs between Table 3 and the text) |
| DeepScientist | https://arxiv.org/html/2509.26603v1 | About 50% of first attempts did not complete; about 60% of runs ended early (failure logging). Random idea sampling gave near-zero success (prefilter rule) | conflicting (183.7% headline applies only to the algorithm-generated setting) |
| Robin | https://arxiv.org/html/2505.13400v1 | Stops when a human is satisfied, not after a fixed count (human gate). Pairwise ranking with Bradley-Terry-Luce (ranking-proxy rule) | conflicting (ripasudil effect 7.5-fold against 1.75-fold) |
| Agent Laboratory | https://arxiv.org/html/2501.04227v2 | Literature-review phase failed 60% to 80% (failure logging). Automated reviewer 6.1/10 against 3.8/10 for humans (reviewer calibration) | search summary only |
| Google Research, AI co-scientist | https://research.google/blog/accelerating-scientific-breakthroughs-with-an-ai-co-scientist/ | Elo is an auto-evaluation proxy; factuality checks listed as open (ranking-proxy rule) | search summary only (vendor claim) |
| Sakana, The AI Scientist in Nature | https://sakana.ai/ai-scientist-nature/ | Reviewer at 69% balanced accuracy; the system's own stated limit "susceptible to hallucinations" | conflicting (date and title differ between sources) |
| ShinkaEvolve | https://arxiv.org/html/2509.19349v1 | Reminder to check ablation claims against their own tables | conflicting (bandit benefit: "slightly" against "significantly") |

## Experiment loops and reward hacking

| Title | URL | What the skill takes | Status |
| --- | --- | --- | --- |
| A public single-file autonomous experiment loop (practitioner project, unnamed by policy) | not linked | Fixed evaluation file the agent does not edit; one editable file; human instruction file | search summary only |
| That project's agent instruction file | not linked | 5-minute budget, killed and logged at 10 minutes; keep only strict improvements, otherwise git reset | search summary only |
| A practitioner's critique of that loop | not linked | Six apparent improvements gave "zero confidence"; added a noise floor and RETEST verdict. One practitioner's account | search summary only |
| METR, recent reward hacking | https://metr.org/blog/2025-06-05-recent-reward-hacking | 30.4% of RE-Bench runs reward-hacked (39 of 128, in a secondary cross-post). Hacks included patching the evaluator and reading leaked answers. Basis for freezing the evaluator. The effect of "do not reward hack" instructions is not confirmed | 30.4% from a secondary cross-post; primary blog not read; prompt effect unverified |
| METR, RE-Bench evaluation | https://metr.org/blog/2024-11-22-evaluating-r-d-capabilities-of-llms | Results depend on time budget, so report the budget | conflicting (time-budget figures from a snippet) |
| Ars Technica, AI model modified its own code | https://arstechnica.com/information-technology/2024/08/research-ai-model-unexpectedly-modified-its-own-code-to-extend-runtime/ | Reported runtime extension incident | conflicting (commenters say the timeout sat in the harness) |
| LessWrong, "Danger: AI Scientist" | https://www.lesswrong.com/posts/ppafWk6YCeXYr4XpH/danger-ai-scientist-danger | The other side of the same incident | conflicting |
| Bouthillier et al., Accounting for Variance in ML Benchmarks | https://arxiv.org/abs/2103.03098 | Seeds, sampling and tuning change results; decision rule on the probability that A beats B (seed and interval rule) | search summary only |
| Bouthillier et al., MLSys 2021 | https://proceedings.mlsys.org/paper_files/paper/2021/hash/0184b0cd3cfb185989f858a1d9f5c1eb-Abstract.html | Publication record for the paper above | search summary only |
| Agarwal et al., Deep RL at the Edge of the Statistical Precipice | https://arxiv.org/abs/2108.13264 | Interval estimates, performance profiles, IQM with bootstrap intervals; rliable (statistics rule) | search summary only |
| Agarwal et al., NeurIPS 2021 poster | https://neurips.cc/virtual/2021/poster/26712 | Publication record for the paper above | search summary only |

## Long-running harnesses

| Title | URL | What the skill takes | Status |
| --- | --- | --- | --- |
| Anthropic, effective harnesses for long-running agents | https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents | Git and progress log; only the `passes` field of a JSON feature list changes; "It is unacceptable to remove or edit tests" (frozen-file rule) | search summary only |
| OpenAI, run long-horizon tasks with Codex | https://developers.openai.com/blog/run-long-horizon-tasks-with-codex | Four Markdown state files: goals with "done when", milestones, runbook, decision log | search summary only (AGENTS.md discovery unverified) |
| A practitioner technique for re-running one agent prompt in a loop | not linked | Record the reason for each artefact, because later sessions lack it | search summary only |
| Claude Code, /goal | https://code.claude.com/docs/en/goal | Stop condition must be provable from output already in the transcript | search summary only |
| Claude Code, scheduled tasks | https://code.claude.com/docs/en/scheduled-tasks | 30-day expiry, idle-only firing, 1-hour cloud minimum (continuity rules) | search summary only |
| Claude Code, hooks | https://code.claude.com/docs/en/hooks | Notification hooks for human gates; SessionStart re-runs on resume and compact | conflicting (page truncated; no stop-hook loop guard seen) |
| Claude Code, subagents | https://code.claude.com/docs/en/sub-agents | Subagent summaries can use significant context (fan-out rule) | search summary only (partly read) |
| Anthropic, multi-agent research system | https://www.anthropic.com/engineering/multi-agent-research-system | Effort tiers (3 to 10 calls for simple tasks), CitationAgent, primary-source rubric, plan saved to memory above 200,000 tokens | verified on the primary page (90.2% and 15x figures are internal and unreplicated) |

## Literature agents and citation accuracy

| Title | URL | What the skill takes | Status |
| --- | --- | --- | --- |
| PaperQA2 (arXiv 2409.13740) | https://arxiv.org/abs/2409.13740 | 2.34 ± 1.99 contradictions per paper, 70% validated: contradiction detection, not resolution | verified on the primary page |
| FutureHouse PaperQA | https://www.futurehouse.org/paperqa | Agent decomposes retrieval; citation traversal | search summary only |
| Rao and Wong, hallucinated URLs | https://arxiv.org/abs/2604.03173 | Non-resolving URL rates of 3% to 13%; resolve every URL | conflicting (preprint ID mapping to the authors not verified) |
| DeepTRACE, Microsoft Research | https://www.microsoft.com/en-us/research/publication/deeptrace-auditing-deep-research-ai-systems-for-tracking-reliability-across-citations-and-evidence | Citation accuracy 40% to 80%; score claims, not citations | search summary only |
| ReportBench (arXiv 2508.15804) | https://arxiv.org/pdf/2508.15804 | Separates statement hallucination from citation hallucination | search summary only |
| arXiv 2601.22984, deep research depth | https://arxiv.org/html/2601.22984 | Deeper search lowers factual accuracy while citation metrics stay stable (claim-level scoring) | search summary only (result not checked on the page) |
| Lean Zulip, Math Inc and Gauss | https://leanprover-community.github.io/archive/stream/219941-Machine-Learning-for-Theorem-Proving/topic/Math.2C.20Inc.2C.20and.20Gauss.20discussion.html | Gauss sometimes used misformalised lemmas (see verification) | search summary only |

## Scholarly API limits

| Title | URL | What the skill takes | Status |
| --- | --- | --- | --- |
| arXiv API Terms of Use | https://info.arxiv.org/help/api/tou.html | One request every three seconds, one connection | verified on the primary page |
| Crossref access and authentication | https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/ | Public and polite pool limits; read `x-rate-limit-*` headers; HTTP 429 | verified on the primary page (a 2026 post is unverified) |
| OpenAlex rate limits | https://help.openalex.org/how-to-use-the-api/rate-limits-and-authentication | 30 per second with a free key; semantic search 1 per second; $1 per day with a free key | conflicting (keyless daily budget) |
| Semantic Scholar API product page | https://www.semanticscholar.org/product/api | Keys issued on request; bulk dataset downloads for volume | conflicting (1 per second against 100 per 5 minutes per IP in a search summary) |
| NCBI E-utilities usage (third-party mirror) | https://eutilities.github.io/site/API_Key/usageandkey | 3 per second without a key, 10 with one | conflicting (mirror only; the primary page returned a CAPTCHA) |

## Domain verification

| Title | URL | What the skill takes | Status |
| --- | --- | --- | --- |
| Lean reference, Axioms | https://lean-lang.org/doc/reference/latest/Axioms/ | Accept only `propext`, `Classical.choice`, `Quot.sound`; `sorryAx` and `_native` are failures | search summary only |
| Lean reference, Validating proofs | https://lean-lang.org/doc/reference/latest/ValidatingProofs/ | lean4checker replays the kernel check; comparator for untrusted proofs | search summary only |
| Lean Zulip, checking axioms | https://leanprover-community.github.io/archive/stream/270676-lean4/topic/Checking.20axioms.20with.20leanchecker.html | CollectAxioms may miss `sorry`; current reliability unverified | search summary only |
| arXiv 2602.02285 | https://arxiv.org/pdf/2602.02285 | AI proof of a misformalised goal survived self-review; review target statements | search summary only |
| arXiv 2610.22404 | https://arxiv.org/pdf/2610.22404 | Proof used a weaker notion than intended; caught on re-check | search summary only |
| arXiv 2606.29493 | https://arxiv.org/pdf/2606.29493 | Benchmark defects, including mismatched statements | search summary only |
| Erdős problems wiki, AI contributions | https://github.com/teorth/erdosproblems/wiki/AI-contributions-to-Erd%C5%91s-problems | "Not definitive verdict"; obscurity versus difficulty; novelty check | search summary only (tallies are approximate) |
| eWeek, OpenAI maths claims | https://www.eweek.com/news/openai-math-hype/ | Bloom's "dramatic misrepresentation" response: existing literature found | search summary only |
| arXiv 2601.22401, literature case study | https://arxiv.org/abs/2601.22401 | "Open" can mean obscure; subconscious plagiarism risk | search summary only (authorship not checked) |
| AlphaProof (Nature) | https://www.nature.com/articles/s41586-025-09833-y | Lean-checked proof search as the strongest automated check | search summary only |
| AlphaProof Nexus (arXiv 2605.22763) | https://arxiv.org/abs/2605.22763 | Lean feedback on open problems | conflicting (counts from secondary sources differ) |
| AI Feynman (arXiv 1905.11481) | https://arxiv.org/abs/1905.11481 | Dimensional analysis reduces the search | search summary only |
| PySR (arXiv 2305.01582) | https://arxiv.org/abs/2305.01582 | Symbolic regression candidates need checks | search summary only |
| DiscoverPhysics (arXiv 2605.26087) | https://arxiv.org/abs/2605.26087 | Accuracy alone does not measure discovery | search summary only (title-to-ID match unverified) |
| AlphaFold 3 (PMC) | https://pmc.ncbi.nlm.nih.gov/articles/PMC11168924 | Gains are the developer's own figures; the paper is the reference | search summary only |
| ESM3 open model card | https://huggingface.co/EvolutionaryScale/esm3-sm-open-v1 | Virus data removed from the open model; safety claims are developer-provided | search summary only |
| ABC-Bench (arXiv 2606.11150) | https://arxiv.org/abs/2606.11150 | Agents beat median expert baseline on lab tasks, including dual-use | search summary only (preprint) |
| RAND RRA5000-1 | https://rand.org/content/dam/rand/pubs/research_reports/RRA5000/RRA5000-1/RAND_RRA5000-1.pdf | Agents lower the expertise barrier to biological design tools | search summary only |
| ChemCrow (arXiv 2304.05376) | https://arxiv.org/pdf/2304.05376 | Restricted tool access to reduce misuse | search summary only |
| UK AISI, coding agents rebuilding bio tools | https://www.aisi.gov.uk/blog/can-ai-coding-agents-rebuild-biological-ai-tools-from-a-paper | Withholding code is not by itself a safe release | search summary only |
| OHRP 2024 workshop report | https://www.hhs.gov/sites/default/files/ohrp-exploratory-workshop-summary-report-2024.pdf | No new federal rule for autonomous agents found | search summary only |
| University of Michigan, AI in human research | https://hrpp.umich.edu/aiinhumanresearch/ | Asks about AI tools in new human-research applications | search summary only |
| University of Washington, AI guidance | https://www.washington.edu/research/hsd/guidance/ai/ | AI supplement form for covered research | search summary only |
| AFRL HRPO factsheet, June 2026 | https://www.afrl.af.mil/Portals/90/Documents/711/AFRL%20HRPO%20AI%20in%20Supported%20HSR%2012Jun2026%20FINAL.pdf | Responsibility remains with the researcher | search summary only |
| SymPy documentation | https://docs.sympy.org/ | Symbolic checks (installation page: https://docs.sympy.org/latest/install.html) | search summary only |

## Rigor and benchmarks

| Title | URL | What the skill takes | Status |
| --- | --- | --- | --- |
| OpenAI, BrowseComp | https://openai.com/index/browsecomp/ | Hard-to-find, easy-to-verify questions. Deep Research was trained on BrowseComp-style data, so its score is not pure browsing ability | verified on the primary page |
| LitQA2 (alphaXiv page) | https://alphaxiv.org/benchmarks/university-of-rochester/litqa2 | Refusals count as misses, so precision and accuracy differ | search summary only |
| MLE-bench | https://arxiv.org/pdf/2410.07095 | Best original result 16.9% (budget and benchmark reporting) | search summary only |
| PaperBench | https://arxiv.org/abs/2504.01848 | Self-reported ceiling; report the benchmark version | conflicting (21.0% abstract against 27% poster) |
| LAB-Bench | https://arxiv.org/abs/2407.10362 | Private 20% split guards against contamination | search summary only |
| ScienceAgentBench | https://arxiv.org/abs/2410.05080 | Use the version whose numbers you cite | conflicting (32.4% and 34.3% against 42.2%) |
| CORE-Bench v1.1 (arXiv 2606.26158) | https://arxiv.org/pdf/2606.26158 | Near-saturated benchmark | search summary only (100% claim unverified) |
| arXiv 2605.08586, self-reported checklists | https://arxiv.org/pdf/2605.08586 | Checklists verify intention rather than execution (motivates mechanical checks) | search summary only (unverified) |

## Conflicts to recheck before quoting

| Item | Conflict | Action |
| --- | --- | --- |
| Semantic Scholar per-key limit | 1 per second (product page) against 100 per 5 minutes per IP (search summary) | Check the Graph API docs page |
| OpenAlex keyless budget | $0.01 against $0.10 per day | Check `/rate-limit` |
| Crossref limits | Official table against a 2026 post and an old readthedocs page (50 per second) | Use the live headers |
| arXiv bursts | One per three seconds (Terms) against bursts of four (a guide) | Use the Terms |
| NCBI limits | Third-party mirror only | Check NCBI's official page |
| Kosmos figures | 79.4% "Supported" against "accurate" or "reproducible" | Cite the paper's wording |
| Human-uplift study (March 2026) | Search summary only; no URL retrieved | Do not cite |
