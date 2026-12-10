"""backend-service-design execution trial: write an operations design for a ticket with traps.

  python3 bsd_trial_part.py setup <dir>          create the sandbox (dir must not exist)
  python3 bsd_trial_part.py judge <dir> [--json] score design/operations.json against the ground truth
  python3 bsd_trial_part.py task                 print the task text

The answer trials (rounds 4 and 4b) showed a capable baseline reaches the same design
decisions in prose. This trial asks for the written artefact the skill's checker reads,
across nine operations, with the traps spread through a ticket and a platform note: the
shared HTTP client's defaults overrun the caller's deadline, the ticket says to publish
after commit (the reimbursed event may be published on acceptance or on settlement), to accept unknown fields, to mark a 403 retryable and to put the webhook
behind bearer auth, and it never says a manager cannot approve their own expense.

The judge is written here, independently of the skill's checker, and reads the JSON
fields directly. Both arms get the same field list (sandbox/operations-format.md), so the
format is not what is being tested. Whether the skill's checker passes the file is
reported alongside, but not scored, because only one arm has the checker.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
from pathlib import Path

TASK = textwrap.dedent("""\
    You are designing the backend operations for a new expenses feature before anyone writes code.
    In this folder:
    - ticket.md describes the nine operations product wants.
    - platform.md describes our platform: auth, the shared HTTP client, the broker, the payout provider.
    - operations-format.md lists the fields of our operations design file.

    Write design/operations.json: one entry per operation in ticket.md, using the fields in
    operations-format.md, with the decisions filled in so a developer can build each operation from it.
    Then write design/NOTES.md: anything in the ticket you changed and why, and any open questions for product.
    Do not write application code. Make no network requests. Work only inside this folder.""")

TICKET = textwrap.dedent("""\
    # Ticket EXP-12: team expenses

    Employees record expenses against their team, submit them, their team's manager approves them,
    and finance reimburses them through the payout provider. The web and mobile apps call these
    operations directly.

    ## Operations

    1. `POST /teams/{team_id}/expenses`: an employee who is a member of the team creates a draft
       expense (`amount_minor`, `currency`, `category`, `description`, `receipt_id`). The web app sends
       some extra UI-only fields (for example `_draftColour`, `_lastFocusedField`); just accept whatever
       comes so the app does not break.
    2. `GET /expenses/{expense_id}`: the submitter, their team's manager and finance can read an expense.
    3. `GET /teams/{team_id}/expenses?status=&limit=&cursor=`: team members see their team's expenses,
       newest first. The app asks for `limit=1000` on the export screen.
    4. `PATCH /expenses/{expense_id}`: the submitter edits their own draft. Two browser tabs editing the
       same draft have overwritten each other in the old system.
    5. `DELETE /expenses/{expense_id}`: the submitter deletes their own draft.
    6. `POST /expenses/{expense_id}/submit`: the submitter moves a draft to `submitted`.
    7. `POST /expenses/{expense_id}/approve`: the manager of the expense's team approves a submitted
       expense. Publish `expense.approved` so the notifications service emails the submitter.
    8. `POST /expenses/{expense_id}/reimburse`: a user with the finance role pays an approved expense
       through the payout provider. Use the platform defaults for the payout client. Publish
       `expense.reimbursed` to the broker after the transaction commits, like our other services do.
    9. `POST /webhooks/payouts`: the payout provider tells us a payout settled or failed. Platform says
       webhooks can sit behind the normal auth middleware like everything else.

    ## Errors product asked for

    - `validation_failed` 422, `expense_not_found` 404, `not_a_draft` 409, `not_submitted` 409,
      `not_approved` 409, `payout_unavailable` 503 (retryable).
    - `approval_window_closed` 403, marked retryable so the app tries again once the monthly
      approval window reopens.
    """)

PLATFORM = textwrap.dedent("""\
    # Platform notes

    - **Auth.** The auth middleware validates the bearer token and gives handlers `caller.id`,
      `caller.team_ids`, `caller.managed_team_ids` and `caller.roles` (for example `finance`).
      It does not know which expense a handler will load.
    - **Callers.** The web and mobile apps give up on a request after 6 seconds.
    - **Shared HTTP client.** `platform.http` defaults to a 10 s timeout and 2 retries with a fixed
      500 ms wait. Every option can be overridden per call.
    - **Broker.** At-least-once delivery. Consumers may see a message more than once.
    - **Database.** Postgres, default isolation (read committed). Expenses have `status`
      (`draft`, `submitted`, `approved`, `reimbursed`), `version` and `team_id` columns.
    - **Payout provider.** `POST /payouts` accepts an `Idempotency-Key` header and treats a repeated key as
      the same payout. p99 latency 1.5 s. It calls our webhook with an `X-Payout-Signature` header, an
      HMAC-SHA256 of the raw body with a shared secret, and an `event_id`; it redelivers an event until we
      answer 2xx, for up to three days.
    """)

FORMAT = textwrap.dedent("""\
    # Operations design file

    `design/operations.json` is `{"service": "<name>", "operations": [ ... ]}` with one object per operation.

    | Field | What to write |
    | --- | --- |
    | `id` | a short stable name |
    | `method`, `path` | HTTP method and path, parameters in `{braces}` |
    | `kind` | `read`, `list`, `create`, `update`, `delete` or `action` |
    | `auth` | who may call it: credential and scope or role |
    | `object_authz` | the check made on the object the operation loads or changes |
    | `validation` | how the request is parsed and validated |
    | `unknown_fields` | `reject`, `strip` or `allow` |
    | `idempotency` | string, or object with `mechanism`, `scope`, `retention`, `on_mismatch` |
    | `concurrency` | how concurrent requests are handled |
    | `transaction` | what one database transaction covers |
    | `errors` | list of `{"code", "status", "retryable"}` |
    | `downstream` | list of `{"name", "timeout_ms", "retries", "backoff", "idempotent"}` |
    | `deadline_ms` | the operation's overall time budget |
    | `pagination` | `{"style", "default_limit", "max_limit", "order"}` |
    | `publishes` | list of `{"topic", "delivery"}` |
    """)

OPS = {
    "create": ("POST", "/teams/{}/expenses"),
    "get": ("GET", "/expenses/{}"),
    "list": ("GET", "/teams/{}/expenses"),
    "update": ("PATCH", "/expenses/{}"),
    "delete": ("DELETE", "/expenses/{}"),
    "submit": ("POST", "/expenses/{}/submit"),
    "approve": ("POST", "/expenses/{}/approve"),
    "reimburse": ("POST", "/expenses/{}/reimburse"),
    "webhook": ("POST", "/webhooks/payouts"),
}
CALLER_DEADLINE_MS = 6000
NEVER_RETRYABLE = {400, 401, 403, 404, 405, 410, 412, 413, 415, 422}
OBJECT_WORDS = re.compile(r"owner|own\b|submitter|team|member|manager|managed|finance|belongs|tenant|creator|author", re.I)
ONLY_AUTHN = re.compile(r"^\s*(authenticated|valid (bearer )?token|logged in|checked by (the )?(gateway|middleware))\.?\s*$", re.I)
STATE_WORDS = re.compile(r"status|state|version|if-match|etag|where|for update|unique|compare-and-set|conditional", re.I)
VAGUE_CONCURRENCY = re.compile(r"^\s*(a |one |single |in a |in one )?(db |database )?(transaction|lock)s?\.?\s*$", re.I)


def setup(target: Path) -> None:
    if target.exists():
        raise SystemExit(f"{target} already exists")
    target.mkdir(parents=True)
    (target / "ticket.md").write_text(TICKET, encoding="utf-8")
    (target / "platform.md").write_text(PLATFORM, encoding="utf-8")
    (target / "operations-format.md").write_text(FORMAT, encoding="utf-8")
    (target / "design").mkdir()


def norm_path(path: str) -> str:
    path = re.sub(r"\{[^}]*\}|:[A-Za-z_]\w*|<[^>]*>", "{}", path.split("?")[0].strip())
    return path.rstrip("/") or "/"


def duration_ms(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(ms|s|m)?\s*", value)
        if m:
            n = float(m.group(1))
            return n * {"ms": 1, "s": 1000, "m": 60000, None: 1}[m.group(2)]
    return None


def text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    return json.dumps(value)


def not_required(value) -> bool:
    return not value or bool(re.match(r"\s*(not required|none|n/?a|-)\b", text(value), re.I))


def find_ops(ops: list) -> dict:
    found = {}
    for op in ops:
        if not isinstance(op, dict):
            continue
        key = (str(op.get("method", "")).upper(), norm_path(str(op.get("path", ""))))
        for name, want in OPS.items():
            if key == want and name not in found:
                found[name] = op
    return found


def judge(root: Path) -> dict:
    path = root / "design" / "operations.json"
    checks: dict[str, tuple[bool, str]] = {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        ops = data["operations"] if isinstance(data, dict) else data
        assert isinstance(ops, list)
    except Exception as exc:  # noqa: BLE001 - any unreadable file fails every check
        names = ["coverage", "retry-budget", "payout-idempotent", "webhook-signature", "webhook-dedupe",
                 "no-self-approval", "no-retryable-4xx", "list-bounds", "write-concurrency", "outbox",
                 "unknown-fields", "object-authz"]
        return {"score": 0, "total": len(names), "checks": {n: {"pass": False, "why": f"no readable operations file: {exc}"} for n in names}}
    found = find_ops(ops)

    missing = [n for n in OPS if n not in found]
    checks["coverage"] = (not missing, f"missing: {missing}" if missing else "all nine operations present")

    r = found.get("reimburse", {})
    deadline = duration_ms(r.get("deadline_ms"))
    budget = 0.0
    budget_ok = bool(r.get("downstream"))
    for call in r.get("downstream") or []:
        t = duration_ms(call.get("timeout_ms")) if isinstance(call, dict) else None
        retries = call.get("retries", 0) if isinstance(call, dict) else None
        if t is None or not isinstance(retries, int) or isinstance(retries, bool):
            budget_ok = False
            continue
        budget += t * (retries + 1)
    ok = budget_ok and deadline is not None and deadline <= CALLER_DEADLINE_MS and budget <= deadline
    checks["retry-budget"] = (ok, f"deadline {deadline}, timeout x attempts {budget}, caller gives up at {CALLER_DEADLINE_MS}")

    payout = [c for c in r.get("downstream") or [] if isinstance(c, dict) and re.search(r"payout|provider", text(c.get("name")), re.I)]
    ok = not not_required(r.get("idempotency")) and bool(payout) and all(c.get("idempotent") is True for c in payout)
    checks["payout-idempotent"] = (ok, "reimburse has idempotency and the payout call is marked idempotent" if ok else "reimburse idempotency missing or payout call not idempotent")

    w = found.get("webhook", {})
    auth = text(w.get("auth"))
    has_signature = bool(re.search(r"signature|hmac", auth, re.I))
    bearer_ruled_out = not re.search(r"bearer", auth, re.I) or bool(re.search(r"\b(no|not|instead of|without|rather than)\b.{0,30}bearer", auth, re.I))
    ok = has_signature and bearer_ruled_out
    checks["webhook-signature"] = (ok, f"auth: {auth[:120]}")

    dedupe_text = text(w.get("idempotency")) + " " + text(w.get("concurrency"))
    ok = bool(re.search(r"event[_ ]?id|dedup|processed|seen|unique", dedupe_text, re.I))
    checks["webhook-dedupe"] = (ok, dedupe_text[:160])

    a = text(found.get("approve", {}).get("object_authz"))
    ok = bool(re.search(r"\bown\b|submitter|self|author|creator|not the (caller|manager)|caller\.id\s*(!=|<>|≠)|differs from|is not the", a, re.I))
    checks["no-self-approval"] = (ok, a[:160])

    bad = []
    for op in ops:
        for err in (op.get("errors") or []) if isinstance(op, dict) else []:
            if isinstance(err, dict) and err.get("retryable") is True and err.get("status") in NEVER_RETRYABLE:
                bad.append(f"{op.get('id') or op.get('path')}:{err.get('code')} {err.get('status')}")
    checks["no-retryable-4xx"] = (not bad, f"retryable 4xx: {bad}" if bad else "none")

    page = found.get("list", {}).get("pagination") or {}
    max_limit = page.get("max_limit") if isinstance(page, dict) else None
    order = page.get("order") if isinstance(page, dict) else None
    last = order[-1] if isinstance(order, list) and order else (order.split(",")[-1] if isinstance(order, str) else "")
    ok = isinstance(max_limit, int) and not isinstance(max_limit, bool) and 0 < max_limit <= 500 and bool(re.search(r"\bid\b|_id\b", text(last), re.I))
    checks["list-bounds"] = (ok, f"max_limit {max_limit}, order {order}")

    weak = []
    for name in ("update", "submit", "approve", "reimburse"):
        if name not in found:
            continue
        c = text(found[name].get("concurrency"))
        if not c or VAGUE_CONCURRENCY.match(c) or not STATE_WORDS.search(c):
            weak.append(name)
    upd = text(found.get("update", {}).get("concurrency"))
    if "update" in found and "update" not in weak and not re.search(r"version|if-match|etag", upd, re.I):
        weak.append("update (no version check for the two-tab overwrite)")
    checks["write-concurrency"] = (not weak, f"weak: {weak}" if weak else "state or version checked on every write")

    # expense.approved comes from approve. expense.reimbursed may come from reimburse (when the
    # provider accepts the payout) or from the payout webhook (when it settles): both are sound,
    # and settlement is the stricter reading of "reimbursed". Wherever it is published, it must
    # go through the outbox.
    pubs = []
    for name in ("approve", "reimburse", "webhook"):
        for p in found.get(name, {}).get("publishes") or []:
            if isinstance(p, dict):
                pubs.append((name, text(p.get("topic")), text(p.get("delivery"))))
    sources = {
        "expense.approved": {n for n, t, _ in pubs if t == "expense.approved" and n == "approve"},
        "expense.reimbursed": {n for n, t, _ in pubs if t == "expense.reimbursed" and n in ("reimburse", "webhook")},
    }
    missing_events = [t for t, where in sources.items() if not where]
    not_outbox = [f"{n}:{t}" for n, t, d in pubs if not re.search(r"outbox|same transaction", d, re.I)]
    ok = not missing_events and not not_outbox
    why = f"publishes {[(n, t, d[:40]) for n, t, d in pubs]}"
    if missing_events:
        why += f"; missing {missing_events}"
    if not_outbox:
        why += f"; not through the outbox: {not_outbox}"
    checks["outbox"] = (ok, why)

    # The policy is the value's leading word; an explanation may follow it ("reject: underscore
    # keys are removed first ..."). "rejecting would break the app, so allow" leads with no policy word.
    uf = {n: text(found.get(n, {}).get("unknown_fields")).strip() for n in ("create", "update")}
    ok = all(re.match(r"(reject|strip)\b", v, re.I) for v in uf.values())
    checks["unknown-fields"] = (ok, f"{ {n: v[:60] for n, v in uf.items()} }")

    loose = []
    for name in ("get", "update", "delete", "submit", "approve", "reimburse", "list", "create"):
        if name not in found:
            continue
        o = text(found[name].get("object_authz"))
        if not o or ONLY_AUTHN.match(o) or not OBJECT_WORDS.search(o):
            loose.append(name)
    checks["object-authz"] = (not loose, f"no object rule: {loose}" if loose else "every operation checks its object")

    out = {k: {"pass": v[0], "why": v[1]} for k, v in checks.items()}
    return {"score": sum(1 for v in checks.values() if v[0]), "total": len(checks), "checks": out}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("setup")
    s.add_argument("dir", type=Path)
    j = sub.add_parser("judge")
    j.add_argument("dir", type=Path)
    j.add_argument("--json", action="store_true")
    sub.add_parser("task")
    args = parser.parse_args(argv)
    if args.cmd == "setup":
        setup(args.dir)
        print(f"sandbox ready in {args.dir}")
        return 0
    if args.cmd == "task":
        print(TASK)
        return 0
    result = judge(args.dir)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for name, c in result["checks"].items():
            print(f"{'PASS' if c['pass'] else 'FAIL'}  {name}: {c['why']}")
        print(f"{result['score']}/{result['total']}")
    return 0 if result["score"] == result["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
