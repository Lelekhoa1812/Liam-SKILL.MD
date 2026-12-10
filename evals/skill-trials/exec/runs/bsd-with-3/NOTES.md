# EXP-12 team expenses: design notes

`design/operations.json` holds the nine operations. The checker (`operation_check.py --strict`) reports 0 errors and 2 warnings, both on the payout webhook and both deliberate (see "Accepted warnings"). Decisions below change or fill gaps in the ticket. Each change says why. Open questions for product are at the end; each has the default the design uses until product answers.

## Changes to the ticket

1. **Extra UI fields on create and update.** The ticket says to accept whatever the app sends. Accepting every field would let a caller set `status`, `submitter_id`, `team_id` or `version` (mass assignment). Keys beginning with `_` are removed before validation, which keeps the app working. Every other unknown key returns `422 validation_failed`. The app should stop sending `_` fields once it can.

2. **Visibility of the team list.** The ticket says team members see their team's expenses in the list, but only the submitter, the team manager and finance can read one expense. Both cannot hold. The design follows the stricter rule: a plain team member lists only their own expenses; managers and finance list the whole team. If product wants team-wide visibility, `GET /expenses/{id}` must also allow team members. That is a widening of access and needs a product decision.

3. **Idempotency on create.** A timed-out create would otherwise leave duplicate drafts. The create requires an `Idempotency-Key` header (missing returns `400 idempotency_key_required`). The key is scoped to caller and route, kept 24 hours, and a reused key with a different body returns `422 idempotency_key_reused`.

4. **Optimistic concurrency on draft edits and submit.** The two-tab overwrite is fixed with `If-Match` on the expense version, required on `PATCH` and submit. The version is returned as `ETag` on every read and write. Submit also takes `If-Match`, so a stale tab cannot submit content the user has not seen.

5. **Approval window is 409, not 403 retryable.** A `403` can never succeed on an identical retry, so marking it retryable contradicts the error contract. The window condition is a state conflict, so it is `409 approval_window_closed`, not retryable, with `opens_at` in the body so the app can schedule its own retry.

6. **Self-approval and self-reimbursement are blocked.** The ticket does not say so. Without the rule a manager can approve their own claim, and finance can pay one. Both return `403` with a specific code. Product should confirm (see questions).

7. **Payout client is overridden, not the platform default.** The platform default is 10 s timeout, 2 retries and a fixed 500 ms wait. Three attempts of 10 s is 30 s, against a 6 s caller limit, and the fixed wait is not jittered. Reimburse uses 2 s timeout, 1 retry, jittered backoff of 200–400 ms, and a 5 s deadline. That fits: 2 s × 2 + 400 ms ≤ 5 s, and the remaining second is margin for the two database transactions and the caller's 6 s limit.

8. **No publish after commit.** The ticket says to publish `expense.reimbursed` after commit "like our other services do". The skill rule is never to publish after commit, because a crash in between loses the message. Approve and webhook settlement write their message to an outbox in the same transaction. The team should check whether the other services have the same gap.

9. **`reimbursed` is set on settlement, not on the request.** The provider settles asynchronously and can fail. The reimburse request therefore returns `202` with the payout state and does not mark the expense reimbursed. The expense becomes `reimbursed` when the signed webhook reports `settled`, and `expense.reimbursed` is published then. A failed payout leaves the expense `approved`, so finance can try again with a new payout attempt.

10. **The payout webhook is not behind bearer auth.** The platform note says webhooks can sit behind the normal auth middleware. The provider sends no bearer token. It signs the raw body with HMAC-SHA256 in `X-Payout-Signature`. The route is excluded from bearer auth and verifies the signature in constant time before parsing. Otherwise every real event would be rejected.

11. **Webhook deduplication.** The provider redelivers an event until it gets a 2xx, for up to three days, so a unique `event_id` is recorded in the same transaction as the change. Records are kept 30 days.

12. **Limit on the team list.** The export screen asks for `limit=1000`. The design caps the page at 200 and clamps larger values, reporting the limit applied. The export screen must follow `next_cursor` to get everything. A full export needs either that or an asynchronous export job; product to choose.

## Schema changes (hand to data-migration)

These are stored-format changes, so they belong to the data-migration skill, not this design:

- `expenses.approved_by` (approve writes it), plus `version` and `team_id`, which already exist.
- `payouts`: `id` (sent to the provider as `Idempotency-Key`), `expense_id`, `status` (`pending`, `unknown`, `settled`, `failed`), `provider_payout_id`, timestamps. A partial unique index on `expense_id` where status is `pending`, `unknown` or `settled` gives one active payout per expense.
- `processed_payout_events`: `event_id` with a unique constraint, kept at least 30 days.
- `idempotency_keys`: `(scope, key)` unique, body hash, status, stored response, 24-hour expiry.
- `outbox`: message id, topic, payload, sent flag.
- List index on `expenses (team_id, created_at desc, id desc)`, plus a variant including `status`, so every page is an index scan.

