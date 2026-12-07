# Tool recipes

Read this when you need to install or run one of the tools the skill names, and want the safe-by-default command, its safety class and its pitfall.

## Contents

1. Rules for every recipe
2. Summary table
3. Browser and UX: Playwright, axe-core, Lighthouse
4. Load: k6, Locust, vegeta
5. Code-level: Hypothesis, fast-check, Stryker, PIT, mutmut, cargo-mutants, PICT
6. Fuzzing: AFL++, libFuzzer, Atheris
7. Security: Semgrep, OSV-Scanner, Trivy, gitleaks, trufflehog, Checkov, ZAP baseline
8. API, resilience and protocol: Schemathesis, Toxiproxy, testssl.sh, sslyze, buf, dig, curl, openssl s_client

## 1. Rules for every recipe

- Use the tool only after the install is confirmed with the user's runtime. Prefer a container or a scratch directory for fuzzers and scanners, and never install with elevated privileges without asking.
- Safety classes and authorisation follow [safety-and-authorisation.md](./safety-and-authorisation.md): passive, active-benign (named target the user confirms they own), disruptive (written authorisation record, ceilings, kill switch).
- Every command below is a safe default, not a complete invocation. Add the host allowlist, rate, duration and output path from `plan.md`. Placeholders: `<target-url>`, `<staging-url>`, `<run-dir>`.
- Where a flag was not confirmed from the research notes, the entry says "unverified: check `--help` for the current flag". Do not guess a flag. Run `--help` first.
- Write raw output to `<run-dir>/evidence/<id>/` and pass it through `redact.py` before it enters a report.
- Tool versions and maintenance status change. See [versions-and-sources.md](./versions-and-sources.md) and re-verify before relying on any version.

## 2. Summary table

| Tool | Purpose | Class | Authorisation | Output |
|---|---|---|---|---|
| Playwright | Browser tests, traces, screenshots | active-benign | Named target and test accounts | Test report, trace, screenshots |
| axe-core | Automated accessibility checks | active-benign | As Playwright | JSON violations |
| Lighthouse | Lab performance and audits | active-benign | Named target | JSON, HTML |
| k6 | Load tests with thresholds | active-benign at smoke, disruptive above | Record for anything above smoke | Summary JSON |
| Locust | Python load tests | as k6 | as k6 | CSV, HTML (unverified) |
| vegeta | Constant-rate HTTP load | as k6 | as k6 | text, JSON, histogram |
| Hypothesis | Property-based tests (Python) | passive | Repo | Test output, `.hypothesis` database |
| fast-check | Property-based tests (JS or TS) | passive | Repo | Test output |
| Stryker | Mutation testing (JS, TS, .NET) | passive | Repo, hermetic tests | Mutation report |
| PIT | Mutation testing (JVM) | passive | Repo, hermetic tests | Mutation report |
| mutmut | Mutation testing (Python) | passive | Repo, hermetic tests | Terminal UI, results |
| cargo-mutants | Mutation testing (Rust) | passive | Repo, hermetic tests | `mutants.out` (unverified) |
| PICT | Pairwise case generation | passive | Repo | TSV |
| AFL++ | Coverage-guided fuzzing | passive in a sandbox | Repo | Crash files |
| libFuzzer | In-process fuzzing (C, C++) | passive in a sandbox | Repo | `crash-`, `leak-`, `timeout-` files |
| Atheris | Python fuzzing | passive in a sandbox | Repo | Crash input |
| Semgrep | SAST | passive | Repo | JSON, SARIF |
| OSV-Scanner | Dependency vulnerabilities | passive | Repo | JSON |
| Trivy | Vulnerabilities, secrets, misconfiguration | passive | Repo | JSON, SARIF |
| gitleaks | Secrets in files or history | passive | Repo | JSON, SARIF, CSV, JUnit |
| trufflehog | Secrets with optional verification | passive with `--no-verification` | Repo. Verification needs the owner's authorisation | JSON, SARIF |
| Checkov | IaC scanning | passive | Repo | JSON, SARIF, others |
| ZAP baseline | Passive web scan with a short spider | active-benign | Named target the user owns, plus the record in practice | HTML, Markdown, XML, JSON |
| Schemathesis | OpenAPI, GraphQL, gRPC property tests | active-benign to disruptive | Staging, scoped token, record if stateful on shared data | Reproducers, report |
| Toxiproxy | TCP fault injection | active-benign on localhost, disruptive elsewhere | Environment owner if shared | HTTP API state |
| testssl.sh or sslyze | TLS configuration scan | active-benign | Ownership or written permission | JSON, CSV, HTML |
| buf | Protobuf compatibility | passive | Repo | Text |
| dig | DNS queries | passive | None | Text |
| curl | HTTP probes | active-benign | Named target | Headers, bodies |
| openssl s_client | TLS handshake and certificate read | active-benign | Named target | Text |

