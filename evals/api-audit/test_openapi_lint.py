"""Tests for skills/api-audit/scripts/openapi_lint.py.

Run from the repository root:
    python3 -m unittest discover -s evals/api-audit
Fixtures are built in temporary directories inside each test.
"""
from __future__ import annotations

import contextlib
import copy
import importlib.util
import sys
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "api-audit"
SCRIPT = SKILL / "scripts" / "openapi_lint.py"

_spec = importlib.util.spec_from_file_location("openapi_lint", SCRIPT)
lint = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = lint
assert _spec.loader is not None
_spec.loader.exec_module(lint)


def clean_doc() -> dict:
    """A document that should produce no findings at all."""
    order = {
        "type": "object",
        "required": ["id"],
        "properties": {"id": {"type": "string"}, "total": {"type": "number"}},
    }
    return {
        "openapi": "3.0.3",
        "info": {"title": "Orders", "version": "1.0.0"},
        "security": [{"bearerAuth": []}],
        "components": {
            "securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer"}},
            "schemas": {"Order": order},
        },
        "paths": {
            "/orders": {
                "get": {
                    "operationId": "listOrders",
                    "parameters": [{"name": "limit", "in": "query", "schema": {"type": "integer"}}],
                    "responses": {
                        "200": {"description": "ok", "content": {"application/json": {"schema": {
                            "type": "array", "items": {"$ref": "#/components/schemas/Order"}}}}},
                        "400": {"description": "bad request"},
                        "500": {"description": "server error"},
                    },
                },
                "post": {
                    "operationId": "createOrder",
                    "parameters": [{"name": "Idempotency-Key", "in": "header", "required": False,
                                    "schema": {"type": "string"}}],
                    "requestBody": {"required": True, "content": {"application/json": {
                        "schema": {"$ref": "#/components/schemas/Order"}}}},
                    "responses": {
                        "201": {"description": "created"},
                        "400": {"description": "bad request"},
                        "500": {"description": "server error"},
                    },
                },
            },
            "/orders/{id}": {
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
                "get": {
                    "operationId": "getOrder",
                    "responses": {
                        "200": {"description": "ok", "content": {"application/json": {
                            "schema": {"$ref": "#/components/schemas/Order"}}}},
                        "404": {"description": "not found"},
                        "500": {"description": "server error"},
                    },
                },
            },
        },
    }


def rules_of(findings: list) -> set:
    return {f.rule for f in findings}


def severities_of(findings: list, rule: str) -> set:
    return {f.severity for f in findings if f.rule == rule}


class LintFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="api-audit-lint-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name: str, doc) -> Path:
        path = self.tmp / name
        path.write_text(json.dumps(doc) if not isinstance(doc, str) else doc, encoding="utf-8")
        return path

    def run_main(self, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = lint.main(list(args))
        return code, out.getvalue(), err.getvalue()


class CleanDocumentTests(unittest.TestCase):
    def test_clean_document_has_no_findings(self) -> None:
        self.assertEqual(lint.lint_document(clean_doc()), [])

    def test_clean_document_verdict_is_pass(self) -> None:
        result, code = lint.verdict(lint.lint_document(clean_doc()))
        self.assertEqual((result, code), ("PASS", 0))


class OperationRuleTests(unittest.TestCase):
    def test_missing_operation_id_is_error(self) -> None:
        doc = clean_doc()
        del doc["paths"]["/orders/{id}"]["get"]["operationId"]
        findings = lint.lint_document(doc)
        self.assertEqual(severities_of(findings, "OAL001"), {"error"})

    def test_duplicate_operation_id_is_error(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders/{id}"]["get"]["operationId"] = "listOrders"
        findings = lint.lint_document(doc)
        self.assertEqual(severities_of(findings, "OAL001"), {"error"})

    def test_public_operation_without_security_warns(self) -> None:
        doc = clean_doc()
        del doc["security"]
        findings = lint.lint_document(doc)
        self.assertEqual(severities_of(findings, "OAL002"), {"warning"})

    def test_empty_security_list_on_operation_warns(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["get"]["security"] = []
        findings = lint.lint_document(doc)
        self.assertIn("OAL002", rules_of(findings))

    def test_empty_requirement_allows_anonymous_and_warns(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["get"]["security"] = [{}]
        self.assertIn("OAL002", rules_of(lint.lint_document(doc)))

    def test_undocumented_scheme_is_error(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["get"]["security"] = [{"apiKeyHeader": []}]
        findings = lint.lint_document(doc)
        self.assertEqual(severities_of(findings, "OAL003"), {"error"})

    def test_unused_scheme_is_info(self) -> None:
        doc = clean_doc()
        doc["components"]["securitySchemes"]["unusedScheme"] = {"type": "http", "scheme": "basic"}
        findings = lint.lint_document(doc)
        self.assertEqual(severities_of(findings, "OAL004"), {"info"})


class ResponseRuleTests(unittest.TestCase):
    def test_missing_4xx_warns(self) -> None:
        doc = clean_doc()
        del doc["paths"]["/orders/{id}"]["get"]["responses"]["404"]
        self.assertIn("OAL005", rules_of(lint.lint_document(doc)))

    def test_default_response_does_not_satisfy_4xx(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders/{id}"]["get"]["responses"] = {
            "200": {"description": "ok"}, "default": {"description": "anything"}}
        findings = lint.lint_document(doc)
        self.assertIn("OAL005", rules_of(findings))
        self.assertNotIn("OAL006", rules_of(findings))

    def test_wildcard_4xx_satisfies_rule(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders/{id}"]["get"]["responses"] = {
            "200": {"description": "ok"}, "4XX": {"description": "client error"}, "5XX": {"description": "server"}}
        self.assertNotIn("OAL005", rules_of(lint.lint_document(doc)))

    def test_default_response_satisfies_5xx(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders/{id}"]["get"]["responses"] = {
            "200": {"description": "ok"}, "404": {"description": "nf"}, "default": {"description": "error"}}
        self.assertNotIn("OAL006", rules_of(lint.lint_document(doc)))

    def test_missing_5xx_is_info(self) -> None:
        doc = clean_doc()
        del doc["paths"]["/orders/{id}"]["get"]["responses"]["500"]
        findings = lint.lint_document(doc)
        self.assertEqual(severities_of(findings, "OAL006"), {"info"})

    def test_error_envelope_under_200_warns(self) -> None:
        doc = clean_doc()
        doc["components"]["schemas"]["Envelope"] = {
            "type": "object", "properties": {"success": {"type": "boolean"}, "error": {"type": "string"}}}
        doc["paths"]["/orders/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"] = {
            "$ref": "#/components/schemas/Envelope"}
        self.assertEqual(severities_of(lint.lint_document(doc), "OAL009"), {"warning"})


class PaginationRuleTests(unittest.TestCase):
    def test_list_without_pagination_warns(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["get"]["parameters"] = []
        self.assertEqual(severities_of(lint.lint_document(doc), "OAL007"), {"warning"})

    def test_list_with_cursor_parameter_passes(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["get"]["parameters"] = [{"name": "page_token", "in": "query", "schema": {"type": "string"}}]
        self.assertNotIn("OAL007", rules_of(lint.lint_document(doc)))

    def test_wrapper_object_list_without_pagination_warns(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["get"]["parameters"] = []
        doc["paths"]["/orders"]["get"]["responses"]["200"]["content"]["application/json"]["schema"] = {
            "type": "object", "properties": {"data": {"type": "array", "items": {"type": "string"}}}}
        self.assertIn("OAL007", rules_of(lint.lint_document(doc)))

    def test_single_object_get_is_not_a_list(self) -> None:
        self.assertNotIn("OAL007", rules_of(lint.lint_document(clean_doc())))


class IdempotencyRuleTests(unittest.TestCase):
    def test_post_without_idempotency_key_is_info(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["post"]["parameters"] = []
        self.assertEqual(severities_of(lint.lint_document(doc), "OAL008"), {"info"})

    def test_put_without_idempotency_key_is_not_flagged(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders/{id}"]["put"] = {
            "operationId": "replaceOrder",
            "requestBody": {"content": {"application/json": {"schema": {"type": "object"}}}},
            "responses": {"200": {"description": "ok"}, "400": {"description": "bad"}, "500": {"description": "x"}},
        }
        self.assertNotIn("OAL008", rules_of(lint.lint_document(doc)))


class RequestBodyRuleTests(unittest.TestCase):
    def test_media_type_without_schema_is_error(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["post"]["requestBody"]["content"]["application/json"] = {}
        self.assertEqual(severities_of(lint.lint_document(doc), "OAL010"), {"error"})

    def test_empty_schema_is_info(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["post"]["requestBody"]["content"]["application/json"] = {"schema": {}}
        self.assertEqual(severities_of(lint.lint_document(doc), "OAL010"), {"info"})

    def test_post_without_request_body_is_info(self) -> None:
        doc = clean_doc()
        del doc["paths"]["/orders"]["post"]["requestBody"]
        self.assertEqual(severities_of(lint.lint_document(doc), "OAL011"), {"info"})


class PathCasingTests(unittest.TestCase):
    def test_mixed_casing_warns_on_minority_segment(self) -> None:
        doc = clean_doc()
        for index, path in enumerate(["/order-items", "/order-lines", "/customer-accounts", "/orderItems"]):
            doc["paths"][path] = {"get": copy.deepcopy(doc["paths"]["/orders"]["get"])}
            doc["paths"][path]["get"]["operationId"] = f"listSegment{index}"
        findings = lint.lint_document(doc)
        locations = {f.location for f in findings if f.rule == "OAL012"}
        self.assertEqual(locations, {'paths["/orderItems"]'})

    def test_uppercase_segment_warns_even_without_a_second_style(self) -> None:
        doc = clean_doc()
        doc["paths"]["/Refund_Requests"] = {"get": copy.deepcopy(doc["paths"]["/orders"]["get"])}
        doc["paths"]["/Refund_Requests"]["get"]["operationId"] = "listRefunds"
        locations = {f.location for f in lint.lint_document(doc) if f.rule == "OAL012"}
        self.assertEqual(locations, {'paths["/Refund_Requests"]'})

    def test_consistent_kebab_case_passes(self) -> None:
        doc = clean_doc()
        doc["paths"]["/order-items"] = {"get": copy.deepcopy(doc["paths"]["/orders"]["get"])}
        doc["paths"]["/order-items"]["get"]["operationId"] = "listItems"
        self.assertNotIn("OAL012", rules_of(lint.lint_document(doc)))


class ReferenceRuleTests(unittest.TestCase):
    def test_unresolved_local_ref_is_error(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["post"]["requestBody"]["content"]["application/json"]["schema"] = {
            "$ref": "#/components/schemas/Missing"}
        self.assertEqual(severities_of(lint.lint_document(doc), "OAL013"), {"error"})

    def test_external_ref_is_warning_not_error(self) -> None:
        doc = clean_doc()
        doc["paths"]["/orders"]["post"]["requestBody"]["content"]["application/json"]["schema"] = {
            "$ref": "other.json#/Order"}
        findings = lint.lint_document(doc)
        self.assertEqual(severities_of(findings, "OAL014"), {"warning"})
        self.assertNotIn("OAL013", rules_of(findings))


class CommandLineTests(LintFixture):
    def test_clean_file_exits_zero(self) -> None:
        code, out, _ = self.run_main(str(self.write("ok.json", clean_doc())))
        self.assertEqual(code, 0)
        self.assertIn("Verdict: PASS", out)

    def test_warning_only_exits_one(self) -> None:
        doc = clean_doc()
        del doc["paths"]["/orders/{id}"]["get"]["responses"]["404"]
        code, out, _ = self.run_main(str(self.write("warn.json", doc)))
        self.assertEqual(code, 1)
        self.assertIn("Verdict: CONCERNS", out)

    def test_error_exits_three(self) -> None:
        doc = clean_doc()
        del doc["paths"]["/orders/{id}"]["get"]["operationId"]
        code, out, _ = self.run_main(str(self.write("err.json", doc)))
        self.assertEqual(code, 3)
        self.assertIn("Verdict: FAIL", out)

    def test_yaml_input_is_refused_with_exit_two(self) -> None:
        path = self.write("spec.yaml", "openapi: 3.0.3\n")
        code, _, err = self.run_main(str(path))
        self.assertEqual(code, 2)
        self.assertIn("YAML is not supported", err)

    def test_swagger_two_is_refused_with_exit_two(self) -> None:
        doc = clean_doc()
        doc["openapi"] = "2.0"
        code, _, err = self.run_main(str(self.write("v2.json", doc)))
        self.assertEqual(code, 2)
        self.assertIn("not an OpenAPI 3.x", err)

    def test_invalid_json_exits_two(self) -> None:
        code, _, err = self.run_main(str(self.write("bad.json", "{not json")))
        self.assertEqual(code, 2)
        self.assertIn("not valid JSON", err)

    def test_missing_file_exits_two(self) -> None:
        code, _, _ = self.run_main(str(self.tmp / "absent.json"))
        self.assertEqual(code, 2)

    def test_json_format_is_parseable(self) -> None:
        doc = clean_doc()
        del doc["paths"]["/orders/{id}"]["get"]["operationId"]
        code, out, _ = self.run_main("--format", "json", str(self.write("j.json", doc)))
        report = json.loads(out)
        self.assertEqual(report["verdict"], "FAIL")
        self.assertEqual(code, 3)

    def test_out_writes_report_file(self) -> None:
        target = self.tmp / "report.json"
        code, _, _ = self.run_main("--out", str(target), str(self.write("o.json", clean_doc())))
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["verdict"], "PASS")

    def test_out_refuses_to_overwrite_the_spec(self) -> None:
        spec = self.write("same.json", clean_doc())
        before = spec.read_text(encoding="utf-8")
        code, _, err = self.run_main("--out", str(spec), str(spec))
        self.assertEqual(code, 2)
        self.assertIn("must not be the spec", err)
        self.assertEqual(spec.read_text(encoding="utf-8"), before)

    def test_out_with_missing_parent_directory_exits_two(self) -> None:
        code, _, err = self.run_main("--out", str(self.tmp / "nope" / "r.json"), str(self.write("p.json", clean_doc())))
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)


if __name__ == "__main__":
    unittest.main()
