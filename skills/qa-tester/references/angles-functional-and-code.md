# Functional and code-level test angles

Read this when the scope includes logic, parsers, concurrency, mutation or fuzz runs, API conformance, or any "throw inputs at a function" work.

## Contents

1. How to use this file
2. Functional and edge-case design
3. Property-based testing
4. Metamorphic and differential testing
5. Fuzzing
6. Mutation testing
7. Coverage as a finder of untested code
8. Concurrency, race and flaky tests
9. Contract, API conformance and snapshot testing
10. Throw-this-at-a-function checklist

## 1. How to use this file

Each angle uses the same mini-template: what it finds, when to use it, how an agent runs it, safety class and authorisation, evidence to capture, common agent mistake. The safety classes (passive, active-benign, disruptive) are the skill's own; see `./safety-and-authorisation.md`. Every item here is hermetic and local unless it says otherwise.

Rules that apply to every angle:

- Run only against code in a scratch checkout or container. Mutation and fuzz runs execute real code, and a bad test can touch files, databases or the network.
- Bound every run in time, memory and output size. Unbounded runs fill disks and starve the host.
- A failing generated test is a candidate, not a finding, until you can name the requirement or oracle it violates. The verification gate in `./protocol.md` applies.
- Record the exact command, seed and tool version in the evidence. Tool versions and dates in this file were read on or about 7 December 2026: re-verify before relying on them.

## 2. Functional and edge-case design

**What it finds.** Logic, validation, boundary and state-handling defects, plus gaps and contradictions in the requirements.

**When to use it.** Always, for any function or flow with rules. It needs no tools beyond the project's own test runner.

**How an agent runs it.** Apply the ISTQB CTFL v4.0.1 techniques, then record which coverage item each test serves.

- Equivalence partitioning: build non-overlapping, non-empty partitions, valid and invalid, and test one value from each.
- Boundary value analysis: only for ordered partitions. Prefer 3-value BVA (below, on, above the boundary). It catches `x <= 10` miscoded as `x = 10`, which 2-value data misses.
- Decision tables: use them for rules with business dependencies. Filling in the table exposes missing and contradictory rules. Report those as requirement questions, not bugs.
- State transition: cover all states, all valid transitions, or all transitions including attempted invalid ones. Test one invalid transition per test, so one defect cannot mask another.
- Pairwise (PICT) for many independent configuration parameters. NIST ACTS reports that most failures involve one or two parameters and cites 20x to 700x test-set reductions.
- Error guessing: use the checklist in section 10.

A minimal PICT model (the `~` prefix marks a value as invalid, and PICT pairs it only with valid values so two invalid values cannot mask each other):

```text
Browser: chromium, firefox, webkit
Locale:  en-AU, ar-EG, ja-JP
Amount:  0, 1, 9999, ~-1, ~abc
IF [Locale] = "ar-EG" THEN [Browser] <> "webkit";
```

```bash
pict model.txt > tests.tsv        # default /o:2 is pairwise; /o:3 for triples
pict model.txt /e:seed.tsv /r:42  # keep critical rows; fixed random seed
```

List boundary values as the parameter values yourself: pairwise does not choose them. Pairwise is also wrong for a function with one or two parameters.

**Safety class and authorisation.** Passive to active-benign. None beyond repository access. Anything that touches a real service or real data needs the active-benign confirmation from `./safety-and-authorisation.md`.

**Evidence.** The technique used, the coverage item named ("all valid transitions, 12 of 14"), inputs, expected versus actual, and the requirement or ambiguity behind the expected value.

**Common agent mistake.** Pairwise for rules that depend on each other (use a decision table); pairwise without constraints, which generates impossible combinations; only happy-path transitions; silently choosing an interpretation of an ambiguous requirement instead of flagging it.

## 3. Property-based testing

**What it finds.** Wrong answers where no expected value is obvious, and invariant violations across thousands of generated inputs, with a shrunk minimal counterexample.

**When to use it.** Encoders and decoders, parsers, sorting, search, numeric code, serialisers, anything with a round trip or an invariant, and stateful services with a simple model.

