"""Tests for skills/security-review/scripts/sink_scan.py.

Run from the repository root:
    python3 -m unittest discover -s evals/security-review -t evals/security-review

Fixtures are written into temporary directories at test time. Secret-shaped values
are assembled from pieces so that no secret-shaped literal sits in this file.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "security-review"
SCRIPT = SKILL / "scripts" / "sink_scan.py"

_spec = importlib.util.spec_from_file_location("sink_scan", SCRIPT)
sink_scan = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sink_scan
assert _spec.loader is not None
_spec.loader.exec_module(sink_scan)

# Assembled at import time so the literal does not appear in this file.
FAKE_AWS_KEY = "AKIA" + "IOSFODNN7EXAMPLE"          # the documented AWS example ID shape
FAKE_PRIVATE_HEADER = "-----BEGIN " + "RSA PRIVATE KEY-----"
FAKE_SECRET_VALUE = "hunter2" + "hunter2"           # value that must never be printed


def make_tree(files: dict) -> Path:
    root = Path(tempfile.mkdtemp(prefix="sink-scan-test-"))
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    return root


def run_main(argv: list) -> tuple:
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = sink_scan.main(argv)
    return code, out.getvalue(), err.getvalue()


def rules_for(leads: list) -> set:
    return {lead.rule for lead in leads}


class SinkScanBase(unittest.TestCase):
    def setUp(self) -> None:
        self.dirs: list = []

    def tearDown(self) -> None:
        for d in self.dirs:
            shutil.rmtree(d, ignore_errors=True)

    def tree(self, files: dict) -> Path:
        root = make_tree(files)
        self.dirs.append(root)
        return root

    def leads_for(self, files: dict) -> list:
        root = self.tree(files)
        leads, _scanned, _skipped = sink_scan.scan_target(root)
        return leads


class PositiveFixtures(SinkScanBase):
    def test_python_shell_true_and_string_sql(self) -> None:
        leads = self.leads_for({
            "app/run.py": 'import subprocess\nsubprocess.run(cmd, shell=True)\n',
            "app/db.py": 'cur.execute("SELECT * FROM t WHERE id = " + uid)\n',
        })
        self.assertIn("PY-CMD-SHELL-TRUE", rules_for(leads))
        self.assertIn("PY-SQL-STRING-BUILD", rules_for(leads))

    def test_python_native_deserialisation_and_unsafe_yaml(self) -> None:
        leads = self.leads_for({
            "app/load.py": "import pickle\nobj = pickle.loads(body)\nconf = yaml.load(text)\n",
        })
        self.assertIn("PY-DESER-NATIVE", rules_for(leads))
        self.assertIn("PY-DESER-YAML-LOAD", rules_for(leads))

    def test_javascript_html_sink_and_template_sql(self) -> None:
        leads = self.leads_for({
            "web/view.js": "el.innerHTML = userComment;\ndb.query(`SELECT * FROM t WHERE n = ${name}`);\n",
        })
        self.assertIn("JS-XSS-HTML-SINK", rules_for(leads))
        self.assertIn("JS-SQL-BUILD", rules_for(leads))

    def test_java_object_stream_and_concatenated_sql(self) -> None:
        leads = self.leads_for({
            "src/Main.java": (
                "ObjectInputStream in = new ObjectInputStream(sock.getInputStream());\n"
                'stmt.executeQuery("SELECT * FROM t WHERE a = \'" + a + "\'");\n'
            ),
        })
        self.assertIn("JAVA-DESER-OBJECT-STREAM", rules_for(leads))
        self.assertIn("JAVA-SQL-CONCAT", rules_for(leads))

    def test_go_shell_and_insecure_tls(self) -> None:
        leads = self.leads_for({
            "cmd/main.go": (
                'exec.Command("sh", "-c", script)\n'
                "tls.Config{InsecureSkipVerify: true}\n"
            ),
        })
        self.assertIn("GO-CMD-SHELL", rules_for(leads))
        self.assertIn("GO-TLS-VERIFY-OFF", rules_for(leads))

    def test_php_eval_and_request_include(self) -> None:
        leads = self.leads_for({
            "public/index.php": "<?php eval($code); include $_GET['page'];\n",
        })
        self.assertIn("PHP-EXEC-CALL", rules_for(leads))
        self.assertIn("PHP-PATH-INCLUDE-REQUEST", rules_for(leads))

    def test_private_key_block_is_a_secret_lead(self) -> None:
        leads = self.leads_for({"config/keys.txt": FAKE_PRIVATE_HEADER + "\nMIIE...\n"})
        self.assertIn("SECRET-PRIVATE-KEY", rules_for(leads))

    def test_aws_key_shape_in_env_file_is_a_secret_lead(self) -> None:
        leads = self.leads_for({".env": "AWS_ACCESS_KEY_ID=" + FAKE_AWS_KEY + "\n"})
        self.assertIn("SECRET-AWS-KEY-ID", rules_for(leads))

    def test_credential_assignment_is_a_secret_lead(self) -> None:
        leads = self.leads_for({"settings.py": 'db_password = "' + FAKE_SECRET_VALUE + '"\n'})
        self.assertIn("SECRET-ASSIGNMENT", rules_for(leads))

    def test_leads_record_path_line_and_strength(self) -> None:
        leads = self.leads_for({"web/view.js": "\n\nel.innerHTML = x;\n"})
        match = [lead for lead in leads if lead.rule == "JS-XSS-HTML-SINK"]
        self.assertEqual(len(match), 1)
        self.assertEqual(match[0].path, "web/view.js")
        self.assertEqual(match[0].line, 3)
        self.assertEqual(match[0].strength, "medium")


class NegativeFixtures(SinkScanBase):
    def test_parameterised_query_is_not_a_lead(self) -> None:
        leads = self.leads_for({"app/db.py": 'cur.execute("SELECT * FROM t WHERE id = %s", (uid,))\n'})
        self.assertNotIn("PY-SQL-STRING-BUILD", rules_for(leads))

    def test_safe_yaml_loader_is_not_a_lead(self) -> None:
        leads = self.leads_for({"app/conf.py": "conf = yaml.load(text, Loader=yaml.SafeLoader)\n"})
        self.assertNotIn("PY-DESER-YAML-LOAD", rules_for(leads))

    def test_text_content_is_not_an_html_sink(self) -> None:
        leads = self.leads_for({"web/view.js": "el.textContent = userComment;\n"})
        self.assertNotIn("JS-XSS-HTML-SINK", rules_for(leads))

    def test_commented_out_sink_is_ignored(self) -> None:
        leads = self.leads_for({"app/old.py": "# subprocess.run(cmd, shell=True)\n"})
        self.assertNotIn("PY-CMD-SHELL-TRUE", rules_for(leads))

    def test_regex_exec_is_not_a_js_command_sink(self) -> None:
        leads = self.leads_for({"web/match.js": "const m = pattern.exec(text);\n"})
        self.assertNotIn("JS-CMD-EXEC", rules_for(leads))

    def test_placeholder_secret_is_not_a_lead(self) -> None:
        leads = self.leads_for({"settings.py": 'api_key = "<your-api-key-here>"\n'})
        self.assertNotIn("SECRET-ASSIGNMENT", rules_for(leads))

    def test_secret_read_from_environment_is_not_a_lead(self) -> None:
        leads = self.leads_for({"settings.py": 'api_key = os.environ["API_KEY"]\n'})
        self.assertNotIn("SECRET-ASSIGNMENT", rules_for(leads))

    def test_clean_file_has_no_leads(self) -> None:
        leads = self.leads_for({"app/main.py": "def add(a, b):\n    return a + b\n"})
        self.assertEqual(leads, [])


class ScanBehaviour(SinkScanBase):
    def test_skipped_directories_are_not_scanned(self) -> None:
        leads = self.leads_for({
            "node_modules/pkg/index.js": "el.innerHTML = x;\n",
            "vendor/lib.php": "<?php eval($x);\n",
            "src/ok.js": "const a = 1;\n",
        })
        self.assertEqual(leads, [])

    def test_symlinks_are_not_followed(self) -> None:
        root = self.tree({"src/real.py": "x = 1\n", "outside/secret.py": "eval(data)\n"})
        link = root / "src" / "link.py"
        try:
            link.symlink_to(root / "outside" / "secret.py")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not supported on this platform")
        leads, _scanned, _skipped = sink_scan.scan_target(root / "src")
        self.assertEqual(leads, [])

    def test_binary_file_is_skipped(self) -> None:
        root = self.tree({})
        (root / "blob.py").write_bytes(b"eval(x)\x00\x01")
        leads, scanned, _ = sink_scan.scan_target(root)
        self.assertEqual(leads, [])
        self.assertEqual(scanned, 0)

    def test_comment_prefix_rules_are_per_language(self) -> None:
        leads = self.leads_for({"app/x.go": "// exec.Command(\"sh\", \"-c\", s)\n"})
        self.assertEqual(leads, [])

    def test_secret_values_never_reach_output_or_json(self) -> None:
        root = self.tree({
            "settings.py": 'db_password = "' + FAKE_SECRET_VALUE + '"\n',
            ".env": "AWS_ACCESS_KEY_ID=" + FAKE_AWS_KEY + "\n",
        })
        out_file = root.parent / (root.name + "-report.json")
        self.dirs.append(out_file)
        code, stdout, _err = run_main([str(root), "--out", str(out_file)])
        self.assertEqual(code, 1)
        report_text = out_file.read_text(encoding="utf-8")
        for blob in (stdout, report_text):
            self.assertNotIn(FAKE_SECRET_VALUE, blob)
            self.assertNotIn(FAKE_AWS_KEY, blob)
            self.assertNotIn("hunter2", blob)

    def test_out_is_the_only_file_written(self) -> None:
        root = self.tree({"app/x.py": "eval(data)\n"})
        before = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
        out_file = root.parent / (root.name + "-out.json")
        self.dirs.append(out_file)
        run_main([str(root), "--out", str(out_file)])
        after = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
        self.assertEqual(before, after)
        self.assertTrue(out_file.exists())

    def test_json_report_has_expected_fields(self) -> None:
        root = self.tree({"app/x.py": "eval(data)\n"})
        out_file = root.parent / (root.name + "-fields.json")
        self.dirs.append(out_file)
        run_main([str(root), "--out", str(out_file)])
        report = json.loads(out_file.read_text(encoding="utf-8"))
        self.assertEqual(report["scanner"], "sink_scan.py")
        self.assertEqual(report["files_scanned"], 1)
        lead = report["leads"][0]
        for key in ("path", "line", "rule", "category", "sink_strength", "reason"):
            self.assertIn(key, lead)
        self.assertEqual(lead["path"], "app/x.py")


class ExitCodesAndCli(SinkScanBase):
    def test_help_exits_zero(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--out", proc.stdout)

    def test_clean_tree_exits_zero(self) -> None:
        root = self.tree({"app/main.py": "print('hi')\n"})
        code, _out, _err = run_main([str(root)])
        self.assertEqual(code, 0)

    def test_tree_with_leads_exits_one(self) -> None:
        root = self.tree({"app/x.py": "eval(data)\n"})
        code, out, _err = run_main([str(root)])
        self.assertEqual(code, 1)
        self.assertIn("PY-EVAL-EXEC", out)

    def test_missing_target_exits_two(self) -> None:
        code, _out, err = run_main(["/nonexistent-dir-for-sink-scan-test"])
        self.assertEqual(code, 2)
        self.assertIn("not a directory", err)

    def test_out_pointing_at_directory_exits_two(self) -> None:
        root = self.tree({"app/x.py": "x = 1\n"})
        code, _out, err = run_main([str(root), "--out", str(root)])
        self.assertEqual(code, 2)
        self.assertIn("--out is a directory", err)

    def test_unwritable_out_exits_two(self) -> None:
        root = self.tree({"app/x.py": "x = 1\n"})
        code, _out, err = run_main([str(root), "--out", str(root / "missing-dir" / "r.json")])
        self.assertEqual(code, 2)
        self.assertIn("cannot write", err)


if __name__ == "__main__":
    unittest.main()
