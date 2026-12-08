"""Tests for skills/cicd-supply-chain-audit/scripts/workflow_scan.py and the skill's hygiene.

Run from the repository root:
    python3 -m unittest discover -s evals/cicd-supply-chain-audit

Fixtures are built inside temporary folders at test time. No secret-shaped
strings are stored in the repository.
"""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import sys
import io
import json
import re
import shutil
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "cicd-supply-chain-audit"
SCRIPT = SKILL / "scripts" / "workflow_scan.py"

_spec = importlib.util.spec_from_file_location("workflow_scan", SCRIPT)
scan = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = scan
assert _spec.loader is not None
_spec.loader.exec_module(scan)

SHA = "0123456789abcdef0123456789abcdef01234567"
CLEAN_TOP = "permissions:\n  contents: read\n"


def wf(body: str) -> str:
    return textwrap.dedent(body).lstrip("\n")


def findings_for(text: str, visibility: str = "unknown"):
    found, _, _, _ = scan.scan_text("ci.yml", text, visibility)
    return found


def rules(found):
    return {f.rule for f in found}


def by_rule(found, rule):
    return [f for f in found if f.rule == rule]


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = scan.main(list(args))
        except SystemExit as exc:  # argparse exits on --help and bad options
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class RepoCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="wfscan-"))
        self.repo = self.tmp / "repo"
        self.workflows = self.repo / ".github" / "workflows"
        self.workflows.mkdir(parents=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name: str, text: str) -> Path:
        path = self.workflows / name
        path.write_text(text, encoding="utf-8")
        return path


class ParserTests(unittest.TestCase):
    def parse(self, text: str):
        p = scan.Parser(text)
        return p.parse(), p

    def test_block_mapping_and_sequences(self):
        doc, _ = self.parse(wf("""
            name: ci
            jobs:
              build:
                steps:
                  - name: one
                    run: echo one
                  - name: two
                    run: echo two
        """))
        steps = doc["jobs"]["build"]["steps"]
        self.assertEqual([s["name"] for s in steps], ["one", "two"])
        self.assertEqual(steps[1]["run"], "echo two")

    def test_key_line_numbers_are_recorded(self):
        doc, _ = self.parse(wf("""
            on: push
            permissions:
              contents: read
        """))
        self.assertEqual(doc.keylines["on"], 1)
        self.assertEqual(doc.keylines["permissions"], 2)

    def test_block_scalar_keeps_hash_lines_and_maps_line_numbers(self):
        doc, _ = self.parse(wf("""
            steps:
              - run: |
                  # not a comment for the shell
                  echo two
        """))
        run = doc["steps"][0]["run"]
        self.assertIsInstance(run, scan.Block)
        self.assertEqual(run, "# not a comment for the shell\necho two")

    def test_trailing_and_full_line_comments_are_ignored(self):
        doc, _ = self.parse(wf("""
            # header comment
            on: push  # trailing
            permissions: read-all
        """))
        self.assertEqual(doc["on"], "push")
        self.assertEqual(doc["permissions"], "read-all")

    def test_flow_list_is_read_as_trigger_names(self):
        doc, _ = self.parse("on: [push, pull_request_target]\n")
        self.assertEqual(scan.flow_items(doc["on"]), ["push", "pull_request_target"])

    def test_crlf_line_endings_parse(self):
        doc, _ = self.parse("on: push\r\njobs:\r\n  a:\r\n    runs-on: x\r\n")
        self.assertEqual(doc["jobs"]["a"]["runs-on"], "x")

    def test_tab_indentation_raises_parse_error(self):
        with self.assertRaises(scan.ParseError):
            self.parse("jobs:\n\ta:\n\t\truns-on: x\n")

    def test_multiline_plain_scalar_raises_parse_error(self):
        with self.assertRaises(scan.ParseError):
            self.parse("steps:\n  - run: echo a\n      && echo b\n")

    def test_anchor_is_reported_as_parser_limit(self):
        found = findings_for(wf("""
            x-base: &base
              contents: read
            permissions: *base
            jobs:
              a:
                runs-on: ubuntu-latest
                steps: []
        """))
        self.assertIn("PARSER-LIMIT", rules(found))
        self.assertTrue(all(f.severity == "info" for f in by_rule(found, "PARSER-LIMIT")))


