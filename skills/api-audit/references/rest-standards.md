# REST design, errors, pagination, rate limits and idempotency

Read this when checking a REST design against a named standard, or when writing a finding that cites a rule.

## Contents

1. Choose one standard per API
2. Errors: RFC 9457 Problem Details
3. Deprecation: RFC 8594 Sunset
4. Methods and status codes
5. Versioning
6. Naming and paths
7. Pagination
8. Rate limits: RateLimit header draft
9. Idempotency: Idempotency-Key draft
10. JSON:API
11. OWASP REST cheat sheet items
12. Standard citations and status

## 1. Choose one standard per API

Guidelines can disagree. Pick the standard the organisation has adopted, state it in the report, and do not silently mix rules from two of them. Record any conflict as a finding. The sources below are verified only as far as this section says.

## 2. Errors: RFC 9457 Problem Details

- Use `application/problem+json`. Members: `type`, `title`, `status`, `detail`, `instance`, all optional. A missing `type` defaults to `about:blank` (verified).
- Consumers must ignore unknown extension members (verified).
- Do not expose internals. The `status` member is advisory and must match the HTTP status (verified).
- Zalando #176 (MUST) requires problem JSON; #177 (MUST NOT) forbids stack traces in errors (verified).
- Check that a 4xx carries an actionable, stable code, and that a 5xx body contains no internals.

## 3. Deprecation: RFC 8594 Sunset

- Header form `Sunset: <HTTP-date>`. The resource is expected to become unresponsive at that time. Use the `sunset` link relation for retirement information (verified).
- Clients treat it as a hint (verified). Do not treat it as enforcement.

## 4. Methods and status codes

- Allowlist methods, reject others with 405, and check authorisation per method (OWASP REST cheat sheet, verified).
- Zalando #243 (MUST) requires official status codes (verified). Zalando #153 (MUST) requires 429 with headers for rate limits (verified).
- RFC 9110 (STD 97, June 2022) defines status and method semantics. The fetched text was truncated, so the sections for 405, 406, 415 and the Allow header were **not verified**. Read https://www.rfc-editor.org/rfc/rfc9110.html before citing a specific section.

## 5. Versioning

- Zalando #116 (MUST) semantic versioning of the spec document; #113 (SHOULD) avoid versioning; #114 (MUST) media-type versioning; #115 (MUST NOT) URL versioning (verified).
- Google AIP-180 is titled "Backwards compatibility"; AIP-185 is titled "API Versioning" (verified titles only).
- **Conflict**: Zalando #115 forbids URL versioning. Whether AIP-185 prescribes URL or media-type versioning was not verified. Read the AIP-185 page before comparing, and record any conflict. Do not choose silently.

## 6. Naming and paths

- Zalando #118 (MUST) snake_case property names; #129 (MUST) kebab-case path segments; #215 (MUST) API identifiers (verified numbers; the rule bodies were not all fetched).
- `openapi_lint.py` rule OAL012 flags uppercase path segments and mixed kebab and snake styles. Zalando #129 is the reference for kebab case in paths when that standard is chosen.

## 7. Pagination

- Zalando #159 (MUST) requires pagination; #160 (SHOULD) prefers cursor-based; #161 (SHOULD) pagination links; #254 (SHOULD) avoid total counts (verified).
- Google AIP-158 is titled "Pagination" (verified title only).
- JSON:API reserves `first`, `last`, `prev` and `next` links (see section 10).
- Questions to ask: is there a maximum page size? Is ordering stable under concurrent writes? Is the cursor opaque?
- `openapi_lint.py` rule OAL007 looks for a pagination query parameter on list GETs. It is a heuristic: a cursor parameter with an unusual name will be flagged, so confirm by reading the operation.

## 8. Rate limits: RateLimit header draft

Source: `draft-ietf-httpapi-ratelimit-headers`, draft-12, an Internet-Draft working-group document, not an RFC (verified).

