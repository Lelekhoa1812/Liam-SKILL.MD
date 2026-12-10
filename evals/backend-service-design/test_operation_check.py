"""Tests for skills/backend-service-design/scripts/operation_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/backend-service-design -t evals/backend-service-design
"""
from __future__ import annotations

import copy
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "backend-service-design" / "scripts" / "operation_check.py"
FORMAT_DOC = ROOT / "skills" / "backend-service-design" / "references" / "operations-format.md"

spec = importlib.util.spec_from_file_location("operation_check", SCRIPT)
check = importlib.util.module_from_spec(spec)
sys.modules["operation_check"] = check
assert spec.loader is not None
spec.loader.exec_module(check)


def documented_json() -> list[dict]:
    text = FORMAT_DOC.read_text(encoding="utf-8")
    return json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))["operations"]


def op_by_id(operations: list[dict], op_id: str) -> dict:
    return next(op for op in operations if op.get("id") == op_id)


def messages(findings: list[dict], severity: str | None = None) -> list[str]:
    return [f["message"] for f in findings if severity is None or f["severity"] == severity]


class Base(unittest.TestCase):
    def setUp(self) -> None:
        self.ops = documented_json()

    def errors(self, ops=None) -> list[str]:
        return messages(check.check_operations(self.ops if ops is None else ops), "error")

    def warnings(self, ops=None) -> list[str]:
        return messages(check.check_operations(self.ops if ops is None else ops), "warning")

    def assertError(self, fragment: str, ops=None) -> None:
        found = self.errors(ops)
        self.assertTrue(any(fragment in m for m in found), f"{fragment!r} not in errors {found}")

    def assertWarning(self, fragment: str, ops=None) -> None:
        found = self.warnings(ops)
        self.assertTrue(any(fragment in m for m in found), f"{fragment!r} not in warnings {found}")

    def assertNoFinding(self, fragment: str, ops=None) -> None:
        found = messages(check.check_operations(self.ops if ops is None else ops))
        self.assertFalse(any(fragment in m for m in found), f"{fragment!r} unexpectedly in {found}")


class DocumentedExamples(Base):
    def test_documented_json_has_no_findings(self) -> None:
        self.assertEqual(check.check_operations(self.ops), [])

    def test_documented_markdown_table_has_no_findings(self) -> None:
        ops = check.parse_markdown(FORMAT_DOC.read_text(encoding="utf-8"))
        self.assertEqual(len(ops), 3)
        self.assertEqual(check.check_operations(ops), [])


class RequiredDecisions(Base):
    def test_missing_auth(self) -> None:
        del op_by_id(self.ops, "create-invoice")["auth"]
        self.assertError("missing 'auth'")

    def test_placeholder_counts_as_missing(self) -> None:
        for placeholder in ("TBD", "n/a", "-", "?", "todo"):
            ops = copy.deepcopy(self.ops)
            op_by_id(ops, "create-invoice")["validation"] = placeholder
            self.assertError("missing 'validation'", ops)

    def test_missing_errors(self) -> None:
        del op_by_id(self.ops, "update-draft")["errors"]
        self.assertError("missing 'errors'")

    def test_invalid_method(self) -> None:
        op_by_id(self.ops, "update-draft")["method"] = "FETCH"
        self.assertError("is not one of")

    def test_duplicate_operation_with_different_param_names(self) -> None:
        dup = copy.deepcopy(op_by_id(self.ops, "update-draft"))
        dup["id"] = "update-draft-2"
        dup["path"] = "/invoices/:id"
        self.ops.append(dup)
        self.assertError("duplicates update-draft")

    def test_duplicate_id(self) -> None:
        dup = copy.deepcopy(op_by_id(self.ops, "update-draft"))
        dup["path"] = "/drafts/{invoice_id}"
        self.ops.append(dup)
        self.assertError("operation id is used twice")


