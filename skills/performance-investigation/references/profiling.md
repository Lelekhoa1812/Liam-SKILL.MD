# Profiling by runtime

## Contents
- Choosing a tool
- Python
- Node.js
- Go
- Linux with perf
- Browser front ends
- Database and I/O counts
- Verification key

## Choosing a tool

Pick the tool by the question, then by the runtime.

| Question | Use |
| --- | --- |
| Where does CPU time go? | a CPU sampling profiler |
| Where is memory allocated, or what keeps growing? | an allocation or heap profiler |
| How many queries, calls or files per request? | a query or I/O count, not a profiler |
| Why is the page slow to respond to input? | the browser Performance panel |
| How big is what I ship? | the build output's size report |

Profile the baseline workload first, then the candidate. Compare the top entries, not every line.

## Verification key

- **Verified**: the command or option is shown in the primary source listed in [sources.md](sources.md).
- **Check with --help**: the form is standard, but this skill did not verify the exact flag against the current docs. Run the tool's own `--help` or documentation before use.

## Python

- **CPU**: `cProfile` records call timings. Check with `python3 -m cProfile --help` before use. The usual form writes a file that you then load with `pstats`, for example `pstats.Stats("run.prof")` with `sort_stats` and `print_stats`. The file-loading form is check-with-help; the docs confirm that `pstats.Stats` accepts profile objects, and `sort_stats` takes one or several keys.
- **Memory**: `tracemalloc` is verified. Start it early, either with the environment variable `PYTHONTRACEMALLOC` or the `-X tracemalloc` option, or at run time with `tracemalloc.start()`. Take a snapshot and group it by line:

  ```python
  import tracemalloc
  tracemalloc.start()          # the default stores one frame per allocation trace
  # ... run the workload ...
  for stat in tracemalloc.take_snapshot().statistics("lineno")[:10]:
      print(stat)
  ```

  The docs say snapshots do not include memory allocated before tracing started, so start before the workload. Take two snapshots and compare them to find growth.

## Node.js

- **CPU**: `node --cpu-prof app.js` is verified. It starts the V8 CPU profiler and writes a `.cpuprofile` file before exit. Without `--cpu-prof-dir` the file goes to the current directory. Without `--cpu-prof-name` the default name is `CPU.<date>.<time>.<pid>.<tid>.<seq>.cpuprofile`. The name can be a template with `${pid}`; quote it so the shell does not expand it.
- The option is marked stable from v22.4.0 and v20.16.0 (verified in the Node CLI docs).
- View the file in a profile viewer such as the browser DevTools (check with the viewer's docs before use).

## Go

- Benchmarks and tests accept a CPU profile flag, `-cpuprofile`, and a memory profile flag, `-memprofile` (both verified in the Go profiling blog).
- View a profile with `go tool pprof <binary> <profile>` (verified in the same blog).
- Command to produce the profile: `go test -bench . -cpuprofile cpu.prof` is the usual form. Check with `go help testflag` before use.
- Use `b.Loop` in new benchmarks so the optimiser cannot remove the work (see [measurement-traps.md](measurement-traps.md)).

## Linux with perf

- `perf record -F <hz> -g -- <command>` is verified: `-F` sets the sampling frequency (`max` is accepted), `-g` records call graphs in user and kernel space, and the command can be any shell command (perf-record man page).
- Read the result with `perf report`. Check with `perf report --help` before use.
- Sampling at a high frequency adds overhead; keep the same frequency for baseline and candidate.

## Browser front ends

- Open DevTools (Command+Option+I on macOS, Control+Shift+I on Windows and Linux), go to the Performance tab, press Record, reproduce the interaction, and stop (verified in the Chrome DevTools Performance docs).
- Use the Network panel for the request waterfall (check the DevTools docs for the current layout before use).
- Field targets: the web's INP boundaries are 200 ms good, above 500 ms poor, assessed at the 75th percentile of page loads (verified on web.dev). Lab traces support the diagnosis; the target is the field percentile.

## Database and I/O counts

- Count queries, network calls and file reads per request. A profiler may hide them because they wait rather than burn CPU.
- A typical N+1 pattern issues one query for a list and then one query per item. Confirm the count with your framework's query log. The exact setting is framework-specific: check its docs before use.
- Record the count before and after. A drop in queries with no change in latency still counts as a finding, because it lowers load on the database.
