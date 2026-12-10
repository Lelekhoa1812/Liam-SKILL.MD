# EXP-12 operations design notes

Design file: `design/operations.json` (9 operations). Checked with `operation_check.py`: 0 errors. One warning remains, on purpose (see item 7 below). Everything here is a decision made without a product answer; each one can be changed, but the design should change with it.

## Changes to the ticket and why

1. **Payout webhook is not behind the bearer auth middleware.** The ticket and platform notes say webhooks can use the normal auth middleware. The payout provider sends no bearer token, so the middleware would reject every event. The route instead checks the `X-Payout-Signature` HMAC-SHA256 over the raw body, in constant time, before parsing anything.

2. **Reimburse does not use the platform payout-client defaults.** The defaults (10 s timeout, 2 retries, fixed 500 ms wait) allow about 31 s, but the apps give up after 6 s. The payout call now has a 2 s timeout, one retry with jittered backoff, and a 5 s operation deadline. Arithmetic: 2 000 x 2 = 4 000 ms, leaving 1 s for backoff and the two short transactions. The provider p99 is 1.5 s, so a 2 s timeout is tight. Timeouts are treated as unknown outcomes and reconciled, not failed.

3. **`expense.reimbursed` is not published after the reimburse transaction commits.** The provider settles payouts asynchronously and can fail after accepting one. The design therefore has reimburse create a `pending` payout and call the provider. The expense becomes `reimbursed`, and `expense.reimbursed` is written to the outbox, only when the settled webhook arrives. Publishing after commit would announce a payment that may not happen. `expense.approved` uses the outbox too, so the email is sent exactly once.

4. **`approval_window_closed` is 409, not 403, and not retryable.** The ticket marks a 403 as retryable. A 403 must never be retryable (the same request cannot succeed), and the window reopens on a date, not after a backoff. The app should show the reopening date from the response body and not retry automatically. The response body still needs a `window_opens_at` field added to the error contract.

5. **UI-only fields are dropped, not "accepted whatever comes".** Accepting every field would let a caller set `status`, `team_id`, `submitter_id` or `version` (mass assignment). The design drops keys that start with `_` (for example `_draftColour`, `_lastFocusedField`) before validation and rejects every other unknown field. The apps keep working.

6. **Edits use optimistic versions (`If-Match`).** The old system lost edits when two tabs edited one draft. PATCH and submit require `If-Match` with the version the user saw, returning `428 version_required` when it is missing and `412 version_mismatch` when it is stale.

7. **Webhook unknown fields are stripped, which the checker warns about.** The provider can add fields, and rejecting them would make it redeliver the same event for up to three days. The handler reads only named fields and never binds the body to a model. The checker warning is accepted for this reason.

8. **List page size.** The export screen asks for `limit=1000`, so the maximum is 1000 and the default is 50. Values above 1000 are rejected, not clamped, because clamping would silently truncate an export. The export screen must follow `next_cursor` to get every row.

9. **Visibility on lists and reads.** The ticket says "team members see their team's expenses" for the list, but says only the submitter, the team's manager and finance can read an expense. The list uses the same rule as the single read, so a plain member sees only their own rows. Any other answer would let the list show drafts that the single read hides.

10. **Unauthorised reads return 404, not 403.** This follows the skill's rule against probing ids. Only a caller who can see an expense but lacks the role for the action gets 403.

11. **Errors added beyond the ticket's list.** These are new codes and need product sign-off: `unauthenticated`, `forbidden`, `team_not_found`, `own_expense_not_allowed`, `receipt_already_used`, `invalid_cursor`, `version_mismatch`, `version_required`, `idempotency_key_reused`, `request_in_progress`, `payout_mismatch`, `payout_state_conflict`, `processing_unavailable`, `invalid_signature`, `payout_not_found`. The apps should treat the unknown ones as generic failures.

12. **New table, not a new status.** Reimburse uses a new `expense_payouts` table (`pending`, `unknown`, `settled`, `failed`) with a partial unique index so only one payout is open per expense. The expense status values stay as they are. The new table is a stored-format change, so it goes through the data-migration skill before any code is written.

13. **Idempotency on create is optional.** A retried create without a key makes a second draft. That is a nuisance, not a financial error, and the user can delete the duplicate. Apps should send a key anyway.

14. **Submit requires `If-Match`.** This is my addition. It guarantees the submitter submits the content they reviewed. The apps need to send the version they hold.

## Open questions for product

1. **Approval window.** The ticket says the window reopens monthly but does not define it. Which days, what time zone, and what happens to expenses submitted while it is closed? Until it is defined, approve fails closed with `approval_window_closed` for every expense.
2. **"Reimbursed" means settled.** The design treats `reimbursed` as money settled by the provider, not as the request being accepted. Confirm.
3. **Self-approval and self-reimbursement.** Both are blocked (403 `own_expense_not_allowed`). This is a control I chose. Confirm, or say which roles may act on their own expense.
4. **Drafts in team lists.** Confirm that plain members see only their own rows, as set out in item 9 above.
5. **Receipts.** `receipt_id` is required on every draft, and one receipt can back only one expense. Ownership is checked against a receipts table, which the platform notes do not mention. If receipts live in another service, that service needs a downstream entry and a timeout.
6. **Field rules are placeholders.** Currency list, category enum, a maximum amount of 100 000 000 minor units (1 000 000.00 in a two-decimal currency), and a 500-character description limit are my choices. Please confirm them.
7. **Payout reference and events.** The design assumes the provider echoes our `Idempotency-Key` (the payout id) back in the webhook as `payout_id`, and that event types are named `payout settled` and `payout failed`. The provider's documentation must confirm both. The notes do not show the event format.
9. **Provider lookup for reconciliation.** Unknown payouts need a reconciler job that asks the provider about them by our payout id. The provider's lookup API must be checked. This job is not an operation, so it is not in `operations.json`.
10. **Webhook secret rotation** and who holds the shared secret. Not in the platform notes.
11. **Failed payouts.** Nothing in the ticket says who hears about a failed payout. The design publishes nothing on failure. Finance or the submitter may need a notification, and that needs a decision.
12. **Client changes needed before release.** Web and mobile must send `If-Match` on PATCH and submit, and an `Idempotency-Key` on create. The export screen must follow `next_cursor`. The expense response should show the payout state so the app can display "payment in progress" after a `202`. None of these is in the ticket.
13. **`created_at` column.** "Newest first" assumes an expense row has a `created_at` column. The platform notes list only `status`, `version` and `team_id`.
14. **Managers and team membership.** Create uses `caller.team_ids` only, and list also accepts `managed_team_ids`. If a manager is not always in `team_ids`, a manager could not create an expense for their own team. Confirm that managers are always members.
15. **Idempotency key retention.** 24 hours is the design value. Confirm that is long enough for the apps' offline retries.

## Not designed here

- Observability, metrics and the test list. These follow `observability-and-tests.md` and can be written once product answers the questions above. The tests that matter most are: the authorisation matrix, the two-tab PATCH race, the concurrent reimburse race, duplicate webhook delivery, and a provider timeout that returns 202.
- Generic `500` responses. Every operation returns an unexpected failure as a generic problem with no internals, and it is not marked retryable. Only the errors listed in `operations.json` are retryable.