class Authorisation(Base):
    def test_object_rule_missing_for_path_with_id(self) -> None:
        del op_by_id(self.ops, "update-draft")["object_authz"]
        self.assertError("no object-level authorisation rule")

    def test_object_rule_that_restates_authentication(self) -> None:
        for vague in ("authenticated", "valid token", "Logged in", "checked by the gateway", "any user"):
            ops = copy.deepcopy(self.ops)
            op_by_id(ops, "update-draft")["object_authz"] = vague
            self.assertError("only restates authentication", ops)

    def test_object_rule_equal_to_auth_is_rejected(self) -> None:
        op = op_by_id(self.ops, "update-draft")
        op["object_authz"] = op["auth"]
        self.assertError("only restates authentication")

    def test_specific_ownership_rule_passes(self) -> None:
        op_by_id(self.ops, "update-draft")["object_authz"] = "invoice.account_id is one of the caller's accounts"
        self.assertEqual(self.errors(), [])

    def test_public_write_warns(self) -> None:
        op_by_id(self.ops, "create-invoice")["auth"] = "public: signup form"
        self.assertWarning("unauthenticated write")

    def test_list_without_row_rule_warns(self) -> None:
        ops = [{"method": "GET", "path": "/reports", "auth": "bearer",
                "errors": [{"code": "bad_query", "status": 400}],
                "pagination": {"style": "cursor", "default_limit": 20, "max_limit": 100, "order": ["id"]}}]
        self.assertWarning("which rows the caller may see", ops)


class Validation(Base):
    def test_unknown_fields_allowed_is_mass_assignment(self) -> None:
        op_by_id(self.ops, "create-invoice")["unknown_fields"] = "allow"
        self.assertError("mass assignment")

    def test_permissive_schema_text_is_mass_assignment(self) -> None:
        op_by_id(self.ops, "update-draft")["validation"] = "UpdateDraft schema, additionalProperties: true"
        self.assertError("mass assignment")

    def test_unknown_fields_stripped_warns(self) -> None:
        op_by_id(self.ops, "create-invoice")["unknown_fields"] = "strip"
        self.assertWarning("stripped silently")

    def test_unknown_fields_unstated_warns(self) -> None:
        del op_by_id(self.ops, "create-invoice")["unknown_fields"]
        self.assertWarning("unknown request fields")


class Idempotency(Base):
    def test_post_without_idempotency(self) -> None:
        del op_by_id(self.ops, "create-invoice")["idempotency"]
        self.assertError("not idempotent by HTTP semantics")

    def test_vague_idempotency(self) -> None:
        op_by_id(self.ops, "create-invoice")["idempotency"] = "we will be careful"
        self.assertError("names no mechanism")

    def test_processed_events_table_is_a_mechanism(self) -> None:
        for wording in ("processed_events table keyed by event_id; a repeat is acknowledged with 200",
                        "consumer records each message id in a processed-messages table"):
            op_by_id(self.ops, "create-invoice")["idempotency"] = wording
            self.assertNoFinding("names no mechanism")

    def test_bare_no_is_not_a_justification(self) -> None:
        op = op_by_id(self.ops, "create-invoice")
        op["idempotency"] = "no"
        self.assertError("names no mechanism")

    def test_justified_waiver_passes_without_retryable_errors(self) -> None:
        op = op_by_id(self.ops, "create-invoice")
        op["idempotency"] = "not required: the invoice is created by a nightly job that checks first"
        for error in op["errors"]:
            error["retryable"] = False
        op["downstream"] = []
        self.assertEqual(self.errors(), [])

    def test_key_object_without_scope_retention_or_mismatch_warns(self) -> None:
        op_by_id(self.ops, "create-invoice")["idempotency"] = {"mechanism": "Idempotency-Key header"}
        for field in ("scope", "retention", "on_mismatch"):
            self.assertWarning(f"no '{field}'")

    def test_put_without_reason_warns(self) -> None:
        ops = [{"method": "PUT", "path": "/settings/{key}", "auth": "bearer", "object_authz": "owner of the settings",
                "validation": "Setting", "unknown_fields": "reject", "concurrency": "If-Match version",
                "errors": [{"code": "bad", "status": 422}, {"code": "gone", "status": 404}, {"code": "stale", "status": 412}]}]
        self.assertWarning("side effects may not be", ops)


