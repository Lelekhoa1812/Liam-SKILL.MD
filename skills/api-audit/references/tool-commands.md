# Tool commands and evidence

Read this before running any external tool, or before quoting a command in a report.

Status key used below:

- **verified**: the command or flag was confirmed on the tool's documentation page when the research was done.
- **check with `--help` before use**: not confirmed. Run `<tool> --help` (or the tool's documentation) and use only the flags it lists. Record the tool version in the report.

Tool behaviour changes between releases. Pin the version in CI before relying on any command here.

## Spectral (OpenAPI, AsyncAPI, Arazzo linting)

- Install: `npm install -g @stoplight/spectral-cli` (verified).
- Built-in rulesets: `spectral:oas`, `spectral:asyncapi`, `spectral:arazzo` (verified, used in a `.spectral.yaml` `extends:` list).
- `spectral lint openapi.yaml` (verified).
- `spectral lint openapi.yaml --ruleset team-rules.yaml` (verified). Use this to load a custom ruleset that encodes the chosen standard.
- Output format, output file and severity-threshold flags (`-f`, `-o`, `--fail-severity`): **check with `spectral lint --help` before use**.

## Redocly CLI (OpenAPI lint)

- `redocly lint openapi.yaml` (verified). `redocly lint` with no argument lints the APIs in `redocly.yaml` (verified).
- `--extends=recommended-strict` (verified). The default ruleset is `recommended` (verified).
- `--format=json`, `--format=github-actions` (verified; other formats are listed on the same page).
- `--generate-ignore-file` writes a baseline of known problems (verified). It writes a file, so run it only with a path you control.
- Exit codes per severity: **check with `redocly lint --help` before use**. The research did not confirm which severities fail the run.

## vacuum (OpenAPI linting)

- Claimed 100% compatible with the Spectral ruleset by its README (verified).
- Command `vacuum lint -d openapi.yaml`: **check with `vacuum lint --help` before use**.

## oasdiff (OpenAPI breaking-change diff)

- Install with `brew install oasdiff` or `go install github.com/oasdiff/oasdiff@latest` (verified).
- Docker form verified: `docker run --rm -t tufin/oasdiff breaking <base> <revision>`.
- Native subcommands `oasdiff breaking <old> <new>`, `oasdiff changelog <old> <new>`, `oasdiff diff <old> <new>`, `oasdiff validate <file>`: **check with `oasdiff --help` before use**. The native shape was inferred from the verified Docker form.
- `--fail-on` exit behaviour and the flags of `breaking-files` (compares against a git ref): **check with `oasdiff --help` before use**.
- oasdiff judges breaking changes against the contract, not against what a server happens to accept (verified from the project's description; the detailed check list was not fetched).

## buf breaking (Protobuf)

- Categories, strictest first: `FILE` (default), `PACKAGE`, `WIRE_JSON` (recommended minimum when JSON encodings are used), `WIRE` (binary only). Verified.
- Sample rule IDs (verified): `FILE_NO_DELETE`, `FIELD_NO_DELETE`, `FIELD_SAME_TYPE`, `FIELD_WIRE_COMPATIBLE_TYPE`, `FIELD_WIRE_JSON_COMPATIBLE_TYPE`, `FIELD_NO_DELETE_UNLESS_NAME_RESERVED`, `ENUM_VALUE_NO_DELETE_UNLESS_NUMBER_RESERVED`, `RPC_SAME_REQUEST_TYPE`.
- Category is set in `buf.yaml` under `breaking: use:` (verified as the mechanism; exact key layout: **check with `buf breaking --help` and the buf configuration docs**).
- Commands `buf breaking --against '.git#branch=main'` and `buf breaking --against '<registry-module-ref>'`: **check with `buf breaking --help` before use**.

## graphql-inspector (GraphQL schema diff)

- Change classes `breaking`, `dangerous`, `non-breaking` (verified).
- Commands: **check with `npx graphql-inspector --help` before use**. The documentation is at the project's docs site (verified URL, content not fetched).

## Schemathesis (API fuzzing and contract testing)

- Install: `pip install schemathesis pytest` or `uv add --dev schemathesis pytest` (verified).
- `uvx schemathesis run https://<host>/openapi.json --header 'Authorization: Bearer <test-token>'` (verified form; use a test token only).
- `uvx schemathesis run ./openapi.yaml --url http://localhost:8000` (verified form).
- `uvx schemathesis replay <ID>` replays a failing case; the ID comes from the run output (verified).
- gRPC unary via reflection: `uvx --from 'schemathesis[grpc]' schemathesis run grpc://localhost:50051` (verified form).
- Scope (verified): OpenAPI 2.0, 3.0, 3.1, 3.2; GraphQL (June 2018 spec and later); gRPC unary only.
- Sample check IDs (verified): ST101 server error, ST103 undocumented status code, ST105 undocumented Content-Type, ST108 response violates schema, ST109 JSON deserialisation error, ST201 schema-violating request accepted, ST203 missing required header accepted, ST204 wrong response to undeclared method, ST401 unauthenticated access accepted.
- `--checks`, `--max-examples`, `--base-url`, `--phases`: **check with `schemathesis run --help` before use**.
- Schemathesis writes test data. Run it only against an environment you are authorised to test.

## Dredd (API Blueprint, OpenAPI 2, OpenAPI 3 experimental)

- `dredd ./openapi.yaml http://127.0.0.1:3000` (verified usage form).
- `dredd init`, `dredd` (run from `dredd.yml`), `--dry-run` / `-y` (parse only, no HTTP) (verified).
- `--hookfiles` / `-f`, `--language` / `-a`, `--server` / `-g`, `--server-wait` (default 3 s), `--loglevel` / `-l` (verified).
- OpenAPI 3 support is marked experimental by the project (verified).

## Pact (consumer-driven contracts)

- Workflow (verified): consumer tests record interactions to a pact file; provider verification replays the requests against the real provider with provider states.
- Publishing and `can-i-deploy`: `pact-broker can-i-deploy --pacticipant <name> --version <sha> --to-environment <env>` is **unverified**. Check with `pact-broker can-i-deploy --help` before use.

## Commands sketched in this skill but not sourced

- The Phase 1 route diff (access-log paths against spec paths using `awk`, `sed`, `sort`, `comm`, `jq`) is an illustrative sketch. Its field index depends on your log format, and the normalisation of `{id}` and UUID segments is a suggestion, not a sourced practice. Check each command with its own `--help` before use.

## Evidence to capture per finding

- The exact command, tool version and exit code.
- The request and response (status, content type, headers that matter, body with secrets redacted).
- The file path and line, or the JSON pointer, for spec findings.
- For a tool that was not run, say so. Never imply a check passed when it did not run.