## 3. Browser and UX

### Playwright

- Purpose: scripted browser tests, traces, screenshots, device, locale, timezone, colour-scheme and reduced-motion emulation.
- Install: use the project's package manager and browser download step. Unverified: check the live docs.
- Safe command: `npx playwright test --project=chromium`, with `baseURL` set to the confirmed target and requests to any other host blocked in the config. `--update-snapshots` replaces reference images, so run it only on purpose.
- Class and authorisation: active-benign; named target and test accounts.
- Output: test report, trace, screenshots. Snapshot defaults: `threshold` 0.2 and `maxDiffPixels` unset, per the snapshots page.
- Pitfall: rendering differs by OS, browser version and headless mode, so run in the same environment as the baselines. Emulation does not replace real devices. Trace and HAR files may hold tokens, so redact first.

### axe-core

- Purpose: automated accessibility rules.
- Install and command: through `@axe-core/playwright`, `new AxeBuilder({ page }).analyze()`, then assert that `violations` is empty. No separate CLI command was confirmed. Unverified: check the live docs.
- Class and authorisation: active-benign; as Playwright.
- Output: JSON with rule id, impact, selector and HTML snippet.
- Pitfall: zero violations is never a conformance claim. Scan each state (open modal, error state, expanded menu), not only page load. Quote the coverage figures with their definitions (57 percent by volume in one vendor study, versus 20 to 30 percent of criteria in older work).

### Lighthouse

- Purpose: lab performance and audit scores.
- Install: unverified: check the live docs.
- Safe command: `lighthouse <target-url> --output=json --output-path=<run-dir>/evidence/<id>/lighthouse.json`. Unverified: check `--help` for the current flag names.
- Class and authorisation: active-benign; named target.
- Output: JSON and HTML.
- Pitfall: Lighthouse cannot measure INP (no user input) and uses Total Blocking Time as a proxy. Never report INP from it. Record device and throttle settings.

## 4. Load

Every load run needs an explicit maximum rate, a duration, a ramp over minutes and abort conditions. Check them with `check_ceilings.py` first. Production needs the record. Prefer open-model executors when making rate or latency claims, because closed models let a slowdown suppress load.

### k6

- Purpose: load tests with thresholds that can abort the run.
- Install: unverified: check the live docs.
- Safe command: `k6 run script.js`, where the script's options set a `constant-arrival-rate` executor with `rate`, `timeUnit`, `duration`, `preAllocatedVUs` and a low `maxVUs`, plus a threshold on error rate and p95 with `abortOnFail: true` and `delayAbortEval`. Confirm the current option names in the k6 docs.
- Class: smoke at 1 to 2 VUs and average load on staging are active-benign. Stress, spike, soak and breakpoint are disruptive. Breakpoint-only-on-non-production is the research team's synthesis.
- Output: end-of-test summary. A new machine-readable summary arrived in v1.5.0 and is planned as the default in v2. Re-verify. The legacy `--summary-export` format is unverified.
- Pitfall: guessing "average" instead of measuring it from logs. Checks do not fail a run unless you add a `checks` threshold. An overloaded generator invalidates results (treat results as suspect above about 70 to 80 percent CPU, a background rule of thumb).

### Locust

- Purpose: Python-scripted load.
- Install: `pip install locust`. Unverified: check the live docs.
- Safe command: `locust -f locustfile.py --headless -u 5 -r 1 -t 2m --host <staging-url>`. Unverified: check `--help` for the current flags, and for how to cap throughput.
- Class and authorisation: as k6.
- Output: CSV and HTML export. Unverified.
- Pitfall: distributed mode uses `--master` and `--worker`, and the master runs no users. One worker per core because of Python's GIL. Do not run distributed generators against anything you do not own.

### vegeta