class DetectionPositiveTests(unittest.TestCase):
    def test_unpinned_action_in_privileged_job_is_high(self):
        found = findings_for(wf(f"""
            on: push
            permissions:
              contents: read
            jobs:
              deploy:
                runs-on: ubuntu-latest
                permissions:
                  id-token: write
                steps:
                  - uses: some-org/tool@v2
        """))
        hits = by_rule(found, "ACTION-UNPINNED")
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].severity, "high")
        self.assertEqual(hits[0].line, 10)

    def test_unpinned_action_in_read_only_job_is_medium(self):
        found = findings_for(wf("""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: some-org/tool@v2
        """))
        self.assertEqual(by_rule(found, "ACTION-UNPINNED")[0].severity, "medium")

    def test_missing_top_level_permissions_is_medium(self):
        found = findings_for(wf("""
            on: push
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - run: echo ok
        """))
        hit = by_rule(found, "PERM-MISSING-TOP")
        self.assertEqual(hit[0].severity, "medium")

    def test_write_all_is_high(self):
        found = findings_for(wf("""
            on: push
            permissions: write-all
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - run: echo ok
        """))
        self.assertEqual(by_rule(found, "PERM-WRITE-ALL")[0].severity, "high")

    def test_pull_request_target_checking_out_pr_head_is_critical(self):
        found = findings_for(wf("""
            on: pull_request_target
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567
                    with:
                      ref: ${{ github.event.pull_request.head.sha }}
                      persist-credentials: false
        """))
        hit = by_rule(found, "PRT-HEAD-CHECKOUT")
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].severity, "critical")
        self.assertEqual(hit[0].line, 10)

    def test_event_title_in_run_block_is_critical_with_block_line(self):
        found = findings_for(wf(f"""
            on: pull_request
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - name: greet
                    run: |
                      echo start
                      echo "${{{{ github.event.pull_request.title }}}}"
        """))
        hit = by_rule(found, "INJECT-RUN")
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].severity, "critical")
        self.assertEqual(hit[0].line, 11)

    def test_non_attacker_event_field_in_run_is_medium(self):
        found = findings_for(wf(f"""
            on: pull_request
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - run: echo "${{{{ github.event.pull_request.number }}}}"
        """))
        self.assertEqual(by_rule(found, "INJECT-RUN")[0].severity, "medium")

    def test_event_text_in_github_script_is_critical(self):
        found = findings_for(wf(f"""
            on: issues
            permissions:
              issues: write
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/github-script@0123456789abcdef0123456789abcdef01234567
                    with:
                      script: |
                        console.log("${{{{ github.event.issue.title }}}}")
        """))
        hit = by_rule(found, "INJECT-RUN")
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0].severity, "critical")

    def test_secret_echo_is_high(self):
        found = findings_for(wf(f"""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - run: echo "${{{{ secrets.DEPLOY_TOKEN }}}}"
        """))
        self.assertEqual(by_rule(found, "SECRET-ECHO")[0].severity, "high")

    def test_stored_cloud_key_input_is_high(self):
        found = findings_for(wf(f"""
            on: push
            permissions:
              contents: read
            jobs:
              deploy:
                runs-on: ubuntu-latest
                steps:
                  - uses: aws-actions/configure-aws-credentials@0123456789abcdef0123456789abcdef01234567
                    with:
                      aws-access-key-id: ${{{{ secrets.AWS_KEY_ID }}}}
        """))
        self.assertEqual(by_rule(found, "CLOUD-LONG-LIVED-KEY")[0].severity, "high")

    def test_self_hosted_runner_is_medium_unless_public(self):
        text = wf("""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: [self-hosted, linux]
                steps:
                  - run: echo ok
        """)
        self.assertEqual(by_rule(findings_for(text), "RUNNER-SELF-HOSTED")[0].severity, "medium")
        self.assertEqual(by_rule(findings_for(text, "public"), "RUNNER-SELF-HOSTED")[0].severity, "high")

    def test_workflow_run_checking_out_triggering_head_is_high(self):
        found = findings_for(wf("""
            on:
              workflow_run:
                workflows: [build]
                types: [completed]
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567
                    with:
                      ref: ${{ github.event.workflow_run.head_sha }}
                      persist-credentials: false
        """))
        self.assertEqual(by_rule(found, "WORKFLOW-RUN-HEAD-CHECKOUT")[0].severity, "high")
        self.assertEqual(by_rule(found, "WORKFLOW-RUN-PRESENT")[0].severity, "medium")

    def test_checkout_without_persist_false_is_low(self):
        found = findings_for(wf(f"""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@0123456789abcdef0123456789abcdef01234567
        """))
        self.assertEqual(by_rule(found, "CHECKOUT-PERSIST-CREDS")[0].severity, "low")

    def test_docker_image_without_digest_is_flagged(self):
        found = findings_for(wf("""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: docker://ghcr.io/example/tool:latest
        """))
        self.assertEqual(len(by_rule(found, "ACTION-UNPINNED")), 1)


