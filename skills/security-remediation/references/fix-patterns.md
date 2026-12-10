# Fix patterns by class

Read this when choosing where a fix belongs, searching for siblings, or picking the preventive control for a class. Each entry gives the owning boundary, the sibling search and the control. The search commands are examples; use the project's own code search or static analyser if it has one.

## Contents

- [General method](#general-method)
- [Injection: SQL, command, template, LDAP](#injection-sql-command-template-ldap)
- [Broken authorisation: IDOR, missing function check](#broken-authorisation-idor-missing-function-check)
- [Cross-site scripting](#cross-site-scripting)
- [Path traversal and unsafe file handling](#path-traversal-and-unsafe-file-handling)
- [Server-side request forgery](#server-side-request-forgery)
- [Unsafe deserialisation](#unsafe-deserialisation)
- [Cryptography and tokens](#cryptography-and-tokens)
- [Sensitive data in logs and errors](#sensitive-data-in-logs-and-errors)
- [Revocation and live sessions](#revocation-and-live-sessions)
- [Configuration and headers](#configuration-and-headers)

## General method

1. **Write the invariant.** One sentence, in terms of actors and assets: "only the owner of a document can change its sharing", "no user-supplied string reaches the shell". If you cannot write it, you do not yet understand the finding.
2. **Find the owner.** The owner is the place where every path to the effect passes and where the needed context exists: the repository method all readers call, the one HTTP client, the template engine's escaping. A route handler is rarely the owner; there is usually more than one handler.
3. **List the siblings.** Search for the same sink, the same unsafe call and the same data. Include background jobs, admin tools, bulk endpoints, exports, webhooks, older API versions and scripts. Put every hit in the ledger: fixed in this change, a new finding, or safe with the reason.
4. **Prefer the framework's safe API to a hand-written filter.** Blocklists of characters miss encodings; the safe API was built and tested for this.
5. **Keep the fix small.** Move the check to the owner, make the unsafe form private, and stop.

## Injection: SQL, command, template, LDAP

- **Owner**: the place queries or commands are built. Use bound parameters, an argument list instead of a shell string, and a template engine with auto-escaping on.
- **Not a fix**: escaping quotes, stripping characters, length limits. They fail on encodings, other dialects and the next field.
- **Siblings**: string concatenation or interpolation into query or command calls, for example `grep -rnE "execute\(f?['\"].*(\+|\{|%s)" src/` for SQL or a search for `shell=True` and `exec(` style calls. Dynamic identifiers (column or table names) cannot be bound; map them through an allowlist.
- **Control**: a static rule that flags interpolation into the query or command API; a query builder as the only exported path to the database.

## Broken authorisation: IDOR, missing function check

- **Owner**: the data-access layer, scoping each lookup by the caller's tenant or ownership, or a policy function every handler calls with the object, not just the route.
- **Not a fix**: hiding the button, checking only that a session exists, unguessable ids.
- **Siblings**: every reader and writer of the same table or object: list, get, export, bulk, search, webhooks, jobs that act on a user's behalf. Search for the model or table name, not the route.
- **Control**: make the unscoped lookup private; a test helper that runs each route as a second tenant and expects refusal; a rule that bans raw table access outside the repository.

## Cross-site scripting

- **Owner**: the output layer. Keep the framework's auto-escaping on and encode for the context (HTML body, attribute, URL, script). Sanitise rich HTML with a maintained allowlist sanitiser, on output.
- **Siblings**: every bypass of escaping, for example raw-HTML helpers, `innerHTML` assignments, `|safe` filters or their equivalent in your framework.
- **Control**: a lint rule against the raw helpers; a content security policy without `unsafe-inline` as defence in depth, not as the fix.

## Path traversal and unsafe file handling

- **Owner**: one function that maps a user-supplied name to a path: resolve it, then confirm the result is inside the allowed base folder. Prefer opaque ids mapped to stored paths over user-chosen names.
- **Siblings**: every place a request value meets `open`, archive extraction, static file serving, or upload storage.
- **Control**: the safe function as the only file helper, a type for validated paths, a rule against raw joins with request data. Write secret or credential files with restrictive permissions at creation time, not with a permission change afterwards.

## Server-side request forgery

- **Owner**: a single outbound HTTP client that resolves the host, rejects private, loopback, link-local and metadata addresses after resolution, connects to the address it checked, and follows redirects only through the same check.
- **Not a fix**: a string check on the URL. Alternate address forms (decimal, IPv6-mapped, DNS that changes between check and use) bypass it.
- **Siblings**: every outbound call taking a user-influenced URL: webhooks, link previews, importers, image fetchers, PDF renderers.
- **Control**: ban direct use of the raw HTTP library outside the wrapper; deny metadata endpoints at the network layer as well.

## Unsafe deserialisation

- **Owner**: the parsing call. Use a data-only format and a safe loader; validate against a schema after parsing.
- **Siblings**: every call to the unsafe loader, including caches, queues and session stores that deserialise objects.
- **Control**: a rule banning the unsafe loader; a type that only the safe parser produces.

## Cryptography and tokens

- **Owner**: one module that issues and checks tokens, hashes passwords and encrypts data, using the platform's vetted primitives.
- **Not a fix**: a longer homemade key or a different home-grown algorithm.
- **Siblings**: other comparisons of secrets with `==` (use constant-time comparison), other random calls used for tokens, other password hashing.
- **Control**: a rule against the weak primitives; the crypto module as the only importer of the low-level library.

## Sensitive data in logs and errors

- **Owner**: the logger configuration and the error handler, with field-level redaction and a generic error body for clients.
- **Siblings**: logging of whole request objects, headers, query strings, URLs with tokens, and exception messages that echo input.
- **Control**: a redaction filter with a test; a rule against logging whole request objects. Check whether anything already logged needs purging and whether a logged secret must be rotated.

## Revocation and live sessions

- **Owner**: the place that serves continuing access: each message on a stream, each file read, each token refresh. Permission checked once at connect lasts until disconnect.
- **Siblings**: websockets, server-sent events, long polls, signed URLs, cached permissions, background jobs started before the revoke.
- **Tests**: connect first, then revoke, then expect the next message refused; plus a reader who still has access as the control.

## Configuration and headers

- **Owner**: the shared configuration or middleware, not each response.
- **Siblings**: every environment and service built from the same template.
- **Control**: a test or CI check that asserts the setting in the built configuration.