- Purpose: constant-rate HTTP load.
- Safe command: `vegeta attack -rate=5/1s -duration=60s -max-workers=10 < targets.txt | vegeta report`. The README confirms `-rate`, `-duration`, `-workers`, `-max-workers`. Verify the exact syntax with `--help`.
- Class and authorisation: as k6.
- Output: text, JSON (durations in nanoseconds), histogram, plot.
- Pitfall: `-rate=0` or infinity means unbounded and can crash the generator or the target. Refuse it. The `-rate` default is 50 per second, so always set it explicitly.

## 5. Code-level

Mutation and property tests run real code. Use hermetic tests, commit or stash first, and never run them against code with real side effects (files, databases, network, payments).

### Hypothesis

- Purpose: property-based tests, shrinking to minimal counterexamples.
- Install: `pip install hypothesis`. Unverified: check the live docs.
- Safe command: `pytest --hypothesis-seed=0`. The seed gives the same cases every run.
- Class: passive.
- Output: test output and a failing-example database in `.hypothesis/examples`.
- Pitfall: defaults are `max_examples` 100, `derandomize` false (true on CI) and a 200 ms deadline (none on CI). Pin regressions with `@example`. Properties that restate the implementation prove nothing.

### fast-check

- Purpose: property-based tests for JavaScript and TypeScript, any test runner.
- Install: as a dev dependency. fast-check 4.x is stable and 5.x is in preview as of the 5 November 2026 docs: re-verify.
- Command: `fc.assert(fc.property(...))` inside your runner. Default `numRuns`, seed replay and model-based commands are unverified: check the live docs.
- Class: passive.
- Pitfall: reporting a failure without its seed. Unverified how replay works here, so record whatever the failure output prints.

### Stryker

- Purpose: mutation testing (JavaScript, TypeScript, .NET).
- Command: unverified: check `--help` for the current flag. Run it over the diff only.
- Output: mutant states killed, survived, no coverage, timeout, compile error, ignored. Score is detected divided by valid, where detected is killed plus timeout.
- Class: passive.
- Pitfall: whole-repository runs are slow (cost is roughly mutants times test time). Treat the mutation score as secondary to seeded-bug detection. The `thresholds.break` setting is unverified.

### PIT

- Purpose: mutation testing for the JVM, working on bytecode.
- Command: unverified: check the live docs for the build-plugin goal.
- Output: Killed, Survived, No coverage, Non viable, Timed out, Memory error, Run error.
- Class: passive.
- Pitfall: equivalent mutants (for example `i >= 1` against `i > 1` when `i` is 2) cannot be killed by any test, so not every survivor is a gap.

### mutmut

- Purpose: Python mutation testing.
- Install: `pip install mutmut`.
- Safe command: `mutmut run`, then `mutmut browse` for survivors. Runs can be stopped and resumed.
- Class: passive.
- Pitfall: it mutates functions, and code outside functions needs mutmut 2. Use source control before applying anything.

### cargo-mutants

- Purpose: finds places where bugs can be inserted without any test failing (Rust).
- Safe command: `cargo mutants` in the source tree. Options such as `--in-diff` and sharding are unverified: check `--help`.
- Class: passive.
- Pitfall: the whole crate is slow. Restrict to changed code.

### PICT

- Purpose: pairwise (and higher-order) case generation with constraints.
- Safe command: `pict model.txt > tests.tsv`. Order defaults to pairwise (`/o:2`). `/r:N` replays a random seed, `/e:file` seeds required rows, and a `~` prefix marks an invalid value.
- Class: passive.
- Pitfall: pairwise misses boundary and negative cases, so keep those deliberate.

## 6. Fuzzing

Fuzzers use all cores, fill disks with corpora and crash artefacts, and can hide crashes behind custom signal handlers. Run them in a container or scratch directory with a time, memory and output cap, and never at code with real side effects. Never run AFL++ helper scripts such as `afl-system-config` or `afl-persistent-config`: they lower system protection.

### AFL++

- Purpose: coverage-guided fuzzing.
- Build: `afl-clang-fast` or `afl-clang-lto`. Run: `afl-fuzz -i input -o output -- bin/target @@`. Wrap it in an external time limit, because the flag for a built-in limit is unverified: check `afl-fuzz -h`.
- Class: passive when sandboxed.
- Pitfall: corpus count is a poor indicator, so measure with `afl-showmap -C`. The `-m` memory limit is not enforced by default.

### libFuzzer

