# Script reference

All four scripts use only the Python standard library (3.8 or later), print JSON, and have `--help`. `<skill-dir>` is the folder holding `SKILL.md`. Run them from the project root.

## lab.py: the workspace ledger

Workspace: `--root` (default `.research`, or `$RESEARCH_ROOT`). Exit codes: 0 ok, 1 missing or unreadable workspace, 2 bad arguments, 3 refused by the research rules (read the message, fix the cause, do not retry unchanged).

| Command | Purpose | Refuses when |
| --- | --- | --- |
| `init --question Q --domain D --success S ... [--digest-every 3 --digest-hours 24 --stall-after 2]` | create the workspace, charter and ledger; `--force` moves the old ledger, experiments and digests to `archive/<timestamp>/` and starts over | a ledger exists without `--force` |
| `brief` | resume summary and decision; start every session with it | |
| `decide` | next move: continue, checkpoint, pivot, milestone, await_human, stopped | never refuses; never a budget stop |
| `audit` | re-check every grade, frozen hash and plan lock; exit 3 on errors | |
| `stage <Stage> done\|failed\|skipped --summary S [--findings N] [--progress yes\|no --signature S]` | record a cycle stage | out of order; summary under 12 characters; forbidden skip; Evaluate/Audit without findings; Revalidate without progress; passing Revalidate after an unrepaired Execute or Test failure; Evaluate done while an experiment preregistered this cycle has no result; programme stopped |
| `hyp add --statement --prediction --falsifier [--prior 0.5 --value high\|medium\|low --parent H-n]` | add a hypothesis | missing falsifier or prediction; prior outside (0, 1) |
| `hyp set H-n --status open\|supported\|refuted\|inconclusive\|parked --reason R` | update a hypothesis | supported without a confirmed result, or while a refuted one exists; refuted without a refuted result |
| `hyp list [--open]` | list, or rank open ones by expected information | |
| `prereg --hypothesis H-n --metric M --prediction P --analysis A [--seeds 3 --command C --controls X]` | write and hash-lock `experiments/E-n/plan.md` | hypothesis unknown, not open, or blocked by a pending question |
| `amend E-n --reason R` | record a deviation from the locked plan (caps the grade at suggested) | |
| `result E-n --outcome confirmed\|refuted\|inconclusive\|invalid --summary S [--metric-key K] [--value V] --run run.json ... [--baseline-run run.json ...]` | record a result (one per experiment; another only after `invalid`); the record's `pool_with` lists earlier experiments on the same hypothesis whose runs belong in the reported estimate; with `--baseline-run`, the value is the paired mean of variant minus baseline per seed (`contrast` says so), so an effect is never a pooled mean of both arms | a result already exists that is not invalid; plan changed since lock; frozen file changed; confirmed or refuted without runs, with failed or timed-out runs, with runs not made under this plan (`runner.py --plan`), or with runs that did not fingerprint a frozen file; `--value` without `--metric-key`, or disagreeing with the logged mean |
| `freeze --file F ... --reason R [--approved Q-n]` | lock evaluator, tests or data by hash; re-freezing a file that changed needs the human's approval, like `unfreeze` | file missing; a changed file re-frozen without an approved question that names it |
| `unfreeze --file F --approved Q-n` | release a frozen file | the question is unanswered, or its text does not name each file |
| `source add --title T (--url\|--doi\|--arxiv) [--status verified\|unverified\|mismatch\|retracted --how H]` | add a source | verified without `--how` |
| `source set S-n --status ... [--how H]` | update a source's status | |
| `claim add --statement S --evidence E-1,S-2 --grade G` | add a graded claim | grade above what the evidence allows (the message says why) |
| `claim set C-n --grade G [--evidence ...]` | regrade or add evidence | same |
| `claim audit C-n --verdict pass\|fail --notes N [--by who] [--independent]` | record an adversarial audit; established needs a passing `--independent` one | notes under 12 characters; `--independent` without a `--by` naming a separate reviewer |
| `ask --question Q --options "A\|B\|C" [--blocking --branch H-n,...]` | register a question for the human | fewer than two options |
| `answer Q-n --choice C --verbatim "<their reply>" [--via structured-tool\|chat-fallback\|standing-instruction]` | record the human's answer with their own words | already answered; a choice that is not an offered option or `Other: ...`; no verbatim reply |
| `criterion add --text T` / `criterion met K-n --evidence C-n` / `criterion drop K-n --reason R --approved Q-n [--duplicate-of K-m]` | success criteria; drop withdraws one, and the record stays | evidence claim below supported; drop without an answered question that names K-n first; dropping the last live criterion |
| `digest [--write] [--text]` | summarise since the last digest; `--write` saves `digests/D-n.md` | |
| `stop --reason R` / `resume [--reason R] [--approved Q-n]` | the human pauses or resumes | resume after a human stop without an answered question that mentions resuming |
| `note --text T [--kind note\|pivot\|dead-end\|insight\|risk]` | free log entry | |