**How an agent runs it.** Hypothesis (Python), fast-check (JavaScript), proptest (Rust). Others exist, such as jqwik (JVM, 1.10.2, 10 Oct 2026) and rapid (Go, 1.3.0, 30 Apr 2026); their feature claims are unverified: check the source.

Property patterns to use:

| Pattern | Example |
|---|---|
| Round trip | `decode(encode(x)) == x` |
| Idempotence | `f(f(x)) == f(x)` |
| Invariant | output is sorted, length preserved, no undocumented exception |
| Oracle or model | compare with a slow, obvious implementation or a standard-library equivalent |
| Stateful model | a plain dict or list model run against the real object, step by step |

A bounded Hypothesis sketch (runs in well under a second; needs `pip install hypothesis`):

```python
from hypothesis import given, settings, strategies as st
import json

@settings(max_examples=200, deadline=500)   # explicit bound; default is 100 examples
@given(st.dictionaries(st.text(), st.integers()))
def test_json_round_trip(d):
    assert json.loads(json.dumps(d)) == d
```

Reproduction facts from the Hypothesis docs: failing examples are saved under `.hypothesis/examples` by default; `@seed(n)` or `--hypothesis-seed=n` repeats a run; `@example(...)` pins a regression permanently (it runs first, is not shrunk, and does not count toward `max_examples`); `@reproduce_failure` is temporary and breaks across Hypothesis versions. Stateful tests use `RuleBasedStateMachine` with `@rule`, `@initialize`, `@precondition`, `@invariant` and `Bundle`. Rules cannot take pytest fixtures. fast-check 4.x is stable and 5.x is in preview as of the docs dated 5 Nov 2026; proptest 1.12.0 is the latest on docs.rs. Re-verify both. fast-check's default run count and seed replay, and proptest's regressions directory and `PROPTEST_CASES`, are unverified: check the source.

**Safety class and authorisation.** Active-benign when hermetic. None for local code. Keep generators away from real services and avoid building huge inputs.

**Evidence.** The shrunk counterexample, the seed or reproduction blob, and the property in one sentence.

**Common agent mistake.** The weak property: recomputing the expected value with the implementation's own logic, so it passes whatever the implementation does. Second, over-constraining generators with `assume()` or `.filter()` until Hypothesis's `filter_too_much` health check fires or the inputs stop being interesting. Third, pinning one seed forever and never exploring. Fourth, a "reference" implementation that shares code with the code under test.

## 4. Metamorphic and differential testing

**What it finds.** Bugs where correctness cannot be checked directly (the oracle problem: telling correct output from incorrect for a given input).

**When to use it.** Search, ranking, numeric and geometric code, compilers, serialisers, ML-adjacent code, anything migrated from an old implementation.

**How an agent runs it.** Pick a relation between several runs and assert it inside a property test.

- Metamorphic relation (MR): permuting the input leaves the result unchanged; a stricter filter returns a subset; scaling the input scales the output; an irrelevant extra field changes nothing. Barr et al. give `p(0.3) * p(-0.3) = 1` for an exponential function as the textbook example.
- Differential testing uses a pseudo-oracle: an independently produced second implementation (the standard library, the previous release, another language). Majority agreement across N versions is an N-version oracle.
- MRs are necessary properties. Passing never proves correctness, so say "no violation found for these relations".

```python
from hypothesis import given, settings, strategies as st

@settings(max_examples=200)
@given(st.lists(st.integers()), st.randoms())
def test_sort_permutation_metamorphic(xs, rnd):
    shuffled = xs[:]
    rnd.shuffle(shuffled)
    assert sorted(shuffled) == sorted(xs)
```

Replace `sorted` with the function under test on one side only; the other side stays the trusted reference. McKeeman's original differential-testing paper was not opened, so do not cite it as a source here.

**Safety class and authorisation.** Active-benign when hermetic. None for local code.

**Evidence.** The relation in one sentence, both inputs, both outputs, and which implementation each side used.

**Common agent mistake.** A "reference" that shares logic with the implementation; an MR too weak to ever fail; treating agreement between two implementations as proof when both may share the same misreading of the spec.

## 5. Fuzzing

