"""Tests for skills/seo-audit/scripts/check_redirects.py.

Offline tests use fixtures/redirects.csv and fixtures/responses.json, plus small maps
written to temporary folders. The live-mode test serves redirects from 127.0.0.1, so
no test reaches the internet.

Run from the repository root:
    python3 -m unittest discover -s evals/seo-audit -t evals/seo-audit
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "seo-audit" / "scripts" / "check_redirects.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

_spec = importlib.util.spec_from_file_location("check_redirects", SCRIPT)
check_redirects = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = check_redirects
assert _spec.loader is not None
_spec.loader.exec_module(check_redirects)


def run_cli(*args: str) -> subprocess.CompletedProcess:
    command = [sys.executable, str(SCRIPT), *args]
    return subprocess.run(command, timeout=60, text=True, capture_output=True)


def json_report(*args: str) -> tuple[int, dict]:
    result = run_cli(*args, "--json")
    return result.returncode, json.loads(result.stdout) if result.stdout.strip() else {}


def write(directory: Path, name: str, text: str) -> Path:
    path = directory / name
    path.write_text(text, encoding="utf-8")
    return path


class FixtureMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.code, cls.report = json_report("--map", str(FIXTURES / "redirects.csv"),
                                           "--responses", str(FIXTURES / "responses.json"),
                                           "--base", "https://old.example")
        cls.issues = {r["old"].rsplit("/", 1)[1]: " | ".join(r["issues"]) for r in cls.report["results"]}

    def test_exit_one(self) -> None:
        self.assertEqual(self.code, 1)

    def test_one_permanent_hop_passes(self) -> None:
        self.assertEqual(self.issues["1"], "")

    def test_chain(self) -> None:
        self.assertIn("chain: 2 hops", self.issues["2"])

    def test_temporary_code(self) -> None:
        self.assertIn("not permanent: uses 302", self.issues["3"])

    def test_wrong_target(self) -> None:
        self.assertIn("wrong target", self.issues["4"])

    def test_loop_reported_alone(self) -> None:
        self.assertTrue(self.issues["5"].startswith("loop"))
        self.assertNotIn("chain", self.issues["5"])

    def test_off_host_is_not_followed(self) -> None:
        self.assertIn("off-host", self.issues["6"])

    def test_old_url_still_serving(self) -> None:
        self.assertIn("not redirected", self.issues["7"])

    def test_target_not_200(self) -> None:
        self.assertIn("target status", self.issues["8"])
        self.assertNotIn("not permanent", self.issues["8"])  # 308 is permanent

    def test_counts(self) -> None:
        self.assertEqual((self.report["rows"], self.report["passed"], self.report["failed"]), (8, 1, 7))


class SmallMaps(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_all_pass_exits_zero(self) -> None:
        mapping = write(self.dir, "map.csv", "https://a.example/x,https://b.example/y\n")
        responses = write(self.dir, "r.json", json.dumps({
            "https://a.example/x": {"status": 308, "location": "https://b.example/y"},
            "https://b.example/y": {"status": 200},
        }))
        result = run_cli("--map", str(mapping), "--responses", str(responses))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("passed: 1", result.stdout)

    def test_relative_location_resolved_against_request(self) -> None:
        mapping = write(self.dir, "map.csv", "/old,/new\n")
        responses = write(self.dir, "r.json", json.dumps({
            "/old": {"status": 301, "location": "new"},
            "/new": {"status": 200},
        }))
        code, report = json_report("--map", str(mapping), "--responses", str(responses), "--base", "https://a.example")
        self.assertEqual(code, 0, report)

    def test_trailing_slash_option(self) -> None:
        mapping = write(self.dir, "map.csv", "/old,/new/\n")
        responses = write(self.dir, "r.json", json.dumps({
            "/old": {"status": 301, "location": "/new"},
            "/new": {"status": 200},
        }))
        args = ["--map", str(mapping), "--responses", str(responses), "--base", "https://a.example"]
        self.assertEqual(run_cli(*args).returncode, 1)
        self.assertEqual(run_cli(*args, "--trailing-slash-equal").returncode, 0)

    def test_unknown_response_is_reported_not_guessed(self) -> None:
        mapping = write(self.dir, "map.csv", "/old,/new\n")
        responses = write(self.dir, "r.json", json.dumps({"/old": {"status": 301, "location": "/new"}}))
        code, report = json_report("--map", str(mapping), "--responses", str(responses), "--base", "https://a.example")
        self.assertEqual(code, 1)
        self.assertIn("unknown", report["results"][0]["issues"][0])

    def test_map_problems(self) -> None:
        mapping = write(self.dir, "map.csv", "\n".join([
            "old,new",
            "/a,/b",          # chain inside the map: /b is also a source
            "/b,/c",
            "/d,/d",          # self-redirect
            "/e,/f",
            "/e,/g",          # conflict
            "/h,/i",
            "/h,/i",          # duplicate
            "/j,/k",
            "/k,/j",          # loop inside the map
        ]) + "\n")
        problems = check_redirects.map_problems(check_redirects.read_map(mapping, "https://a.example", False))
        kinds = sorted({p["kind"] for p in problems})
        self.assertEqual(kinds, ["conflict", "duplicate", "map-chain", "map-loop", "self-redirect"])
        chain = [p for p in problems if p["kind"] == "map-chain"][0]
        self.assertIn("https://a.example/c", chain["detail"])

    def test_header_row_and_comments_skipped(self) -> None:
        mapping = write(self.dir, "map.csv", "old,new\n# comment\n\n/a,/b\n")
        rows = check_redirects.read_map(mapping, "https://a.example", False)
        self.assertEqual([r["line"] for r in rows], [4])

    def test_too_many_hops(self) -> None:
        mapping = write(self.dir, "map.csv", "/0,/9\n")
        responses = {f"/{i}": {"status": 301, "location": f"/{i + 1}"} for i in range(9)}
        responses["/9"] = {"status": 200}
        path = write(self.dir, "r.json", json.dumps(responses))
        code, report = json_report("--map", str(mapping), "--responses", str(path),
                                   "--base", "https://a.example", "--max-hops", "3")
        self.assertEqual(code, 1)
        self.assertIn("too many hops", report["results"][0]["issues"][0])


class BadInput(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_path_without_base_exits_two(self) -> None:
        mapping = write(self.dir, "map.csv", "/a,/b\n")
        responses = write(self.dir, "r.json", "{}")
        self.assertEqual(run_cli("--map", str(mapping), "--responses", str(responses)).returncode, 2)

    def test_malformed_row_exits_two(self) -> None:
        mapping = write(self.dir, "map.csv", "/a\n")
        responses = write(self.dir, "r.json", "{}")
        result = run_cli("--map", str(mapping), "--responses", str(responses), "--base", "https://a.example")
        self.assertEqual(result.returncode, 2)
        self.assertIn("line 1", result.stderr)

    def test_bad_response_json_exits_two(self) -> None:
        mapping = write(self.dir, "map.csv", "/a,/b\n")
        responses = write(self.dir, "r.json", '{"/a": {"status": "301"}}')
        result = run_cli("--map", str(mapping), "--responses", str(responses), "--base", "https://a.example")
        self.assertEqual(result.returncode, 2)

    def test_credentials_refused(self) -> None:
        userinfo = "u:p" + "\N{COMMERCIAL AT}"  # built at run time so the file holds no address-shaped text
        mapping = write(self.dir, "map.csv", f"https://{userinfo}a.example/a,https://a.example/b\n")
        responses = write(self.dir, "r.json", "{}")
        self.assertEqual(run_cli("--map", str(mapping), "--responses", str(responses)).returncode, 2)

    def test_live_needs_allowed_hosts(self) -> None:
        mapping = write(self.dir, "map.csv", "https://a.example/a,https://a.example/b\n")
        result = run_cli("--map", str(mapping), "--live")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--allow-host", result.stderr)

    def test_live_refuses_unlisted_old_host(self) -> None:
        mapping = write(self.dir, "map.csv", "https://a.example/a,https://b.example/b\n")
        result = run_cli("--map", str(mapping), "--live", "--allow-host", "b.example")
        self.assertEqual(result.returncode, 2)
        self.assertIn("a.example", result.stderr)

    def test_help_works(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


class _Redirector(BaseHTTPRequestHandler):
    routes: dict = {}
    seen: list = []

    def _answer(self) -> None:
        type(self).seen.append((self.command, self.path))
        status, location = self.routes.get(self.path, (404, None))
        if self.command == "HEAD" and self.path == "/head-refused":
            status, location = 405, None
        headers = {"Content-Length": "0"}
        if location:
            headers["Location"] = location
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()

    def do_HEAD(self) -> None:  # noqa: N802
        self._answer()

    def do_GET(self) -> None:  # noqa: N802
        self._answer()

    def log_message(self, *args) -> None:
        pass


class LiveOnLoopback(unittest.TestCase):
    def test_live_mode_follows_by_hand_and_stays_on_allowed_hosts(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Redirector)
        port = server.server_address[1]
        origin = f"http://127.0.0.1:{port}"
        _Redirector.seen = []
        _Redirector.routes = {
            "/good": (301, "/new-good"),
            "/new-good": (200, None),
            "/temp": (307, "/new-temp"),
            "/new-temp": (200, None),
            "/away": (301, "https://elsewhere.example/landing"),
            "/head-refused": (301, "/new-head"),
            "/new-head": (200, None),
        }
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                mapping = write(Path(tmp), "map.csv", "\n".join([
                    "/good,/new-good",
                    "/temp,/new-temp",
                    "/away,/new-away",
                    "/head-refused,/new-head",
                ]) + "\n")
                code, report = json_report("--map", str(mapping), "--base", origin, "--live",
                                           "--allow-host", f"127.0.0.1:{port}")
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(code, 1)
        by_old = {r["old"].rsplit("/", 1)[1]: r for r in report["results"]}
        self.assertTrue(by_old["good"]["ok"], by_old["good"])
        self.assertIn("not permanent: uses 307", by_old["temp"]["issues"][0])
        self.assertIn("off-host", by_old["away"]["issues"][0])
        self.assertTrue(by_old["head-refused"]["ok"], by_old["head-refused"])
        self.assertIn(("GET", "/head-refused"), _Redirector.seen)
        self.assertTrue(all(method in ("HEAD", "GET") for method, _ in _Redirector.seen))


if __name__ == "__main__":
    unittest.main()