- Purpose: in-process fuzzing of C and C++. It is in maintenance mode, and its authors have moved to Centipede (maturity unverified).
- Safe command: `./fuzz_target corpus/ -max_total_time=60 -rss_limit_mb=2048`, with the target built with `-fsanitize=fuzzer,address`.
- Class: passive when sandboxed.
- Pitfall: the target must tolerate any input and must not call `exit()`. Passing files instead of directories replays them as a regression run. Without a sanitiser, bugs go undetected.

### Atheris

- Purpose: coverage-guided Python fuzzing.
- Install: `pip3 install atheris`. Harness uses `atheris.instrument_imports()`, `atheris.Setup(sys.argv, TestOneInput)` and `atheris.Fuzz()`.
- Safe command: `python3 fuzz.py -max_total_time=60` (or `-atheris_runs=N`).
- Class: passive when sandboxed.
- Pitfall: native extensions must be instrumented, and Apple Clang lacks libFuzzer, so macOS needs a recent LLVM. `instrument_all()` is experimental.

## 7. Security

Source-side tools are local, but some send data out. The egress flags below are not optional.

### Semgrep

- Purpose: SAST.
- Install: `pip install semgrep` is typical. Unverified: check the live docs.
- Safe command: `semgrep scan --config <local-rules-dir> --metrics off --error --json-output <run-dir>/evidence/<id>/semgrep.json <path>`.
- Class: passive.
- Output: JSON or SARIF (`--json`, `--sarif`, with `--json-output` or `--sarif-output` writing to a file). Exit codes: 0 ok, 1 findings with `--error`, 2 fatal.
- Pitfall: `--config auto` fetches rules and logs the project URL to the registry. `--metrics` defaults to `auto`, which sends metrics when config comes from the server. Whether `scan` uploads source is not documented, so a no-egress run is unverified: check the live docs. `semgrep ci` sends findings to the dashboard when logged in, so do not use it.

### OSV-Scanner

- Purpose: dependency vulnerabilities.
- Install: binary, or the `ghcr.io/google/osv-scanner` image.
- Safe command: `osv-scanner scan -r <path> --format json --output-file <run-dir>/evidence/<id>/osv.json`. For offline use, `--offline-vulnerabilities` with `--download-offline-databases`.
- Class: passive.
- Pitfall: what data goes to the OSV API, the exit codes and SARIF support are unverified: check the live docs. Do not run its `fix` command on untrusted projects.

### Trivy

- Purpose: vulnerabilities, secrets, misconfiguration and licences in a filesystem.
- Safe command: `trivy fs --scanners vuln,secret,misconfig --severity HIGH,CRITICAL --format json <path>`. The default scanners are `vuln,secret`.
- Class: passive.
- Output: table (default), json, sarif, cyclonedx, spdx.
- Pitfall: it needs a vulnerability database, so a first run reaches the network. `--skip-db-update` and `--offline-scan` exist. The default exit code is unverified: set `--exit-code` explicitly if you gate on it.

### gitleaks

- Purpose: secrets in files and git history. The project says it is feature complete, with security patches only, and the maintainer is shifting to a successor: re-check.
- Safe command: `gitleaks dir <path> --redact --report-format json --report-path <run-dir>/evidence/<id>/gitleaks.json`. History: `gitleaks git`.
- Class: passive.
- Output: json, csv, junit, sarif. Exit 0 no leaks, 1 leaks or error.
- Pitfall: `--redact` defaults to 100 percent. Leave it on. Never paste a match into a report.

### trufflehog

- Purpose: secrets with an optional live check.
- Safe command: `trufflehog filesystem <path> --no-verification --json`.
- Class: passive with `--no-verification`.
- Output: `--json`, `--sarif` (buffered in memory until the scan ends).
- Pitfall: verification logs in to the provider with the found credential. That is a credential-use action against a third party, so it is off unless the owner authorises it. The README's quick-start examples use `--results=verified`, which calls provider APIs. Use `--trust-local-git-config` only on trusted repositories.

### Checkov

- Purpose: infrastructure-as-code scanning.
- Safe command: `checkov -d <path> -o json --output-file-path <run-dir>/evidence/<id>/ --compact`. Never pass `--bc-api-key`.
- Class: passive.
- Output: cli, json, sarif, csv, junitxml and others.
- Pitfall: with a platform key it uploads results unless `--skip-results-upload`. External-check and module download flags fetch from the network even without a key. Failed checks exit non-zero unless `--soft-fail`.

### ZAP baseline