- Fields: `RateLimit-Policy` (parameters `q`, `qu`, `w`, `pk`) and `RateLimit` (parameters `a`, `w`, `pk`, `c`), plus `RateLimit-Partition` (verified).
- **Discrepancy**: the draft's normative parameters are `q`, `a`, `w`, `pk` and `c`. Its FAQ and an example still use older names such as `limit`, `remaining` and `reset`. Do not write checks for `X-RateLimit-Remaining` or similar legacy names. Check the exact draft version before writing a test.
- Evidence to capture: a 429 from a burst test, with its headers, and the published policy.
- Cite the draft by number and date. Do not cite it as an RFC.

## 9. Idempotency: Idempotency-Key draft

Source: `draft-ietf-httpapi-idempotency-key-header`, draft-09, an Internet-Draft, not an RFC (verified).

- The value is an Item Structured Header (RFC 9651) and must be a String (verified).
- A key must be unique, and must not be reused with a different payload. This is a client MUST (verified).
- Status codes (SHOULD): 400 when the key is missing; 422 when a key is reused with a different payload; 409 when the original request is still in progress (verified).
- Retention: the server should publish an expiration policy. No period is set by the draft (verified).
- Use high-entropy keys, and consider a composite cache key (verified).
- Checks: are POST and other non-idempotent operations covered? Is a replayed response consistent with the original? Is the key scoped per client?
- `openapi_lint.py` rule OAL008 flags a POST with no `Idempotency-Key` header parameter. It is an info finding because the header is a draft.

## 10. JSON:API

Source: JSON:API v1.1 (verified).

- Media type `application/vnd.api+json` for Content-Type on every request and response. Only `ext` and `profile` parameters are allowed, otherwise 415. Respond 406 when Accept asks for unsupported extensions.
- A document must contain at least one of `data`, `errors` or `meta`. `data` and `errors` must not coexist. `included` appears only with `data`.
- Pagination links: `first`, `last`, `prev`, `next`. Unavailable links are omitted or null.
- Error object members: `id`, `links`, `status`, `code`, `title`, `detail`, `source`, `meta`. At least one is required.

## 11. OWASP REST cheat sheet items

Source: OWASP REST Security Cheat Sheet (verified).

- Allowlist methods; reject others with 405; verify authorisation per method.
- Validate length, range, format and type. Limit request size; oversized requests return 413.
- Require a supported Content-Type for request bodies; unsupported types return 415. Reserve 406 for Accept negotiation. Do not echo Accept into Content-Type. Send `X-Content-Type-Options: nosniff`.
- HTTPS only; HSTS; `Cache-Control: no-store` on sensitive responses; `X-Frame-Options: DENY` or CSP `frame-ancestors`.
- Generic errors; return 500 without internals.
- Keep audit logs, and sanitise what is logged.
- Return 429 when clients send requests too quickly.

## 12. Standard citations and status

| Source | Status | Use |
|---|---|---|
| RFC 9457 Problem Details | RFC, verified | Error bodies |
| RFC 8594 Sunset | RFC, verified | Deprecation hint |
| RFC 9110 HTTP Semantics | RFC, semantics partly unverified | Status and method rules; read the section first |
| Zalando RESTful API Guidelines | Public guideline; MUST/SHOULD labels and numbers verified (first part of the page); bodies of some sections truncated | Cite by number, for example "Zalando #176" |
| Google AIP index | Titles verified; per-AIP content not fetched | Cite by number and title; read the page before citing content |
| Microsoft REST API Guidelines | Repository structure verified; rule content not fetched | Read `azure/Guidelines.md` or `graph/GuidelinesGraph.md` before citing |
| JSON:API v1.1 | Verified | Only when the API uses JSON:API |
| RateLimit header draft | Internet-Draft, parameter discrepancy noted | Cite draft and date |
| Idempotency-Key draft | Internet-Draft | Cite draft and date |

Google AIP-155 is titled "Request identification", not "idempotency". Do not assume its content.