class Concurrency(Base):
    def test_write_without_concurrency(self) -> None:
        del op_by_id(self.ops, "update-draft")["concurrency"]
        self.assertError("no concurrency control")

    def test_transaction_alone_is_vague(self) -> None:
        for vague in ("transaction", "in a transaction", "a lock", "Database handles it", "optimistic"):
            ops = copy.deepcopy(self.ops)
            op_by_id(ops, "update-draft")["concurrency"] = vague
            self.assertError("names no mechanism", ops)

    def test_unrecognised_mechanism(self) -> None:
        op_by_id(self.ops, "update-draft")["concurrency"] = "the frontend disables the button"
        self.assertError("no recognisable mechanism")

    def test_last_write_wins_warns(self) -> None:
        op_by_id(self.ops, "update-draft")["concurrency"] = "last-write-wins on notes"
        self.assertWarning("discards a concurrent update")
        self.assertNoFinding("no conflict error")

    def test_mechanism_without_conflict_error_warns(self) -> None:
        op = op_by_id(self.ops, "update-draft")
        op["errors"] = [e for e in op["errors"] if e["status"] not in (409, 412, 428)]
        self.assertWarning("no conflict error")

    def test_vague_mechanism_does_not_also_ask_for_conflict_error(self) -> None:
        op = op_by_id(self.ops, "update-draft")
        op["concurrency"] = "transaction"
        op["errors"] = [e for e in op["errors"] if e["status"] not in (409, 412, 428)]
        self.assertNoFinding("no conflict error")


class Errors(Base):
    def test_retryable_on_non_idempotent_post(self) -> None:
        op = op_by_id(self.ops, "create-invoice")
        op["idempotency"] = "not required: internal tool used by one operator at a time"
        self.assertError("retryable but the operation is not idempotent")

    def test_retryable_client_errors(self) -> None:
        for status in (400, 401, 403, 404, 422, 412):
            ops = copy.deepcopy(self.ops)
            op_by_id(ops, "update-draft")["errors"].append({"code": f"e{status}", "status": status, "retryable": True})
            self.assertError("cannot change that outcome", ops)

    def test_retryable_409_is_allowed(self) -> None:
        op_by_id(self.ops, "create-invoice")["errors"].append(
            {"code": "request_in_progress", "status": 409, "retryable": True})
        self.assertEqual(self.errors(), [])

    def test_code_with_spaces_rejected(self) -> None:
        op_by_id(self.ops, "update-draft")["errors"].append({"code": "Something went wrong", "status": 500})
        self.assertError("not a stable identifier")

    def test_status_outside_error_range(self) -> None:
        for status in (200, 302, 600, "abc", None):
            ops = copy.deepcopy(self.ops)
            op_by_id(ops, "update-draft")["errors"].append({"code": "odd", "status": status})
            self.assertError("status must be an HTTP error status", ops)

    def test_duplicate_code_in_one_operation(self) -> None:
        op_by_id(self.ops, "update-draft")["errors"].append({"code": "version_mismatch", "status": 412})
        self.assertError("listed twice")

    def test_same_code_with_two_statuses_across_operations_warns(self) -> None:
        op_by_id(self.ops, "update-draft")["errors"].append({"code": "account_not_found", "status": 403})
        self.assertWarning("keep one meaning per code")

    def test_errors_not_a_list(self) -> None:
        op_by_id(self.ops, "update-draft")["errors"] = {"code": "x", "status": 400}
        self.assertError("must be a list")

    def test_missing_validation_and_not_found_errors_warn(self) -> None:
        op_by_id(self.ops, "update-draft")["errors"] = [{"code": "version_mismatch", "status": 412}]
        self.assertWarning("no validation error")
        self.assertWarning("no not-found or forbidden error")


class Pagination(Base):
    def test_list_without_pagination(self) -> None:
        del op_by_id(self.ops, "list-invoices")["pagination"]
        self.assertError("no pagination")

    def test_list_without_max(self) -> None:
        del op_by_id(self.ops, "list-invoices")["pagination"]["max_limit"]
        self.assertError("no maximum page size")

    def test_default_above_max(self) -> None:
        op_by_id(self.ops, "list-invoices")["pagination"]["default_limit"] = 500
        self.assertError("above max_limit")

    def test_order_without_tie_breaker_warns(self) -> None:
        op_by_id(self.ops, "list-invoices")["pagination"]["order"] = ["issued_at desc"]
        self.assertWarning("no unique tie-breaker")

    def test_tie_breaker_ending_in_id_column_passes(self) -> None:
        op_by_id(self.ops, "list-invoices")["pagination"]["order"] = ["issued_at", "invoice_id"]
        self.assertEqual(check.check_operations(self.ops), [])

    def test_very_large_max_warns(self) -> None:
        op_by_id(self.ops, "list-invoices")["pagination"]["max_limit"] = 50000
        self.assertWarning("is large")

    def test_get_by_id_is_not_a_list(self) -> None:
        ops = [{"method": "GET", "path": "/invoices/{id}", "auth": "bearer", "object_authz": "owner of the account",
                "errors": [{"code": "invoice_not_found", "status": 404}]}]
        self.assertEqual(check.check_operations(ops), [])

    def test_explicit_kind_read_overrides_list_inference(self) -> None:
        ops = [{"method": "GET", "path": "/me", "kind": "read", "auth": "bearer",
                "errors": [{"code": "unauthenticated", "status": 401}]}]
        self.assertEqual(check.check_operations(ops), [])


