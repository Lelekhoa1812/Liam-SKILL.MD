"""Tests for skills/kubernetes-container-audit/scripts/manifest_scan.py.

Run from the repository root:
    python3 -m unittest discover -s evals/kubernetes-container-audit

Fixtures are written into temporary directories inside each test. Positive
fixtures must raise the named check; negative fixtures must not.
"""
from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "kubernetes-container-audit"
SCRIPT = SKILL / "scripts" / "manifest_scan.py"

_spec = importlib.util.spec_from_file_location("manifest_scan", SCRIPT)
manifest_scan = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = manifest_scan
assert _spec.loader is not None
_spec.loader.exec_module(manifest_scan)

DIGEST = "sha256:" + "a" * 64

HARDENED_DEPLOYMENT = f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 2
  template:
    spec:
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: registry.example.com/web:1.4.2@{DIGEST}
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 256Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: web
spec:
  minAvailable: 1
---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: web
spec:
  podSelector: {{}}
"""

INSECURE_DEPLOYMENT = """apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  template:
    spec:
      hostNetwork: true
      volumes:
        - name: host
          hostPath:
            path: /var/log
      containers:
        - name: web
          image: nginx:latest
          env:
            - name: DB_PASSWORD
              value: hunter2-do-not-print
          securityContext:
            privileged: true
            allowPrivilegeEscalation: true
            capabilities:
              add: [SYS_ADMIN]
