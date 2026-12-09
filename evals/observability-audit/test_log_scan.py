"""Tests for skills/observability-audit/scripts/log_scan.py.

Positive and negative fixtures are built in temporary directories at run time.
Run from the repository root:
    python3 -m unittest discover -s evals/observability-audit -t evals/observability-audit
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "observability-audit" / "scripts" / "log_scan.py"

_spec = importlib.util.spec_from_file_location("log_scan", SCRIPT)
log_scan = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = log_scan
assert _spec.loader is not None
_spec.loader.exec_module(log_scan)


def write(root: Path, rel: str, body: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = log_scan.main(argv)
    return code, out.getvalue(), err.getvalue()


def rules_of(findings):
    return sorted({f["rule"] for f in findings})


class PositiveFixtures(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def scan(self):
        return log_scan.scan(self.root, [])[0]

    def test_python_logger_with_password_is_sensitive(self) -> None:
        write(self.root, "app/auth.py", 'logger.info("login failed for %s password=%s", user, password)\n')
        findings = self.scan()
        self.assertEqual(rules_of(findings), ["SENSITIVE_IN_LOG"])
        self.assertEqual(findings[0]["line"], 1)

    def test_js_console_log_of_request_headers_is_whole_object_and_unstructured(self) -> None:
        write(self.root, "src/server.js", "console.log('incoming', req.headers);\n")
        findings = self.scan()
        self.assertEqual(rules_of(findings), ["UNSTRUCTURED_PRINT", "WHOLE_OBJECT"])

    def test_java_system_out_with_email_is_flagged(self) -> None:
        write(self.root, "src/main/App.java", 'System.out.println("sending to " + customer.email);\n')
        findings = self.scan()
        self.assertEqual(rules_of(findings), ["SENSITIVE_IN_LOG", "UNSTRUCTURED_PRINT"])

    def test_go_log_printf_with_request_header_is_whole_object(self) -> None:
        write(self.root, "cmd/api.go", 'log.Printf("headers: %v", r.Header)\n')
        self.assertIn("WHOLE_OBJECT", rules_of(self.scan()))

    def test_go_bare_request_argument_is_whole_object(self) -> None:
        write(self.root, "cmd/handler.go", 'log.Println("got", r)\n')
        self.assertIn("WHOLE_OBJECT", rules_of(self.scan()))

    def test_python_print_of_request_body_is_flagged_in_non_test_code(self) -> None:
        write(self.root, "svc/views.py", "print(request.body)\n")
        self.assertEqual(rules_of(self.scan()), ["UNSTRUCTURED_PRINT", "WHOLE_OBJECT"])

    def test_csharp_console_writeline_with_card_number_is_flagged(self) -> None:
        write(self.root, "Billing/Pay.cs", 'Console.WriteLine("card_number " + card_number);\n')
        self.assertIn("SENSITIVE_IN_LOG", rules_of(self.scan()))

    def test_ruby_rails_logger_with_cookie_is_sensitive(self) -> None:
        write(self.root, "app/controllers/x.rb", 'Rails.logger.info("cookie: #{cookies}")\n')
        self.assertIn("SENSITIVE_IN_LOG", rules_of(self.scan()))

    def test_unstructured_print_in_test_file_is_skipped_but_sensitive_is_not(self) -> None:
        write(self.root, "tests/test_auth.py", 'print("password", password)\n')
        write(self.root, "src/auth_test.go", 'fmt.Println("token", token)\n')
        findings = self.scan()
        rules = [f["rule"] for f in findings]
        self.assertNotIn("UNSTRUCTURED_PRINT", rules)
        self.assertIn("SENSITIVE_IN_LOG", rules)

    def test_json_output_shape_and_exit_code_one(self) -> None:
        write(self.root, "a.py", "logger.error(token)\n")
        code, out, _ = run_main(["--json", str(self.root)])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(data["scanned_files"], 1)
        self.assertEqual(data["findings"][0]["rule"], "SENSITIVE_IN_LOG")
        self.assertEqual(set(data["findings"][0]), {"path", "line", "rule", "reason", "snippet"})


class NegativeFixtures(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_structured_log_with_ids_only_is_clean(self) -> None:
        write(self.root, "app/orders.py", 'logger.info("order placed", extra={"order_id": oid, "trace_id": tid})\n')
        findings, scanned = log_scan.scan(self.root, [])
        self.assertEqual(findings, [])
        self.assertEqual(scanned, 1)

    def test_sensitive_words_inside_a_plain_message_are_not_identifiers(self) -> None:
        write(self.root, "app/a.py", 'logger.info("password reset email sent to the user")\n')
        write(self.root, "app/b.js", 'logger.info("tokenizer ready", { tokenizerName })\n')
        self.assertEqual(log_scan.scan(self.root, [])[0], [])

    def test_identifier_parts_and_interpolations_still_count(self) -> None:
        cases = {
            "a.py": ('logger.info(f"user {user.email} signed in")\n', "email"),
            "b.js": ("logger.info(`auth ${authToken}`)\n", "token"),
            "c.js": ("logger.warn('key', process.env.API_KEY)\n", "api_key"),
            "d.rb": ('logger.info("card #{credit_card_number}")\n', "credit_card"),
            "e.py": ('logger.debug("pw %s", user_passwords)\n', "password"),
        }
        for name, (body, expected) in cases.items():
            write(self.root, f"app/{name}", body)
        findings = [f for f in log_scan.scan(self.root, [])[0] if f["rule"] == "SENSITIVE_IN_LOG"]
        by_file = {f["path"].split("/")[-1]: f["reason"] for f in findings}
        for name, (_, expected) in cases.items():
            with self.subTest(name=name):
                self.assertIn(name, by_file)
                self.assertIn(expected, by_file[name])

    def test_print_in_test_directory_is_clean(self) -> None:
        write(self.root, "__tests__/app.test.js", "console.log('debug', result);\n")
        write(self.root, "test/helpers.rb", 'puts "debug"\n')
        self.assertEqual(log_scan.scan(self.root, [])[0], [])

    def test_excluded_and_generated_dirs_are_not_scanned(self) -> None:
        write(self.root, "node_modules/lib/index.js", "console.log(password);\n")
        write(self.root, "vendor/x.go", 'log.Println(r.Header)\n')
        write(self.root, "dist/bundle.js", "console.log(token);\n")
        write(self.root, "fixtures/bad.py", "print(password)\n")
        findings, scanned = log_scan.scan(self.root, ["fixtures/*"])
        self.assertEqual(findings, [])
        self.assertEqual(scanned, 0)

    def test_unsupported_extension_is_ignored(self) -> None:
        write(self.root, "notes.md", "logger.info(password)\n")
        self.assertEqual(log_scan.scan(self.root, [])[0], [])

    def test_comment_line_is_ignored(self) -> None:
        write(self.root, "a.py", "# logger.info(password)\n")
        self.assertEqual(log_scan.scan(self.root, [])[0], [])

    def test_non_logging_call_mentioning_password_is_clean(self) -> None:
        write(self.root, "a.py", "hash_password(password)\n")
        self.assertEqual(log_scan.scan(self.root, [])[0], [])

    def test_missing_path_exits_two(self) -> None:
        code, _, err = run_main([str(self.root / "missing")])
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)

    def test_clean_tree_exits_zero(self) -> None:
        write(self.root, "a.py", 'logger.info("ok")\n')
        code, out, _ = run_main([str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("0 finding(s)", out)


class MaskingAndCli(unittest.TestCase):
    def test_secret_literal_is_never_printed(self) -> None:
        secret = "AKIA" + "ABCDEFGHIJKLMNOP"  # split so the file itself holds no key-shaped literal
        line = f'logger.info("key %s", "{secret}") and password = "hunter2hunter2"'
        snippet = log_scan.snippet_of(line)
        self.assertNotIn(secret, snippet)
        self.assertNotIn("hunter2hunter2", snippet)
        self.assertIn("***MASKED***", snippet)

    def test_snippet_is_truncated_to_160_characters(self) -> None:
        line = 'logger.info("' + "x" * 400 + '")'
        self.assertLessEqual(len(log_scan.snippet_of(line)), 160)

    def test_help_exits_zero(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--exclude", result.stdout)

    def test_bad_flag_exits_two(self) -> None:
        result = subprocess.run([sys.executable, str(SCRIPT), "--no-such-flag"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