class Downstream(Base):
    def call(self) -> dict:
        return op_by_id(self.ops, "create-invoice")["downstream"][0]

    def test_no_timeout(self) -> None:
        del self.call()["timeout_ms"]
        self.assertError("has no timeout")

    def test_zero_timeout_is_no_timeout(self) -> None:
        self.call()["timeout_ms"] = 0
        self.assertError("has no timeout")

    def test_no_retry_policy(self) -> None:
        del self.call()["retries"]
        self.assertError("no retry policy")

    def test_retries_without_backoff(self) -> None:
        self.call()["backoff"] = ""
        self.assertError("retries with no backoff")

    def test_backoff_without_jitter_warns(self) -> None:
        self.call()["backoff"] = "exponential"
        self.assertWarning("without jitter")

    def test_retrying_non_idempotent_call(self) -> None:
        self.call()["idempotent"] = False
        self.assertError("retries a call that is not idempotent")

    def test_retry_budget_exceeds_deadline(self) -> None:
        self.call()["timeout_ms"] = 2000
        self.call()["retries"] = 2
        self.assertError("above the 3000 ms deadline")

    def test_duration_strings(self) -> None:
        self.call()["timeout_ms"] = None
        self.call()["timeout"] = "1.5s"
        op_by_id(self.ops, "create-invoice")["deadline_ms"] = "2s"
        self.assertError("3000 ms, above the 2000 ms deadline")

    def test_no_deadline_warns(self) -> None:
        del op_by_id(self.ops, "create-invoice")["deadline_ms"]
        self.assertWarning("no overall deadline")

    def test_many_retries_warn(self) -> None:
        self.call()["retries"] = 8
        op_by_id(self.ops, "create-invoice")["deadline_ms"] = 60000
        self.assertWarning("retries at several layers multiply")

    def test_safe_method_calling_non_idempotent_downstream(self) -> None:
        op_by_id(self.ops, "list-invoices")["downstream"] = [
            {"name": "audit", "timeout_ms": 100, "retries": 0, "idempotent": False}]
        op_by_id(self.ops, "list-invoices")["deadline_ms"] = 1000
        self.assertError("a safe method must not cause effects")


class Publishing(Base):
    def test_publish_after_commit_is_rejected(self) -> None:
        op_by_id(self.ops, "create-invoice")["publishes"] = [{"topic": "invoice.created", "delivery": "after commit"}]
        self.assertError("use an outbox")

    def test_publish_with_no_delivery(self) -> None:
        op_by_id(self.ops, "create-invoice")["publishes"] = [{"topic": "invoice.created"}]
        self.assertError("use an outbox")

    def test_same_transaction_delivery_passes(self) -> None:
        op_by_id(self.ops, "create-invoice")["publishes"] = [{"topic": "invoice.created", "delivery": "same transaction"}]
        self.assertEqual(check.check_operations(self.ops), [])

    def test_get_that_publishes(self) -> None:
        op_by_id(self.ops, "list-invoices")["publishes"] = [{"topic": "invoices.viewed", "delivery": "outbox"}]
        self.assertError("a safe method must not cause effects")


