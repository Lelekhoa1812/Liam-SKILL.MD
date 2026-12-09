# Sources

Each row lists a source, the URL, and the claim it supported in this skill. "Verified" means the page was read and the claim is in it. Anything not listed here is either common practice or marked "check before use" in the skill.

| Source | URL | Supported |
| --- | --- | --- |
| Python timeit documentation | https://docs.python.org/3/library/timeit.html | The minimum of repeated runs is the lower bound; slower values come from interference; "look at the entire vector"; repeat default is 5 (verified). |
| Python tracemalloc documentation | https://docs.python.org/3/library/tracemalloc.html | Traces Python allocations; start early by environment variable or `tracemalloc.start()`; default stores one frame; snapshots exclude earlier allocations; `take_snapshot` and `statistics` (verified). |
| Python profile documentation | https://docs.python.org/3/library/profile.html | Only partly read: the fetched page did not show the cProfile command line or the pstats sort keys. The `-o` form and sort keys in the skill are marked "check with --help". |
| Node.js CLI documentation | https://nodejs.org/api/cli.html | `--cpu-prof`, `--cpu-prof-dir`, `--cpu-prof-name`, default file name, `${pid}` template, stable from v22.4.0 and v20.16.0 (verified). |
| NumPy percentile reference | https://numpy.org/doc/stable/reference/generated/numpy.percentile.html | Default method is `linear`, which corresponds to Hyndman and Fan type 7 (verified). |
| wrk2 repository (Gil Tene) | https://github.com/giltene/wrk2 | Definition of coordinated omission in the README; constant-throughput load and latency measured from intended send time (verified). |
| Go testing package documentation | https://pkg.go.dev/testing | `b.Loop` prevents the compiler from optimising away the loop body; new benchmarks should prefer `B.Loop`; `b.ResetTimer` (verified). |
| JMH dead-code sample | https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java | Compilers can eliminate redundant computations; return the result to limit dead-code elimination; results are consumed by Blackholes (verified). |
| Go profiling blog | https://go.dev/blog/pprof | Benchmarks accept `-cpuprofile` and `-memprofile`; view with `go tool pprof <binary> <profile>` (verified). The `go test -bench . -cpuprofile` invocation was not in the page and is marked "check with go help testflag". |
| Go benchstat documentation | https://pkg.go.dev/golang.org/x/perf/cmd/benchstat | Run at least 10 times, ideally 20; interleave before and after runs; reports median and confidence interval; "statistically significant" is not "large" (verified). |
| Linux perf-record manual | https://man7.org/linux/man-pages/man1/perf-record.1.html | Any shell command can be profiled; `-F` sets frequency, `max` allowed; `-g` records call graphs (verified in the fetched manual text). The fetched text came through a summary tool; re-read the manual before quoting exact wording. |
| Chrome DevTools Performance docs | https://developer.chrome.com/docs/devtools/performance | The Performance panel records runtime performance; open DevTools, Performance tab, Record, stop (verified). |
| web.dev INP article | https://web.dev/articles/inp | INP good at or below 200 ms, poor above 500 ms, assessed at the 75th percentile of page loads (verified). |
| Efron 1979 paper | https://www.projecteuclid.org/euclid.aos/1176344552 | Origin of the bootstrap method, "Bootstrap Methods: Another Look at the Jackknife", Annals of Statistics 1979 (search result; abstract only). The percentile interval is not attributed to this paper in this skill. |

## Status of items that need a second check

- **Gil Tene and the term "coordinated omission"**: the attribution comes from a secondary search summary, not from a primary page. The skill says "associated with" and cites the wrk2 README for the definition. Confirm with his talk "How NOT to Measure Latency" before quoting him directly.
- **Bootstrap percentile interval**: the skill describes the method, but no fetched source verified the percentile-interval details. Check a statistics text before citing a particular variant.
- **Python cProfile flags and pstats load form**: not verified against the current page. Use `python3 -m cProfile --help` and the pstats docs before use.
- **Go `-bench . -cpuprofile` invocation**: flag confirmed, invocation not. Use `go help testflag`.