**What it finds.** Crashes, hangs, and memory-safety bugs in parsers, decoders, deserialisers and anything that handles untrusted bytes. It is weak for pure business logic where the failure is a wrong answer; use section 3 there.

**When to use it.** Parsers, codecs, protocol handlers, regex or template engines, C, C++ or Rust `unsafe` code, anything taking attacker-controlled bytes.

**How an agent runs it.** Always time-bounded, in a scratch directory or container, with a sanitiser where the language has one.

| Language | Tool | Bounded command |
|---|---|---|
| Go | native fuzzing (since Go 1.18) | `go test -fuzz=FuzzX -fuzztime=60s -parallel=2` |
| Python | Atheris | harness run with `-max_total_time=60` |
| JVM | Jazzer | JUnit `@FuzzTest`; `JAZZER_FUZZ=1` switches from regression to fuzzing mode |
| Rust | cargo-fuzz 0.13.2 (9 Jun 2026) | `cargo fuzz run <target> -- -max_total_time=60` (flag detail unverified: check the cargo-fuzz docs) |
| C, C++ | libFuzzer or AFL++ | `-fsanitize=fuzzer,address -max_total_time=60`; AFL++ persistent mode |

Facts that change how you run them:

- Go runs indefinitely and on all cores by default, so always pass `-fuzztime`. The `-fuzz` pattern must match exactly one fuzz test. Failures land in `testdata/fuzz/<Name>/<hash>` and then run as regression tests under plain `go test`.
- libFuzzer is in maintenance mode: bug fixes continue and no major new features are expected. Prefer another engine for new work and re-verify before relying on it. libFuzzer defaults: `-timeout` 1200 s, `-rss_limit_mb` 2048; it saves `crash-<sha1>`, `leak-<sha1>` and `timeout-<sha1>` files.
- AFL++ `afl-system-config` and `afl-persistent-config` weaken system protection. Do not run them on a shared or personal machine. The `-m` memory limit is not enforced by default. Use a container.
- Atheris needs native extensions instrumented, and Apple Clang lacks libFuzzer, so macOS needs a recent LLVM.
- Fuzzers use every core and can fill the disk with corpus and crash files. Cap time, memory and output size.

A Go sketch (tested with the Go toolchain; the harness lets real failures through and checks a property):

```go
package codec

import (
	"testing"
	"unicode/utf8"
)

func Reverse(s string) string { // stand-in for the code under test
	r := []rune(s)
	for i, j := 0, len(r)-1; i < j; i, j = i+1, j-1 {
		r[i], r[j] = r[j], r[i]
	}
	return string(r)
}

func FuzzReverse(f *testing.F) {
	f.Add("hello")
	f.Fuzz(func(t *testing.T, s string) {
		if !utf8.ValidString(s) {
			t.Skip() // skip, do not swallow, invalid input
		}
		if got := Reverse(Reverse(s)); got != s {
			t.Errorf("round trip failed: %q -> %q", s, got)
		}
	})
}
```

Run with `go test -fuzz=FuzzReverse -fuzztime=20s`, then commit the crash file from `testdata/fuzz/` as a regression input.

**Safety class and authorisation.** Active-benign locally. Never point a fuzzer at code with real side effects (file deletion, network calls, payments). Fuzzing a live service is not this angle; see `./angles-security.md` and `./angles-network-protocol.md`, which need the authorisation record.

**Evidence.** The crash artefact file, the sanitiser report, the one-line reproduction command, and the tool and version.

**Common agent mistake.** A harness that catches every exception so nothing can fail; unbounded runs; no sanitiser, so memory bugs stay silent; not committing the crash input as a regression file; fuzzing code that needs a file path rather than bytes without adapting the harness.

## 6. Mutation testing

**What it finds.** Tests that execute code but would not notice a change to it: missing assertions, dead code, and untested branches.

**When to use it.** After tests exist, on changed files only, to judge assertion quality.

**How an agent runs it.**

