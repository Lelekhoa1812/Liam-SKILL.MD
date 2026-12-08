"""Tests for skills/api-audit/scripts/spec_diff.py.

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
SCRIPT = SKILL / "scripts" / "spec_diff.py"

_spec = importlib.util.spec_from_file_location("spec_diff", SCRIPT)
spec_diff = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = spec_diff
assert _spec.loader is not None
_spec.loader.exec_module(spec_diff)


def base_doc() -> dict:
    """A baseline contract used as the old side of every comparison."""
    return {
        "openapi": "3.0.3",
        "info": {"title": "Orders", "version": "1.0.0"},
        "security": [{"bearerAuth": []}],
        "components": {
            "securitySchemes": {"bearerAuth": {"type": "http", "scheme": "bearer"}},
            "schemas": {
                "Order": {
                    "type": "object",
                    "required": ["id"],
                    "properties": {
                        "id": {"type": "string"},
                        "status": {"type": "string", "enum": ["open", "closed"]},
                        "total": {"type": "number"},
                    },
                },
                "NewOrder": {
                    "type": "object",
                    "properties": {
                        "status": {"type": "string", "enum": ["open", "closed", "pending"]},
                        "note": {"type": "string"},
                    },
                },
            },
        },
        "paths": {
            "/orders": {
                "get": {
                    "operationId": "listOrders",
                    "parameters": [{"name": "limit", "in": "query", "schema": {"type": "integer"}}],
                    "responses": {"200": {"description": "ok", "content": {"application/json": {
                        "schema": {"type": "array", "items": {"$ref": "#/components/schemas/Order"}}}}}},
                },
                "post": {
                    "operationId": "createOrder",
                    "requestBody": {"required": True, "content": {"application/json": {
                        "schema": {"$ref": "#/components/schemas/NewOrder"}}}},
                    "responses": {"201": {"description": "created", "content": {"application/json": {
                        "schema": {"$ref": "#/components/schemas/Order"}}}}},
                },
            },
            "/orders/{id}": {
                "get": {
                    "operationId": "getOrder",
                    "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string"}}],
                    "responses": {"200": {"description": "ok", "content": {"application/json": {
                        "schema": {"$ref": "#/components/schemas/Order"}}}},
                             "404": {"description": "not found"}},
                },
            },
        },
    }


def rules(findings: list) -> set:
    return {f.rule for f in findings}


def categories(findings: list, rule: str) -> set:
    return {f.category for f in findings if f.rule == rule}


def diff(old: dict, new: dict) -> list:
    return spec_diff.diff_documents(old, new)


class DiffRuleTests(unittest.TestCase):
    def test_identical_documents_have_no_findings(self) -> None:
        self.assertEqual(diff(base_doc(), base_doc()), [])

    def test_removed_path_is_breaking(self) -> None:
        new = base_doc()
        del new["paths"]["/orders/{id}"]
        self.assertEqual(categories(diff(base_doc(), new), "removed-path"), {"breaking"})

    def test_removed_operation_is_breaking(self) -> None:
        new = base_doc()
        del new["paths"]["/orders"]["post"]
        self.assertEqual(categories(diff(base_doc(), new), "removed-operation"), {"breaking"})

    def test_added_path_is_info_only(self) -> None:
        new = base_doc()
        new["paths"]["/refunds"] = {"get": {"operationId": "listRefunds", "responses": {"200": {"description": "ok"}}}}
        findings = diff(base_doc(), new)
        self.assertEqual(categories(findings, "path-added"), {"info"})
        self.assertFalse(any(f.category == "breaking" for f in findings))

    def test_new_required_query_param_is_breaking(self) -> None:
        new = base_doc()
        new["paths"]["/orders"]["get"]["parameters"].append(
            {"name": "region", "in": "query", "required": True, "schema": {"type": "string"}})
        self.assertEqual(categories(diff(base_doc(), new), "new-required-param"), {"breaking"})

    def test_new_optional_param_is_not_breaking(self) -> None:
        new = base_doc()
        new["paths"]["/orders"]["get"]["parameters"].append(
            {"name": "region", "in": "query", "required": False, "schema": {"type": "string"}})
        self.assertNotIn("new-required-param", rules(diff(base_doc(), new)))

    def test_param_becoming_required_is_breaking(self) -> None:
        new = base_doc()
        new["paths"]["/orders"]["get"]["parameters"][0]["required"] = True
        self.assertEqual(categories(diff(base_doc(), new), "param-now-required"), {"breaking"})

    def test_removed_param_is_dangerous_not_breaking(self) -> None:
        new = base_doc()
        new["paths"]["/orders"]["get"]["parameters"] = []
        findings = diff(base_doc(), new)
        self.assertEqual(categories(findings, "removed-param"), {"dangerous"})

    def test_removed_response_field_is_breaking(self) -> None:
        new = base_doc()
        del new["components"]["schemas"]["Order"]["properties"]["total"]
        findings = diff(base_doc(), new)
        self.assertEqual(categories(findings, "response-field-removed"), {"breaking"})

    def test_removed_field_inside_allof_is_detected(self) -> None:
        old = base_doc()
        old["components"]["schemas"]["Wrapped"] = {"allOf": [
            {"$ref": "#/components/schemas/Order"}, {"type": "object", "properties": {"extra": {"type": "string"}}}]}
        old["paths"]["/orders/{id}"]["get"]["responses"]["200"]["content"]["application/json"]["schema"] = {
            "$ref": "#/components/schemas/Wrapped"}
        new = copy.deepcopy(old)
        del new["components"]["schemas"]["Order"]["properties"]["total"]
        new_wrapped = new["components"]["schemas"]["Wrapped"]
        new_wrapped["allOf"][1]["properties"].pop("extra")
        findings = diff(old, new)
        self.assertIn('response-field-removed', rules(findings))

    def test_field_removed_through_ref_is_detected(self) -> None:
        new = base_doc()
        del new["components"]["schemas"]["Order"]["properties"]["id"]
        findings = diff(base_doc(), new)
        self.assertIn("response-field-removed", rules(findings))

    def test_new_required_request_field_is_breaking(self) -> None:
        new = base_doc()
        new["components"]["schemas"]["NewOrder"]["required"] = ["note"]
        findings = diff(base_doc(), new)
        self.assertEqual(categories(findings, "required-field-added"), {"breaking"})

    def test_new_optional_request_field_is_not_breaking(self) -> None:
        new = base_doc()
        new["components"]["schemas"]["NewOrder"]["properties"]["channel"] = {"type": "string"}
        self.assertNotIn("required-field-added", rules(diff(base_doc(), new)))

    def test_request_body_becoming_required_is_breaking(self) -> None:
        old = base_doc()
        old["paths"]["/orders"]["post"]["requestBody"]["required"] = False
        new = copy.deepcopy(base_doc())
        new["paths"]["/orders"]["post"]["requestBody"]["required"] = True
        self.assertIn("request-body-now-required", rules(diff(old, new)))

    def test_narrowed_request_enum_is_breaking(self) -> None:
        new = base_doc()
        new["components"]["schemas"]["NewOrder"]["properties"]["status"]["enum"] = ["open"]
        findings = diff(base_doc(), new)
        self.assertEqual(categories(findings, "enum-narrowed"), {"breaking"})

    def test_widened_request_enum_is_not_breaking(self) -> None:
        new = base_doc()
        new["components"]["schemas"]["NewOrder"]["properties"]["status"]["enum"] = ["open", "closed", "pending", "draft"]
        self.assertNotIn("enum-narrowed", rules(diff(base_doc(), new)))

    def test_added_response_enum_value_is_dangerous(self) -> None:
        new = base_doc()
        new["components"]["schemas"]["Order"]["properties"]["status"]["enum"] = ["open", "closed", "archived"]
        findings = diff(base_doc(), new)
        self.assertEqual(categories(findings, "enum-value-added"), {"dangerous"})
        self.assertNotIn("enum-value-removed", rules(findings))

    def test_removed_response_enum_value_is_breaking(self) -> None:
        new = base_doc()
        new["components"]["schemas"]["Order"]["properties"]["status"]["enum"] = ["open"]
        self.assertEqual(categories(diff(base_doc(), new), "enum-value-removed"), {"breaking"})

    def test_type_change_is_breaking(self) -> None:
        new = base_doc()
        new["components"]["schemas"]["Order"]["properties"]["total"]["type"] = "string"
        self.assertEqual(categories(diff(base_doc(), new), "type-changed"), {"breaking"})

    def test_removed_success_response_is_breaking(self) -> None:
        new = base_doc()
        del new["paths"]["/orders"]["post"]["responses"]["201"]
        new["paths"]["/orders"]["post"]["responses"]["200"] = {"description": "ok"}
        self.assertEqual(categories(diff(base_doc(), new), "removed-success-response"), {"breaking"})

    def test_removed_error_response_is_dangerous(self) -> None:
        new = base_doc()
        del new["paths"]["/orders/{id}"]["get"]["responses"]["404"]
        self.assertEqual(categories(diff(base_doc(), new), "removed-error-response"), {"dangerous"})

    def test_public_operation_becoming_authenticated_is_breaking(self) -> None:
        old = base_doc()
        old["paths"]["/orders/{id}"]["get"]["security"] = []
        new = copy.deepcopy(old)
        new["paths"]["/orders/{id}"]["get"]["security"] = [{"bearerAuth": []}]
        self.assertEqual(categories(diff(old, new), "auth-now-required"), {"breaking"})

    def test_auth_removed_is_dangerous(self) -> None:
        new = base_doc()
        new["paths"]["/orders/{id}"]["get"]["security"] = []
        self.assertEqual(categories(diff(base_doc(), new), "auth-removed"), {"dangerous"})

    def test_removed_request_media_type_is_breaking(self) -> None:
        old = base_doc()
        old["paths"]["/orders"]["post"]["requestBody"]["content"]["application/xml"] = {
            "schema": {"$ref": "#/components/schemas/NewOrder"}}
        findings = diff(old, base_doc())
        self.assertEqual(categories(findings, "request-media-type-removed"), {"breaking"})


class CommandLineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="api-audit-diff-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name: str, doc) -> Path:
        path = self.tmp / name
        path.write_text(json.dumps(doc) if not isinstance(doc, str) else doc, encoding="utf-8")
        return path

    def run_main(self, *args: str):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = spec_diff.main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_no_breaking_changes_exit_zero(self) -> None:
        old = self.write("old.json", base_doc())
        code, out, _ = self.run_main(str(old), str(old))
        self.assertEqual(code, 0)
        self.assertIn("0 breaking", out)

    def test_breaking_change_exits_one(self) -> None:
        new_doc = base_doc()
        del new_doc["paths"]["/orders/{id}"]
        code, out, _ = self.run_main(str(self.write("o.json", base_doc())), str(self.write("n.json", new_doc)))
        self.assertEqual(code, 1)
        self.assertIn("[breaking] removed-path", out)

    def test_dangerous_only_exits_zero_by_default(self) -> None:
        new_doc = base_doc()
        new_doc["paths"]["/orders"]["get"]["parameters"] = []
        code, _, _ = self.run_main(str(self.write("o.json", base_doc())), str(self.write("n.json", new_doc)))
        self.assertEqual(code, 0)

    def test_fail_on_dangerous_exits_one(self) -> None:
        new_doc = base_doc()
        new_doc["paths"]["/orders"]["get"]["parameters"] = []
        code, _, _ = self.run_main("--fail-on", "dangerous",
                                   str(self.write("o.json", base_doc())), str(self.write("n.json", new_doc)))
        self.assertEqual(code, 1)

    def test_json_format_and_out_file(self) -> None:
        new_doc = base_doc()
        del new_doc["paths"]["/orders/{id}"]
        target = self.tmp / "report.json"
        code, out, _ = self.run_main("--format", "json", "--out", str(target),
                                     str(self.write("o.json", base_doc())), str(self.write("n.json", new_doc)))
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["findings"][0]["rule"], "removed-path")
        self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["findings"][0]["rule"], "removed-path")

    def test_out_refuses_an_input_file(self) -> None:
        old = self.write("old.json", base_doc())
        code, _, err = self.run_main("--out", str(old), str(old), str(old))
        self.assertEqual(code, 2)
        self.assertIn("must not be one of the input files", err)

    def test_yaml_input_exits_two(self) -> None:
        code, _, err = self.run_main(str(self.write("a.yaml", "openapi: 3.0.3\n")), str(self.write("b.json", base_doc())))
        self.assertEqual(code, 2)
        self.assertIn("YAML is not supported", err)

    def test_non_openapi_three_exits_two(self) -> None:
        doc = base_doc()
        doc["openapi"] = "2.0"
        code, _, err = self.run_main(str(self.write("a.json", doc)), str(self.write("b.json", base_doc())))
        self.assertEqual(code, 2)
        self.assertIn("not an OpenAPI 3.x", err)

    def test_missing_input_exits_two(self) -> None:
        code, _, _ = self.run_main(str(self.tmp / "gone.json"), str(self.tmp / "gone2.json"))
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