class DetectionNegativeTests(unittest.TestCase):
    def test_fully_pinned_least_privilege_workflow_has_no_high_findings(self):
        text = wf(f"""
            name: ci
            on:
              push:
                branches: [main]
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@{SHA} # v4
                    with:
                      persist-credentials: false
                  - name: title
                    env:
                      TITLE: ${{{{ github.event.head_commit.message }}}}
                    run: echo "$TITLE"
              deploy:
                runs-on: ubuntu-latest
                environment: prod
                permissions:
                  contents: read
                  id-token: write
                steps:
                  - uses: aws-actions/configure-aws-credentials@{SHA}
                    with:
                      role-to-assume: arn:aws:iam::123456789012:role/deploy
        """)
        found = findings_for(text)
        severe = [f for f in found if f.severity in ("critical", "high", "medium")]
        self.assertEqual(severe, [])
        self.assertIn("OIDC-PRESENT", rules(found))

    def test_pull_request_target_checking_out_base_is_not_critical(self):
        found = findings_for(wf(f"""
            on: pull_request_target
            permissions:
              contents: read
            jobs:
              label:
                runs-on: ubuntu-latest
                steps:
                  - uses: actions/checkout@{SHA}
                    with:
                      persist-credentials: false
        """))
        self.assertNotIn("PRT-HEAD-CHECKOUT", rules(found))
        self.assertIn("PRT-PRESENT", rules(found))

    def test_env_indirection_is_not_flagged_as_injection(self):
        found = findings_for(wf("""
            on: pull_request
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - env:
                      TITLE: ${{ github.event.pull_request.title }}
                    run: echo "$TITLE"
        """))
        self.assertNotIn("INJECT-RUN", rules(found))

    def test_commented_out_uses_line_is_ignored(self):
        found = findings_for(wf("""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  # - uses: some-org/tool@v2
                  - run: echo ok
        """))
        self.assertNotIn("ACTION-UNPINNED", rules(found))

    def test_local_action_is_not_pin_checked(self):
        found = findings_for(wf("""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: ./.github/actions/local
        """))
        self.assertNotIn("ACTION-UNPINNED", rules(found))

    def test_docker_image_with_digest_is_pinned(self):
        digest = "sha256:" + "a" * 64
        found = findings_for(wf(f"""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: docker://ghcr.io/example/tool@{digest}
        """))
        self.assertNotIn("ACTION-UNPINNED", rules(found))

    def test_hash_inside_run_block_does_not_hide_later_expression(self):
        found = findings_for(wf(f"""
            on: issue_comment
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - run: |
                      # reviewer note
                      echo "${{{{ github.event.comment.body }}}}"
        """))
        self.assertEqual(by_rule(found, "INJECT-RUN")[0].severity, "critical")


class FileLevelTests(RepoCase):
    def test_unparseable_file_is_not_silently_passed(self):
        self.write("bad.yml", "jobs:\n\ta:\n\t\truns-on: x\n")
        code, out, _ = run_cli(str(self.repo), "--fail-on", "high")
        self.assertEqual(code, 1)
        self.assertIn("NOT-SCANNED", out)

    def test_no_workflow_folder_exits_3(self):
        empty = self.tmp / "empty"
        empty.mkdir()
        code, out, err = run_cli(str(empty))
        self.assertEqual(code, 3)
        self.assertEqual(out, "")
        self.assertIn("no workflow files", err)

    def test_non_workflow_yaml_in_repo_root_is_not_scanned(self):
        (self.repo / "docker-compose.yml").write_text("services:\n  web:\n    image: x:latest\n", encoding="utf-8")
        code, out, _ = run_cli(str(self.repo))
        self.assertEqual(code, 3)

    def test_symlinked_workflow_is_reported_not_followed(self):
        real = self.tmp / "outside.yml"
        real.write_text(wf("on: push\njobs:\n  a:\n    runs-on: x\n"), encoding="utf-8")
        link = self.workflows / "link.yml"
        try:
            link.symlink_to(real)
        except OSError:
            self.skipTest("symlinks not available")
        code, out, _ = run_cli(str(self.repo))
        self.assertIn("NOT-SCANNED", out)
        self.assertEqual(code, 1)

    def test_missing_path_exits_2(self):
        code, _, err = run_cli(str(self.tmp / "does-not-exist"))
        self.assertEqual(code, 2)
        self.assertIn("path not found", err)

    def test_help_exits_zero(self):
        code, out, _ = run_cli("--help")
        self.assertEqual(code, 0)
        self.assertIn("LIMITS", out)