- Purpose: passive scan after a one-minute spider.
- Safe command: `docker run -t ghcr.io/zaproxy/zaproxy:stable zap-baseline.py -t <staging-url> -m 1 -J report.json`. Mount a writable directory for reports: unverified: check the ZAP docs for the current flag.
- Class: active-benign, because it contacts the target. The docs call it usable against production but carry no authorisation warning. Require the authorisation record anyway.
- Output: `-r` HTML, `-w` Markdown, `-x` XML, `-J` JSON. Exit 0 success, 1 a FAIL, 2 a WARN, 3 other failure. Alerts default to WARN, and `-c` with a config from `-g` can set FAIL, IGNORE or INFO.
- Pitfall: do not substitute the full scan, which "does perform actual attacks" and is disruptive. Authenticated scanning with `-n` and `-U` uses real credentials, so it needs the record and a test account.

## 8. API, resilience and protocol

### Schemathesis

- Purpose: property-based tests from OpenAPI, GraphQL and gRPC.
- Safe command: `schemathesis run <openapi-file> --url <staging-url>`. Unverified: check `--help` for the current flags. `--phases` exists to select phases, and the stateful phase runs by default.
- Class: active-benign to disruptive, because the stateful phase creates and may delete real data.
- Output: failures with a `curl` reproducer.
- Pitfall: production, or an admin token. Use a scoped token and a staging tenant. Whether it has a rate cap flag is unverified.

### Toxiproxy

- Purpose: TCP fault injection (latency, bandwidth, timeout, reset_peer, slicer, limit_data).
- Safe command: `toxiproxy-cli create -l localhost:26379 -u localhost:6379 redis`, then `toxiproxy-cli toxic add -t latency -a latency=1000 redis`.
- Class: active-benign on localhost or in CI. Disruptive on shared hosts.
- Output: proxy and toxic state through the HTTP API on port 8474.
- Pitfall: the API is unauthenticated by default, so set `TOXIPROXY_AUTH_TOKEN`. `--net=host` exposes it on all interfaces. Latency is downstream only unless an upstream toxic is added. Also inject `reset_peer` and a timeout of 0 (a hang), not only latency. Avoid ports 32768 to 61000.

### testssl.sh or sslyze

- Purpose: TLS configuration scan of a host you own.
- testssl.sh: runs as a script or in the `ghcr.io/testssl/testssl.sh` image and writes CSV, JSON and HTML. Command with a JSON file: unverified: check `--help` for the current flag. The project says use is at your own risk.
- sslyze: Python library and CLI (AGPL-3.0), checks certificates, ciphers and known attacks, supports several non-HTTP protocols, writes JSON, and has a mode that compares against the TLSRef intermediate profile and exits non-zero if not compliant. Command: unverified: check `sslyze --help`. README examples lag the release.
- Class: active-benign; ownership or written permission.
- Pitfall: scanning the CDN edge and assuming the origin matches. Missing other TLS ports. Linking to TLSRef instead of hard-coding cipher lists.

### buf

- Purpose: protobuf compatibility gate.
- Safe command: `buf breaking --against '.git#branch=main'`.
- Class: passive.
- Pitfall: category choice. FILE (default) is strictest, then PACKAGE, WIRE_JSON and WIRE. A stricter category passes all looser ones.

### dig

- Purpose: DNS queries.
- Safe command: `dig +noall +answer <domain> TXT`. Flag details are background knowledge: unverified, check the man page. Use `+trace` for delegation and `+dnssec` for signatures through a validating resolver.
- Class: passive.
- Pitfall: judging propagation through a cached resolver.

### curl

- Purpose: HTTP probes.
- Safe command: `curl -sS -I <target-url>` reads headers only. `--http1.1`, `--http2` and `--http3` select the version, and HTTP/3 needs a curl build with QUIC. Other flags such as a timeout: unverified, check `curl --help`.
- Class: active-benign on a named target. Disruptive if used to script volume.
- Pitfall: following redirects to hosts outside the allowlist. Do not paste cookies or tokens from `-v` output.

### openssl s_client

- Purpose: read a served certificate chain and handshake.
- Safe command: `openssl s_client -connect <host>:443 -servername <host> -showcerts`. `-status` requests a stapled OCSP response and `-tls1_2` or `-tls1_3` forces a version. Flag detail is unverified: check `openssl s_client -help`.
- Class: active-benign; named host.
- Pitfall: omitting `-servername` returns the wrong certificate on name-based hosts. Only check OCSP stapling if the certificate contains an OCSP URL.