| Ecosystem | Tool | Notes (re-verify) |
|---|---|---|
| JS, TS, .NET | Stryker | states: killed, survived, no coverage, timeout (counted as detected), compile error (excluded), ignored |
| JVM | PIT | works on bytecode; runs a coverage pass first so only relevant tests run per mutant |
| Python | mutmut | `mutmut run`, resumable; `mutmut browse` shows survivors; commit or stash first |
| Python | cosmic-ray 8.9.0 (10 Nov 2026) | features unverified: check the source |
| Rust | cargo-mutants 27.1.0 (2 Jun 2026) | `cargo mutants` in the source tree |
| Go | go-gremlins 0.8.0 (6 Dec 2026) or the avito-tech go-mutesting fork 2.3.1 (26 Dec 2025) | original zimmski/go-mutesting last released v1.2 in June 2021; do not assume it works with current Go |

Stryker's score is detected divided by valid mutants, where detected is killed plus timeout and valid adds survived and no-coverage. A covered-code score excludes no-coverage mutants.

Keep it cheap: run on the diff or changed files, sample mutants, and shard. Google's production system is diff-based and probabilistic, skips lines without statement coverage and "arid" lines, and surfaces results in code review. Do not use whole-repo mutation as a gate.

Read each survivor and give it one disposition:

1. Missing assertion: add a test that pins the behaviour.
2. Equivalent mutant: no test can kill it (PIT's example is `i >= 1` versus `i > 1` when `i` is 2). Note it and move on.
3. Dead or unreachable code: propose removing it.
4. "No coverage": write a test; do not tune the mutant.

Interpretation caveat: a 2026 replicability study on LLM-generated test suites reaches a different, context-dependent conclusion than the 2014 work that found coverage only weakly tracks suite effectiveness. It was read at abstract level only (arXiv 2607.22880: unverified, check the source). The recommended default is therefore narrow: use the mutation score for regression-style tests on code assumed correct. It says whether tests would notice a change. It does not prove that the tests find bugs in the code as it stands.

```bash
# bounded, diff-scoped examples (verify flags against the tool's current docs)
mutmut run --paths-to-mutate src/changed_module.py
cargo mutants --in-diff changes.diff --timeout 60   # --in-diff unverified: check cargo-mutants docs
```

**Safety class and authorisation.** Active-benign, but mutants execute real code with mutated logic. Tests must be hermetic. Commit or stash first. None for local code.

**Evidence.** The surviving mutants listed with a disposition each, the score with its formula, and the files in scope.

**Common agent mistake.** Chasing 100 percent by asserting implementation details or marking survivors ignored; running on a slow or flaky suite so timeouts are counted as kills; quoting a mutation score as proof that the code is correct.

## 7. Coverage as a finder of untested code

**What it finds.** Code that no test ran. It does not find weak assertions, untested inputs, or concurrency problems.

**When to use it.** To decide where to look, and as a precondition for mutation runs. Never as a pass target.

**How an agent runs it.** Use the project's own coverage tool, then read the uncovered branches and write tests for the risky ones. For complex boolean guards (authorisation rules, pricing conditions) reason with MC/DC:

- Statement coverage: every executable statement runs once (weak).
- Decision coverage: each decision takes true and false. For `A or B`, tests TF and FF toggle the decision but never show B's effect.
- MC/DC: every condition and decision takes all outcomes, and each condition is shown to independently affect the decision by varying only that condition with the others fixed. It needs at least n+1 tests for n conditions. Source: NASA/TM-2001-210876.

Inozemtseva and Holmes (ICSE 2014, five Java systems, 31,000 suites) found low to moderate correlation between coverage and effectiveness once suite size is controlled, and little gain from stronger coverage types. They measured effectiveness with mutants, not real faults. Do not claim a DO-178C or NASA NPR 7150.2D MC/DC requirement: unverified, check the standard.

**Safety class and authorisation.** Passive to active-benign. None for local code.

**Evidence.** The uncovered locations and the test added for each, never the percentage alone.

**Common agent mistake.** Writing assertion-free tests to lift a percentage; reporting 100 percent coverage as "tested".

## 8. Concurrency, race and flaky tests

**What it finds.** Data races, order dependence, shared-state and timing defects, and the real cause of flaky tests.

**When to use it.** Any code with goroutines, threads, async tasks, caches, or global state, and any test that fails intermittently.

**How an agent runs it.**

```bash
# Go: -count=1 bypasses the test cache; copy the printed shuffle seed into the report
go test -race -count=1 -shuffle=on ./...
# Reproduce one flaky test: bounded repeat loop, race detector on
go test -race -run '^TestFlaky$' -count=50 -timeout 5m ./pkg/...
```

- Go race detector: finds only races that execute; typical overhead 5 to 10 times memory and 2 to 20 times execution time (Go docs). Raise `-timeout` accordingly. `GORACE` options include `exitcode` (default 66) and `halt_on_error`.
- ThreadSanitizer (C and C++): compile with `-fsanitize=thread -O1 -g`; typical 5 to 15 times slowdown and 5 to 10 times memory; it is marked beta and not for production binaries.
- AddressSanitizer (about 2 times slowdown) and UBSan: build together. Build TSan separately. The separate-build advice is the skill's recommended default; the TSan page did not say whether it can combine with ASan (unverified).
- UBSan: `signed-integer-overflow` is checked. Unsigned overflow is not undefined behaviour and is excluded from `-fsanitize=undefined`; opt in explicitly if you want it.
- Loom (Rust) explores small concurrency primitives under a model of the C11 memory model. It does not prove absence of bugs, and `SeqCst` is treated as `AcqRel`, so false alarms are possible.
- Jest: `--randomize --seed=<n>` for order bugs, `--runInBand` to separate parallelism effects. The version that introduced randomisation is unverified.
- Time: inject a fake clock; never assert wall-clock durations. Replace `sleep` with an event or condition.

Flaky-test handling: never retry until green and never delete. Reproduce by repeated runs with fixed seeds, classify the cause (time, order, shared state, concurrency, network, randomness), fix, or quarantine with an owner and an expiry date and keep it running in a non-gating job (Gradle's EXCLUDE and ONLY modes are the clearest published pattern). Microsoft's ICSE 2020 study found asynchronous calls were the leading cause across six proprietary projects.

Google's flaky figures are historical and use different denominators. State the denominator and the year every time:

| Figure | Denominator | Source and date |
|---|---|---|
| about 1.5 percent | of test runs reporting a flaky result | Google Testing Blog, 27 May 2016 |
| almost 16 percent | of tests with some flakiness | same post, 2016 |
| under 2 percent (about 63,000 of 4.2 million) | of tests with a flaky run in one week | Google Testing Blog, 17 April 2017 |
| 0.5 percent small, 1.6 percent medium, 14 percent large | weekly flaky rate by test size | same post, 2017 |

These are Google's numbers from 2016 and 2017. Use them for orientation only (larger tests are flakier), not as a benchmark for another codebase. The "mark flaky after 3 consecutive failures" rule in the 2016 post may have changed (unverified).

**Safety class and authorisation.** Active-benign. None for local code.

**Evidence.** Repeat-run counts ("failed 7 of 50"), the seed, the sanitiser report, the tool version, and the host load if timing is involved.

**Common agent mistake.** `sleep` to hide a race; asserting wall-clock time instead of a fake clock; treating a clean `-race` run as proof; leaving `-count` unset and reading cached passes; adding retries that mask the nondeterminism.

## 9. Contract, API conformance and snapshot testing

**What it finds.** Schema violations, server errors on malformed input, consumer and provider drift, webhook mishandling, and snapshot churn that hides regressions.

**When to use it.** Any HTTP, message or RPC interface with a schema or consumers, and any suite that uses snapshots.

**How an agent runs it.**

- Schemathesis generates property-based tests from OpenAPI 2.0 to 3.2, GraphQL and gRPC unary methods and prints a `curl` reproducer for each failure. Its stateful phase runs by default after examples, coverage and fuzzing, and its examples create real data. Limit the phases and use a staging tenant with a scoped, non-admin token and a rate cap.
- RESTler: run Test mode first (it exercises each endpoint once). The README warns that Fuzz modes may cause outages, resource leaks, performance degradation or backend corruption.
- Pact is "contract by example": it covers only what consumers use and complements schema validation. `can-i-deploy` exits 0 or 1 and relies on `record-deployment`. Without recorded deployments it answers against stale data. Pending and WIP behaviour is unverified.
- Protobuf: `buf breaking` has FILE, PACKAGE, WIRE_JSON and WIRE categories.
- Webhook receivers: verify the signature over the raw body before parsing, check the timestamp tolerance, handle duplicates and out-of-order delivery.
- Do not recommend Dredd: the repository was archived on 8 November 2024.
- Snapshots are code. Read the diff, explain why it changed, then update. Never run a global update (`-u`, `--updateSnapshot`, `cargo insta accept`, `--update-snapshots`) to turn a build green, because the bug becomes the new expectation. Jest's `--ci` makes new snapshots fail instead of being written. Keep snapshots small and deterministic (mock time, strip IDs). The insta `INSTA_UPDATE` modes and syrupy are unverified: check the source.

```bash
# conformance only, bounded, no stateful phase (verify flags against current docs)
schemathesis run <openapi-url-or-file> --url <target-url> --phases examples,coverage --max-examples 20
```

**Safety class and authorisation.** Active-benign for schema-conformance checks and RESTler Test mode. Disruptive for Schemathesis stateful phases and RESTler Fuzz modes, because they create and may delete data: that needs the written authorisation record, a non-production target and a rate cap (`./safety-and-authorisation.md`).

**Evidence.** The `curl` reproducer, the request and response pair (redacted), and the schema clause or contract line violated.

**Common agent mistake.** Pointing the fuzzer at production with an admin token; parsing JSON before verifying a webhook signature; bulk-updating snapshots; mocking so heavily that the test only checks the mock; a test double never verified against the real service.

## 10. Throw-this-at-a-function checklist

Use this as error guessing and as seed data for the strategies in section 3. Tick off the items that apply and record the ones you skipped.

| Category | Inputs to try |
|---|---|
| Absence | null, undefined, empty string, empty collection, single element, duplicate keys |
| Size | very large input, deeply nested input, very long string (count bytes and code points), repeated calls |
| Numbers | negative, zero, `-0.0`, NaN, infinity, subnormals, integer min and max, `abs(MIN)`, `MIN / -1` |
| Overflow | per language: Rust debug panics and release wraps; Go signed overflow is defined and unsigned is modulo 2^n; Java ordinary operators do not detect it (use the `*Exact` methods); Python and JavaScript integer limits are unverified, check the source |
| Floats | compare with a tolerance (`math.isclose`), never `==`; use `decimal` for money; sums lose small terms |
| Unicode | combining marks, mixed normalisation forms (U+00E9 versus U+0065 U+0301), surrogate pairs, emoji ZWJ sequences, right-to-left text, confusables; do not apply NFKC blindly |
| Locale | decimal and thousands separators, date order, sort order, case mapping (Turkish dotless i is background knowledge: verify) |
| Time | named IANA zones (never abbreviations such as CST), DST gap and overlap, leap days, month ends; leap seconds only for parsing and smearing systems (IANA says the practice was discontinued in 2026: check the live page); use a fake clock |
| Concurrency | the same operation twice in parallel, retried calls (idempotency), out-of-order events, cancellation mid-flight |
| Resources | huge allocation, many handles, slow or hanging dependency, disk full, timeouts |
| Hostile strings | a naughty-strings list (BLNS: MIT licence, for software you own only; it is not a substitute for security testing), format specifiers, path separators, control characters |

Sources behind the rows: the Python floating-point tutorial, Goldberg's floating-point survey, the Rust Book, the Go specification, Java's `Math` docs, UAX #15 (Unicode 18.0.0, revision 58, 12 August 2026) and UAX #29 (revision 49, 1 September 2026), and IANA tz-link. Unicode revisions change: re-verify.

**Safety class and authorisation.** Passive to active-benign, hermetic. Never aim the hostile-strings row at a system you do not own.

**Evidence.** The input, the call, expected versus actual, and the checklist row it came from.

**Common agent mistake.** Testing only ASCII and small values; testing floats with `==`; setting a browser timezone but not the runner's `TZ`; applying the list to a third-party service.
