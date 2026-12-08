"""Tests for skills/iac-audit/scripts/tf_scan.py.

Run from the repository root:
    python3 -m unittest discover -s evals/iac-audit

Fixtures are written into temporary directories at test time. Secret-shaped values
are assembled at runtime so that no secret-shaped literal sits in this file.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "iac-audit" / "scripts" / "tf_scan.py"

FAKE_KEY = "AKIA" + "Q" * 16                       # shaped like an AWS access key id
FAKE_PASSWORD = "hunter2" + "-canary-value"        # secret-named literal
PRIVATE_KEY_MARKER = "-----BEGIN " + "RSA PRIVATE KEY-----"

CLEAN_MAIN = """
terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
  backend "s3" {
    bucket         = "state-bucket"
    key            = "app.tfstate"
    dynamodb_table = "locks"
    encrypt        = true
  }
}

provider "aws" {
  region = "ap-southeast-2"
  default_tags {
    tags = { Owner = "platform" }
  }
}

resource "aws_s3_bucket" "logs" {
  bucket = "app-logs"
  tags   = { Service = "app" }
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_security_group" "web" {
  name = "web"
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = { Service = "app" }
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "5.1.0"
}

module "local" {
  source = "./modules/local"
}
"""


def write_tree(root: Path, files: dict) -> None:
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def run_tool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


class ScanFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="iac-audit-test-"))
        (self.tmp / ".terraform.lock.hcl").write_text("# lock\n", encoding="utf-8")

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def scan(self, files: dict, *extra: str) -> dict:
        write_tree(self.tmp, files)
        result = run_tool(str(self.tmp), "--format", "json", "--fail-on", "low", *extra)
        self.assertIn(result.returncode, (0, 1), result.stderr)
        return json.loads(result.stdout)

    def rules(self, report: dict) -> list:
        return [f["rule"] for f in report["findings"]]

    def find(self, report: dict, rule: str) -> list:
        return [f for f in report["findings"] if f["rule"] == rule]


class IamRuleTests(ScanFixture):
    def test_wildcard_action_in_hcl_is_critical(self) -> None:
        report = self.scan({"iam.tf": 'data "aws_iam_policy_document" "x" {\n  statement {\n    actions   = ["*"]\n    resources = ["arn:aws:s3:::b/*"]\n  }\n}\n'})
        hits = self.find(report, "iam-wildcard-action")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["severity"], "critical")
        self.assertEqual(hits[0]["line"], 3)

    def test_wildcard_action_in_json_policy_inside_jsonencode(self) -> None:
        body = 'resource "aws_iam_policy" "p" {\n  policy = jsonencode({\n    Statement = [{ Effect = "Allow", Action = "*", Resource = "arn:x" }]\n  })\n}\n'
        report = self.scan({"p.tf": body})
        self.assertEqual(len(self.find(report, "iam-wildcard-action")), 1)
        self.assertEqual(self.find(report, "iam-wildcard-resource"), [])

    def test_service_wildcard_is_high(self) -> None:
        report = self.scan({"p.tf": 'resource "aws_iam_policy" "p" {\n  policy = jsonencode({ Action = "s3:*", Resource = "arn:x" })\n}\n'})
        hits = self.find(report, "iam-service-wildcard-action")
        self.assertEqual([h["severity"] for h in hits], ["high"])

    def test_resource_wildcard_is_high(self) -> None:
        report = self.scan({"p.tf": 'data "aws_iam_policy_document" "x" {\n  statement {\n    actions   = ["s3:GetObject"]\n    resources = ["*"]\n  }\n}\n'})
        self.assertEqual([f["severity"] for f in self.find(report, "iam-wildcard-resource")], ["high"])

    def test_principal_wildcard_is_high(self) -> None:
        report = self.scan({"p.tf": 'data "aws_iam_policy_document" "x" {\n  statement {\n    principals {\n      type        = "AWS"\n      identifiers = ["*"]\n    }\n  }\n}\n'})
        self.assertEqual(len(self.find(report, "principal-wildcard")), 1)

    def test_specific_actions_are_clean(self) -> None:
        report = self.scan({"p.tf": 'data "aws_iam_policy_document" "x" {\n  statement {\n    actions   = ["s3:GetObject"]\n    resources = ["arn:aws:s3:::b/*"]\n  }\n}\n'})
        self.assertFalse([r for r in self.rules(report) if r.startswith("iam-")])


class NetworkRuleTests(ScanFixture):
    def sg(self, from_port: int, to_port: int, protocol: str = '"tcp"', cidr: str = '["0.0.0.0/0"]') -> dict:
        return {"sg.tf": 'resource "aws_security_group" "s" {\n  tags = { a = "b" }\n  ingress {\n    from_port   = %d\n    to_port     = %d\n    protocol    = %s\n    cidr_blocks = %s\n  }\n}\n'
                % (from_port, to_port, protocol, cidr)}

    def test_ssh_open_to_world_is_high(self) -> None:
        hits = self.find(self.scan(self.sg(22, 22)), "public-ingress-admin-port")
        self.assertEqual([h["severity"] for h in hits], ["high"])

    def test_postgres_open_to_world_is_critical(self) -> None:
        hits = self.find(self.scan(self.sg(5432, 5432)), "public-ingress-data-port")
        self.assertEqual([h["severity"] for h in hits], ["critical"])

    def test_https_open_to_world_is_clean(self) -> None:
        report = self.scan(self.sg(443, 443))
        self.assertFalse([r for r in self.rules(report) if r.startswith("public-ingress")])

    def test_all_protocols_open_to_world_is_critical(self) -> None:
        hits = self.find(self.scan(self.sg(0, 0, protocol='"-1"')), "public-ingress-all-ports")
        self.assertEqual([h["severity"] for h in hits], ["critical"])

    def test_ipv6_world_range_is_checked(self) -> None:
        hits = self.find(self.scan(self.sg(3389, 3389, cidr='["::/0"]')), "public-ingress-admin-port")
        self.assertEqual(len(hits), 1)

    def test_private_range_is_not_flagged(self) -> None:
        report = self.scan(self.sg(22, 22, cidr='["10.0.0.0/16"]'))
        self.assertFalse([r for r in self.rules(report) if r.startswith("public-ingress")])

    def test_security_group_rule_resource_is_checked(self) -> None:
        body = ('resource "aws_security_group_rule" "r" {\n  type              = "ingress"\n  from_port         = 6379\n'
                '  to_port           = 6379\n  protocol          = "tcp"\n  cidr_blocks       = ["0.0.0.0/0"]\n  security_group_id = "sg-1"\n}\n')
        hits = self.find(self.scan({"r.tf": body}), "public-ingress-data-port")
        self.assertEqual(len(hits), 1)


class ResourceRuleTests(ScanFixture):
    def test_public_acl_is_critical(self) -> None:
        report = self.scan({"b.tf": 'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n  acl    = "public-read"\n  tags = {}\n}\n'})
        self.assertEqual([f["severity"] for f in self.find(report, "public-acl")], ["critical"])

    def test_public_access_block_turned_off_is_high(self) -> None:
        report = self.scan({"b.tf": 'resource "aws_s3_bucket_public_access_block" "b" {\n  block_public_acls = false\n  tags = {}\n}\n'})
        self.assertEqual(len(self.find(report, "public-access-block-disabled")), 1)

    def test_encryption_false_is_high(self) -> None:
        report = self.scan({"db.tf": 'resource "aws_ebs_volume" "v" {\n  encrypted = false\n  tags = {}\n}\n'})
        self.assertEqual([f["severity"] for f in self.find(report, "encryption-disabled")], ["high"])

    def test_stateful_without_prevent_destroy_is_high(self) -> None:
        report = self.scan({"db.tf": 'resource "aws_db_instance" "main" {\n  engine = "postgres"\n  tags = {}\n}\n'})
        self.assertEqual(len(self.find(report, "stateful-no-prevent-destroy")), 1)

    def test_stateful_with_prevent_destroy_is_clean(self) -> None:
        body = ('resource "aws_db_instance" "main" {\n  engine = "postgres"\n  tags = {}\n'
                '  lifecycle {\n    prevent_destroy = true\n  }\n}\n')
        report = self.scan({"db.tf": body})
        self.assertEqual(self.find(report, "stateful-no-prevent-destroy"), [])

    def test_local_exec_is_high(self) -> None:
        body = 'resource "null_resource" "x" {\n  provisioner "local-exec" {\n    command = "echo hi"\n  }\n}\n'
        self.assertEqual([f["severity"] for f in self.find(self.scan({"x.tf": body}), "provisioner-local-exec")], ["high"])

    def test_external_data_source_is_high(self) -> None:
        body = 'data "external" "x" {\n  program = ["python3", "get.py"]\n}\n'
        self.assertEqual(len(self.find(self.scan({"x.tf": body}), "external-data-source")), 1)


class SecretRuleTests(ScanFixture):
    def test_key_shape_is_critical_and_value_is_not_printed(self) -> None:
        body = 'locals {\n  aws_key = "%s"\n}\n' % FAKE_KEY
        write_tree(self.tmp, {"k.tf": body})
        result = run_tool(str(self.tmp), "--format", "json")
        self.assertNotIn(FAKE_KEY, result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual([f["severity"] for f in self.find(report, "hardcoded-secret")], ["critical"])

    def test_literal_password_is_high_and_value_is_not_printed(self) -> None:
        body = 'locals {\n  db_password = "%s"\n}\n' % FAKE_PASSWORD
        write_tree(self.tmp, {"s.tf": body})
        for fmt_args in (["--format", "json"], []):
            result = run_tool(str(self.tmp), "--fail-on", "low", *fmt_args)
            self.assertNotIn(FAKE_PASSWORD, result.stdout)
            self.assertNotIn(FAKE_PASSWORD, result.stderr)
        report = json.loads(run_tool(str(self.tmp), "--format", "json").stdout)
        self.assertEqual([f["severity"] for f in self.find(report, "hardcoded-secret")], ["high"])

    def test_out_report_does_not_contain_secret_value(self) -> None:
        body = 'locals {\n  db_password = "%s"\n  aws_key = "%s"\n}\n' % (FAKE_PASSWORD, FAKE_KEY)
        write_tree(self.tmp, {"s.tf": body})
        out = self.tmp / "report.json"
        run_tool(str(self.tmp), "--out", str(out))
        text = out.read_text(encoding="utf-8")
        self.assertNotIn(FAKE_PASSWORD, text)
        self.assertNotIn(FAKE_KEY, text)
        self.assertIn("hardcoded-secret", text)

    def test_private_key_block_is_critical(self) -> None:
        body = '# not a comment\nlocals {\n  key = <<EOT\n%s\nEOT\n}\n' % PRIVATE_KEY_MARKER
        report = self.scan({"k.tf": body})
        self.assertEqual([f["severity"] for f in self.find(report, "hardcoded-secret")], ["critical"])

    def test_interpolated_value_and_name_suffixes_are_not_flagged(self) -> None:
        body = 'locals {\n  db_password = "${var.pw}"\n  token_type = "Bearer"\n  secret_name = "app/db"\n}\n'
        report = self.scan({"s.tf": body})
        self.assertEqual(self.find(report, "hardcoded-secret"), [])


class ModuleProviderBackendTests(ScanFixture):
    def test_registry_module_without_version_is_medium(self) -> None:
        body = 'module "vpc" {\n  source = "terraform-aws-modules/vpc/aws"\n}\n'
        self.assertEqual([f["severity"] for f in self.find(self.scan({"m.tf": body}), "module-unpinned")], ["medium"])

    def test_git_module_with_ref_is_clean(self) -> None:
        body = 'module "vpc" {\n  source = "git::https://example.com/org/mod.git?ref=v1.2.0"\n}\n'
        self.assertEqual(self.find(self.scan({"m.tf": body}), "module-unpinned"), [])

    def test_local_module_is_clean(self) -> None:
        body = 'module "local" {\n  source = "../modules/local"\n}\n'
        self.assertEqual(self.find(self.scan({"m.tf": body}), "module-unpinned"), [])

    def test_provider_without_version_is_medium(self) -> None:
        body = 'terraform {\n  required_providers {\n    aws = {\n      source = "hashicorp/aws"\n    }\n  }\n}\n'
        self.assertEqual(len(self.find(self.scan({"t.tf": body}), "provider-unpinned")), 1)

    def test_provider_open_ended_constraint_is_low(self) -> None:
        body = 'terraform {\n  required_providers {\n    aws = {\n      source  = "hashicorp/aws"\n      version = ">= 5.0"\n    }\n  }\n}\n'
        self.assertEqual([f["severity"] for f in self.find(self.scan({"t.tf": body}), "provider-unbounded")], ["low"])

    def test_s3_backend_without_lock_is_medium(self) -> None:
        body = 'terraform {\n  backend "s3" {\n    bucket = "b"\n    key    = "k"\n    encrypt = true\n  }\n}\n'
        report = self.scan({"t.tf": body})
        self.assertEqual(len(self.find(report, "backend-lock-not-visible")), 1)
        self.assertEqual(self.find(report, "backend-encryption-not-visible"), [])

    def test_local_backend_is_medium(self) -> None:
        body = 'terraform {\n  backend "local" {\n    path = "terraform.tfstate"\n  }\n}\n'
        self.assertEqual(len(self.find(self.scan({"t.tf": body}), "backend-local")), 1)

    def test_resources_without_any_backend_is_medium(self) -> None:
        body = 'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n  tags = {}\n}\n'
        report = self.scan({"b.tf": body})
        self.assertEqual(len(self.find(report, "no-backend-block")), 1)

    def test_missing_lock_file_is_low(self) -> None:
        (self.tmp / ".terraform.lock.hcl").unlink()
        body = 'terraform {\n  required_providers {\n    aws = {\n      source = "hashicorp/aws"\n      version = "~> 5.0"\n    }\n  }\n}\n'
        self.assertEqual(len(self.find(self.scan({"t.tf": body}), "no-lock-file")), 1)


class HygieneRuleTests(ScanFixture):
    def test_missing_tags_is_low(self) -> None:
        body = 'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n}\n'
        self.assertEqual([f["severity"] for f in self.find(self.scan({"b.tf": body}), "missing-tags")], ["low"])

    def test_provider_default_tags_suppresses_missing_tags(self) -> None:
        body = ('provider "aws" {\n  default_tags {\n    tags = { Owner = "x" }\n  }\n}\n'
                'resource "aws_s3_bucket" "b" {\n  bucket = "x"\n}\n')
        self.assertEqual(self.find(self.scan({"b.tf": body}), "missing-tags"), [])

    def test_suppression_without_reason_is_low(self) -> None:
        body = 'resource "aws_s3_bucket" "b" {\n  #checkov:skip=CKV_AWS_18\n  bucket = "x"\n  tags = {}\n}\n'
        report = self.scan({"b.tf": body})
        self.assertEqual(len(self.find(report, "suppression-without-reason")), 1)
        self.assertEqual(report["suppressions_found"], 1)

    def test_suppression_with_reason_is_counted_not_flagged(self) -> None:
        body = 'resource "aws_s3_bucket" "b" {\n  #checkov:skip=CKV_AWS_18:Access logs bucket, reviewed 2026-01\n  bucket = "x"\n  tags = {}\n}\n'
        report = self.scan({"b.tf": body})
        self.assertEqual(self.find(report, "suppression-without-reason"), [])
        self.assertEqual(report["suppressions_found"], 1)

    def test_wildcard_inside_comment_is_ignored(self) -> None:
        body = '# actions = ["*"]\n// Action = "*"\n/* acl = "public-read" */\nlocals {\n  note = "ok"\n}\n'
        report = self.scan({"c.tf": body})
        self.assertEqual(report["findings"], [])

    def test_wildcard_inside_heredoc_is_still_seen(self) -> None:
        body = 'resource "aws_iam_policy" "p" {\n  policy = <<POLICY\n{ "Action": "*", "Resource": "arn:x" }\nPOLICY\n  tags = {}\n}\n'
        self.assertEqual(len(self.find(self.scan({"p.tf": body}), "iam-wildcard-action")), 1)

    def test_symlink_is_not_followed(self) -> None:
        outside = Path(tempfile.mkdtemp(prefix="iac-audit-outside-"))
        try:
            target = outside / "evil.tf"
            target.write_text('resource "aws_iam_policy" "p" {\n  policy = jsonencode({ Action = "*" })\n}\n', encoding="utf-8")
            scan_dir = self.tmp / "repo"
            scan_dir.mkdir()
            try:
                os.symlink(str(target), str(scan_dir / "link.tf"))
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not supported here")
            result = run_tool(str(scan_dir), "--format", "json")
            report = json.loads(result.stdout)
            self.assertEqual(report["findings"], [])
            self.assertEqual(report["skipped"]["symlinks"], 1)
        finally:
            shutil.rmtree(outside, ignore_errors=True)


class CleanAndCliTests(ScanFixture):
    def test_clean_module_passes_with_exit_zero(self) -> None:
        write_tree(self.tmp, {"main.tf": CLEAN_MAIN})
        result = run_tool(str(self.tmp), "--format", "json")
        self.assertEqual(result.returncode, 0, result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["result"], "PASS")
        self.assertEqual(report["findings"], [], report["findings"])

    def test_fail_on_threshold_controls_exit_code(self) -> None:
        body = 'resource "aws_db_instance" "main" {\n  engine = "postgres"\n  tags = {}\n}\n'  # one High finding
        write_tree(self.tmp, {"db.tf": body})
        self.assertEqual(run_tool(str(self.tmp), "--fail-on", "high").returncode, 1)
        self.assertEqual(run_tool(str(self.tmp), "--fail-on", "critical").returncode, 0)

    def test_single_file_argument_is_scanned(self) -> None:
        write_tree(self.tmp, {"one.tf": 'resource "aws_s3_bucket" "b" {\n  acl = "public-read"\n  tags = {}\n}\n'})
        result = run_tool(str(self.tmp / "one.tf"), "--format", "json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["files_scanned"], 1)

    def test_help_exits_zero(self) -> None:
        self.assertEqual(run_tool("--help").returncode, 0)

    def test_missing_path_is_usage_error(self) -> None:
        self.assertEqual(run_tool(str(self.tmp / "nope")).returncode, 2)

    def test_non_terraform_single_file_is_usage_error(self) -> None:
        write_tree(self.tmp, {"notes.txt": "hello"})
        self.assertEqual(run_tool(str(self.tmp / "notes.txt")).returncode, 2)

    def test_out_into_missing_directory_is_usage_error(self) -> None:
        write_tree(self.tmp, {"a.tf": "locals {}\n"})
        self.assertEqual(run_tool(str(self.tmp), "--out", str(self.tmp / "missing" / "r.json")).returncode, 2)

    def test_no_file_written_without_out(self) -> None:
        write_tree(self.tmp, {"a.tf": 'resource "aws_s3_bucket" "b" {\n  acl = "public-read"\n  tags = {}\n}\n'})
        before = sorted(p.name for p in self.tmp.iterdir())
        run_tool(str(self.tmp))
        self.assertEqual(sorted(p.name for p in self.tmp.iterdir()), before)

    def test_out_writes_json_report(self) -> None:
        write_tree(self.tmp, {"a.tf": 'resource "aws_s3_bucket" "b" {\n  acl = "public-read"\n  tags = {}\n}\n'})
        out = self.tmp / "report.json"
        run_tool(str(self.tmp), "--out", str(out))
        report = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(report["counts"]["critical"], 1)
        self.assertTrue(report["limits"])


if __name__ == "__main__":
    unittest.main()
