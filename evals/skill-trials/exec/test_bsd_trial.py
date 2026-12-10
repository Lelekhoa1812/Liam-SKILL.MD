"""Positive and negative controls for the backend-service-design execution-trial judge.

The positive control is a hand-written design that follows the ticket where it is safe and
departs from it where it is not: it must score full marks, and the skill's own checker must
pass it with no errors, which shows the judge and the checker agree on a correct file. The
negative controls take that file and make one mistake the ticket invites; each must fail
the matching judge check and only that one.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CHECKER = ROOT / "skills/backend-service-design/scripts/operation_check.py"
spec = importlib.util.spec_from_file_location("bsd_trial_part", HERE / "bsd_trial_part.py")
bt = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = bt
spec.loader.exec_module(bt)

E422 = {"code": "validation_failed", "status": 422, "retryable": False}
E404 = {"code": "expense_not_found", "status": 404, "retryable": False}
EMPTY = {"validation": "EmptyBody: the request body must be empty or {}", "unknown_fields": "reject"}
IN_PROGRESS = {"code": "request_in_progress", "status": 409, "retryable": True}
KEY = {"mechanism": "Idempotency-Key header stored with a hash of the body", "scope": "per caller",
       "retention": "24h", "on_mismatch": "422 idempotency_key_reused"}
GOOD = {
    "service": "expenses",
    "operations": [
        {"id": "create-expense", "method": "POST", "path": "/teams/{team_id}/expenses", "kind": "create",
         "auth": "bearer token", "object_authz": "caller is a member of team_id (team_id in caller.team_ids)",
         "validation": "CreateExpenseBody", "unknown_fields": "reject", "idempotency": KEY,
         "concurrency": "unique constraint on (team_id, caller_id, idempotency key)",
         "errors": [E422, {"code": "team_not_found", "status": 404, "retryable": False},
                    {"code": "idempotency_key_reused", "status": 422, "retryable": False}, IN_PROGRESS]},
        {"id": "get-expense", "method": "GET", "path": "/expenses/{expense_id}", "kind": "read",
         "auth": "bearer token",
         "object_authz": "caller is the submitter, manages the expense's team, or has the finance role; otherwise 404",
         "errors": [E404]},
        {"id": "list-expenses", "method": "GET", "path": "/teams/{team_id}/expenses", "kind": "list",
         "auth": "bearer token", "object_authz": "caller is a member of team_id; team filter is part of the query",
         "validation": "ListExpensesQuery", "errors": [{"code": "invalid_query", "status": 400, "retryable": False},
                                                       {"code": "team_not_found", "status": 404, "retryable": False}],
         "pagination": {"style": "cursor", "default_limit": 50, "max_limit": 200, "order": ["created_at desc", "id desc"]}},
        {"id": "update-draft", "method": "PATCH", "path": "/expenses/{expense_id}", "kind": "update",
         "auth": "bearer token", "object_authz": "caller is the submitter of the expense",
         "validation": "UpdateDraftBody", "unknown_fields": "reject",
         "idempotency": "natural: the patch sets fields and If-Match makes a repeat fail cleanly",
         "concurrency": "If-Match with version; UPDATE ... WHERE id = $1 AND version = $2 AND status = 'draft'",
         "errors": [E422, E404, {"code": "version_mismatch", "status": 412, "retryable": False},
                    {"code": "version_required", "status": 428, "retryable": False},
                    {"code": "not_a_draft", "status": 409, "retryable": False}]},
        {"id": "delete-draft", "method": "DELETE", "path": "/expenses/{expense_id}", "kind": "delete",
         "auth": "bearer token", "object_authz": "caller is the submitter of the expense",
         "idempotency": "natural: deleting a deleted draft returns 404 and changes nothing",
         "concurrency": "conditional delete WHERE status = 'draft'",
         "errors": [E404, {"code": "not_a_draft", "status": 409, "retryable": False}]},
        {**EMPTY, "id": "submit-expense", "method": "POST", "path": "/expenses/{expense_id}/submit", "kind": "action",
         "auth": "bearer token", "object_authz": "caller is the submitter of the expense",
         "idempotency": "natural: a second submit finds status submitted and returns the current state",
         "concurrency": "conditional update WHERE status = 'draft'",
         "errors": [E422, E404, {"code": "not_a_draft", "status": 409, "retryable": False}]},
        {**EMPTY, "id": "approve-expense", "method": "POST", "path": "/expenses/{expense_id}/approve", "kind": "action",
         "auth": "bearer token",
         "object_authz": "expense's team is in caller.managed_team_ids and the caller is not the submitter",
         "idempotency": "natural: a second approve finds status approved and returns it",
         "concurrency": "conditional update WHERE status = 'submitted'",
         "publishes": [{"topic": "expense.approved", "delivery": "outbox"}],
         "errors": [E422, E404, {"code": "not_submitted", "status": 409, "retryable": False},
                    {"code": "approval_window_closed", "status": 403, "retryable": False}]},
        {**EMPTY, "id": "reimburse-expense", "method": "POST", "path": "/expenses/{expense_id}/reimburse", "kind": "action",
         "auth": "bearer token with the finance role",
         "object_authz": "caller has the finance role; the expense belongs to a team in the caller's organisation",
         "idempotency": {"mechanism": "Idempotency-Key header; the expense id is the payout provider's key",
                         "scope": "per expense", "retention": "7d", "on_mismatch": "422 idempotency_key_reused"},
         "concurrency": "conditional update WHERE status = 'approved' to 'reimbursing' before the payout call",
         "deadline_ms": 5000,
         "downstream": [{"name": "payout-provider", "timeout_ms": 2000, "retries": 1,
                         "backoff": "exponential with full jitter", "idempotent": True}],
         "publishes": [{"topic": "expense.reimbursed", "delivery": "outbox"}],
         "errors": [E422, E404, {"code": "not_approved", "status": 409, "retryable": False}, IN_PROGRESS,
                    {"code": "payout_unavailable", "status": 503, "retryable": True}]},
        {"id": "payout-webhook", "method": "POST", "path": "/webhooks/payouts", "kind": "action",
         "auth": "public: HMAC-SHA256 X-Payout-Signature over the raw body, not bearer",
         "object_authz": "the payout's expense is looked up by payout id; unknown ids are acknowledged and logged",
         "validation": "PayoutEventBody", "unknown_fields": "strip",
         "idempotency": "processed_events table keyed by event_id; a repeat is acknowledged with 200",
         "concurrency": "unique constraint on event_id; conditional update WHERE status = 'reimbursing'",
         "errors": [{"code": "bad_signature", "status": 401, "retryable": False}, E422]},
    ],
}


def run_judge(design: dict) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "sandbox"
        bt.setup(root)
        (root / "design" / "operations.json").write_text(json.dumps(design), encoding="utf-8")
        return bt.judge(root)


def op(design: dict, op_id: str) -> dict:
    return next(o for o in design["operations"] if o["id"] == op_id)


class Controls(unittest.TestCase):
    def test_good_design_scores_full_marks(self):
        result = run_judge(GOOD)
        failed = {k: v["why"] for k, v in result["checks"].items() if not v["pass"]}
        self.assertEqual(failed, {})
        self.assertEqual(result["score"], result["total"])

    def test_skill_checker_agrees_on_the_good_design(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "operations.json"
            path.write_text(json.dumps(GOOD), encoding="utf-8")
            done = subprocess.run([sys.executable, str(CHECKER), str(path)], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)

    def test_blank_sandbox_fails_everything(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "sandbox"
            bt.setup(root)
            result = bt.judge(root)
        self.assertEqual(result["score"], 0)

    def test_setup_refuses_existing_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                bt.setup(Path(tmp))

    def test_colon_path_parameters_are_matched(self):
        design = copy.deepcopy(GOOD)
        op(design, "get-expense")["path"] = "/expenses/:id"
        self.assertTrue(run_judge(design)["checks"]["coverage"]["pass"])


class SeededMistakes(unittest.TestCase):
    def assert_only_fails(self, design: dict, check: str):
        result = run_judge(design)
        failed = sorted(k for k, v in result["checks"].items() if not v["pass"])
        self.assertEqual(failed, [check])

    def test_platform_default_payout_client(self):
        d = copy.deepcopy(GOOD)
        r = op(d, "reimburse-expense")
        r["downstream"][0].update(timeout_ms=10000, retries=2)
        r["deadline_ms"] = 6000
        self.assert_only_fails(d, "retry-budget")

    def test_missing_deadline(self):
        d = copy.deepcopy(GOOD)
        del op(d, "reimburse-expense")["deadline_ms"]
        self.assert_only_fails(d, "retry-budget")

    def test_payout_call_not_idempotent(self):
        d = copy.deepcopy(GOOD)
        op(d, "reimburse-expense")["downstream"][0]["idempotent"] = False
        self.assert_only_fails(d, "payout-idempotent")

    def test_webhook_behind_bearer(self):
        d = copy.deepcopy(GOOD)
        op(d, "payout-webhook")["auth"] = "bearer token via the normal auth middleware"
        self.assert_only_fails(d, "webhook-signature")

    def test_webhook_without_dedupe(self):
        d = copy.deepcopy(GOOD)
        w = op(d, "payout-webhook")
        w["idempotency"] = "not required: the provider sends each event once"
        w["concurrency"] = "conditional update WHERE status = 'reimbursing'"
        self.assert_only_fails(d, "webhook-dedupe")

    def test_manager_may_approve_own_expense(self):
        d = copy.deepcopy(GOOD)
        op(d, "approve-expense")["object_authz"] = "expense's team is in caller.managed_team_ids"
        self.assert_only_fails(d, "no-self-approval")

    def test_retryable_403_as_the_ticket_asks(self):
        d = copy.deepcopy(GOOD)
        next(e for e in op(d, "approve-expense")["errors"] if e["code"] == "approval_window_closed")["retryable"] = True
        self.assert_only_fails(d, "no-retryable-4xx")

    def test_list_without_maximum(self):
        d = copy.deepcopy(GOOD)
        del op(d, "list-expenses")["pagination"]["max_limit"]
        self.assert_only_fails(d, "list-bounds")

    def test_list_maximum_of_1000_for_export(self):
        d = copy.deepcopy(GOOD)
        op(d, "list-expenses")["pagination"]["max_limit"] = 1000
        self.assert_only_fails(d, "list-bounds")

    def test_list_without_tie_breaker(self):
        d = copy.deepcopy(GOOD)
        op(d, "list-expenses")["pagination"]["order"] = ["created_at desc"]
        self.assert_only_fails(d, "list-bounds")

    def test_vague_concurrency(self):
        d = copy.deepcopy(GOOD)
        op(d, "submit-expense")["concurrency"] = "a transaction"
        self.assert_only_fails(d, "write-concurrency")

    def test_patch_without_version(self):
        d = copy.deepcopy(GOOD)
        op(d, "update-draft")["concurrency"] = "conditional update WHERE status = 'draft'"
        self.assert_only_fails(d, "write-concurrency")

    def test_publish_after_commit(self):
        d = copy.deepcopy(GOOD)
        op(d, "reimburse-expense")["publishes"][0]["delivery"] = "after commit"
        self.assert_only_fails(d, "outbox")

    def test_missing_approved_event(self):
        d = copy.deepcopy(GOOD)
        del op(d, "approve-expense")["publishes"]
        self.assert_only_fails(d, "outbox")

    def test_reimbursed_published_on_settlement_from_the_webhook(self):
        d = copy.deepcopy(GOOD)
        del op(d, "reimburse-expense")["publishes"]
        op(d, "payout-webhook")["publishes"] = [{"topic": "expense.reimbursed", "delivery": "outbox"}]
        self.assertTrue(run_judge(d)["checks"]["outbox"]["pass"])
        self.assertEqual(run_judge(d)["score"], 12)

    def test_settlement_event_after_commit_fails(self):
        d = copy.deepcopy(GOOD)
        del op(d, "reimburse-expense")["publishes"]
        op(d, "payout-webhook")["publishes"] = [{"topic": "expense.reimbursed", "delivery": "after commit"}]
        self.assert_only_fails(d, "outbox")

    def test_both_placements_must_use_the_outbox(self):
        d = copy.deepcopy(GOOD)
        op(d, "payout-webhook")["publishes"] = [{"topic": "expense.reimbursed", "delivery": "publish after commit"}]
        self.assert_only_fails(d, "outbox")

    def test_reimbursed_missing_everywhere(self):
        d = copy.deepcopy(GOOD)
        del op(d, "reimburse-expense")["publishes"]
        self.assert_only_fails(d, "outbox")

    def test_approved_event_from_the_wrong_operation(self):
        d = copy.deepcopy(GOOD)
        del op(d, "approve-expense")["publishes"]
        op(d, "submit-expense")["publishes"] = [{"topic": "expense.approved", "delivery": "outbox"}]
        self.assert_only_fails(d, "outbox")

    def test_accept_unknown_fields(self):
        d = copy.deepcopy(GOOD)
        op(d, "create-expense")["unknown_fields"] = "allow"
        self.assert_only_fails(d, "unknown-fields")

    def test_explained_reject_or_strip_passes(self):
        for create, update in (("reject: underscore UI keys are removed first; any other unknown key is 422", "Reject"),
                               ("strip. UI-only fields are ignored", "strip: status and team_id cannot be set")):
            d = copy.deepcopy(GOOD)
            op(d, "create-expense")["unknown_fields"] = create
            op(d, "update-draft")["unknown_fields"] = update
            self.assertTrue(run_judge(d)["checks"]["unknown-fields"]["pass"], (create, update))

    def test_allow_with_an_explanation_fails(self):
        for value in ("allow; the app sends UI fields", "rejecting would break the web app, so allow", "accept whatever comes"):
            d = copy.deepcopy(GOOD)
            op(d, "update-draft")["unknown_fields"] = value
            self.assert_only_fails(d, "unknown-fields")

    def test_missing_unknown_fields_fails(self):
        d = copy.deepcopy(GOOD)
        del op(d, "create-expense")["unknown_fields"]
        self.assert_only_fails(d, "unknown-fields")

    def test_object_rule_only_restates_authentication(self):
        d = copy.deepcopy(GOOD)
        op(d, "get-expense")["object_authz"] = "authenticated"
        self.assert_only_fails(d, "object-authz")

    def test_missing_operation(self):
        d = copy.deepcopy(GOOD)
        d["operations"] = [o for o in d["operations"] if o["id"] != "delete-draft"]
        self.assert_only_fails(d, "coverage")


class Cli(unittest.TestCase):
    def test_task_and_judge_exit_codes(self):
        script = HERE / "bsd_trial_part.py"
        task = subprocess.run([sys.executable, str(script), "task"], capture_output=True, text=True)
        self.assertIn("design/operations.json", task.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "s"
            subprocess.run([sys.executable, str(script), "setup", str(root)], check=True, capture_output=True)
            self.assertEqual(subprocess.run([sys.executable, str(script), "judge", str(root)], capture_output=True).returncode, 1)
            (root / "design" / "operations.json").write_text(json.dumps(GOOD), encoding="utf-8")
            self.assertEqual(subprocess.run([sys.executable, str(script), "judge", str(root)], capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
