"""Tests for skills/cloud-posture-audit/scripts/cmd_guard.py.

Positive fixtures are commands that must run (read-only). Negative fixtures are commands
that must not run (mutating, unknown, refused, compound). The catalogue test runs every
command in references/command-catalogue.md through the guard, so a write added to the
catalogue fails the build.

Run from the repository root:
    python3 -m unittest discover -s evals/cloud-posture-audit
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "cloud-posture-audit"
GUARD = SKILL / "scripts" / "cmd_guard.py"
CATALOGUE = SKILL / "references" / "command-catalogue.md"

_spec = importlib.util.spec_from_file_location("cmd_guard", GUARD)
cmd_guard = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = cmd_guard
assert _spec.loader is not None
_spec.loader.exec_module(cmd_guard)

READ, MUT, UNK = cmd_guard.READ_ONLY, cmd_guard.MUTATING, cmd_guard.UNKNOWN

READ_CASES = [
    "aws ec2 describe-volumes --filters Name=status,Values=available",
    "aws --profile audit --region eu-west-1 iam list-users",
    "aws ce get-cost-and-usage --time-period Start=2026-01-01,End=2026-02-01 --granularity MONTHLY",
    "aws ec2 describe-security-groups --query 'SecurityGroups[?IpPermissions[?IpRanges[?CidrIp==`0.0.0.0/0`]]].{id:GroupId}'",
    "aws s3 ls s3://bucket-name",
    "aws iam get-credential-report",
    "aws ssm get-parameter --name app/setting",
    "aws help",
    "az role assignment list --all -o table",
    "az policy state summarize",
    "az vm show --resource-group rg --name vm1",
    "az vm list --query \"[?name=='a;b']\"",
    "gcloud projects get-iam-policy my-project --format=json",
    "gcloud compute instances list --format=json",
    "kubectl get pods -A -o wide",
    "kubectl -n payments get deploy -o json",
    "kubectl get secrets -A -o name",
    "kubectl get secret app-token",
    "kubectl auth can-i --list --as=system:serviceaccount:ns:sa",
    "kubectl logs deploy/api --tail=100",
    "kubectl rollout status deploy/api",
    "kubectl config view",
    "terraform plan -refresh-only -detailed-exitcode -no-color",
    "terraform show -json tfplan.bin",
    "terraform state list",
    "terraform fmt -check -recursive",
    "terraform validate",
    "terraform workspace list",
    "vercel ls my-project",
    "vercel env ls",
    "vercel inspect https://example.vercel.app",
    "rtk aws ec2 describe-volumes",
    "kubectl version --client",
    "gcloud config list",
    "aws ec2 terminate-instances --help",
]

MUTATING_CASES = [
    "aws ec2 terminate-instances --instance-ids i-123",
    "aws iam create-access-key --user-name bob",
    "aws s3 cp local.txt s3://bucket/",
    "aws s3 rm s3://bucket/key",
    "aws lambda invoke --function-name fn out.json",
    "aws ssm put-parameter --name x --value y",
    "aws ec2 start-instances --instance-ids i-1",
    "az group delete --name rg --yes",
    "az vm restart --resource-group rg --name vm1",
    "az role assignment create --role Reader --assignee someone",
    "gcloud compute instances delete vm1 --zone us-central1-a",
    "gcloud projects add-iam-policy-binding p --member user:a --role roles/viewer",
    "kubectl apply -f deploy.yaml",
    "kubectl delete pod web-1",
    "kubectl rollout restart deploy/api",
    "kubectl exec -it pod -- sh",
    "kubectl auth reconcile -f rbac.yaml",
    "terraform apply -auto-approve",
    "terraform destroy",
    "terraform init",
    "terraform fmt",
    "terraform state rm aws_s3_bucket.logs",
    "terraform refresh",
    "terraform workspace select prod",
    "terraform providers lock",
    "vercel deploy --prod",
    "vercel env pull .env.local",
    "vercel env add API_KEY production",
    "vercel rm my-project",
]

UNKNOWN_CASES = [
    # refused secret or credential reads
    "aws secretsmanager get-secret-value --secret-id prod/db",
    "aws ssm get-parameter --name x --with-decryption",
    "aws sts get-session-token",
    "aws s3api get-object --bucket b --key k out.bin",
    "az keyvault secret show --vault-name v --name s",
    "az storage account keys list -n acct",
    "az account get-access-token",
    "gcloud secrets versions access latest --secret=s",
    "gcloud auth print-access-token",
    "kubectl get secret app -o yaml",
    "kubectl get secrets -n payments -o json",
    "kubectl describe secret app",
    "terraform state show aws_db_instance.main",
    "terraform state pull",
    # not on the allowlist, or no verb
    "aws foo-bar baz",
    "aws",
    "az vm show --name delete --resource-group list",
    "kubectl frobnicate pods",
    "kubectl proxy",
    "terraform show",
    "terraform console",
    "terraform output -json",
    "vercel frobnicate",
    # not a supported CLI, or environment prefixes
    "AWS_PROFILE=prod aws ec2 describe-volumes",
    "sudo aws ec2 describe-volumes",
    "/usr/local/bin/aws ec2 describe-volumes",
    "rm -rf ./build",
    # shell operators, expansion, parse errors
    "aws ec2 describe-volumes && aws ec2 terminate-instances --instance-ids i-1",
    "aws ec2 describe-volumes > out.json",
    "aws ec2 describe-volumes; rm -rf /",
    "echo $(aws ec2 describe-volumes)",
    "aws ec2 describe-instances --filters Name=$FILTER",
    "aws ec2 describe-instances --filters \"Name=$FILTER\"",
    "aws ec2 describe-instances --filters 'Name=tag,Values=\"unclosed",
]


class ReadOnlyCases(unittest.TestCase):
    def test_read_only_commands_are_allowed(self) -> None:
        for cmd in READ_CASES:
            with self.subTest(cmd=cmd):
                self.assertEqual(cmd_guard.classify(cmd).verdict, READ, cmd_guard.classify(cmd))

    def test_help_request_is_read_only_even_for_a_write_verb(self) -> None:
        v = cmd_guard.classify("terraform apply --help")
        self.assertEqual(v.verdict, READ)
        self.assertIn("no request sent", v.reason)

    def test_fmt_without_check_is_not_read_only(self) -> None:
        self.assertEqual(cmd_guard.classify("terraform fmt").verdict, MUT)
        self.assertEqual(cmd_guard.classify("terraform fmt -check").verdict, READ)

    def test_show_without_json_and_file_is_unknown(self) -> None:
        self.assertEqual(cmd_guard.classify("terraform show").verdict, UNK)
        self.assertEqual(cmd_guard.classify("terraform show -json plan.bin").verdict, READ)

    def test_kubectl_get_secret_names_only_is_allowed_with_a_note(self) -> None:
        v = cmd_guard.classify("kubectl get secrets -A -o name")
        self.assertEqual(v.verdict, READ)
        self.assertTrue(any("names" in n for n in v.notes), v.notes)

    def test_plan_with_out_flag_carries_a_sensitive_file_note(self) -> None:
        v = cmd_guard.classify("terraform plan -out=tfplan.bin")
        self.assertEqual(v.verdict, READ)
        self.assertTrue(any("sensitive" in n or "secrets" in n for n in v.notes))

    def test_quoted_operators_inside_single_quotes_are_literal(self) -> None:
        cmd = "aws ec2 describe-addresses --query 'Addresses[?AssociationId==null && PublicIp!=`x`]'"
        self.assertEqual(cmd_guard.classify(cmd).verdict, READ)


class MutatingCases(unittest.TestCase):
    def test_mutating_commands_are_refused_as_mutating(self) -> None:
        for cmd in MUTATING_CASES:
            with self.subTest(cmd=cmd):
                self.assertEqual(cmd_guard.classify(cmd).verdict, MUT, cmd_guard.classify(cmd))


class UnknownCases(unittest.TestCase):
    def test_unknown_and_refused_commands_are_not_allowed(self) -> None:
        for cmd in UNKNOWN_CASES:
            with self.subTest(cmd=cmd):
                self.assertEqual(cmd_guard.classify(cmd).verdict, UNK, cmd_guard.classify(cmd))

    def test_refusal_reason_names_the_secret_rule(self) -> None:
        v = cmd_guard.classify("aws secretsmanager get-secret-value --secret-id prod/db")
        self.assertIn("refused", v.reason)
        self.assertIn("secret", v.reason)

    def test_ambiguous_read_and_mutating_words_are_unknown(self) -> None:
        v = cmd_guard.classify("az vm show --name delete --resource-group list")
        self.assertEqual(v.verdict, UNK)
        self.assertIn("ambiguous", v.reason)

    def test_empty_command_is_unknown_in_the_library(self) -> None:
        self.assertEqual(cmd_guard.classify("   ").verdict, UNK)

    def test_unsupported_cli_is_unknown_and_named(self) -> None:
        v = cmd_guard.classify("rm -rf ./build")
        self.assertEqual(v.verdict, UNK)
        self.assertIn("not a supported CLI", v.reason)


class ShellHazardTests(unittest.TestCase):
    def test_unquoted_operators_are_detected(self) -> None:
        for text in ["a | b", "a && b", "a ; b", "a > f", "a < f", "a `b`", "a (b)", "a\nb"]:
            with self.subTest(text=text):
                self.assertIsNotNone(cmd_guard.shell_hazard(text))

    def test_expansion_is_detected_outside_single_quotes(self) -> None:
        self.assertIsNotNone(cmd_guard.shell_hazard("echo $HOME"))
        self.assertIsNotNone(cmd_guard.shell_hazard('echo "$HOME"'))
        self.assertIsNone(cmd_guard.shell_hazard("echo '$HOME'"))

    def test_unbalanced_quotes_are_detected(self) -> None:
        self.assertEqual(cmd_guard.shell_hazard("echo 'open"), "unbalanced quotes")

    def test_text_after_a_comment_marker_is_ignored_as_the_shell_does(self) -> None:
        self.assertIsNone(cmd_guard.shell_hazard("aws ec2 describe-volumes  # a; b (c)"))
        self.assertEqual(cmd_guard.classify("aws ec2 describe-volumes  # then; rm -rf").verdict, READ)

    def test_hash_inside_a_word_is_not_a_comment(self) -> None:
        self.assertIsNotNone(cmd_guard.shell_hazard("aws s3 ls s3://b/x#y; rm"))

    def test_plain_commands_pass(self) -> None:
        self.assertIsNone(cmd_guard.shell_hazard("aws ec2 describe-volumes --filters Name=status,Values=available"))


class CommandLineTests(unittest.TestCase):
    def run_guard(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(GUARD), *args],
            capture_output=True, text=True, check=False,
        )

    def test_exit_0_for_read_only(self) -> None:
        self.assertEqual(self.run_guard("aws ec2 describe-volumes").returncode, 0)

    def test_exit_1_for_mutating(self) -> None:
        self.assertEqual(self.run_guard("kubectl apply -f x.yaml").returncode, 1)

    def test_exit_3_for_unknown_or_refused(self) -> None:
        self.assertEqual(self.run_guard("aws secretsmanager get-secret-value --secret-id x").returncode, 3)
        self.assertEqual(self.run_guard("aws ec2 describe-volumes; ls").returncode, 3)

    def test_exit_2_for_empty_argument(self) -> None:
        self.assertEqual(self.run_guard("   ").returncode, 2)

    def test_exit_2_with_no_argument(self) -> None:
        self.assertEqual(self.run_guard().returncode, 2)

    def test_help_exits_0(self) -> None:
        result = self.run_guard("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("Exit codes", result.stdout)

    def test_json_output_is_parseable_and_carries_exit_code(self) -> None:
        result = self.run_guard("--json", "terraform apply")
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["verdict"], MUT)
        self.assertEqual(payload["exit_code"], 1)
        self.assertEqual(payload["cli"], "terraform")

    def test_text_output_names_verdict_and_reason(self) -> None:
        result = self.run_guard("vercel ls")
        self.assertIn("verdict: read-only", result.stdout)
        self.assertIn("reason:", result.stdout)
        self.assertIn("note: vercel verb set is UNVERIFIED", result.stdout)


class CatalogueTests(unittest.TestCase):
    """Every command in the catalogue must be read-only, and unverified ones must say so."""

    def catalogue_commands(self):
        text = CATALOGUE.read_text(encoding="utf-8")
        blocks = re.findall(r"```bash\n(.*?)```", text, re.S)
        commands = []
        for block in blocks:
            for raw in block.splitlines():
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                commands.append(line)
        return commands

    def test_catalogue_has_a_useful_number_of_commands(self) -> None:
        self.assertGreaterEqual(len(self.catalogue_commands()), 40)

    def test_every_catalogue_command_is_read_only(self) -> None:
        for line in self.catalogue_commands():
            with self.subTest(line=line):
                verdict = cmd_guard.classify(line)
                self.assertEqual(verdict.verdict, READ, f"{line!r}: {verdict.reason}")

    def test_every_unverified_line_says_check_with_help(self) -> None:
        text = CATALOGUE.read_text(encoding="utf-8")
        for block in re.findall(r"```bash\n(.*?)```", text, re.S):
            for raw in block.splitlines():
                if "UNVERIFIED" in raw:
                    with self.subTest(line=raw):
                        self.assertIn("check with --help before use", raw)

    def test_no_angle_bracket_placeholders_in_bash_blocks(self) -> None:
        for line in self.catalogue_commands():
            with self.subTest(line=line):
                self.assertNotRegex(line, r"[<>]")


if __name__ == "__main__":
    unittest.main()
