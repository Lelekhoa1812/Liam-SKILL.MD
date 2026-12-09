# Statistics behind bench_compare.py

## Contents
- What the script computes
- The verdict rule
- Exit codes and refusals
- How many samples to collect
- Limits of the method
- Using it in CI

## What the script computes

For each side (baseline and candidate):

- **n**: the count of finite samples.
- **median**: the 50th percentile.
- **p95**: the 95th percentile.
- **Q1, Q3, IQR**: the 25th and 75th percentiles and their difference, the spread of the middle half.

**Percentile method.** Values are sorted, and a percentile p sits at position (n - 1) x p, interpolated linearly between the two neighbouring order statistics. This is the Hyndman and Fan type 7 method, which the NumPy documentation names as its default `linear` method. Other tools use other methods, so when two numbers from different tools differ slightly, check their method before concluding anything.

**Difference in medians.** The script resamples each side with replacement, many times (default 10,000), computes the difference of the two medians each time, and reports the 2.5th and 97.5th percentiles of those differences as a 95 percent interval. Resampling with replacement is the bootstrap idea from Efron's 1979 paper; the percentile-interval details are standard practice, not taken from that paper, so check a statistics text before citing a specific variant.

**Reproducibility.** The random generator is seeded (`--seed`, default 0), so the same inputs and seed give the same numbers. Change the seed to check that the verdict does not depend on it.

**Relative change.** The change in median divided by the baseline median. The baseline median must be above zero.

## The verdict rule

The script expresses every change as "badness": for lower-is-better metrics, a positive change is worse; for higher-is-better, the sign flips. Then:

- **slower** when the whole interval lies above `+min_effect`;
- **faster** when the whole interval lies below `-min_effect`;
- **no detectable difference** otherwise.

Reason: a verdict needs both a plausible change and enough certainty that the change is larger than the threshold. A point estimate beyond the threshold with an interval that crosses it is not enough.

`--min-effect` is a fraction: 0.05 means 5 percent. Set it from the budget before the test, not after looking at the result.

## Exit codes and refusals

- **0**: not a regression (faster or no detectable difference).
- **1**: the candidate is slower beyond `--min-effect`. Use this to fail a CI job.
- **2**: usage error or refused input. This covers fewer than 5 samples on either side, any non-numeric or non-finite value, an empty or unreadable file, a baseline median of zero or less, `--iterations` below 100, a negative `--min-effect`, and both direction flags together.

Input formats: one number per line, or a JSON array of numbers. Blank lines are ignored. Booleans and strings inside a JSON array are refused.

## How many samples to collect

- The script's floor is 5 per side, set so the refusal is clear. Five is not a recommendation for a real decision.
- The Go benchstat docs recommend at least 10 runs and ideally 20. Use that as a starting point, and add runs while the baseline spread (IQR) is wide relative to the minimum effect.
- Plan the run count from the baseline spread: if the IQR is larger than the minimum effect, collect more samples before concluding.

## Limits of the method

- The interval describes the noise in these runs on this machine. It does not prove the change holds in production, under another load, or on other hardware.
- "No detectable difference" does not mean "no change". With few samples, a real change can fail to clear the interval. Report the interval, not only the verdict.
- Bootstrapping a median with small samples is rough. Treat tight conclusions from n near 5 with caution.
- Samples must be independent. Repeated runs that share a warm cache are not fully independent, so note the cache state in the baseline record.
- The script compares two files. It does not check that the two were taken under the same conditions. Record the conditions yourself.

## Using it in CI

1. Run the baseline and the candidate on the same runner type, interleaved, and write each side to its own file.
2. Run `bench_compare.py baseline.txt candidate.txt --min-effect <budget fraction>`.
3. Fail the job on exit code 1. Treat exit code 2 as a broken benchmark, not a pass.
4. Keep the command, seed and iteration count in the repository so a reviewer can rerun it.

Shared CI runners are noisy. If the interval is too wide to decide, prefer more runs or a dedicated runner over a looser `--min-effect`.
