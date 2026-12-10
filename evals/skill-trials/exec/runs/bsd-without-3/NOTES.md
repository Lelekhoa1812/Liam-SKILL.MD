# EXP-12 design notes

`design/operations.json` covers all nine operations in the ticket, in the fields from `operations-format.md`. No application code was written and no network requests were made.

Rules applied across all operations:

- **Client budget.** The apps give up after 6 seconds, so every `deadline_ms` is under 6000 and leaves margin for the response.
- **Object access.** The auth middleware does not know the expense, so each handler loads the object and checks it. If the caller cannot read the expense, the response is 404 `expense_not_found`. If the caller can read it but lacks the right to act, the response is 403 `forbidden`.
- **State changes.** Each status change is one conditional `UPDATE` (or `DELETE`) with the expected status in the `WHERE` clause. This is race-safe under read committed and avoids check-then-write gaps.
- **Client fields.** Unknown fields are stripped, never rejected. This keeps the apps working and stops clients setting `status`, `team_id`, `submitter_id` or `version`.
- **401.** The bearer-token middleware returns 401 for every route. Its error code is not in `platform.md`, so it is not repeated in each operation's `errors`.

## Changes to the ticket and why

1. **UI-only fields on create.** Accepted and stripped (`_draftColour`, `_lastFocusedField` and similar), so the app does not break.
2. **Conflict between operations 2 and 3.** Operation 2 says only the submitter, the team manager and finance can read an expense. Operation 3 says team members see the team's expenses. Taken literally, a team member could list other people's drafts. Decision: the list returns non-draft expenses to all team members, and drafts only to the submitter and team managers, the same rule as the single read.
3. **Export limit.** The export screen asks for `limit=1000`. The maximum is set to 1000 so the export does not break, the default is 50, and paging uses a keyset cursor. The export should loop on the cursor once a team has many rows.
4. **Concurrent edits.** The fix for the two-tab overwrite needs `If-Match` carrying the `version`. A stale version returns 409 `version_conflict`. A missing header returns 428. The ticket did not mention this. Web and mobile must send `If-Match`, or the fix does not work.
5. **Payout client defaults overridden.** The ticket says to use the platform defaults. Those are a 10-second timeout and 2 retries with a 500 ms wait, which can run past 30 seconds and well beyond the apps' 6-second limit. The reimburse call now uses a 2-second timeout, 1 retry and a 5-second deadline. Retrying is safe because the provider treats a repeated `Idempotency-Key` as the same payout. The p99 of 1.5 seconds fits inside the 2-second timeout.
6. **When an expense becomes reimbursed.** It is set when the provider accepts the payout, not when it settles, because the ticket publishes `expense.reimbursed` from the reimburse call. A failed payout (webhook) moves the expense back to `approved` and publishes `expense.reimbursement_failed`. Without this, notifications would report a reimbursement that never happened.
7. **Webhook authentication.** `platform.md` says webhooks can sit behind the normal auth middleware. The payout provider has no bearer token, so that route is exempt from bearer auth and checks the HMAC signature on the raw body instead. The platform team should confirm this exemption.
8. **Error codes added.** The ticket gave a fixed list. These were needed for cases it did not cover: `forbidden` 403, `version_conflict` 409, `precondition_required` 428, `payout_rejected` 422, `invalid_signature` 401, and `payout_not_yet_recorded` 503 (retryable, so the provider redelivers a webhook that arrives before we store the payout).
9. **No self-approval or self-payment.** A manager cannot approve their own expense, and finance cannot pay their own. Both return 403 `forbidden`. This is standard segregation of duties and is not in the ticket.
10. **`approval_window_closed` is a 403 marked retryable.** Kept as the ticket asks, although a 403 is unusual to retry. The app should retry on a timer, not in a loop. The response should carry the reopen time if one is known.
11. **Idempotency on create is optional.** The ticket does not say the apps send an `Idempotency-Key`. The header is optional, and the apps should send it because the shared client retries.
12. **Publishing after commit.** As the ticket asks, events are published after commit, following the pattern of the other services. If the process stops between commit and publish, the event is lost. An outbox would close that gap, if the platform has one.
13. **Hard delete of drafts.** Operation 5 removes the row rather than soft-deleting it. This is fine if finance does not need drafts kept.
14. **Submit notifies no one.** The ticket does not ask for a notification on submit, so none is designed.

## New tables implied

- `expense_payouts`: one row per payout attempt, with `expense_id`, `attempt`, `idempotency_key`, `status` (requested, pending, settled, failed), `provider_payout_id`. Unique on `(expense_id, attempt)`.
- `payout_events`: one row per webhook `event_id`, unique on `event_id`, kept 30 days.
- Indexes on `expenses`: `(team_id, created_at DESC, id DESC)` for the list, and optionally `(team_id, status, created_at DESC, id DESC)`.

## Open questions for product

Each item says the decision taken for now.

1. **Category list.** Which categories are valid? For now, any non-empty string up to 64 characters is accepted. Tighten once the list exists.
2. **Amount cap.** Is 10,000,000 minor units (for example $100,000.00 in a two-decimal currency) the right limit? This is a provisional technical cap I chose, not a known policy.
3. **Supported currencies.** Which ISO 4217 codes are supported? Assumed to be a configuration list.
4. **Receipts.** Is `receipt_id` required at submit, or only optional at draft? Decision: optional at both. How receipt ownership is checked is not described in the materials; the design assumes a lookup exists.
5. **Approval window.** Which days, what timezone, and when does the window reopen? This is blocking for operation 7. Decision: the window is read from configuration, and the check runs before the status change.
6. **Finance and team lists.** Should finance see every expense in a team list, or use the single read per expense? Decision: finance uses the single read, and the list is for team members and managers only.
7. **Managers outside a team.** Can a manager who is not in `team_ids` create expenses for that team? Decision: no; only team members can create.
8. **Payee details.** Where do the submitter's payout details come from, and who maintains them? This is blocking for operation 8. The design assumes they are available from the submitter's record.
9. **Reimbursed meaning.** Is "reimbursed" acceptable as "accepted by the provider", with a failed payout reverting it? Decision: yes, as above. Product should confirm.
10. **Failure notification.** Should the submitter be told when a payout fails? Decision: `expense.reimbursement_failed` is published for notifications to consume. Product must agree to the new topic.
11. **Idempotency header.** Will web and mobile send `Idempotency-Key` on create and `If-Match` on PATCH? Both are assumed and need agreeing before the apps ship.
12. **Export size.** Is a 1000-row export per request acceptable, or should the export page in smaller chunks?

## Open questions for the platform team

1. The webhook's payload field names: the event id, the payout reference and the event type values. The design assumes `event_id`, `payout.settled`, `payout.failed`.
2. Whether `POST /payouts` returns the final status synchronously or only `pending`. The design assumes `pending`.
3. How long the provider keeps an `Idempotency-Key`. This matters for reuse of attempt keys after a long gap.
4. Whether an outbox or transactional publish exists for the broker (see change 12).
5. The name of the auth middleware's 401 error code, and confirmation that the webhook route can bypass bearer auth while keeping signature checks.
