# Angle: network and protocol testing

Read this when the scope includes TLS, HTTP semantics, an API contract (OpenAPI, GraphQL, gRPC, WebSocket, SSE, webhooks), DNS or email authentication, a message broker, or the behaviour of proxies, CDNs and WAFs.

## Contents

1. How to use this file
2. TLS and certificates
3. HTTP semantics
4. API testing
5. DNS and email authentication
6. MQTT and other protocols
7. Network fault injection
8. Scanning boundaries
9. Proxies, CDNs and WAFs
10. Technique index by safety class

## 1. How to use this file

Every technique carries a safety class. Authorisation is the contract's: passive needs repo or access only, active-benign needs a named target the user confirms they own, disruptive needs the written authorisation record, a non-production target unless the record covers production, numeric ceilings and a kill switch. See [safety-and-authorisation.md](./safety-and-authorisation.md).

Format of each entry: what it finds, when to use it, how to run it, class and authorisation, evidence, common mistake.

Evidence for every network check: the raw tool output file, the command line, timestamps, and the target and scope statement. Store them under `evidence/<id>/` in the run folder.

Cloud targets: a hosting provider's testing policy applies on top of ownership. Policies are undated, so say "as read on 7 December 2026, check the live page" and apply the strictest of provider policy and contract. Do not assert what Google Cloud allows for load testing, because its policy text was not retrieved.

## 2. TLS and certificates

**Finds:** weak protocol versions or ciphers, bad certificate chains, missing HSTS, expiring certificates, renewal that is not automated.

