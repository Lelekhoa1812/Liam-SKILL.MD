"""Tests for skills/seo-audit/scripts/link_graph.py.

The site-folder tests use the checked-in fixture under fixtures/site. The URL-mode
tests inject a fake fetcher, and one test serves a tiny site from 127.0.0.1, so no
test reaches the internet.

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
SCRIPT = ROOT / "skills" / "seo-audit" / "scripts" / "link_graph.py"
FIXTURE_SITE = Path(__file__).resolve().parent / "fixtures" / "site"

_spec = importlib.util.spec_from_file_location("link_graph", SCRIPT)
link_graph = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = link_graph
assert _spec.loader is not None
_spec.loader.exec_module(link_graph)


def run_cli(*args: str) -> subprocess.CompletedProcess:
    command = [sys.executable, str(SCRIPT), *args]
    return subprocess.run(command, timeout=60, text=True, capture_output=True)


def report_for(*args: str) -> tuple[int, dict]:
    result = run_cli(*args, "--json")
    return result.returncode, json.loads(result.stdout) if result.stdout.strip() else {}


class NormalisePath(unittest.TestCase):
    def test_spellings_of_one_page_collapse(self) -> None:
        for spelling in ["/about", "/about/", "/about.html", "/about/index.html", "/about//", "/about.HTML"]:
            self.assertEqual(link_graph.normalise_path(spelling), "/about", spelling)
        self.assertEqual(link_graph.normalise_path("/index.html"), "/")
        self.assertEqual(link_graph.normalise_path(""), "/")

    def test_percent_encoding_is_decoded(self) -> None:
        self.assertEqual(link_graph.normalise_path("/a%20b.html"), "/a b")


class SiteFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.code, cls.report = report_for("--site", str(FIXTURE_SITE), "--base-url",
                                          "https://www.example.com", "--max-depth", "3")

    def test_exit_one_when_findings(self) -> None:
        self.assertEqual(self.code, 1)

    def test_counts_pages_once_per_spelling(self) -> None:
        self.assertEqual(self.report["pages"], 12)

    def test_broken_link_is_reported_with_source(self) -> None:
        broken = self.report["broken_links"]
        self.assertEqual(len(broken), 1)
        self.assertEqual(broken[0]["from"], "/docs")
        self.assertEqual(broken[0]["to"], "/docs/retired-page")

    def test_existing_asset_link_is_not_broken(self) -> None:
        self.assertNotIn("/img/chart.png", [b.get("to") for b in self.report["broken_links"]])

    def test_orphan_and_unreachable_are_separate(self) -> None:
        self.assertEqual(self.report["orphans"], ["/landing-old"])
        self.assertEqual(self.report["unreachable_from_home"], ["/island-a", "/island-b"])

    def test_error_page_excluded_by_default(self) -> None:
        self.assertNotIn("/404", self.report["orphans"])

    def test_absolute_link_to_base_url_counts_as_internal(self) -> None:
        depths = {d["page"]: d["depth"] for d in self.report["deepest_pages"]}
        self.assertEqual(self.report["depth_histogram"]["1"], 3)  # docs, blog, pricing
        self.assertEqual(depths["/docs/expert"], 4)

    def test_external_links_ignored_and_other_schemes_skipped(self) -> None:
        self.assertEqual(self.report["external_links_ignored"], 1)

    def test_too_deep_respects_max_depth(self) -> None:
        self.assertEqual(self.report["too_deep"], [{"page": "/docs/expert", "depth": 4}])

    def test_nofollow_internal_link_is_a_warning(self) -> None:
        self.assertEqual(self.report["nofollow_internal_links"], [{"from": "/pricing", "to": "/docs/setup"}])

    def test_noindex_page_listed(self) -> None:
        self.assertEqual(self.report["noindex_pages"], ["/blog/first-post"])

    def test_findings_total(self) -> None:
        # 1 broken + 1 orphan + 2 unreachable + 1 too deep
        self.assertEqual(self.report["findings"], 5)

    def test_absolute_links_count_as_external_when_no_base_url_given(self) -> None:
        _, report = report_for("--site", str(FIXTURE_SITE))
        self.assertIn("/pricing", report["orphans"])
        self.assertEqual(report["external_links_ignored"], 2)

    def test_no_default_excludes_reports_error_page(self) -> None:
        _, report = report_for("--site", str(FIXTURE_SITE), "--no-default-excludes")
        self.assertIn("/404", report["orphans"])

    def test_custom_exclude(self) -> None:
        _, report = report_for("--site", str(FIXTURE_SITE), "--base-url", "https://www.example.com",
                               "--exclude", "/island-*", "--exclude", "/landing-*")
        self.assertEqual(report["orphans"], [])
        self.assertEqual(report["unreachable_from_home"], [])

    def test_text_output_mentions_each_section(self) -> None:
        result = run_cli("--site", str(FIXTURE_SITE), "--base-url", "https://www.example.com")
        for heading in ["Broken internal links: 1", "Orphan pages", "Click depth from home", "Result:"]:
            self.assertIn(heading, result.stdout)


class CleanSite(unittest.TestCase):
    def test_clean_site_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text('<a href="/a">a</a><a href="b.html">b</a>', encoding="utf-8")
            (root / "a.html").write_text('<a href="/">home</a>', encoding="utf-8")
            (root / "b.html").write_text('<base href="/sub/"><a href="c">c</a>', encoding="utf-8")
            (root / "sub").mkdir()
            (root / "sub" / "c.html").write_text("<p>c</p>", encoding="utf-8")
            result = run_cli("--site", tmp, "--max-depth", "2")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("Result: 0 finding(s)", result.stdout)

    def test_malformed_href_is_broken(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "index.html").write_text('<a href="http://[bad">x</a>', encoding="utf-8")
            code, report = report_for("--site", tmp)
            self.assertEqual(code, 1)
            self.assertEqual(report["broken_links"][0]["reason"], "malformed URL")


class BadInput(unittest.TestCase):
    def test_missing_folder_exits_two(self) -> None:
        self.assertEqual(run_cli("--site", "/nonexistent-folder-for-test").returncode, 2)

    def test_folder_without_html_exits_two(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "notes.txt").write_text("x", encoding="utf-8")
            self.assertEqual(run_cli("--site", tmp).returncode, 2)

    def test_missing_home_exits_two(self) -> None:
        result = run_cli("--site", str(FIXTURE_SITE), "--home", "/nope")
        self.assertEqual(result.returncode, 2)
        self.assertIn("home page not found", result.stderr)

    def test_url_mode_refuses_without_allow_network(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            urls = Path(tmp, "urls.txt")
            urls.write_text("https://www.example.com/\n", encoding="utf-8")
            result = run_cli("--urls", str(urls))
            self.assertEqual(result.returncode, 2)
            self.assertIn("--allow-network", result.stderr)

    def test_help_works(self) -> None:
        result = run_cli("--help")
        self.assertEqual(result.returncode, 0)
        self.assertIn("usage:", result.stdout)


class FakeWeb:
    """A fetcher over an in-memory site; records every request."""

    def __init__(self, pages: dict) -> None:
        self.pages = pages
        self.requests: list[tuple[str, str]] = []

    def __call__(self, url: str, method: str):
        self.requests.append((method, url))
        status, body = self.pages.get(url, (404, ""))
        return status, {"content-type": "text/html; charset=utf-8"}, body.encode("utf-8")


class UrlMode(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.urls = Path(self.tmp.name, "urls.txt")
        self.urls.write_text("# pages\nhttps://site.example/\nhttps://site.example/about\n", encoding="utf-8")
        self.web = FakeWeb({
            "https://site.example/": (200, '<a href="/about">a</a><a href="/gone">g</a><a href="/moved">m</a>'
                                           '<a href="/unlisted">u</a><a href="https://other.example/">o</a>'),
            "https://site.example/about": (200, '<a href="/">home</a>'),
            "https://site.example/moved": (301, ""),
            "https://site.example/unlisted": (200, ""),
        })

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_main(self, *extra: str) -> tuple[int, dict]:
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = link_graph.main(["--urls", str(self.urls), "--allow-network", "--json", *extra], fetch=self.web)
        return code, json.loads(out.getvalue())

    def test_reports_broken_and_redirected_links(self) -> None:
        code, report = self.run_main()
        self.assertEqual(code, 1)
        self.assertEqual([b["to"] for b in report["broken_links"]], ["/gone"])
        self.assertEqual(report["broken_links"][0]["reason"], "status 404")
        self.assertEqual(report["redirected_links"], [{"from": "/", "to": "/moved", "status": 301}])

    def test_never_requests_other_hosts(self) -> None:
        self.run_main()
        self.assertTrue(all(url.startswith("https://site.example/") for _, url in self.web.requests))

    def test_unlisted_internal_links_checked_with_head(self) -> None:
        self.run_main()
        self.assertIn(("HEAD", "https://site.example/unlisted"), self.web.requests)

    def test_request_budget_is_respected(self) -> None:
        code, report = self.run_main("--max-requests", "2")
        self.assertLessEqual(len(self.web.requests), 2)
        self.assertTrue(report["unchecked_links"])

    def test_credentials_in_url_refused(self) -> None:
        userinfo = "user:pw" + "\N{COMMERCIAL AT}"  # built at run time so the file holds no address-shaped text
        self.urls.write_text(f"https://{userinfo}site.example/\n", encoding="utf-8")
        with self.assertRaises(link_graph.InputError):
            link_graph.run(link_graph.build_parser().parse_args(["--urls", str(self.urls), "--allow-network"]),
                           fetch=self.web)


class _LocalSite(BaseHTTPRequestHandler):
    routes = {
        "/": (200, '<a href="/docs">docs</a><a href="/old">old</a>'),
        "/docs": (200, '<a href="/">home</a>'),
        "/old": (404, ""),
    }

    def _send(self, with_body: bool) -> None:
        status, body = self.routes.get(self.path, (404, ""))
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if with_body:
            self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        self._send(True)

    def do_HEAD(self) -> None:  # noqa: N802
        self._send(False)

    def log_message(self, *args) -> None:
        pass


class LoopbackServer(unittest.TestCase):
    def test_real_http_on_loopback(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _LocalSite)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            port = server.server_address[1]
            with tempfile.TemporaryDirectory() as tmp:
                urls = Path(tmp, "urls.txt")
                urls.write_text(f"http://127.0.0.1:{port}/\nhttp://127.0.0.1:{port}/docs\n", encoding="utf-8")
                result = run_cli("--urls", str(urls), "--allow-network", "--json")
                report = json.loads(result.stdout)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(report["pages"], 2)
                self.assertEqual([b["to"] for b in report["broken_links"]], ["/old"])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
