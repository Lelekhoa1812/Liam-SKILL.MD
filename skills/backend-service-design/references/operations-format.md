# Operations file format

Read this when writing or fixing the operations design that `scripts/operation_check.py` reads. Write JSON when the design has nested detail; write a Markdown table when it should sit in a pull request description or a design note. Both forms hold the same decisions.

## Contents

- [Fields](#fields)
- [JSON example](#json-example)
- [Markdown table example](#markdown-table-example)
- [How the checker decides](#how-the-checker-decides)

## Fields

One entry per operation. An operation is anything a caller can invoke: an HTTP route, an RPC method, a command handler. For RPC, use the HTTP method that matches its semantics (a read is `GET`, a create is `POST`) and the method name as the path.

| Field | Required | What to write |
| --- | --- | --- |
| `id` | recommended | A short stable name, used in findings. |
| `method`, `path` | yes | Path parameters in `{braces}`, `:colon` or `<angle>` form. |
| `kind` | no | `read`, `list`, `create`, `update`, `delete` or `action`. Inferred when absent: a `GET` whose last segment is not a parameter is a list. Set `read` for singletons such as `/me`. |
| `auth` | yes | Who may call it: the credential and the scope or role. `public: <reason>` for open operations. |
| `object_authz` | when the path has an id, or for a write | The check made on the loaded object: owner, tenant, role on that object. |
| `validation` | for a body | The schema or type that parses the request at the boundary. |
| `unknown_fields` | for a body | `reject`, `strip` or `allow`. |
| `idempotency` | `POST`, `PATCH` | A mechanism (string or object with `mechanism`, `scope`, `retention`, `on_mismatch`), or `not required: <reason>`. |
| `concurrency` | writes | The mechanism that stops lost updates or duplicates, or `not required: <reason>`. |
| `errors` | yes | List of `{code, status, retryable}`. |
| `downstream` | when it calls out | List of `{name, timeout_ms, retries, backoff, idempotent}`. |
| `deadline_ms` | with downstream calls | The whole operation's time budget. |
| `pagination` | lists | `{style, default_limit, max_limit, order}`; `order` ends with a unique key. |
| `publishes` | when it emits messages | List of `{topic, delivery}`; delivery is `outbox` or `same transaction`. |
| `transaction` | no | Free text: what one transaction covers. Not checked; write it for the reader. |

Durations accept a number of milliseconds or a string such as `800ms`, `2s` or `1m`.

## JSON example

```json
{
  "service": "billing",
  "operations": [
    {
      "id": "list-invoices",
      "method": "GET",
      "path": "/accounts/{account_id}/invoices",
      "auth": "bearer token with scope invoices:read",
      "object_authz": "caller is a member of account_id; account filter is part of the query",
      "validation": "ListInvoicesQuery (status filter, limit, cursor)",
      "errors": [
        {"code": "invalid_query", "status": 400, "retryable": false},
        {"code": "account_not_found", "status": 404, "retryable": false}
      ],
      "pagination": {"style": "cursor", "default_limit": 50, "max_limit": 200, "order": ["issued_at desc", "id desc"]}
    },
    {
      "id": "create-invoice",
      "method": "POST",
      "path": "/accounts/{account_id}/invoices",
      "auth": "bearer token with scope invoices:write",
      "object_authz": "caller has the billing-admin role on account_id",
      "validation": "CreateInvoiceBody",
      "unknown_fields": "reject",
      "idempotency": {
        "mechanism": "Idempotency-Key header stored with a hash of the body",
        "scope": "per account and caller",
        "retention": "24h",
        "on_mismatch": "422 idempotency_key_reused"
      },
      "concurrency": "unique constraint on (account_id, external_ref)",
      "transaction": "invoice row, line rows and idempotency record commit together",
      "deadline_ms": 3000,
      "downstream": [
        {"name": "tax-quote", "timeout_ms": 800, "retries": 1, "backoff": "exponential with full jitter", "idempotent": true}
      ],
      "publishes": [{"topic": "invoice.created", "delivery": "outbox"}],
      "errors": [
        {"code": "validation_failed", "status": 422, "retryable": false},
        {"code": "account_not_found", "status": 404, "retryable": false},
        {"code": "duplicate_external_ref", "status": 409, "retryable": false},
        {"code": "idempotency_key_reused", "status": 422, "retryable": false},
        {"code": "tax_unavailable", "status": 503, "retryable": true}
      ]
    },
    {
      "id": "update-draft",
      "method": "PATCH",
      "path": "/invoices/{invoice_id}",
      "auth": "bearer token with scope invoices:write",
      "object_authz": "invoice belongs to an account where the caller is billing-admin; checked after load",
      "validation": "UpdateDraftBody (only notes, due_date, lines)",
      "unknown_fields": "reject",
      "idempotency": "natural: the patch sets fields to values and the If-Match version makes a repeat fail cleanly",
      "concurrency": "If-Match with the row version; UPDATE ... WHERE id = $1 AND version = $2",
      "errors": [
        {"code": "validation_failed", "status": 422, "retryable": false},
        {"code": "invoice_not_found", "status": 404, "retryable": false},
        {"code": "version_mismatch", "status": 412, "retryable": false},
        {"code": "version_required", "status": 428, "retryable": false}
      ]
    }
  ]
}
```

## Markdown table example

Cells use small conventions so the checker can read them:

- `errors`: comma-separated `code status`, with the word `retryable` where it applies.
- `downstream`: semicolon-separated `name timeout=800ms retries=1 backoff=exponential+jitter idempotent=yes`.
- `pagination`: `cursor default=50 max=200 order=issued_at,id`.
- `publishes`: semicolon-separated `topic delivery=outbox`.
- Use `-` for a cell that does not apply. Escape a pipe inside a cell as `\|`.

| id | method | path | auth | object authz | validation | unknown fields | idempotency | concurrency | errors | downstream | deadline | pagination | publishes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| get-invoice | GET | /invoices/{invoice_id} | bearer, invoices:read | invoice's account has the caller as a member | - | - | - | - | invoice_not_found 404 | - | - | - | - |
| send-invoice | POST | /invoices/{invoice_id}/send | bearer, invoices:write | caller is billing-admin on the invoice's account | SendInvoiceBody | reject | Idempotency-Key header, 24h window per caller | conditional update WHERE status = 'draft' | validation_failed 422, invoice_not_found 404, not_a_draft 409 | - | - | - | invoice.sent delivery=outbox |
| delete-draft | DELETE | /invoices/{invoice_id} | bearer, invoices:write | caller is billing-admin on the invoice's account | - | - | natural: deleting a deleted draft returns 404 and changes nothing | conditional delete WHERE status = 'draft' AND version = $v | invoice_not_found 404, not_a_draft 409 | - | - | - | - |

## How the checker decides

- **Unsafe** means `POST` or `PATCH`. These need an idempotency mechanism or a written reason it is not needed. `PUT` and `DELETE` are idempotent by HTTP semantics, but the checker warns when the design does not say why repeated side effects are safe.
- **Write** means `POST`, `PUT`, `PATCH` or `DELETE`. Every write needs concurrency control. "A transaction" or "a lock" on its own is rejected because neither says what is compared or locked.
- **Retryable** errors are contradictions in two cases: the status is one that a repeat of the same request cannot change (400, 401, 403, 404, 405, 412, 413, 415, 422 and similar; `409` is allowed because an in-progress key is worth retrying), or the operation has no idempotency mechanism.
- **Retry budget**: the sum over downstream calls of `timeout_ms x (retries + 1)` must fit inside `deadline_ms`. Backoff waits are not counted, so a design that only just fits is already over.
- **Object-level rule**: phrases that only restate authentication ("authenticated", "valid token", "checked by the gateway") are rejected for a path with an id.
- `--strict` fails on warnings too. Use it before asking for review; leave a warning only with a reason written in the design.
