# Sources

Read this to see which standard or documentation backs a rule. Rules not listed here are the skill's own practice.

| Source | Backs |
| --- | --- |
| [RFC 9110 HTTP Semantics, section 9.2: safe and idempotent methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2) | `GET`, `HEAD`, `PUT` and `DELETE` are idempotent by definition; `POST` and `PATCH` are not, so the service must supply idempotency for them. |
| [RFC 9110 section 13: conditional requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13) and [RFC 6585 section 3: 428 Precondition Required](https://www.rfc-editor.org/rfc/rfc6585.html#section-3) | `ETag`, `If-Match`, `412` for a stale version and `428` when the precondition is required but missing. |
| [RFC 9457 Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html) | The error body shape: `type`, `title`, `status`, `detail`, `instance` and extension members. |
| [RFC 6585 section 4: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) and [RFC 9110 section 10.2.3: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3) | Rate-limit responses and telling the client when to retry. |
| [IETF HTTPAPI draft: The Idempotency-Key HTTP Header Field](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) | Client-generated keys for `POST` and `PATCH`, key reuse with a different payload, and concurrent requests with the same key. |
| [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) | Broken object-level authorisation (API1), broken object property level authorisation and mass assignment (API3), unrestricted resource consumption (API4), broken function-level authorisation (API5). |
| [OWASP Mass Assignment Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html) | Rejecting or allow-listing request fields instead of binding the whole body to a model. |
| [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) | What to log, and data that must not be logged. |
| [W3C Trace Context](https://www.w3.org/TR/trace-context/) | The `traceparent` header for carrying a request or trace id across services. |
| [PostgreSQL documentation: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) | Read Committed allows lost updates in read-modify-write; serialisable transactions can fail and must be retried in full. |
| [PostgreSQL documentation: SELECT, the locking clause](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE) and [INSERT ... ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT) | Row locks for read-check-write, and unique-constraint based creates. Other engines have equivalents; use the engine's own documentation. |
| [Timeouts, retries and backoff with jitter (Amazon Builders' Library)](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) | Choosing timeouts from measured latency, retrying at one layer, exponential backoff with jitter, and retry amplification. |
| [Google SRE book, chapter 22: Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) | Deadline propagation, retry budgets and limiting retries per request. |