class CliTests(RepoCase):
    def medium_only_repo(self):
        self.write("ci.yml", wf("""
            on: push
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - run: echo ok
        """))

    def test_exit_0_when_only_findings_below_threshold(self):
        self.medium_only_repo()
        code, out, _ = run_cli(str(self.repo))
        self.assertEqual(code, 0)
        self.assertIn("PERM-MISSING-TOP", out)

    def test_fail_on_medium_exits_1(self):
        self.medium_only_repo()
        code, _, _ = run_cli(str(self.repo), "--fail-on", "medium")
        self.assertEqual(code, 1)

    def test_json_output_is_valid_and_counts_match(self):
        self.write("ci.yml", wf("""
            on: pull_request_target
            permissions: write-all
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - uses: some-org/tool@v2
        """))
        code, out, _ = run_cli(str(self.repo), "--format", "json")
        report = json.loads(out)
        self.assertEqual(report["files_scanned"], 1)
        self.assertEqual(sum(report["counts"].values()), len(report["findings"]))
        self.assertEqual(report["counts"]["high"], len([f for f in report["findings"] if f["severity"] == "high"]))
        self.assertEqual(code, 1)

    def test_out_writes_same_report_and_nothing_else(self):
        self.medium_only_repo()
        out_path = self.tmp / "report.txt"
        before = sorted(p.name for p in self.tmp.iterdir())
        code, out, _ = run_cli(str(self.repo), "--out", str(out_path))
        self.assertEqual(out_path.read_text(encoding="utf-8"), out)
        after = sorted(p.name for p in self.tmp.iterdir())
        self.assertEqual(before + ["report.txt"], after)
        self.assertEqual(code, 0)

    def test_no_out_flag_writes_no_file(self):
        self.medium_only_repo()
        before = sorted(str(p) for p in self.tmp.rglob("*"))
        run_cli(str(self.repo))
        self.assertEqual(before, sorted(str(p) for p in self.tmp.rglob("*")))

    def test_out_into_missing_folder_exits_2(self):
        self.medium_only_repo()
        code, _, err = run_cli(str(self.repo), "--out", str(self.tmp / "missing" / "r.txt"))
        self.assertEqual(code, 2)
        self.assertIn("does not exist", err)

    def test_report_never_echoes_the_workflow_line_text(self):
        marker = "marker-LINE-TEXT-9731"
        self.write("ci.yml", wf(f"""
            on: push
            permissions:
              contents: read
            jobs:
              test:
                runs-on: ubuntu-latest
                steps:
                  - run: echo "${{{{ secrets.DEPLOY_TOKEN }}}}" {marker}
        """))
        code, out, _ = run_cli(str(self.repo), "--format", "json")
        self.assertIn("SECRET-ECHO", out)
        self.assertNotIn(marker, out)
        self.assertNotIn(str(self.tmp), out)  # paths in the report are relative to the scanned folder


class HygieneTests(unittest.TestCase):
    def test_skill_frontmatter_and_attribution(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        match = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(match)
        fm = match.group(1)
        keys = re.findall(r"^([a-z-]+):", fm, re.M)
        self.assertEqual(sorted(keys), ["description", "name"])
        self.assertIn("name: cicd-supply-chain-audit", fm)
        desc = re.search(r"^description: (.*)$", fm, re.M).group(1)
        self.assertLessEqual(len(desc), 1024)
        self.assertLess(text.count("\n") + 1, 500)
        self.assertTrue(text.rstrip().endswith("remove any trailer that slipped in."))
        self.assertEqual(re.findall(r"^## .*$", text, re.M)[-1], "## Git attribution")

    def test_scanner_uses_only_standard_library(self):
        tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        allowed = {"__future__", "argparse", "json", "re", "sys", "dataclasses", "pathlib", "typing"}
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module.split(".")[0])
        self.assertLessEqual(names, allowed)

    def test_every_reference_linked_from_skill_exists(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        for target in re.findall(r"\]\((references/[^)#]+)\)", text):
            self.assertTrue((SKILL / target).is_file(), target)


if __name__ == "__main__":
    unittest.main()