class MarkdownParsing(unittest.TestCase):
    HEADER = ("| method | path | auth | object authz | validation | unknown fields | idempotency | concurrency "
              "| errors | downstream | deadline | pagination | publishes |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")

    def parse(self, row: str) -> list[dict]:
        return check.parse_markdown(self.HEADER + row + "\n")

    def test_error_cell_with_message_text_keeps_the_space(self) -> None:
        ops = self.parse("| GET | /x/{id} | jwt | owner | - | - | - | - | Not Found 404 | - | - | - | - |")
        self.assertEqual(ops[0]["errors"], [{"code": "Not Found", "status": 404}])
        self.assertTrue(any("not a stable identifier" in m for m in messages(check.check_operations(ops))))

    def test_downstream_cell(self) -> None:
        ops = self.parse("| POST | /pay | jwt | payer owns the order | PayBody | reject | Idempotency-Key | unique order_id "
                         "| bad 422, dup 409 | psp timeout=2s retries=3 backoff=exponential+jitter idempotent=no | 4s | - | - |")
        call = ops[0]["downstream"][0]
        self.assertEqual(call["name"], "psp")
        self.assertEqual(call["backoff"], "exponential jitter")
        errors = messages(check.check_operations(ops), "error")
        self.assertTrue(any("retries a call that is not idempotent" in m for m in errors), errors)
        self.assertTrue(any("8000 ms, above the 4000 ms deadline" in m for m in errors), errors)

    def test_pagination_cell(self) -> None:
        ops = self.parse("| GET | /items | jwt | items filtered by tenant | ListQuery | - | - | - | bad 400 | - | - "
                         "| cursor default=20 max=100 order=created_at,id | - |")
        self.assertEqual(ops[0]["pagination"]["max_limit"], "100")
        self.assertEqual(check.check_operations(ops), [])

    def test_escaped_pipe_in_cell(self) -> None:
        ops = self.parse("| PATCH | /a/{id} | jwt | role admin \\| owner | ABody | reject | key per user, 24h | version "
                         "| bad 422, gone 404, stale 412 | - | - | - | - |")
        self.assertEqual(ops[0]["object_authz"], "role admin | owner")

    def test_no_table_is_input_error(self) -> None:
        with self.assertRaises(check.InputError):
            check.parse_markdown("# Design\n\nNo table here.\n")

    def test_table_without_method_column_is_skipped(self) -> None:
        text = "| a | b |\n|---|---|\n| 1 | 2 |\n\n" + self.HEADER + \
            "| GET | /x/{id} | jwt | owner | - | - | - | - | gone 404 | - | - | - | - |\n"
        self.assertEqual(len(check.parse_markdown(text)), 1)


class CommandLine(unittest.TestCase):
    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)

    def write(self, directory: str, name: str, content: str) -> str:
        path = Path(directory) / name
        path.write_text(content, encoding="utf-8")
        return str(path)

    def test_help(self) -> None:
        result = self.run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)

    def test_clean_file_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "ops.json", json.dumps({"operations": documented_json()}))
            self.assertEqual(self.run_cli(path, "--strict").returncode, 0)

    def test_bare_list_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "ops.json", json.dumps(documented_json()))
            self.assertEqual(self.run_cli(path).returncode, 0)

    def test_errors_exit_one_and_json_output(self) -> None:
        ops = documented_json()
        del op_by_id(ops, "create-invoice")["idempotency"]
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "ops.json", json.dumps(ops))
            result = self.run_cli(path, "--json")
            self.assertEqual(result.returncode, 1)
            data = json.loads(result.stdout)
            self.assertFalse(data["ok"])
            self.assertGreaterEqual(data["errors"], 1)
            self.assertEqual(data["operations"], 3)

    def test_warnings_fail_only_in_strict(self) -> None:
        ops = documented_json()
        op_by_id(ops, "create-invoice")["downstream"][0]["backoff"] = "exponential"
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "ops.json", json.dumps(ops))
            self.assertEqual(self.run_cli(path).returncode, 0)
            self.assertEqual(self.run_cli(path, "--strict").returncode, 1)

    def test_invalid_json_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "ops.json", "{not json")
            result = self.run_cli(path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("invalid JSON", result.stderr)

    def test_empty_operations_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "ops.json", json.dumps({"operations": []}))
            self.assertEqual(self.run_cli(path).returncode, 2)

    def test_missing_file_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.run_cli(str(Path(tmp) / "absent.json")).returncode, 2)

    def test_markdown_detected_by_extension(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "design.md", FORMAT_DOC.read_text(encoding="utf-8"))
            result = self.run_cli(path, "--strict")
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_format_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "design.txt", FORMAT_DOC.read_text(encoding="utf-8"))
            self.assertEqual(self.run_cli(path, "--format", "markdown").returncode, 0)
            self.assertEqual(self.run_cli(path).returncode, 2)

    def test_non_object_operation_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = self.write(tmp, "ops.json", json.dumps(["GET /x"]))
            result = self.run_cli(path)
            self.assertEqual(result.returncode, 1)
            self.assertIn("operation must be an object", result.stdout)


if __name__ == "__main__":
    unittest.main()
