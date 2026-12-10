# EXP-12 design notes: team expenses backend operations

Source files: `ticket.md`, `platform.md`, `operations-format.md`. Output: `design/operations.json` (nine operations, one per ticket item).

## Changes to the ticket and why

1. **Webhook is not behind bearer auth (op 9).** The ticket and platform notes suggest the normal auth middleware. The payout provider holds no user token, so that would reject every real delivery. The route authenticates by HMAC-SHA256 of the raw body (`X-Payout-Signature`), verified before JSON parsing, and is excluded from the bearer middleware.
2. **Payout client overrides the platform default (op 8).** Platform defaults are a 10 s timeout and 2 retries with a 500 ms wait. Those can run to about 21 s, far past the 6 s the apps wait. Override: 1.8 s timeout (p99 is 1.5 s), one retry after 250 ms, and a retry only if the remaining budget covers another attempt. Total budget 5 s, leaving about 1 s for the network.
3. **Reimbursement is safe to retry (op 8).** Without a key, a timed-out payout retried by the app could pay twice. The key is `reimburse:{expense_id}:{attempt}`, stored in a `payouts` row, so retries reuse the same payout. The attempt number changes only after a failed payout, because the provider would otherwise return the failed payout again.
4. **Expense status moves to `reimbursed` on provider acceptance, not settlement (op 8, 9).** The ticket says publish `expense.reimbursed` after the transaction commits, so the status change must happen at acceptance. Settlement and failure are tracked on `payouts`. A failure reverts the expense to `approved` (see open questions).
5. **Edits use optimistic locking (op 4).** The old overwrite between tabs is fixed with a required `version` in the PATCH body, a guarded UPDATE, and a new `version_conflict` 409. Apps must send `version` and handle the 409. This is a client change, so coordinate with the web and mobile teams before release.
6. **Self-approval is refused (op 7).** A manager who submitted an expense gets 403 `forbidden`. This is a decision made without product input; see open questions.
7. **List limit is 1000, not clamped (op 3).** The export screen asks for `limit=1000`, so `max_limit` is 1000 and default 50. Values above 1000 return 422 rather than a silently short page. Index on `(team_id, created_at DESC, id DESC)` and check the query against the 6 s budget with a full team.
8. **Delete is soft and repeatable (op 5).** A repeat DELETE of an already deleted draft returns 204, so a retry after a lost response is safe.
9. **Unknown fields.** Create and PATCH accept and discard `_`-prefixed UI fields as the ticket asks. They also ignore other unknown keys, including server-owned fields such as `status` and `team_id`, rather than rejecting. Reimburse rejects any non-UI key, because a client must never set the payout amount. Webhook ignores unknown keys so the provider can add fields.
10. **Access rules.** Object-level misses return 404 `expense_not_found`, so existence is not revealed. A caller who can see the object but may not act on it gets 403 `forbidden`. Role and team-level checks return 403 without touching the object.
11. **Approval window (op 7).** `approval_window_closed` is 403 and retryable, as the ticket asks. Retrying without a delay would loop, so the response should carry `Retry-After` when the reopen time is known. The window rule itself is not in the ticket.

## Error codes added beyond the ticket

| Code | Status | Retryable | Used by |
| --- | --- | --- | --- |
| `version_conflict` | 409 | false | PATCH |
| `forbidden` | 403 | false | create, list, PATCH, DELETE, submit, approve, reimburse |
| `invalid_signature` | 401 | false | webhook |

Bearer-token failures (401) come from the auth middleware and are not listed per operation. The name of the middleware's error code is not in the platform notes.

## Schema assumptions

The platform notes give `status`, `version` and `team_id`. The design also assumes these columns or tables exist or will be added:

- `expenses`: `submitter_id`, `amount_minor`, `currency`, `category`, `description`, `receipt_id`, `created_at`, `updated_at`, `approved_by`, `approved_at`, `deleted_at`.
- `payouts` (new): `id`, `expense_id`, `attempt`, `status` (requested, accepted, settled, failed), `provider_payout_id`, unique on `(expense_id, attempt)`.
- `processed_events` (new): unique on `event_id`.

## Timing budget (per call, from the 6 s client limit)

- Reimburse: DB steps about 0.3 s, payout 1.8 s, retry wait 0.25 s, second attempt 1.8 s, DB 0.3 s, broker 0.5 s. Worst case about 4.95 s, under the 5 s deadline.
- Approve: lock and checks, broker 0.5 s with no retry.
- Lists and reads: 5 s deadline, sized for the 1000-row export.

## Open questions for product

1. **Category list.** What values are allowed? Until answered, the API rejects any category not in a list to be provided.
2. **Currency and amount limits.** The design accepts any ISO 4217 code and any positive integer that fits bigint. Is there a maximum amount or a list of supported currencies?
3. **Receipts.** Must a receipt be attached before submit? Should `receipt_id` be checked against the receipts record for ownership? The platform notes do not describe a receipts service.
4. **Approval window.** Which days or dates define the window, who sets it, and when does it reopen? The `Retry-After` value depends on this.
5. **Who can see and approve.** The design lets team managers list the team's expenses, which the ticket does not say. Can finance list expenses by team? Should managers be blocked from approving their own expenses (current design: yes)?
6. **Failed payouts.** When the provider reports a failure, the design reverts the expense to `approved` and publishes no event. Should finance or the submitter be told? Should a failure publish a new event?
7. **Submission notice.** The ticket defines no event on submit, so managers are not notified. Is that intended?
8. **Export screen paging.** Does the export screen follow `next_cursor` until it is empty? If it reads only one page, it will silently export at most 1000 rows.
9. **Duplicate drafts.** Is it acceptable that a retried create can produce a second draft? If not, an `Idempotency-Key` header is needed.
10. **Client changes.** Web and mobile must send `version` on PATCH and handle `version_conflict`, and must not retry PATCH after a 409 as if it had failed. Is the timeline acceptable?
11. **Deleted drafts.** How long are soft-deleted tombstones kept? Who may see them?
12. **Approval-time retry.** If the app retries `approval_window_closed` automatically, that could loop. Should the app schedule a retry from `Retry-After` instead?

## Open questions for platform and payout provider

1. **Webhook payload.** Which field identifies the payout: the provider's payout id, or our idempotency key echoed back? Without it, the webhook cannot match a payout. Current design: an unknown payout returns 503 so the provider redelivers until the reimburse transaction has committed.
2. **Signature encoding.** Is `X-Payout-Signature` hex or base64? Is the HMAC over the exact raw bytes? Is there a timestamp to prevent replay? The design relies on `event_id` dedupe instead.
3. **Provider key retention.** How long does the provider keep an `Idempotency-Key`? This must be at least as long as any retry window.
4. **Lost events.** Approve and reimburse publish after commit, as the platform does elsewhere. If the process dies between commit and publish, the event is lost. An outbox table in the same transaction would prevent this. The design follows the house pattern and flags the gap; platform should confirm whether that is acceptable.
5. **Notification consumer.** Confirm that `expense.approved` and `expense.reimbursed` consumers dedupe on `event_id`, because delivery is at-least-once.
6. **Provider timeout.** The provider's webhook timeout is not in the platform notes; the design aims to respond within 3 s.
