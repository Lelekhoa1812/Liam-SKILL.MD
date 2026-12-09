# Measurement traps

## Contents
- Debug and unoptimised builds
- Cold versus warm caches
- Coordinated omission in load tests
- Averages hiding tails
- Minimum versus mean
- Micro-benchmarks the optimiser deletes
- Noisy machines and drift
- Significant is not large

Each trap below lists the mistake, why it changes the answer, and what to do.

## Debug and unoptimised builds

- **Mistake**: measuring a debug build, or a build without the optimisation flags the release uses.
- **Why it matters**: the hot spots differ. An optimised build can inline or remove the code you are tuning, so a win in the debug build may not exist in production.
- **Do**: build the same way you ship, and record the build command. Check your toolchain's documentation for its optimisation settings.

## Cold versus warm caches

- **Mistake**: comparing a cold run with a warm one, or mixing them in the same sample file.
- **Why it matters**: a cold cache pays for disk reads, connection setup, JIT compilation and lazy loading that a warm run does not. The two can differ by a large factor.
- **Do**: fix one state for the whole comparison, name it in the baseline notes, and when the production state is mixed, measure both states as separate budgets.

## Coordinated omission in load tests

- **Mistake**: measuring latency with a closed-loop load generator, one that waits for each response before sending the next.
- **Why it matters**: when the server stalls, the generator sends fewer requests during the stall, so the slowest requests are not recorded. wrk2's README describes this as "high latency responses result in the load generator coordinating with the server", which means "most of the high latency artifacts exhibited by the measured server will be ignored".
- **Do**: send requests at a constant rate and measure each one from its intended send time. wrk2 is the reference implementation of that approach; its README describes "constant throughput load generation with latency measurement" and measuring "from the time the transmission should have occurred".
- **Term origin**: the term is associated with Gil Tene, who also wrote the HdrHistogram library. This is from a secondary search summary; see [sources.md](sources.md) for the status.

## Averages hiding tails

- **Mistake**: reporting only the mean or median.
- **Why it matters**: a 2 percent mean gain can coexist with a much worse 95th percentile. Users notice the tail. The web's field metrics are percentile-based: INP is assessed at the 75th percentile of page loads.
- **Do**: report median and p95 with the IQR of the baseline. Use the percentile your budget names.

## Minimum versus mean

- **Mistake**: reporting the mean and standard deviation of timing runs, or reporting the single fastest run as the result.
- **Why it matters**: the Python timeit docs say the minimum is "probably the only number you should be interested in" for a micro-benchmark, because slow results come from interference, not Python. The same docs then say to "look at the entire vector and apply common sense rather than statistics". Both halves matter: the minimum bounds how fast the code can run, and the full set shows whether the machine was noisy.
- **Do**: keep the whole sample set. Use the minimum only as a lower-bound check, and use the median and percentiles for the verdict.

## Micro-benchmarks the optimiser deletes

- **Mistake**: timing a function whose result is never used.
- **Why it matters**: JMH's dead-code sample says compilers "are smart enough to deduce some computations are redundant and eliminate them completely", and it suggests returning the result so the work stays. Go's `testing` docs say a benchmark loop that could be optimised away needs protection, and `b.Loop` is the recommended form for new benchmarks.
- **Do**: return the value, or pass it to a sink the compiler cannot remove. Check the benchmark's time against a known-slow reference to confirm it is doing work.

## Noisy machines and drift

- **Mistake**: running the baseline in one block and the candidate in another, on a laptop with other work running.
- **Why it matters**: other processes and thermal state shift the numbers over minutes. A block run can make the candidate look faster because it ran at a cooler moment.
- **Do**: close heavy programs, keep the same power mode, and interleave baseline and candidate runs. The Go benchstat docs recommend interleaving before and after runs so noise spreads evenly over both sides.

## Significant is not large

- **Mistake**: treating a statistically significant change as important.
- **Why it matters**: with enough low-noise samples, very small changes become significant. The benchstat docs warn that "statistically significant" is not the same as "large".
- **Do**: decide the minimum effect that matters before the test, as the budget, and judge the result against it. `bench_compare.py` uses `--min-effect` for this.