Grade rules: see the table in `SKILL.md`. Hypothesis ranking score: `prior × (1 − prior) × value weight ÷ (1 + attempts)`, so uncertain, valuable, untried ideas come first.

## runner.py: reproducible runs

```bash
runner.py --out <runs-folder> [--plan plan.md] [--seeds 1-5] [--timeout SECONDS] [--input FILE ...] [--env NAME ...] [--cwd DIR] -- <command ...>
```

Writes `<out>/seed-<seed>-<timestamp>/run.json`, `stdout.txt` and `stderr.txt` per seed. The command gets `RESEARCH_SEED`, `RESEARCH_RUN_DIR` and `PYTHONHASHSEED`; it writes `metrics.json` into `RESEARCH_RUN_DIR` to have metrics recorded. On timeout the whole process group is terminated. `--env` records named variables and refuses names that look like secrets (key, token, secret, password, credential, auth, cookie, session, private, DSN) and values holding `user:password@` in a URL. Exit codes: 0 all runs succeeded, 1 usage, 4 a run failed or timed out.

## stats.py: honest comparisons

```bash
stats.py summary --values 1,2,3 | --file data.csv --column x | --runs run.json ... --metric m
stats.py compare (--a-values|--a-file|--a-runs) ... (--b-values|--b-file|--b-runs) ... --direction higher|lower [--paired] [--metric m] [--sesoi d]
stats.py adjust --p 0.01,0.04 --method holm|bh|bonferroni [--alpha 0.05]
stats.py runs --runs run.json ... --metric m
```

`compare` returns the difference, its bootstrap confidence interval, a permutation p-value, Hedges' g, Cliff's delta and a verdict: `better`, `worse` or `no_detectable_difference` (the interval contains zero). With `--sesoi d` (the smallest effect of interest, in metric units) it adds `meaningful` (the interval clears `d` in the better direction), the verdict `equivalent` when the whole interval lies within ±`d`, and a `runs_hint` estimating the runs per arm needed when the interval is still too wide. It refuses fewer than two values per arm, failed runs, repeated seeds, and NaN, infinite or non-numeric values (a CSV column with `NA` rows is refused, not silently filtered). With `--paired` and run files on both sides, pairs are matched by recorded seed and mismatched seed sets are refused. `ci_excludes_zero` is reported alongside the verdict, so an `equivalent` verdict still shows whether the difference was statistically detectable. `--seed` (default 0) makes resampling reproducible; `--reps` (default 10000) and `--level` (default 0.95) are adjustable.

## scholar.py: citation checks

```bash
scholar.py verify --doi 10.xxxx/yyy [--title T] [--no-retraction-check]
scholar.py verify --arxiv 2401.01234 [--title T]
scholar.py verify --title T [--year Y]
scholar.py batch refs.jsonl
scholar.py search "query" --source openalex|arxiv|crossref [--limit 10]
```

Verdicts: `verified`, `exists` (found, but no title was given or the retraction check could not run; not enough for `verified` in the ledger), `mismatch`, `retracted`, `not_found`, `error`. Exit codes: 0 all verified or exist, 1 usage or network error, 5 a citation is mismatched, retracted or not found. Optional key from the environment: `OPENALEX_API_KEY`. The script waits at least three seconds between arXiv calls and backs off on HTTP 429.
