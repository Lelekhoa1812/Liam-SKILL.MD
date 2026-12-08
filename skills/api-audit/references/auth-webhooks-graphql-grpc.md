# Auth, GraphQL, gRPC, webhooks and event APIs

Read this when the API uses OAuth or JWT, exposes GraphQL or gRPC, sends or receives webhooks, or publishes events.

## Contents

1. OAuth 2.0 and 2.1
2. JWT validation
3. Scopes and object checks
4. GraphQL
5. gRPC
6. Outbound webhooks
7. Inbound webhooks
8. Event and async APIs
9. Operations and SLOs

## 1. OAuth 2.0 and 2.1

Sources: RFC 9700 OAuth 2.0 Security Best Current Practice (BCP 240, January 2025 per the fetched text) and the OAuth 2.1 Internet-Draft (draft-ietf-oauth-v2-1-17, not an RFC; verified in part).

From RFC 9700 (verified):
- Public clients MUST use PKCE. Confidential clients SHOULD. The authorisation server MUST support and enforce PKCE, and use S256.
- Redirect URIs: exact string matching. The loopback port exception applies to native apps. Wildcards are discouraged.
- Sender-constrain access tokens with mTLS (RFC 8705) or DPoP (RFC 9449); this is a SHOULD. Public-client refresh tokens MUST be sender-constrained or rotated.
- Access tokens MUST NOT be passed in URI query parameters.
- The resource owner password grant MUST NOT be used. The implicit grant SHOULD NOT be used.
- Mix-up defence is REQUIRED when several authorisation servers are used. Authorisation responses MUST NOT use unencrypted connections.

From the OAuth 2.1 draft (verified in part): PKCE is required; the implicit and resource owner password grants are not specified; the authorisation server MUST reject redirect URIs that do not exactly match a registered one, with the loopback exception. The bearer-token query-string prohibition was **not verified** in this draft. Cite RFC 9700 for it.

Questions to ask: which flows are used (authorisation code with PKCE, client credentials, device)? Is token lifetime defined, and is revocation possible? Does any endpoint accept tokens in a URL?

## 2. JWT validation

Source: RFC 8725 JWT Best Current Practices (verified), plus the OWASP REST cheat sheet additions.

- Libraries must let the caller specify allowed algorithms, and each key must be bound to one algorithm. This prevents RS256-to-HS256 confusion (RFC 8725 section 2.1).
- Do not accept `none` unless protection is provided elsewhere (section 3.2).
- Validate every signature and reject the token if any check fails. Validate `iss` and `aud`; `aud` is required when one issuer serves several relying parties.
- Use an explicit `typ`, and keep token types mutually exclusive.
- Validate or allowlist `kid`. Do not blindly follow `jku` or `x5u`, because that is an SSRF risk. Keys need sufficient entropy; do not use a password directly as an HMAC key.
- The OWASP REST cheat sheet adds: choose the verification algorithm from server configuration, not from the token header; validate `iss`, `aud` and `exp` (and `nbf` where the profile requires it); keep a server-side denylist on `jti` for revocation.

Verifying a signature is not enough. Check the algorithm allowlist, `aud`, `iss` and `typ` as well.

Test matrix: missing token, expired token, malformed token, token from another issuer, `alg: none`, wrong audience, and a token whose `kid` points to an unexpected key source. Capture the response for each. Redact token values in the report.

## 3. Scopes and object checks

- Are scopes minimal and checked on each endpoint? Build a scope-by-endpoint matrix.
- Object-level checks belong to each request, not only to the collection. See API1 and API5 in `owasp-api-top10.md`.

## 4. GraphQL

Source: OWASP GraphQL Cheat Sheet (verified).

- Disable introspection in production and public environments. If it is needed, allow it only for approved roles. Disable GraphiQL in production.
- Introspection off is not a control. Field suggestions and field guessing still reveal the schema. Consider disabling suggestions, and make authorisation per field the real control.
- Depth and complexity limits are off by default. Set them. Add pagination to list fields.
- Set application-level timeouts on resolvers (the cheat sheet gives 10 seconds as an example; the right value varies).
- Batching and alias abuse: count distinct object requests per caller. Do not allow batching for sensitive operations (login, OTP, tokens). Cap the number of batched operations.
- HTTP rate limits do not see expensive queries. Apply GraphQL limits inside the business logic.
- Mask errors. Do not return stack traces in production.
- Check authorisation on every object, on both edges and nodes. Remove unneeded `node` and `nodes` fields. Control mutations separately.
- Allowlist input and use typed scalars. Persisted queries are **not verified** as guidance by the fetched page.

