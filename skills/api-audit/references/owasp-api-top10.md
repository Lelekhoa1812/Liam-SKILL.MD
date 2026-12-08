# OWASP API Security Top 10 (2023): challenge and test approach

Read this when mapping an API design or endpoint to the OWASP API risks, or when planning a runtime security test.

Risk titles and summaries are verified from the OWASP API Security Top 10 2023 edition. The test approaches are this skill's proposals, anchored to the WSTG chapter 16 sub-section titles, which were verified as an index only. The per-test WSTG bodies were not retrieved, so check them before citing a specific test procedure.

WSTG chapter 16 index (verified): 16.1 API Reconnaissance; 16.2 BOLA; 16.3 Excessive Data Exposure; 16.4 BFLA; 16.5 Testing API Authentication Mechanisms; 16.6 API Rate Limiting and Resource Consumption; 16.7 API Mass Assignment; 16.8 GraphQL; 16.9 Inbound Webhooks; 16.10 gRPC.

Source for risk summaries: https://api-security.owasp.org/editions/2023/en/0x11-t10

## Risks

| ID | Risk (verified title) | Challenge questions | Test approach (proposal) | Evidence |
|---|---|---|---|---|
| API1 | Broken Object Level Authorization: any function that takes an object ID must check the caller may access that object. | Does every ID-bearing route check ownership or tenant? Are IDs sequential or guessable? | Two accounts (A and B) plus an unauthenticated caller. Request A's objects as B for every ID-bearing route and every verb (WSTG 16.2). | Request and response pairs; table of routes tested. |
| API2 | Broken Authentication: clients or tokens can be compromised or impersonated. | Which auth schemes? Token lifetime, rotation, revocation? Are login and reset endpoints rate-limited? | Missing, expired, malformed and other-issuer tokens; JWT checks (see `auth-webhooks-graphql-grpc.md`); credential-stuffing exposure on login (WSTG 16.5). | Token validation matrix. |
| API3 | Broken Object Property Level Authorization: covers both excessive data exposure and mass assignment. | Does the response include fields the caller should not see? Can the caller write read-only or privileged fields? | Compare response bodies across roles for hidden fields (WSTG 16.3). Send privileged properties (role, isAdmin, tenantId, ownerId) in POST and PATCH bodies and check whether they persist (WSTG 16.7). | Field diff per role; list of accepted properties. |
| API4 | Unrestricted Resource Consumption: bandwidth, CPU, memory, storage, and per-request charges from third parties. | Limits on page size, body size, query cost, file size and per-user quota? Which endpoints trigger paid third parties (SMS, email)? | Request the maximum page size; send oversized bodies (expect 413); send deep or large queries; check 429 behaviour and headers (WSTG 16.6). Test cost-triggering endpoints only in a sandbox. | Limits table; measured responses. |
| API5 | Broken Function Level Authorization: admin or hierarchy functions reachable by lower roles. | Is there one policy per function? Are admin endpoints distinct and checked? | Call every privileged route as each lower role and as unauthenticated. Try method swapping (GET versus DELETE) (WSTG 16.4). | Role-by-endpoint matrix. |
| API6 | Unrestricted Access to Sensitive Business Flows: automated misuse of flows such as purchase or comment. | Which business flows matter? Is there anti-automation, per-flow limits or proof-of-humanity? | Script each flow at volume in a sandbox; confirm limits and anomaly detection. | Flow inventory; throughput results. |
| API7 | Server Side Request Forgery: the API fetches a user-supplied URI without validation. | Which endpoints accept URLs (webhook targets, imports, previews)? Are internal ranges and metadata addresses blocked? | Supply internal, loopback and link-local addresses, and redirects to them; check egress allow-listing. | Request and observed outbound behaviour. |
| API8 | Security Misconfiguration: complex configuration left at unsafe defaults. | CORS origins, verbose errors, stack traces, debug endpoints, TLS versions, HSTS, content-type enforcement? | Check headers and error bodies against the REST items in `rest-standards.md` section "OWASP REST cheat sheet items". | Configuration review; header captures. |
| API9 | Improper Inventory Management: unknown hosts, versions and debug endpoints. | See Phase 1 in SKILL.md. | Compare observed routes with the spec; probe for debug, old-version and internal paths. | Inventory list. |
| API10 | Unsafe Consumption of APIs: trusting third-party API data. | Does the API validate and bound data from partners and upstreams? Does it follow redirects blindly? | Feed malformed or oversized upstream responses through a test double; check validation and timeouts. | Test-double results. |

## Rules that apply across the risks

- Authorisation is checked per object and per function, on every verb. A single check on the collection route does not protect the item route.
- Introspection being off is not a control. Field suggestions and field guessing still reveal schema, so authorisation per field is the control (see `auth-webhooks-graphql-grpc.md`).
- Rate limits applied per HTTP request do not see batched or aliased operations. Count the operations, not only the requests.
- Test only the environments you are authorised to test. Some checks write data or incur cost; run them in a sandbox with test accounts.