"""


def run_cli(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class ScanFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="k8s-audit-"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self, name: str, text: str) -> Path:
        path = self.tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def scan(self, *paths: Path, fail_on: str = "High") -> dict:
        proc = run_cli(*[str(p) for p in paths], "--json", "--fail-on", fail_on)
        self.assertIn(proc.returncode, (0, 1), proc.stderr)
        return json.loads(proc.stdout)

    @staticmethod
    def checks(report: dict) -> set:
        return {f["check"] for f in report["findings"]}


class KubernetesPositiveTests(ScanFixture):
    def test_insecure_deployment_raises_restricted_findings(self) -> None:
        report = self.scan(self.write("deploy.yaml", INSECURE_DEPLOYMENT))
        found = self.checks(report)
        for check in ("K-PRIV", "K-HOSTNS", "K-HOSTPATH", "K-PE-TRUE", "K-CAP-ADD",
                      "K-CAP-DROP", "K-NONROOT-MISSING", "K-SECCOMP-MISSING",
                      "K-IMG-LATEST", "K-IMG-NODIGEST", "K-ENV-SECRET", "K-PROBE-READY",
                      "K-RES-REQ", "K-PDB-HINT", "K-NETPOL-HINT"):
            self.assertIn(check, found)
        self.assertEqual(report["verdict"], "FAIL")

    def test_privileged_is_critical_and_confirmed(self) -> None:
        report = self.scan(self.write("deploy.yaml", INSECURE_DEPLOYMENT))
        priv = [f for f in report["findings"] if f["check"] == "K-PRIV"]
        self.assertEqual(len(priv), 1)
        self.assertEqual(priv[0]["severity"], "Critical")
        self.assertEqual(priv[0]["confidence"], "Confirmed")

    def test_secret_value_is_never_printed(self) -> None:
        path = self.write("deploy.yaml", INSECURE_DEPLOYMENT)
        proc = run_cli(str(path))
        self.assertNotIn("hunter2-do-not-print", proc.stdout)
        self.assertIn("DB_PASSWORD", proc.stdout)

    def test_pod_kind_with_same_indent_list_is_checked(self) -> None:
        text = ("apiVersion: v1\nkind: Pod\nmetadata:\n  name: p\nspec:\n  containers:\n"
                "  - name: a\n    image: busybox\n    securityContext:\n      privileged: true\n")
        report = self.scan(self.write("pod.yaml", text))
        self.assertIn("K-PRIV", self.checks(report))

    def test_uid_zero_is_high(self) -> None:
        text = ("apiVersion: v1\nkind: Pod\nspec:\n  containers:\n  - name: a\n    image: busybox:1\n"
                "    securityContext:\n      runAsUser: 0\n")
        report = self.scan(self.write("uid.yaml", text))
        self.assertIn("K-UID0", self.checks(report))

    def test_seccomp_unconfined_is_high(self) -> None:
        text = ("apiVersion: v1\nkind: Pod\nspec:\n  securityContext:\n    seccompProfile:\n"
                "      type: Unconfined\n  containers:\n  - name: a\n    image: busybox:1\n")
        report = self.scan(self.write("sec.yaml", text))
        self.assertIn("K-SECCOMP-UNCONF", self.checks(report))

    def test_secret_object_reports_key_names_only(self) -> None:
        text = ("apiVersion: v1\nkind: Secret\nmetadata:\n  name: s\ntype: Opaque\n"
                "data:\n  apiToken: c2VjcmV0LXZhbHVl\n")
        path = self.write("secret.yaml", text)
        report = self.scan(path)
        self.assertIn("K-SECRET-OBJECT", self.checks(report))
        proc = run_cli(str(path))
        self.assertIn("apiToken", proc.stdout)
        self.assertNotIn("c2VjcmV0LXZhbHVl", proc.stdout)

    def test_helm_template_file_is_flagged_as_partial(self) -> None:
        text = "apiVersion: apps/v1\nkind: Deployment\nmetadata:\n  name: {{ .Release.Name }}\n"
        report = self.scan(self.write("templates/deploy.yaml", text))
        self.assertIn("K-TEMPLATE", self.checks(report))

    def test_inline_flow_containers_are_reported_not_guessed(self) -> None:
        text = ("apiVersion: v1\nkind: Pod\nspec:\n  containers: [{name: a, image: busybox:1}]\n")
        report = self.scan(self.write("flow.yaml", text))
        self.assertIn("K-PARSE", self.checks(report))
        self.assertNotIn("K-PRIV", self.checks(report))


class KubernetesNegativeTests(ScanFixture):
    def test_hardened_deployment_passes_at_high(self) -> None:
        report = self.scan(self.write("good.yaml", HARDENED_DEPLOYMENT))
        self.assertEqual(report["verdict"], "PASS")
        self.assertEqual([f for f in report["findings"] if f["severity"] in ("Critical", "High")], [])

    def test_hardened_deployment_has_no_findings_at_all(self) -> None:
        report = self.scan(self.write("good.yaml", HARDENED_DEPLOYMENT))
        self.assertEqual(report["findings"], [])

    def test_pod_level_run_as_non_root_is_inherited(self) -> None:
        report = self.scan(self.write("good.yaml", HARDENED_DEPLOYMENT))
        self.assertNotIn("K-NONROOT-MISSING", self.checks(report))
        self.assertNotIn("K-SECCOMP-MISSING", self.checks(report))

    def test_block_scalar_text_is_not_structure(self) -> None:
        text = ("apiVersion: v1\nkind: Pod\nspec:\n  containers:\n  - name: a\n    image: busybox:1\n"
                "    command: |\n      echo privileged: true\n      hostNetwork: true\n")
        report = self.scan(self.write("script.yaml", text))
        found = self.checks(report)
        self.assertNotIn("K-PRIV", found)
        self.assertNotIn("K-HOSTNS", found)

    def test_comment_cannot_suppress_a_finding(self) -> None:
        text = INSECURE_DEPLOYMENT.replace("privileged: true",
                                           "privileged: true  # checkov:skip=CKV_K8S_16 approved")
        report = self.scan(self.write("skip.yaml", text))
        self.assertIn("K-PRIV", self.checks(report))

    def test_limits_without_requests_are_not_flagged_as_missing_requests(self) -> None:
        text = HARDENED_DEPLOYMENT.replace("          resources:\n            requests:\n              cpu: 100m\n              memory: 128Mi\n", "          resources:\n")
        report = self.scan(self.write("limits.yaml", text))
        self.assertNotIn("K-RES-REQ", self.checks(report))

    def test_digest_pinned_image_is_not_flagged(self) -> None:
        issues = manifest_scan.image_issues(f"registry.example.com/web:1.4.2@{DIGEST}")
        self.assertEqual(issues, [])

    def test_registry_port_is_not_mistaken_for_a_tag(self) -> None:
        checks = [c for c, *_ in manifest_scan.image_issues("registry.local:5000/app")]
        self.assertIn("K-IMG-UNTAGGED", checks)
        checks = [c for c, *_ in manifest_scan.image_issues("registry.local:5000/app:2.0")]
        self.assertNotIn("K-IMG-UNTAGGED", checks)
        self.assertIn("K-IMG-NODIGEST", checks)

    def test_templated_image_is_unverified_info(self) -> None:
        issues = manifest_scan.image_issues("{{ .Values.image }}")
        self.assertEqual(issues[0][0], "K-IMG-TEMPLATED")
        self.assertEqual(issues[0][1], "Info")


class DockerfileTests(ScanFixture):
    def test_no_user_is_root_likely(self) -> None:
        path = self.write("Dockerfile", "FROM python:3.12-slim@" + DIGEST + "\nCOPY . /app\nCMD [\"python\", \"app.py\"]\n")
        report = self.scan(path)
        root = [f for f in report["findings"] if f["check"] == "K-DF-ROOT"]
        self.assertEqual(len(root), 1)
        self.assertEqual(root[0]["confidence"], "Likely")

    def test_explicit_root_user_is_confirmed(self) -> None:
        path = self.write("Dockerfile", f"FROM alpine:3.20@{DIGEST}\nUSER root\n")
        report = self.scan(path)
        root = [f for f in report["findings"] if f["check"] == "K-DF-ROOT"]
        self.assertEqual(root[0]["confidence"], "Confirmed")

    def test_numeric_non_root_user_passes(self) -> None:
        path = self.write("Dockerfile", f"FROM alpine:3.20@{DIGEST}\nUSER 10001:10001\nCMD [\"app\"]\n")
        report = self.scan(path)
        self.assertNotIn("K-DF-ROOT", self.checks(report))

    def test_root_in_builder_stage_does_not_count_for_final_stage(self) -> None:
        text = (f"FROM golang:1.22@{DIGEST} AS build\nUSER root\nRUN go build\n"
                f"FROM gcr.io/distroless/static@{DIGEST}\nUSER 65532\nCOPY --from=build /app /app\n")
        report = self.scan(self.write("Dockerfile.multi", text))
        self.assertNotIn("K-DF-ROOT", self.checks(report))

    def test_builder_alias_is_not_treated_as_untagged_image(self) -> None:
        text = (f"FROM golang:1.22@{DIGEST} AS build\nRUN go build\n"
                f"FROM build\nUSER 10001\n")
        report = self.scan(self.write("Dockerfile.alias", text))
        self.assertNotIn("K-IMG-UNTAGGED", self.checks(report))

    def test_remote_add_is_flagged(self) -> None:
        text = f"FROM alpine:3.20@{DIGEST}\nUSER 10001\nADD https://example.com/tool.tar.gz /opt/\n"
        report = self.scan(self.write("Dockerfile.add", text))
        self.assertIn("K-DF-ADD-URL", self.checks(report))

    def test_local_add_is_not_flagged(self) -> None:
        text = f"FROM alpine:3.20@{DIGEST}\nUSER 10001\nADD ./vendor.tar.gz /opt/\n"
        report = self.scan(self.write("Dockerfile.localadd", text))
        self.assertNotIn("K-DF-ADD-URL", self.checks(report))

    def test_secret_in_env_is_critical_and_value_not_printed(self) -> None:
        path = self.write("Dockerfile.env", f"FROM alpine:3.20@{DIGEST}\nUSER 10001\n"
                                            "ENV API_TOKEN=tok-live-value-123\n")
        report = self.scan(path)
        secret = [f for f in report["findings"] if f["check"] == "K-DF-SECRET"]
        self.assertEqual(secret[0]["severity"], "Critical")
        proc = run_cli(str(path))
        self.assertNotIn("tok-live-value-123", proc.stdout)
        self.assertIn("API_TOKEN", proc.stdout)

    def test_arg_without_default_is_not_flagged(self) -> None:
        path = self.write("Dockerfile.arg", f"FROM alpine:3.20@{DIGEST}\nUSER 10001\nARG API_TOKEN\n")
        report = self.scan(path)
        self.assertNotIn("K-DF-SECRET", self.checks(report))

    def test_apt_without_flags_or_cleanup_is_flagged(self) -> None:
        text = f"FROM debian:12@{DIGEST}\nUSER 10001\nRUN apt-get update && apt-get install -y curl\n"
        report = self.scan(self.write("Dockerfile.apt", text))
        found = self.checks(report)
        self.assertIn("K-DF-APT-REC", found)
        self.assertIn("K-DF-APT-CLEAN", found)

    def test_apt_with_flags_and_cleanup_in_same_run_passes(self) -> None:
        text = (f"FROM debian:12@{DIGEST}\nUSER 10001\n"
                "RUN apt-get update \\\n && apt-get install -y --no-install-recommends curl \\\n"
                " && rm -rf /var/lib/apt/lists/*\n")
        report = self.scan(self.write("Dockerfile.aptok", text))
        found = self.checks(report)
        self.assertNotIn("K-DF-APT-REC", found)
        self.assertNotIn("K-DF-APT-CLEAN", found)


class CliContractTests(ScanFixture):
    def test_help_exits_zero(self) -> None:
        proc = run_cli("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("--fail-on", proc.stdout)

    def test_missing_path_exits_three(self) -> None:
        proc = run_cli(str(self.tmp / "nope.yaml"))
        self.assertEqual(proc.returncode, 3)

    def test_directory_without_manifests_exits_three(self) -> None:
        (self.tmp / "readme.txt").write_text("nothing here", encoding="utf-8")
        proc = run_cli(str(self.tmp))
        self.assertEqual(proc.returncode, 3)

    def test_findings_at_threshold_exit_one_and_below_exit_zero(self) -> None:
        path = self.write("deploy.yaml", INSECURE_DEPLOYMENT)
        self.assertEqual(run_cli(str(path)).returncode, 1)
        self.assertEqual(run_cli(str(path), "--fail-on", "Critical").returncode, 1)
        ok = self.write("good.yaml", HARDENED_DEPLOYMENT)
        self.assertEqual(run_cli(str(ok)).returncode, 0)

    def test_out_writes_only_the_named_file(self) -> None:
        path = self.write("deploy.yaml", INSECURE_DEPLOYMENT)
        out_dir = self.tmp / "out"
        out_dir.mkdir()
        report_file = out_dir / "report.txt"
        before = sorted(str(p) for p in self.tmp.rglob("*"))
        proc = run_cli(str(path), "--out", str(report_file))
        self.assertIn(proc.returncode, (0, 1))
        self.assertTrue(report_file.is_file())
        self.assertIn("K-PRIV", report_file.read_text(encoding="utf-8"))
        after = sorted(str(p) for p in self.tmp.rglob("*") if p != report_file)
        self.assertEqual(before, after)

    def test_out_into_missing_directory_is_usage_error(self) -> None:
        path = self.write("good.yaml", HARDENED_DEPLOYMENT)
        proc = run_cli(str(path), "--out", str(self.tmp / "missing" / "r.txt"))
        self.assertEqual(proc.returncode, 2)

    def test_symlinks_are_not_followed(self) -> None:
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks unavailable")
        target = self.write("real/deploy.yaml", INSECURE_DEPLOYMENT)
        link_dir = self.tmp / "scan"
        link_dir.mkdir()
        try:
            os.symlink(target, link_dir / "link.yaml")
        except OSError:
            self.skipTest("cannot create symlinks here")
        # The only candidate is a symlink, so nothing is scanned: exit 3, no findings.
        proc = run_cli(str(link_dir))
        self.assertEqual(proc.returncode, 3)
        self.assertNotIn("K-PRIV", proc.stdout)
        # A real file next to the link is scanned; the link itself is not.
        (link_dir / "real.yaml").write_text(INSECURE_DEPLOYMENT, encoding="utf-8")
        report = self.scan(link_dir)
        self.assertEqual(report["files_scanned"], [str(link_dir / "real.yaml")])
        self.assertTrue(any("symlink" in s for s in report["files_skipped"]))

    def test_scanner_writes_nothing_inside_scanned_tree(self) -> None:
        self.write("deploy.yaml", INSECURE_DEPLOYMENT)
        before = sorted(str(p) for p in self.tmp.rglob("*"))
        run_cli(str(self.tmp))
        after = sorted(str(p) for p in self.tmp.rglob("*"))
        self.assertEqual(before, after)

    def test_text_report_has_limits_section(self) -> None:
        path = self.write("good.yaml", HARDENED_DEPLOYMENT)
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = manifest_scan.main([str(path)])
        self.assertIn(code, (0, 1))
        self.assertIn("Limits of this scan", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
