# Write safety: partial reads, partial failures, retries

Read this when an endpoint replaces a whole resource or list (PUT, a full-body PATCH, "set members"), when a list or batch endpoint can succeed for some items and not others, when a POST creates something with a cost or an outside effect, or when a client retries on timeout. These defects pass lint and the breaking-change diff, because the contract looks fine; they show up as lost data and double charges.

## Contents

1. A truncated read must not be written back
2. Partial failure inside a 200
3. Idempotency keys bound to the payload
4. A timeout means the outcome is unknown
5. How to report these

## 1. A truncated read must not be written back

Many reads return less than the whole: a page of results, the first 100 members, a body cut at a size limit, a summary view without nested fields. If a client (or an agent, or a sync job) loads that view, edits it and sends it back to an endpoint that replaces the whole set, every item it never saw is deleted.

Check:

- Does any read cap, page or summarise a collection that a write elsewhere replaces as a whole? Look for list fields inside a resource (labels, tags, assignees, members, permissions) and for `PUT` or "set" operations on them.
- Does the read tell the client it was cut? A `next` cursor, a `truncated: true` flag, a `total` larger than the returned count, or a documented maximum. Silence is the defect: the client cannot know.
- Does the replacing write protect itself? Good answers: it takes an `If-Match` ETag or a version and rejects a stale or partial base with 412 or 409; it accepts add and remove operations instead of a full list; or it refuses a body that came from a view marked as cut.

Rule for any client code you review, including agent tools: never write back a list or body obtained from a truncated or paginated read. Read every page first, or switch to add and remove operations.

## 2. Partial failure inside a 200

A list, search or batch endpoint that calls several backends may return 200 with some of them missing. If the response body has no place to say so, a failed backend looks the same as "no results", and clients show an empty state or, worse, act on it (a sync that deletes local items the server "no longer has").

Check:

- Does a 200 response carry a field for the parts that failed, such as `errors`, `failed`, `partial: true` or per-item status in a batch result? Is it in the schema, not just in one example?
- Does the documentation say clients must check it, and do the known clients check it before showing "empty" or deleting anything?
- For batch writes, is each item's outcome reported separately, with a status a client can retry on? A single 200 for a batch where three of ten items failed is a finding unless the body says which three.
- Would 207 Multi-Status, or failing the whole request, be clearer for this case? Recommend the change only if the clients can take it; otherwise recommend the explicit field.

Test it, where an authorised test environment exists, by making one dependency fail and reading the real response. A mocked dependency tells you what the mock does.

## 3. Idempotency keys bound to the payload

The idempotency-key draft ([rest-standards.md](rest-standards.md), section 9) says a key must not be reused with a different payload and suggests 422 when it is. Check that the server enforces this, not just that the header exists:

- The server stores, with each key, a fingerprint of the request that matters: method, path, the caller's identity and a hash of the normalised body.
- A repeat with the same key and the same fingerprint returns the stored result (or 409 while the first is still running) and does not repeat the effect.
- A repeat with the same key and a different body is rejected (422 or the API's documented equivalent). Replaying the old result for a new body silently drops the caller's change; running it as new makes the key meaningless.
- The key is scoped to the caller, so one client's key cannot return another client's stored response.
- The retention period is published, and a key used after it expires is treated as new on purpose, with that documented.

A spec with an `Idempotency-Key` parameter and no stated rule for a changed body is a Medium finding for any endpoint that charges, sends or creates something outside the service.

## 4. A timeout means the outcome is unknown

When a client times out, the server may have finished, may still be working, or may have failed. The client does not know which. Treating a timeout as failure and retrying with a fresh key creates duplicates; treating it as success loses work.

Check what the contract offers a client in that state:

- Can the client retry safely with the **same** idempotency key and get the original outcome? That is the simplest answer, and the documentation should say to reuse the key.
- For long or outside effects (a payment, an email, a call to another provider), is there a way to look the operation up by key or operation id, and does the response for an accepted-but-unfinished request (202 with a status URL, or a pending state) exist?
- Do SDKs and documented client examples generate a new key per attempt? That defeats the key; it is a finding.
- Does the server, when it calls an outside provider, follow the same rule: pass a stable key downstream, record the request as pending before the call, and reconcile on timeout instead of calling again?

## 5. How to report these

Each finding names the endpoint pair (the read and the write that loses data, or the effect and the retry that duplicates it), the spec location as a JSON pointer, and the sequence of calls that shows the loss. Severity follows the scheme in SKILL.md: silent data loss or a duplicated payment on a live contract is High or Critical; a missing partial-failure field on a read-only aggregate is Medium. Where you read the contract but could not run the sequence, say "not verified at runtime".
