# EXP-12 operations design notes

Companion to `design/operations.json`. Decisions are made so a developer can build; each one that departs from the ticket or platform notes is listed under "Changes", and each open question is listed for product.

## Changes to the ticket

1. **Payout client uses overrides, not platform defaults (reimburse).** The ticket says to use the platform defaults. The defaults are a 10 s timeout and 2 retries with a 500 ms wait, which is up to about 31 s. The web and mobile apps give up at 6 s, so the operation would be abandoned by the client while still running. Chosen: timeout 1800 ms, one retry, fixed 200 ms wait, operation deadline 5000 ms. The payout p99 is 1.5 s, and the payout call is safe to retry because of its Idempotency-Key.

2. **The payout webhook does not use bearer auth.** The ticket says "Platform says webhooks can sit behind the normal auth middleware". `platform.md` does not say this. The provider calls us with an HMAC signature (`X-Payout-Signature`), not a bearer token, so the auth middleware would reject every delivery. Chosen: bypass bearer auth for that one route and verify the HMAC over the raw body before parsing.

3. **Visibility rules were inconsistent; list is narrowed.** Single read (op 2) allows the submitter, the team's manager and finance. The list (op 3) allowed every team member to see all of the team's expenses, including colleagues' drafts. Chosen: plain members see only their own expenses in the list; managers and finance see all of the team's. Reason: it matches the single-read rule and avoids exposing colleagues' drafts. Product must confirm (question 1).

4. **Read denial returns 404, action denial returns 403.** If the caller cannot read an expense, the answer is `expense_not_found` 404, so existence is not revealed. If the caller can read it but may not act on it (for example a manager editing), the answer is 403 `forbidden`.

5. **Concurrency on edits.** The ticket's two-tab overwrite is fixed with optimistic locking on `version`. PATCH and submit require `If-Match` (missing gives 428). A stale value gives 409 `version_conflict`. Submit needs it because submit is the moment the content is locked. Approve does not, because submitted content cannot change.

6. **Unknown fields.** Keys starting with an underscore (`_draftColour`, `_lastFocusedField`) are removed before validation, so the apps keep working and the values are never stored. Every other unknown key, and every protected field (`status`, `team_id`, `submitter_id`, `version`, `approved_by`), returns 422. The enum value used is `reject`, with this stripping rule as a pre-step.

7. **Self-approval is blocked.** A manager who is also the submitter cannot approve their own expense (403). The ticket does not say this; it is a control choice.

8. **Idempotency added where a retry would otherwise cause harm.** Create, submit and approve accept an optional `Idempotency-Key` header (24 h). Without it, a retry after a timeout can create a second draft or show a false 409. Reimburse does not use a client key: the payout key is derived as `reimburse:{expense_id}:{payout_attempt}`.

9. **Failed payouts return the expense to `approved`.** The status set has no "failed" state. On `payout.failed` the expense goes back to `approved`, `payout_status` becomes `failed`, and `payout_attempt` goes up, so finance can pay again with a new key. Without the attempt counter, the provider would return the failed payout for the old key.

10. **`reimbursed` means accepted, not settled.** The reimburse call returns once the provider accepts the payout (`payout_status = pending`). `payout.settled` only updates `payout_status`. `expense.reimbursed` is published on acceptance, so consumers should not read it as "money has arrived".

11. **Deletion is soft.** Deleting a draft sets `deleted_at` rather than removing the row, so there is an audit trail. A repeated delete by the submitter returns 204.

12. **Webhook acknowledgement order.** An unknown `payout_id` returns 503 so the provider redelivers, because the reimburse transaction may not have committed yet. Returning 2xx early would lose the event. The webhook returns 2xx only after its own transaction commits.

13. **Reimburse holds a row lock during the provider call.** This stops two finance users paying the same expense at once. The lock wait is capped at 500 ms, and the held time is bounded by the 5000 ms deadline. Pool sizing should allow for this.

14. **`approval_window_closed` is retryable, as asked, with a `Retry-After` header.** Automatic retries would receive 403 again and again until the window opens, so the apps should schedule the retry for the reopening time rather than retry immediately.

15. **Two new 409-class concepts and four new codes are needed.** `forbidden` (403), `version_conflict` (409), `precondition_required` (428), `invalid_signature` (401) and `payout_rejected` (502) are not in the ticket's error list. Product must sign off on them. `payout_rejected` covers the provider refusing a payout (4xx), which should not be retried.

16. **Schema additions.** Columns: `submitter_id`, `category`, `description`, `receipt_id`, `payout_id`, `payout_status`, `payout_attempt`, `deleted_at`, `approved_by`, `approved_at`, `submitted_at`, `created_at`, `updated_at`. Tables: `idempotency_keys` (scope, key, request hash, response, created_at) and `processed_payout_events` (event_id unique). Column names other than `status`, `version` and `team_id` are my assumptions from the operation design; they must match the real schema.

## Assumptions about the platform and provider

- The auth middleware provides `caller.id`, `caller.team_ids`, `caller.managed_team_ids` and `caller.roles`, and runs before the handler on every route except the webhook.
- `POST /payouts` returns the payout `id` in its response. The webhook's `type` field carries `payout.settled` or `payout.failed`, and it carries `event_id` and `payout_id`. None of these shapes are in `platform.md`; confirm with the provider.
- The platform retries downstream calls only on timeouts, connection errors and 5xx, not on 4xx. If it retries on all errors, the reimburse retry must be disabled for 4xx.
- The broker client can publish after the commit. A publish failure after commit cannot be rolled back (see question 9).

## Open questions for product

1. **Who can see drafts?** Confirm that plain team members should see only their own expenses in the list (change 3). Should finance see every team's expenses through the list, as the design allows?
2. **Limits and lists.** What are the maximum amount, the currency list and the category list? The design uses the 32-bit column limit and "configured list" placeholders. Is 1000 characters right for description?
3. **Receipts.** Is `receipt_id` required before submit? Who owns receipts, and must the service check that the caller owns the receipt? The design only checks format.
4. **Payee details.** Where does the payout payee come from (the submitter's bank details, and which service holds them)? `platform.md` does not say, so reimburse cannot be built until this is answered.
5. **Approval window.** What defines the monthly window: dates, time zone and the date it reopens? Is `approval_window_closed` shown to approvers only? The design needs the rule to decide 403 versus allowed.
6. **Self-approval and self-reimbursement.** Confirm that a manager cannot approve their own expense (change 7). Can a finance user reimburse their own expense? The design allows it.
7. **Failed payouts.** On `payout.failed`, should the submitter be told? The design publishes nothing. Should finance be told?
8. **Idempotency keys at the provider.** How long does the provider keep an Idempotency-Key? If it keeps keys for less than a day, the derived key may not protect against a late retry.
9. **Outbox.** The ticket asks for publish after commit, as in other services. If the process crashes between commit and publish, the event is lost and the email is never sent. A transactional outbox would close this gap. Do we want it?
10. **Mobile and web clients.** Will they send `Idempotency-Key` and `If-Match`? Without them, the duplicate protection in changes 5 and 8 is weaker.
11. **Webhook replay.** The provider's signature has no timestamp, so a captured delivery could be replayed. The event_id check stops duplicate processing, but the provider should confirm whether it can add a timestamp.
12. **Retry wording.** Is "retryable" on `approval_window_closed` meant for automatic retry? The design says apps should wait until the window reopens.
