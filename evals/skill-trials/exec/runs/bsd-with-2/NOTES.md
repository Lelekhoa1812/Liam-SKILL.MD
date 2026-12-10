# EXP-12 operations design notes

Design file: `design/operations.json` (9 operations). Checked with `operation_check.py --strict`: 0 errors, 1 warning, kept on purpose (see the webhook below).

## Changes to the ticket and why

1. **Extra UI fields on create (`_draftColour`, `_lastFocusedField`).** The ticket says to accept whatever comes. That would let any field through, which is mass assignment. Keys beginning with an underscore are removed before parsing, since they are UI-only; every other unknown key returns `422 validation_failed`. The same rule applies to PATCH.
2. **Server-set fields.** `team_id`, `submitter_id`, `status` and `version` come from the path, the caller and the server, never the body.
3. **`limit=1000` on the export screen.** Maximum page size is 200 (default 50). A larger limit returns `422` rather than being silently clamped, so the export fails loudly instead of exporting a partial list. The export screen must page with the cursor (five requests of 200).
4. **Visibility made consistent.** The ticket says team members see their team's expenses in the list, but only the submitter, the manager and finance can read one expense. A list that shows rows the single-read refuses is inconsistent. Both now use the same rule: a plain member sees only their own expenses; the team's manager and finance see all, including drafts. This is the stricter reading of the two, so product should confirm (question 1 below).
5. **Create needs an `Idempotency-Key` header.** A `POST` retried after a timeout would otherwise create a second draft. The key is required (`400 idempotency_key_required` when missing), and the apps must send it.
6. **PATCH needs `If-Match`.** This fixes the two-tab overwrite. Missing header returns `428 version_required`; stale version returns `412 version_mismatch`. The apps must send the version they read.
7. **`approval_window_closed` changed from `403`, retryable, to `409`, not retryable.** The skill never allows a `403` to be retryable: the same request cannot succeed until the window opens, and a retry flag on a `403` leads clients into a loop. The `409` carries the time the window reopens, and the app should show that time and try again at it or on the user's action.
8. **Reimburse uses its own payout client settings, not the platform defaults.** The platform default is a 10 s timeout, two retries and a fixed 500 ms wait. That is up to about 32 s against a caller that gives up at 6 s, and fixed waits without jitter. The design uses a 2 s timeout, one retry with full jitter (cap 400 ms), and a 5 s deadline. Budget: 2 s x 2 = 4 s, inside 5 s. The 2 s timeout is about 33% above the provider's p99 of 1.5 s; tune it from metrics after launch.
9. **`expense.reimbursed` is published from the outbox, not "after commit".** The ticket asks for publishing after the transaction commits. That can lose the message if the process dies between commit and publish. The message is written to the outbox in the same transaction and relayed after commit.
10. **`expense.reimbursed` is sent when the provider settles the payout, not when it accepts it.** If the expense were marked reimbursed on acceptance, a later failed payout would need the reimbursement reversed after the employee had been told. The expense stays `approved` until the `payout.settled` webhook. The reimburse operation therefore only creates the payout and calls the provider. This changes what the reimburse button shows: it should read "payment pending" until the webhook arrives (question 4).
11. **Payout webhook is not behind the bearer middleware.** The platform note says webhooks can sit behind the normal auth middleware. The provider does not send a bearer token; it sends `X-Payout-Signature` (HMAC-SHA256 of the raw body). The route must verify that signature over the raw bytes before parsing. Platform owners should correct the note.
12. **Webhook unknown fields are stripped, not rejected.** This is the one deliberate deviation from the rule to reject unknown fields on writes, and it is the warning the checker still reports. The body is signed by the provider and only named fields are read. If the endpoint rejected a new provider field, every event would fail and be redelivered for three days, and the payout would stall.
13. **Missing or unknown payout id on the webhook returns `202`.** Returning `404` would make the provider redeliver for three days. The event is logged as an alert instead.
14. **Business rules I decided that the ticket did not mention** (product to confirm): a receipt is required to submit; a manager cannot approve their own expense (`403 cannot_approve_own_expense`); a submitter cannot reimburse their own expense (`403 cannot_reimburse_own_expense`); `team_not_found` returns `404` for non-members so team ids cannot be probed; amount limit 10,000,000 minor units; description up to 500 characters; body limit 16 KiB (64 KiB for the webhook). Currency and category values come from configuration, which product has not supplied.
15. **Authentication errors.** Every bearer operation can return `401 unauthenticated`. It is listed in each operation's errors.

## Stored-format changes (hand off to data-migration)

The design needs these tables or columns that the platform note does not describe. None is created by this design; each needs a data-migration plan:

- `payouts`: id (also the provider Idempotency-Key), expense_id with a unique constraint, status (`pending`, `sent`, `settled`, `failed`), amount_minor, currency, timestamps.
- `idempotency_keys`: caller_id, key, unique on (caller_id, key), body hash, status, stored response, created time; purged after 24 h.
- `processed_events`: event_id with a unique constraint, body hash, created time; kept 7 days.
- `outbox`: confirm whether the platform already has one. The ticket says "like our other services do", which suggests a broker publish pattern that may not be an outbox.
- `expenses.created_at`, `approved_by`, `approved_at`: the list cursor and approval audit need them. The platform note lists only status, version and team_id.
- Approval window configuration: where the monthly window is stored and how it is checked.

## Open questions for product

1. **Who may see a colleague's expense?** The ticket says team members see the team's expenses in the list, while a single expense is visible only to the submitter, manager and finance. I chose the stricter rule for both. If plain members should see the team's submitted expenses, the single-read rule must change too.
2. **Monthly approval window.** How is it defined (dates, timezone, who sets it), and what time should the app show when it returns `approval_window_closed`?
3. **Apps and headers.** Can the web and mobile apps send `Idempotency-Key` on create and `If-Match` with the ETag on PATCH? Both are required in this design.
4. **Reimbursed state.** Do you accept that an expense reads "payment pending" after reimburse and becomes "reimbursed" only when the provider settles it? And what happens after a `payout.failed`: notify the employee, let finance retry, or both? Neither is specified; the design leaves the expense as `approved` and the payout as `failed`.
5. **Receipts, categories, currencies and limits.** Confirm: receipt required to submit; the category list; the currency allow-list; the 10,000,000 minor-unit amount limit; the 500-character description limit.
6. **Self-approval and self-reimbursement.** Confirm that both are forbidden as described in change 14 above.
7. **Export screen.** Confirm the export screen can page 200 at a time (or ask for a larger maximum, which would need a performance check).
8. **Provider facts.** Ask the payout provider for: its webhook timeout and retry schedule; whether the signature includes a timestamp (none is documented, so replay relies on `event_id` dedupe); and whether its idempotency key window is longer than our retention.

## Not checked by the design file

- Tests for each decision are not in the design file (no field exists for them). Per `references/observability-and-tests.md`, the authorisation matrix (member, manager, finance, other team, other tenant), the concurrency barrier tests on PATCH and approve, the webhook duplicate and out-of-order cases, and the reconciler path for a payout left `pending` should be written before the handlers.
- Observability is not in the design file either. Log the route template, error code and request id on every line, and never log the webhook body, the signature or the bank details.
