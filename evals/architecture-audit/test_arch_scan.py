"""Tests for skills/architecture-audit/scripts/arch_scan.py.

Fixtures are built in temporary directories inside each test. Positive
fixtures must produce a finding; negative fixtures must not.

Run from the repository root:
    python3 -m unittest discover -s evals/architecture-audit
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "architecture-audit" / "scripts" / "arch_scan.py"

_spec = importlib.util.spec_from_file_location("arch_scan", SCRIPT)
arch_scan = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = arch_scan
assert _spec.loader is not None
_spec.loader.exec_module(arch_scan)

HAS_GIT = shutil.which("git") is not None


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def opts(**overrides) -> dict:
    base = {
        "since": "12 months ago", "top": 20, "min_commits": 3, "exclude": [],
        "adr_dir": [], "include_lazy": False,
    }
    base.update(overrides)
    return base


def scan(root: Path, **overrides) -> dict:
    return arch_scan.scan(str(root), opts(**overrides))


def run_cli(args: list) -> tuple:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT)] + args,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", check=False,
    )
    return proc.returncode, proc.stdout, proc.stderr


def git(root: Path, args: list, email: str = "dev@example.com") -> None:
    env = dict(os.environ)
    env.update({
        "GIT_AUTHOR_NAME": "dev", "GIT_AUTHOR_EMAIL": email,
        "GIT_COMMITTER_NAME": "dev", "GIT_COMMITTER_EMAIL": email,
    })
    subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"] + args,
        cwd=str(root), env=env, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )


class PythonCycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_eager_cycle_is_detected(self) -> None:
        write(self.tmp, "pkg/__init__.py", "")
        write(self.tmp, "pkg/a.py", "from pkg.b import thing\n")
        write(self.tmp, "pkg/b.py", "from pkg.a import other\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["python"], [["pkg/a.py", "pkg/b.py"]])

    def test_relative_import_cycle_is_detected(self) -> None:
        write(self.tmp, "pkg/__init__.py", "")
        write(self.tmp, "pkg/x.py", "from . import y\n")
        write(self.tmp, "pkg/y.py", "from .x import z\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["python"], [["pkg/x.py", "pkg/y.py"]])

    def test_src_layout_is_resolved(self) -> None:
        write(self.tmp, "src/app/__init__.py", "")
        write(self.tmp, "src/app/a.py", "import app.b\n")
        write(self.tmp, "src/app/b.py", "from app import a\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["python"], [["src/app/a.py", "src/app/b.py"]])

    def test_acyclic_python_has_no_cycle(self) -> None:
        write(self.tmp, "pkg/__init__.py", "")
        write(self.tmp, "pkg/a.py", "from pkg.b import thing\nimport json\n")
        write(self.tmp, "pkg/b.py", "thing = 1\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["python"], [])
        self.assertGreaterEqual(rep["cycles"]["python_external_or_unresolved_imports"], 1)

    def test_function_level_import_is_lazy_and_excluded_by_default(self) -> None:
        write(self.tmp, "pkg/__init__.py", "")
        write(self.tmp, "pkg/a.py", "from pkg.b import thing\n")
        write(self.tmp, "pkg/b.py", "def f():\n    from pkg.a import other\n    return other\n")
        self.assertEqual(scan(self.tmp)["cycles"]["python"], [])
        self.assertEqual(scan(self.tmp, include_lazy=True)["cycles"]["python"], [["pkg/a.py", "pkg/b.py"]])

    def test_type_checking_import_is_excluded_by_default(self) -> None:
        write(self.tmp, "pkg/__init__.py", "")
        write(self.tmp, "pkg/a.py", "from pkg.b import thing\n")
        write(self.tmp, "pkg/b.py",
              "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from pkg.a import Other\n")
        self.assertEqual(scan(self.tmp)["cycles"]["python"], [])
        self.assertEqual(scan(self.tmp, include_lazy=True)["cycles"]["python"], [["pkg/a.py", "pkg/b.py"]])

    def test_syntax_error_is_recorded_and_does_not_stop_the_scan(self) -> None:
        write(self.tmp, "pkg/__init__.py", "")
        write(self.tmp, "pkg/broken.py", "def (:\n")
        write(self.tmp, "pkg/ok.py", "import json\n")
        rep = scan(self.tmp)
        reasons = {(s["path"], s["reason"]) for s in rep["scope"]["skipped"]}
        self.assertIn(("pkg/broken.py", "syntax_error"), reasons)
        self.assertEqual(rep["scope"]["python_files"], 3)


class JsCycleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_cycle_through_index_file_is_detected(self) -> None:
        write(self.tmp, "src/a.ts", "import { b } from './lib';\nexport const a = 1;\n")
        write(self.tmp, "src/lib/index.ts", "export { a } from '../a';\nexport const b = 2;\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["js_ts"], [["src/a.ts", "src/lib/index.ts"]])

    def test_require_and_js_extension_rewrite_are_resolved(self) -> None:
        write(self.tmp, "a.js", "const b = require('./b.js');\nmodule.exports = 1;\n")
        write(self.tmp, "b.ts", "import type { X } from './a';\nexport type Y = X;\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["js_ts"], [["a.js", "b.ts"]])

    def test_acyclic_js_with_packages_has_no_cycle(self) -> None:
        write(self.tmp, "src/app.tsx", "import React from 'react';\nimport { x } from './util';\n")
        write(self.tmp, "src/util.ts", "export const x = 1;\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["js_ts"], [])
        self.assertEqual(rep["cycles"]["js_package_imports_ignored"], 1)

    def test_commented_out_import_creates_no_edge(self) -> None:
        write(self.tmp, "a.ts", "// import { b } from './b';\nexport const a = 1;\n")
        write(self.tmp, "b.ts", "import { a } from './a';\nexport const b = 1;\n")
        self.assertEqual(scan(self.tmp)["cycles"]["js_ts"], [])

    def test_alias_import_is_counted_not_resolved(self) -> None:
        write(self.tmp, "a.ts", "import { x } from '@/lib/x';\nexport const a = x;\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["cycles"]["js_alias_imports_not_resolved"], 1)
        self.assertEqual(rep["cycles"]["js_ts"], [])


class ListingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_largest_files_are_ranked_by_line_count(self) -> None:
        write(self.tmp, "small.py", "x = 1\n")
        write(self.tmp, "big.py", "x = 1\n" * 50)
        write(self.tmp, "mid.py", "x = 1\n" * 10)
        rep = scan(self.tmp, top=2)
        self.assertEqual([r["path"] for r in rep["largest_files"]], ["big.py", "mid.py"])
        self.assertEqual(rep["largest_files"][0]["lines"], 50)

    def test_skipped_directories_are_not_scanned(self) -> None:
        write(self.tmp, "node_modules/lib/huge.js", "x\n" * 999)
        write(self.tmp, "app.js", "x\n")
        rep = scan(self.tmp)
        self.assertEqual([r["path"] for r in rep["largest_files"]], ["app.js"])

    def test_symlink_outside_repo_is_not_followed(self) -> None:
        outside = Path(tempfile.mkdtemp())
        try:
            secret_like = outside / "outside.py"
            secret_like.write_text("x = 1\n" * 500, encoding="utf-8")
            try:
                os.symlink(str(secret_like), str(self.tmp / "link.py"))
            except (OSError, NotImplementedError):
                self.skipTest("symlinks not supported here")
            rep = scan(self.tmp)
            self.assertNotIn("link.py", [r["path"] for r in rep["largest_files"]])
        finally:
            shutil.rmtree(outside, ignore_errors=True)


class NetworkAndRetryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_python_call_without_timeout_is_flagged_and_multiline_timeout_is_not(self) -> None:
        write(self.tmp, "client.py",
              "import requests\n"
              "def bad(url):\n    return requests.get(url)\n"
              "def good(url):\n    return requests.get(\n        url,\n        timeout=5,\n    )\n")
        hits = scan(self.tmp)["network_calls"]["hits"]
        flags = {h["line"]: h["timeout_or_signal_hint"] for h in hits}
        self.assertEqual(flags, {3: False, 5: True})

    def test_js_fetch_with_and_without_signal(self) -> None:
        write(self.tmp, "api.ts",
              "export const a = () => fetch('/x');\n"
              "export const b = () => fetch('/y', { signal: AbortSignal.timeout(3000) });\n")
        rep = scan(self.tmp)
        self.assertEqual(rep["network_calls"]["without_timeout_or_signal_hint"], 1)
        self.assertEqual(rep["summary"]["network_calls_without_timeout_hint"], 1)

    def test_retry_without_backoff_is_listed_and_retry_with_backoff_is_not(self) -> None:
        write(self.tmp, "bad_retry.py", "max_attempts = 5\nfor _ in range(max_attempts):\n    pass\n")
        write(self.tmp, "good_retry.py",
              "max_attempts = 5\nimport time\nfor i in range(max_attempts):\n    time.sleep(2 ** i)\n")
        paths = [r["path"] for r in scan(self.tmp)["retry_without_backoff_hint"]]
        self.assertEqual(paths, ["bad_retry.py"])

    def test_secret_shaped_value_is_never_printed(self) -> None:
        fake = "FAKE-TEST-TOKEN-VALUE-0042"
        write(self.tmp, "auth.py",
              "import requests\n"
              f"def call():\n    return requests.get('https://example.com', headers={{'Authorization': '{fake}'}})\n")
        code, out, err = run_cli([str(self.tmp)])
        self.assertEqual(code, 0)
        self.assertNotIn(fake, out)
        self.assertNotIn(fake, err)


class AdrTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_adr_hygiene_counts(self) -> None:
        adr = self.tmp / "docs" / "adr"
        write(self.tmp, "docs/adr/README.md", "# Index\n")
        write(self.tmp, "docs/adr/0001-use-postgres.md",
              "# 1. Use Postgres\n\n## Status\n\nAccepted\n\n## Context\nText.\n")
        write(self.tmp, "docs/adr/0002-queue.md", "# 2. Queue\n\n## Context\nNo status here.\n")
        write(self.tmp, "docs/adr/0003-old-cache.md",
              "# 3. Cache\n\n## Status\n\nSuperseded\n\nSee the newer decision.\n")
        self.assertTrue(adr.is_dir())
        rep = scan(self.tmp)["adr"]
        self.assertEqual(rep["dirs_found"], ["docs/adr"])
        self.assertEqual(rep["adr_files"], 3)
        self.assertEqual(rep["missing_status"], ["docs/adr/0002-queue.md"])
        self.assertEqual(rep["superseded_without_link"], ["docs/adr/0003-old-cache.md"])
        self.assertEqual(rep["status_counts"], {"accepted": 1, "missing": 1, "superseded": 1})

    def test_no_adr_directory_is_reported_not_fatal(self) -> None:
        write(self.tmp, "app.py", "x = 1\n")
        rep = scan(self.tmp)["adr"]
        self.assertEqual(rep["dirs_found"], [])
        self.assertIn("no ADR directory", rep["note"])

    def test_inline_status_line_is_read(self) -> None:
        write(self.tmp, "decisions/0001-x.md", "# X\n\n- Status: proposed\n")
        rep = scan(self.tmp)["adr"]
        self.assertEqual(rep["status_counts"], {"proposed": 1})
        self.assertEqual(rep["dirs_found"], ["decisions"])


@unittest.skipUnless(HAS_GIT, "git is not installed")
class GitHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        git(self.tmp, ["init", "-q"])

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _commit(self, rel: str, text: str, email: str, msg: str) -> None:
        write(self.tmp, rel, text)
        git(self.tmp, ["add", rel], email=email)
        git(self.tmp, ["commit", "-q", "-m", msg], email=email)

    def test_hotspot_single_author_and_shared_files(self) -> None:
        a, b = "alice@example.com", "bob@example.com"
        for i in range(4):
            self._commit("hot.py", "x = 1\n" * (i + 2), a, f"hot {i}")
        for i in range(3):
            self._commit("solo.py", f"y = {i}\n" * 5, a, f"solo {i}")
        for i in range(4):
            self._commit("shared.py", f"z = {i}\n", a if i % 2 else b, f"shared {i}")
        rep = scan(self.tmp)
        git_info = rep["git"]
        self.assertTrue(git_info["available"])
        self.assertEqual(git_info["commits_scanned"], 11)
        hot_paths = [h["path"] for h in rep["hotspots"]]
        self.assertEqual(hot_paths[0], "hot.py")
        singles = [r["path"] for r in rep["single_author_files"]]
        self.assertIn("solo.py", singles)
        self.assertNotIn("shared.py", singles)
        shared = next(h for h in rep["hotspots"] if h["path"] == "shared.py")
        self.assertEqual(shared["distinct_authors"], 2)
        self.assertFalse(shared["dominant_author_flag"])
        hot = next(h for h in rep["hotspots"] if h["path"] == "hot.py")
        self.assertTrue(hot["dominant_author_flag"])

    def test_author_emails_are_not_printed(self) -> None:
        self._commit("a.py", "x = 1\n", "private.person@example.com", "one")
        self._commit("a.py", "x = 2\n", "private.person@example.com", "two")
        self._commit("a.py", "x = 3\n", "private.person@example.com", "three")
        code, out, _ = run_cli([str(self.tmp)])
        self.assertEqual(code, 0)
        self.assertNotIn("private.person", out)
        self.assertIn("a-", out)

    def test_adr_commit_count_comes_from_git(self) -> None:
        self._commit("docs/adr/0001-x.md", "# X\n\n## Status\n\nProposed\n", "a@example.com", "propose")
        self._commit("docs/adr/0001-x.md", "# X\n\n## Status\n\nAccepted\n", "a@example.com", "accept")
        rep = scan(self.tmp)["adr"]
        self.assertEqual(rep["accepted_with_multiple_commits"], [{"path": "docs/adr/0001-x.md", "commits": 2}])


class GitAbsentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_plain_directory_is_scanned_without_git(self) -> None:
        write(self.tmp, "a.py", "import b\n")
        write(self.tmp, "b.py", "import a\n")
        rep = scan(self.tmp)
        self.assertFalse(rep["git"]["available"])
        self.assertTrue(rep["git"]["reason"])
        self.assertEqual(rep["hotspots"], [])
        self.assertEqual(rep["cycles"]["python"], [["a.py", "b.py"]])


class NoExecutionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_module_level_code_is_never_run(self) -> None:
        marker = self.tmp / "marker-was-written.txt"
        repo = self.tmp / "repo"
        write(repo, "side_effect.py",
              f"open({str(marker)!r}, 'w').write('ran')\nraise SystemExit(9)\n")
        write(repo, "setup_like.js",
              "require('fs');\nprocess.exit(9);\n")
        code, _, _ = run_cli([str(repo)])
        self.assertEqual(code, 0)
        self.assertFalse(marker.exists())


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.repo = self.tmp / "repo"
        self.repo.mkdir()

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_help_exits_zero(self) -> None:
        code, out, _ = run_cli(["--help"])
        self.assertEqual(code, 0)
        self.assertIn("--fail-on-cycles", out)

    def test_missing_repo_exits_two(self) -> None:
        code, _, err = run_cli([str(self.tmp / "does-not-exist")])
        self.assertEqual(code, 2)
        self.assertIn("not a directory", err)

    def test_clean_repo_exits_zero_and_cycle_exits_one_with_flag(self) -> None:
        write(self.repo, "a.py", "import json\n")
        self.assertEqual(run_cli(["--fail-on-cycles", str(self.repo)])[0], 0)
        write(self.repo, "pkg/__init__.py", "")
        write(self.repo, "pkg/x.py", "from pkg import y\n")
        write(self.repo, "pkg/y.py", "from pkg import x\n")
        self.assertEqual(run_cli(["--fail-on-cycles", str(self.repo)])[0], 1)
        self.assertEqual(run_cli([str(self.repo)])[0], 0)

    def test_out_inside_repo_is_refused(self) -> None:
        write(self.repo, "a.py", "x = 1\n")
        code, _, err = run_cli([str(self.repo), "--out", str(self.repo / "report.json")])
        self.assertEqual(code, 2)
        self.assertIn("outside", err)
        self.assertFalse((self.repo / "report.json").exists())

    def test_out_outside_repo_writes_json_and_markdown(self) -> None:
        write(self.repo, "a.py", "x = 1\n")
        out_json = self.tmp / "report.json"
        code, _, _ = run_cli([str(self.repo), "--out", str(out_json)])
        self.assertEqual(code, 0)
        data = json.loads(out_json.read_text(encoding="utf-8"))
        self.assertEqual(data["tool"], "arch_scan")
        self.assertEqual(data["schema_version"], 1)
        out_md = self.tmp / "report.md"
        code, _, _ = run_cli([str(self.repo), "--format", "markdown", "--out", str(out_md)])
        self.assertEqual(code, 0)
        text = out_md.read_text(encoding="utf-8")
        self.assertIn("## Import cycles", text)
        self.assertIn("## ADRs", text)

    def test_report_does_not_contain_absolute_repo_path(self) -> None:
        write(self.repo, "a.py", "x = 1\n")
        _, out, _ = run_cli([str(self.repo)])
        self.assertNotIn(str(self.tmp), out)
        self.assertEqual(json.loads(out)["repo_name"], "repo")

    def test_invalid_adr_dir_is_refused(self) -> None:
        write(self.repo, "a.py", "x = 1\n")
        self.assertEqual(run_cli([str(self.repo), "--adr-dir", "../elsewhere"])[0], 2)
        self.assertEqual(run_cli([str(self.repo), "--top", "0"])[0], 2)


if __name__ == "__main__":
    unittest.main()
