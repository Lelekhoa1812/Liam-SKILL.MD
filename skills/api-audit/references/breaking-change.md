# Breaking-change analysis

Read this before judging whether an API change breaks consumers, or before choosing a diff tool for OpenAPI, Protobuf or GraphQL.

## The baseline comes first

A breaking-change check compares a candidate against a baseline. Choose the baseline deliberately:

- Use the last release that consumers actually depend on, not the branch tip. Diffing against the wrong ref hides breaks.
- If there is no released version, say so in the report, and name the git ref you used.
- If several versions are live, run the check against each one that still serves traffic.

Linting is not compatibility. A clean lint run says nothing about breaking changes. Run a diff tool against the baseline as well.

## Classes of change

| Class | Meaning | Examples |
|---|---|---|
| breaking | Clients built against the old contract can fail. | Removed path or operation; new required request field; removed response field; narrowed request enum; changed type. |
| dangerous | May fail depending on the client. | New enum value in a response, for a client with a closed enum; removed request parameter that a strict server now rejects. |
| non-breaking | Clients keep working. | New optional request field; new path; new optional response field. |

The breaking and dangerous terms match the graphql-inspector categories (verified). The rule set in `scripts/spec_diff.py` uses the same three categories.

## Tools by format

### OpenAPI: oasdiff (preferred when installed)

Install and command status are in `tool-commands.md`. Use `oasdiff breaking` for breaking changes only, `oasdiff changelog` for consumer-relevant changes, and `oasdiff diff` for a full machine-readable diff. Check every subcommand and the `--fail-on` behaviour with `oasdiff --help` before use.

### OpenAPI: scripts/spec_diff.py (stdlib fallback)

When oasdiff is not installed, run the stdlib checker. It is a first pass, not a replacement:

```bash
python3 skills/api-audit/scripts/spec_diff.py <baseline.json> <candidate.json> --format text
```

It reports the rules below. Exit code 1 means a breaking change was found. It follows only local `$ref` targets, flattens `allOf`, and reports `oneOf` and `anyOf` as not compared. Treat its output as a list to verify, not a final verdict.

| Rule | Category |
|---|---|
| removed-path, removed-operation | breaking |
| removed-success-response (2xx) | breaking |
| removed-error-response (non-2xx) | dangerous |
| new-required-param, param-now-required | breaking |
| removed-param | dangerous |
| auth-now-required | breaking |
| auth-removed | dangerous |
| request-body-now-required | breaking |
| request-media-type-removed, response-media-type-removed | breaking |
| response-field-removed | breaking |
| request-field-removed | dangerous |
| required-field-added | breaking |
| type-changed (any change of `type`) | breaking |
| enum-narrowed (request, or an enum constraint added) | breaking |
| enum-value-removed (response) | breaking |
| enum-value-added (response) | dangerous |
| path-added, composition-not-compared | info |

Checking the rules against the research: removed path or operation, new required parameter, removed response field and narrowed enum are the classes the research names. Changed status codes and changed auth requirements are also covered above.

### Protobuf: buf breaking

Pick the category from the consumers, not from habit:

- `FILE` (default): protects generated source. The research names it for C++ and Python.
- `PACKAGE`: per-package generated code. The research names it for Go.
- `WIRE_JSON`: binary and JSON encodings. Use it when Connect, gRPC-Gateway or gRPC JSON is in use. The research recommends it as the minimum.
- `WIRE`: binary only. Use only when JSON decoding cannot occur.

Command status is in `tool-commands.md`. Verify `buf.yaml` `breaking: use:` with the buf documentation before relying on it.

### GraphQL: graphql-inspector

Use the breaking, dangerous and non-breaking categories. Command syntax was not verified; check with `npx graphql-inspector --help` before use.

## Protobuf evolution rules (proto3 language guide, verified)

- Never reuse a field number. Changing a field number is not a safe change.
- After deleting a field, reserve its number and its name, so nobody reuses them.
- Adding enum values is safe. Unknown enum values are preserved, but each language represents them differently. Check each consumer's language.
- `int32` to `int64` is listed as compatible, but values that do not fit are truncated when read.
- Renaming a field changes its JSON and TextProto representation. Binary wire compatibility does not protect JSON consumers, which is why `WIRE_JSON` matters.

## Deprecation and versioning

- A breaking change needs a version change or a deprecation path. Shipping a breaking change to a live, consumed contract without one is Critical under the severity scheme in SKILL.md.
- The `Sunset` HTTP header (RFC 8594, verified) announces the date a resource is expected to become unresponsive. It is a hint for clients. Do not rely on it to stop traffic.
- Zalando rule #185 (verified) says client approval is required before shutdown. Record who approved it.
- Versioning style (URL, media type, header) is a separate decision. See `rest-standards.md` for the conflict between the standards.

## Report fields

- Baseline (ref or file, date) and candidate (ref or file).
- The exact command run, tool version and exit code.
- Counts per category, and the list of breaking and dangerous findings with their locations.
- Consumers known to depend on each removed or changed element, if telemetry exists. If it does not, say so.