**Standards.** Cite TLS 1.3 as RFC 9846 (July 2026), which obsoletes RFC 8446, and name 8446 only as the former number. NIST SP 800-52 Rev 2 (August 2019) is still the current published revision, and NIST has said it will be revised: do not describe a Rev 3 as final. Re-verify all of this before relying on it. Link to TLSRef (Mozilla's Server Side TLS guidance moved there) and do not hard-code cipher lists in a test or report, because the profile values were not retrievable here and they change.

**Certificate lifetimes.** Public certificate maximum lifetimes fall to 200 days for certificates issued on or after 15 March 2026, 100 days from 15 March 2027 and 47 days from 15 March 2029. This is from CA/Browser Forum Baseline Requirements v2.3.2 (3 December 2026), applies to public CAs by issuance date, and must be re-verified before you rely on it. The practical test is whether renewal is automated and monitored, and what alert fires before expiry.

**OCSP.** Do not treat stapling as universal. Let's Encrypt announced removal of OCSP URLs on 7 May 2025 and responders off on 6 August 2025, and the page carries no completion note. Make the stapling check conditional: only if the served certificate contains an OCSP URL. Other CAs were not checked.

| Technique | Class | Authorisation | How to run | Common mistake |
|---|---|---|---|---|
| Read the served certificate and chain | passive | access | `openssl s_client` with `-servername`, or the browser. Flag detail is unverified: check `--help` | Omitting `-servername`, so a name-based host returns the wrong certificate |
| Scan protocols and ciphers | active-benign | ownership or written permission | `testssl.sh` or `sslyze`, own host only. Recipes in [tool-recipes.md](./tool-recipes.md) | Scanning the CDN edge and assuming the origin matches. Scanning only port 443 and missing other TLS ports or STARTTLS services |
| Compare against a profile | active-benign | as above | sslyze has a mode that checks against the TLSRef intermediate or modern profile and exits non-zero if not compliant | Treating a profile miss as a vulnerability. It is a policy deviation |
| HTTP/2 and HTTP/3 behaviour | active-benign | as above | `curl --http1.1`, `--http2`, `--http3` (HTTP/3 needs a curl build with QUIC). Check the `Alt-Svc` header | Assuming a successful h3 request proves fallback works when UDP 443 is blocked |
| HSTS | passive | access | Read the header from an HTTPS response. Check it is not sent over plain HTTP, that `max-age` is large, and that `includeSubDomains` is only set when every subdomain is ready. HSTS is RFC 6797 (background, unverified in the notes) | Enabling preload before auditing subdomains. Preload is effectively irreversible |

## 3. HTTP semantics

**Baseline.** RFC 9110 (semantics), RFC 9111 (caching) and RFC 9112 (HTTP/1.1 messaging), June 2022. RFC 9112 is updated by RFC 9931, whose subject was not read, so do not describe it.

**Finds:** wrong status codes, non-idempotent PUT or DELETE, cacheable private responses, bad conditional or range handling, CORS and cookie mistakes, unsafe redirects.

| Check | Class | How to run | Evidence and common mistake |
|---|---|---|---|
| Methods and status codes | active-benign on test data. Disruptive if write methods hit real data | OPTIONS and HEAD. Repeat PUT and DELETE on a test object and confirm the same outcome. An unsupported method returns 405 with an `Allow` header | Response pairs. Mistake: write methods against production |
| Caching | passive to active-benign | Read `ETag`, `Last-Modified`, `Cache-Control`, `Vary`. Resend with `If-None-Match` and expect 304. `Range: bytes=0-99` expects 206 with `Content-Range`, and a bad range expects 416 | Headers. Mistake: authenticated responses cacheable by a shared cache because `private` or `no-store` is missing |
| CORS preflight and real request | active-benign | Send an `OPTIONS` preflight and the real request with a foreign `Origin`. Read `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials` and `Vary: Origin`, using MDN's CORS rules as the checklist | Headers. Mistake: wildcard origin with credentials, or a reflected origin without `Vary: Origin` |
| Cookies | passive | Check `Secure`, `HttpOnly`, `SameSite`, and the `__Host-` prefix on session cookies, per MDN's cookie guide. Behaviour of the `Partitioned` attribute is unverified | `Set-Cookie` lines with values redacted. Mistake: pasting a live cookie |
| Redirects | active-benign | Follow each redirect and re-check the host against the allowlist. Check HTTP redirects to HTTPS and that open redirect parameters are validated | Redirect chain. Mistake: following a redirect to a host that is not in scope |
| Request smuggling | disruptive for live probing | Checklist review only by default: is HTTP/2 used end to end, does the front end normalise ambiguous requests, does the origin reject requests with both `Content-Length` and `Transfer-Encoding`, is the connection discarded after a server error, is connection reuse to the origin reviewed. Live probes can poison shared connections and affect other users, so they need the written record and an isolated non-production target | Configuration evidence. Mistake: probing production behind a shared CDN |

Smuggling arises when a front end and back end disagree about message framing. Per the PortSwigger academy, risk is mainly in HTTP/2-to-HTTP/1 downgrade, and attacks can affect other users.

## 4. API testing

**Finds:** contract violations, server errors on odd input, auth gaps, breaking changes, unsafe webhook handling.

### 4.1 OpenAPI-driven testing with Schemathesis

- Generates tests from OpenAPI 2.0 to 3.2, GraphQL and gRPC unary methods, and prints a `curl` or `grpcurl` reproducer for each failure.
- Its stateful phase chains operations and runs by default in `schemathesis run`. The documentation's examples create real data. Class: active-benign to disruptive, because it creates and may delete resources. Staging only, a scoped token (never an admin token), non-production data, and a request-rate cap. `--phases` exists to select phases. Whether a rate flag exists is unverified: check `--help`.
- Common mistake: pointing it at production, or with an admin token, then deleting data.

### 4.2 Other API fuzzers

- RESTler is a stateful fuzzer. Its README warns that Fuzz mode may cause outages, resource leaks, degraded performance or backend corruption, and says to run Test mode first. Compile and Test modes against staging are active-benign. Fuzz-lean and Fuzz are disruptive. Release date unverified.
- Dredd is archived (8 November 2024). Do not recommend it for new work.
- Example-based collection runners (Newman, Bruno) were not researched. Positioning is unverified.

### 4.3 GraphQL

OWASP's cheat sheet gives qualitative controls only, with no numeric limits, so do not invent thresholds. Check that depth, batching and alias limits exist and that introspection is disabled in production. A single introspection query is active-benign. Deeply nested, aliased or batched queries are disruptive and need the record.

### 4.4 gRPC

- `buf breaking --against '.git#branch=main'` is a compatibility gate. Categories from strictest to most lenient: FILE (default), PACKAGE, WIRE_JSON, WIRE. Choose the category that matches your consumers: FILE is noisy when consumers only need WIRE, while WIRE misses breakage for JSON-transcoding clients. Class: passive (local).
- Health: `grpc.health.v1.Health` `Check`. List and describe with `grpcurl`, which uses reflection by default or `-proto` or `-protoset` when reflection is off. Class: active-benign. Reflection left on in production is worth reporting as an inference from OWASP's introspection guidance, not a gRPC rule.

### 4.5 WebSocket and SSE

Unsourced beyond the specs, so test conservatively on your own endpoint (active-benign): the handshake checks `Origin` and authenticates, SSE reconnects with `Last-Event-ID`, ping and pong and idle timeouts behave, and a proxy that buffers or times out does not silently break the stream. Specs: RFC 6455 for WebSocket, the WHATWG HTML spec for SSE. Unverified: check the live source for details.

### 4.6 Webhooks (sender and receiver)

Receiver-side tests on your own endpoint are active-benign. Use a payment provider's guidance as a model, not a rule:

- Verify the signature over the raw body before parsing JSON. Parsing first changes the signed bytes.
- Reject a replay with an old timestamp. A default tolerance of about 5 minutes is one provider's choice. Never set tolerance to 0.
- Alter one byte of the body and expect rejection.
- Send the same event id twice and expect one side effect. Events can arrive out of order and duplicates happen.
- Return 500 and check retries and backoff.
- Use constant-time comparison. Return 2xx quickly and process asynchronously.
- Clock skew breaks timestamp checks, so confirm time sync.

Stub the sender's real third parties. Common mistake: parsing before verifying.

## 5. DNS and email authentication

**Finds:** wrong or stale records, missing email authentication, resolver and cache confusion.

- DMARC is RFC 9989 (May 2026), which obsoletes RFC 7489 and RFC 9091. Companion RFCs 9990 and 9991 were not read. Cite 9989 first.
- Queries are passive (public DNS). Use `dig` for A, AAAA, MX and TXT, `dig +trace` for delegation, and compare authoritative servers. Do not rely on a cached resolver to judge propagation.
- Email: look up SPF (TXT, with its 10-lookup limit), the DKIM selector record (`<selector>._domainkey.<domain>`), the DMARC record (`_dmarc.<domain>`), MTA-STS and TLS-RPT. To check headers, send a test message to a mailbox you own and read `Authentication-Results`. This is active-benign. SPF, DKIM, MTA-STS and `dig +dnssec` details are background knowledge, so unverified: check the live source before asserting them.
- Common mistake: moving DMARC to `p=reject` before reports show all legitimate senders align.

## 6. MQTT and other protocols

Short checklist. All are background knowledge except the MQTT 5.0 specification (OASIS Standard, 7 March 2019). Unverified: check the live source before asserting details.

- MQTT: on your own broker (active-benign), check authentication, TLS (typically port 8883), ACLs, retained messages, QoS 1 and 2 duplicate delivery, and last-will. On a shared broker retained messages and wildcards can affect other clients, so that is disruptive.
- SSH and SFTP: key-only authentication, no root login, modern key exchange and ciphers, host key fingerprints, SFTP permissions on a test account.
- NTP and clock: check clock skew, because it breaks TLS validity, token expiry and signed webhooks. Passive.
- AMQP: not researched. Treat as unverified.

## 7. Network fault injection

Fault injection (latency, resets, partitions, packet loss) belongs to resilience testing. Read [angles-performance-resilience.md](./angles-performance-resilience.md). Short rules here: Toxiproxy on localhost or in CI is active-benign. Anything on a shared host, cluster or cloud account is disruptive. `tc netem` acts on every packet of a device unless filtered, so it can cut your own SSH session.

## 8. Scanning boundaries

- Nmap's guide says to secure written authorisation, that legality varies, that complaints to ISPs are common and criminal cases rare but real, and that a scan followed by an exploit attempt is much more likely to be treated as an attack.
- The same guide says sensitive systems are safer without `-sV`, `-O` and NSE scripts, and with slower timing and fewer ports and hosts.
- Safe profile (the research team's synthesis, not a vendor rule): one named host you own, a TCP connect or SYN scan of a stated port list, timing `-T3` or slower, no version detection, OS detection or NSE scripts unless authorised, and the time and scope logged. Compare open ports with an expected-ports list. Class: active-benign on your own systems with owner approval.
- Disruptive and prohibited without written authorisation: full port ranges, aggressive timing, NSE `intrusive` or `dos` categories.
- Common mistake: scanning a cloud IP that now belongs to someone else, or a third-party SaaS or CDN edge because DNS pointed there. Resolve the name, confirm the address belongs to the user, then scan.
- `scanme.nmap.org` may be scanned with Nmap only, with no exploits or DoS, and about a dozen scans a day. Do not use it as a general test target.

## 9. Proxies, CDNs and WAFs

Intermediaries disagree with the origin. Smuggling is the only class with a primary source here. The rest are checklist items from background knowledge: unverified, check the live source before asserting them. All are active-benign on your own estate.

- Edge versus origin: test both, and do not assume they match. A WAF block page differs from an origin response. Check whether the origin is reachable directly by address (a bypass), only on your own estate.
- Trust of forwarding headers: the application should trust `X-Forwarded-For`, `X-Forwarded-Proto` and `Forwarded` only from known proxies. A spoofed header should not change rate limiting or allow-lists.
- Host handling: `Host` and `X-Forwarded-Host` should not build password-reset links or cache keys.
- Path normalisation: `//`, `/./`, encoded dots and slashes, trailing slash and case should behave the same at CDN, WAF and origin, so access rules cannot be bypassed.
- Cache key: it includes everything the response varies on, and authenticated responses are not cached.
- Timeouts: a load-balancer idle timeout shorter than the back end's keep-alive causes intermittent 502 responses. Large uploads and WebSocket upgrades must survive every hop.
- Common mistake: testing one hop and assuming the chain behaves alike.

## 10. Technique index by safety class

| Class | Techniques | Authorisation |
|---|---|---|
| passive | DNS queries, certificate reads, header and cookie reads, HSTS reads, `buf breaking` locally, capture of your own traffic | Repo or access |
| active-benign | TLS scans, curl probes, CORS checks, redirects, single-host nmap safe profile, introspection and `grpcurl list`, WebSocket and SSE checks, webhook receiver tests, Schemathesis and RESTler Test mode on staging with limits, MQTT on your own broker | Named target the user confirms they own |
| disruptive | Live smuggling probes, GraphQL depth, alias and batch abuse, RESTler Fuzz modes, Schemathesis stateful phase on shared data, `tc netem` on shared hosts, rate-limit pushing past limits, slow-client stalls at volume, full-range or NSE nmap | Written authorisation record, non-production unless the record covers production, ceilings, kill switch |