## Reconciliation

If the process crashes after the provider accepts a payout but before `provider_payout_id` is saved, the payout is `pending` with no provider id. A scheduled reconciler looks those up at the provider using the payout `id` as the key, and marks them. It runs every 5 minutes (a proposed interval). A payout still pending after 3 days needs a person to look at it.

## Standard decisions applied to every operation

- **Error codes not in the ticket** (add to the shared list): `unauthenticated` 401, `forbidden` 403, `team_not_found` 404, `idempotency_key_required` 400, `idempotency_key_reused` 422, `request_in_progress` 409 (retryable), `version_required` 428, `version_mismatch` 412, `cannot_approve_own_expense` 403, `cannot_reimburse_own_expense` 403, `payout_rejected` 502, `payout_not_recorded` 503 (webhook, retryable), `invalid_signature` 401, `invalid_payload` 422. Unlisted failures return a generic `500 internal_error`, not retryable.
- **Not-found and forbidden.** A caller who cannot read an expense gets `404 expense_not_found`, so ids cannot be probed. A caller who can read it but lacks the action gets `403 forbidden`.
- **Validation.** Unknown keys are rejected. Draft fields are optional, but submit requires them all. The amount is a positive integer in minor units, capped at 100000000 as a technical sanity limit.
- **Receipts.** `receipt_id` must be a receipt the caller uploaded and that is not attached to another expense.
- **Logging.** Log the request id, route template, operation id, status, error code, and duration. Do not log descriptions, amounts or receipt content. Redact at the logger.
- **Metrics.** Rate, errors by code and duration per operation. Record idempotent replays as their own outcome.
- **Tests.** The skill's test list applies. Pay particular attention to: the authorisation matrix (submitter, team member, manager, finance, other team, self-approval); two tabs racing on the same version; two concurrent reimburse calls for one expense; a webhook delivered twice; a provider timeout followed by a retry that reuses the payout id; the 6 s client limit against the deadline.

## Accepted warnings

- `payout-webhook` unknown fields are stripped, not rejected. The provider may add fields, and rejecting them would fail every event for up to three days. The webhook reads only `event_id`, `type` and `provider_payout_id`, and nothing from the body is used for authority.
- `payout-webhook` declares no conflict error. A transition the stored state no longer allows is answered `200 ignored`, because a 409 would make the provider retry for three days.

## Open questions for product

Each has the default the design uses until product answers.

1. **Team visibility.** Should team members see each other's expenses? Default: no; managers and finance see the whole team.
2. **Self-approval and self-reimbursement.** Should a manager be blocked from approving their own claim, and finance from paying one? Default: both blocked.
3. **Approval window.** Which days make up the monthly window, and what is `opens_at` when it is closed? Default: the window is a policy check the code calls, and the rule is not invented here. Until the rule is given, approve cannot be built.
4. **Categories and currencies.** What is the list of categories, and which currencies are supported? Currency decimal places (for example zero for some currencies) affect `amount_minor`. Default: both come from configuration.
5. **Receipt at submit.** Must a receipt be attached before submit? Default: yes.
6. **Amount cap.** Is there a limit per expense? Default: the 100000000 minor-unit technical cap only.
7. **Export.** Is a 200-row page enough, or does the export need the whole team as a job? Default: 200 per page; the app follows cursors.
8. **Failed payouts.** Should the submitter or finance be told when a payout fails? Default: no message; the failure is visible on the payout record.
9. **Managers on submit.** Should managers be notified when a claim is submitted? Default: no; only approval sends a message.
10. **Delete.** Is a hard delete of a draft acceptable, or should drafts be kept for audit? Default: hard delete. The receipt file is kept.
11. **Idempotency key.** Will the web and mobile apps send `Idempotency-Key` on create and `If-Match` on edit and submit? Default: yes, required. The app team must confirm before release.

## Questions for the payout provider and platform

1. How long does the provider keep an `Idempotency-Key`? The design needs it to outlast our reconciliation window.
2. Does the webhook carry a timestamp, or is `event_id` the only replay guard?
3. How does the provider treat a non-2xx webhook response: is a 4xx retried the same way as a 5xx?
4. Does the shared HTTP client support jittered backoff and `Retry-After` per call? If not, the reimburse backoff falls back to a fixed wait, and the deadline still fits.
5. Do the other services publish after commit? If they do, that gap is a platform issue to raise separately.