Libraries named by the cheat sheet (verified names): `graphql-depth-limit`, `graphql-input-number`, `graphql-cost-analysis`, `graphql-validation-complexity` (JavaScript); `MaxQueryDepthInstrumentation`, `MaxQueryComplexityInstrumentation` (graphql-java). Check each library's own documentation before adopting it.

Test approach (proposal): send an over-depth query; send an alias batch of 1,000 operations; send an introspection query; send a cross-user object request. Capture the status codes and timings.

Breaking changes: use graphql-inspector (see `breaking-change.md`).

## 5. gRPC

- Breaking changes: `buf breaking` with `WIRE_JSON`, `FILE` or `PACKAGE` (see `breaking-change.md`).
- Testing: Schemathesis supports gRPC unary calls through reflection (verified). See `tool-commands.md`.
- Status codes (verified from the gRPC error guide): CANCELLED, DEADLINE_EXCEEDED, UNIMPLEMENTED, UNAVAILABLE, UNKNOWN, INTERNAL, RESOURCE_EXHAUSTED, UNAUTHENTICATED. PERMISSION_DENIED, INVALID_ARGUMENT and FAILED_PRECONDITION were **not** on the fetched page; check them in the gRPC status documentation before citing.
- Rich errors send details as trailing metadata. Language support varies, and proxies cannot see the details.
- Deadlines: DEADLINE_EXCEEDED semantics are verified. The guidance on deadline values was not fetched. Check that every call has a deadline and that it propagates.
- Evolution rules: see the proto3 section of `breaking-change.md`.

## 6. Outbound webhooks

Source: Standard Webhooks specification v1.0.0 (verified from the project's spec on GitHub, Apache 2.0).

- Headers: `webhook-id` (stable across retries), `webhook-timestamp` (Unix seconds), `webhook-signature` (a space-delimited list of versioned signatures).
- Signed content (v1): `msg_id.timestamp.payload`, signed with HMAC-SHA256 keyed by the decoded secret; the base64 digest is prefixed `v1,`.
- Secrets: 24 to 64 random bytes, base64-encoded, prefixed `whsec_`.
- v2a asymmetric signatures (`endpoint_id.msg_id.timestamp.payload`, SHA-256, ed25519) are preferred by the spec. v1a is deprecated in favour of v2a.
- Multiple signatures in one header allow key rotation.
- The spec does not give a numeric timestamp tolerance. "5 minutes" appears only as a storage example. Choose and document a value.
- Producers retry until success or until delivery is judged impossible. The spec describes a multi-day schedule with backoff and jitter. HTTP 410 Gone means disable the endpoint.
- Consumers should use `webhook-id` as an idempotency key.

Outbound checks: SSRF protection on destination URLs (API7); bounded retries; signature present on every delivery; endpoint verification before delivery.

## 7. Inbound webhooks

WSTG 16.9 is titled "Inbound Webhooks" (verified title; body not fetched). Test:

- A wrong signature is rejected.
- A stale timestamp is rejected.
- A replayed `webhook-id` is rejected.
- An altered payload is rejected.
- Secret rotation works, including a period when two signatures are valid.

Store seen IDs for longer than the timestamp tolerance. A retry reuses the same ID, so the ID is the idempotency key.

## 8. Event and async APIs

- AsyncAPI and Arazzo rulesets are built into Spectral as `spectral:asyncapi` and `spectral:arazzo` (verified). Redocly lint supports AsyncAPI and Arazzo (verified).
- Zalando sections 19 to 21 cover events. Only the titles were verified.
- Check: a schema-registry compatibility mode (backward, forward or full). The sources here do not confirm the names of these modes, so check the registry's own documentation.
- Also check ordering keys, dead-letter handling, consumer idempotency (the same role as `webhook-id`), event versioning, and whether at-least-once delivery is documented. The Standard Webhooks retries imply duplicates; that inference is this skill's, not the spec's wording.

## 9. Operations and SLOs

Source: Google SRE book, service-level objectives chapter (verified).

- An SLI is a quantitative measure. An SLO is a target for an SLI. An SLA carries consequences.
- Pick a few SLIs that reflect what users care about: availability, latency, throughput and correctness. Use percentiles rather than averages.
- The error budget is 1 minus the SLO. Keep an internal margin tighter than any published SLO.
- Decide whether client-side errors (4xx) count against availability. Define "well-formed requests". Decide whether rate-limited 429s count.
- Check that a correlation ID is returned or logged (proposal).
