"""Tests for skills/agentic-verifier/scripts (readiness_check.py and code_scan.py).

Run from the repository root: python3 -m unittest discover -s evals/agentic-verifier -v
The readiness tests start local HTTP servers on 127.0.0.1. The code tests write their fixtures to temporary folders,
and the one credential-shaped value is assembled at run time, so no secret-shaped literal is stored in the repo.
"""

import http.server
import importlib.util
import json
import re
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "skills" / "agentic-verifier"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ready = load("readiness_check", SKILL / "scripts" / "readiness_check.py")
scan = load("code_scan", SKILL / "scripts" / "code_scan.py")

GOOD_HOME = (
    '<html><head><link rel="canonical" href="https://example.test/">'
    '<script type="application/ld+json">{"@type":"Organization"}</script></head><body><main>'
    + "<p>Orders, invoices and shipping status for merchants, with search and export. </p>" * 8
    + "</main></body></html>"
)
BAD_HOME = '<html><body><div id="root"></div><script src="/app.js"></script></body></html>'
NOT_FOUND_JSON = json.dumps({"type": "about:blank", "title": "Not found", "status": 404, "code": "not_found"})


def good_site(method, path, accept):
    not_found = (404, "application/problem+json", NOT_FOUND_JSON, {})
    if method == "POST":
        if path == "/mcp":
            return (200, "application/json", json.dumps({"jsonrpc": "2.0", "id": "readiness", "result": {}}), {})
        return not_found
    if path == "/":
        if "text/markdown" in accept:
            return (200, "text/markdown", "# Orders\n\nExport orders.", {})
        return (200, "text/html", GOOD_HOME, {})
    routes = {
        "/robots.txt": (200, "text/plain", "User-agent: *\nAllow: /\nSitemap: /sitemap.xml\n", {}),
        "/sitemap.xml": (200, "application/xml", "<urlset><url><loc>/</loc></url></urlset>", {}),
        "/llms.txt": (200, "text/plain", "# Example\n\n- Orders\n", {}),
        "/.well-known/agent-card.json": (200, "application/json", "{}", {}),
        "/openapi.json": (200, "application/json", "{}", {}),
    }
    return routes.get(path, not_found)


def bad_site(method, path, accept):
    return (200, "text/html", BAD_HOME, {})


def html_errors_site(method, path, accept):
    if path == "/":
        return (200, "text/html", GOOD_HOME, {})
    return (404, "text/html", "<html><body>Not here</body></html>", {})


def serve(handler_fn):
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _serve(self, method):
            length = int(self.headers.get("Content-Length") or 0)
            if length:
                self.rfile.read(length)
            seen.append((method, self.path))
            status, ctype, body, headers = handler_fn(method, self.path, self.headers.get("Accept", ""))
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            self._serve("GET")

        def do_POST(self):
            self._serve("POST")

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}", seen, server


def closed_url():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def run_script(script, *args):
    return subprocess.run([sys.executable, "-I", str(script), *args], capture_output=True, text=True)


def by_id(report):
    return {c["id"]: c for c in report["checks"]}


class ReadinessTests(unittest.TestCase):
    def setUp(self):
        self.servers = []

    def tearDown(self):
        for server in self.servers:
            server.shutdown()
            server.server_close()

    def site(self, handler):
        url, seen, server = serve(handler)
        self.servers.append(server)
        return url, seen

    def report(self, url, *extra):
        # The test servers run on 127.0.0.1, which the private-host guard refuses unless --allow-private is given.
        result = run_script(SKILL / "scripts" / "readiness_check.py", url, "--json", "--allow-private", *extra)
        return result, (json.loads(result.stdout) if result.stdout.strip() else None)

    def test_good_site_scores_as_the_rubric_predicts(self):
        url, _ = self.site(good_site)
        result, report = self.report(url)
        self.assertEqual(result.returncode, 0, result.stderr)
        checks = by_id(report)
        # Plain HTTP in tests, so the HTTPS check is partial. Essential 4.5/5 -> 54, recommended 5/5 -> 30,
        # bonus 3/4 -> 7.5 (oauth metadata is absent). 91.5 rounds half up to 92.
        self.assertEqual(checks["https"]["result"], "partial")
        self.assertEqual(report["score"], 92)
        for check_id in ("reachable-home", "content-in-html", "honest-404", "structured-errors", "robots-txt",
                         "sitemap", "llms-txt", "markdown-negotiation", "canonical-url", "structured-data",
                         "agent-card", "openapi"):
            self.assertEqual(checks[check_id]["result"], "pass", check_id)
        self.assertEqual(checks["oauth-metadata"]["result"], "fail")
        self.assertEqual(report["issues"][0]["id"], "https")

    def test_bad_site_scores_low_and_names_the_fixes(self):
        url, _ = self.site(bad_site)
        result, report = self.report(url)
        self.assertEqual(result.returncode, 0, result.stderr)
        # Essential: reachable 1 + https 0.5 of 5 -> 18. Recommended: robots, llms, sitemap, markdown and canonical
        # all partial -> 15. Bonus: every JSON discovery path returns HTML, so none counts -> 0. Total 33.
        self.assertEqual(report["score"], 33)
        checks = by_id(report)
        self.assertEqual(checks["content-in-html"]["result"], "fail")
        self.assertEqual(checks["honest-404"]["result"], "fail")
        self.assertEqual(checks["structured-errors"]["result"], "fail")
        self.assertEqual(checks["robots-txt"]["result"], "partial", "an app shell is not a robots.txt file")
        self.assertEqual(checks["llms-txt"]["result"], "partial", "an app shell is not an llms.txt file")
        fails = [i for i in report["issues"] if i["result"] == "fail"]
        self.assertTrue(all(i["recommendation"] for i in fails))

    def test_html_error_pages_are_partial_not_fail(self):
        url, _ = self.site(html_errors_site)
        _, report = self.report(url)
        checks = by_id(report)
        self.assertEqual(checks["honest-404"]["result"], "pass")
        self.assertEqual(checks["structured-errors"]["result"], "partial")

    def test_unreachable_target_exits_3_with_no_score(self):
        result, report = self.report(closed_url())
        self.assertEqual(result.returncode, 3)
        self.assertIsNone(report["score"])
        self.assertTrue(report["error"].startswith("unreachable"))

    def test_mcp_probe_is_off_by_default_and_counts_when_requested(self):
        url, seen = self.site(good_site)
        self.report(url)
        self.assertEqual([m for m, _ in seen if m == "POST"], [], "no POST without --probe-mcp")
        seen.clear()
        _, report = self.report(url, "--probe-mcp")
        self.assertEqual(by_id(report)["mcp-endpoint"]["result"], "pass")
        self.assertEqual(len([m for m, _ in seen if m == "POST"]), 1)

    def test_request_budget_is_respected(self):
        url, seen = self.site(good_site)
        self.report(url, "--probe-mcp")
        self.assertLessEqual(len(seen), 16)

    def test_rejects_non_http_urls(self):
        result = run_script(SKILL / "scripts" / "readiness_check.py", "ftp://example.test/")
        self.assertEqual(result.returncode, 1)

    def test_refuses_loopback_and_private_hosts_without_sending_anything(self):
        url, seen = self.site(good_site)
        result = run_script(SKILL / "scripts" / "readiness_check.py", url, "--json")
        self.assertEqual(result.returncode, 1)
        self.assertIn("non-public address", result.stderr)
        self.assertEqual(seen, [], "no request is sent to a refused host")
        for host in ("http://10.0.0.1", "http://192.168.1.1", "http://169.254.169.254", "http://[::1]:9"):
            with self.subTest(host=host):
                self.assertEqual(run_script(SKILL / "scripts" / "readiness_check.py", host).returncode, 1)

    def test_public_literal_addresses_are_allowed_without_a_lookup(self):
        self.assertIsNone(ready.non_public_reason("8.8.8.8"))
        self.assertIsNotNone(ready.non_public_reason("100.64.0.1"), "carrier-grade NAT is not public")
        self.assertIsNotNone(ready.non_public_reason("::1"))
        self.assertIsNotNone(ready.non_public_reason("127.0.0.1"))

    def test_redirect_to_a_private_address_is_refused_unless_allowed(self):
        request = urllib.request.Request("https://example.test/")
        guarded = ready._GuardedRedirects(allow_private=False)
        with self.assertRaises(urllib.error.URLError) as caught:
            guarded.redirect_request(request, None, 302, "Found", {}, "http://127.0.0.1:1/")
        self.assertIn("redirect refused", str(caught.exception))
        self.assertIsNotNone(ready._GuardedRedirects(allow_private=True).redirect_request(
            request, None, 302, "Found", {}, "http://127.0.0.1:1/"))

    def test_a_rebinding_answer_cannot_move_the_request_onto_a_private_host(self):
        # A rebinding DNS server answers with a public address for the check, then with the
        # private address of a real local server for the connection.
        url, seen = self.site(good_site)
        port = urllib.parse.urlsplit(url).port
        real = ready.socket.getaddrinfo
        answers = []

        def rebinding(host, port_, *args, **kwargs):
            if host != "rebind.example":
                return real(host, port_, *args, **kwargs)
            answers.append(host)
            address = "93.184.215.14" if len(answers) == 1 else "127.0.0.1"
            return [(ready.socket.AF_INET, ready.socket.SOCK_STREAM, 6, "", (address, port_ or 0))]

        ready.socket.getaddrinfo = rebinding
        try:
            self.assertIsNone(ready.non_public_reason("rebind.example"), "the first answer looks public")
            client = ready.Client(f"http://rebind.example:{port}/", timeout=2)
            with self.assertRaises(ready.Unreachable) as caught:
                client.get("/")
            self.assertIn("not a public address", str(caught.exception))
        finally:
            ready.socket.getaddrinfo = real
        self.assertEqual(seen, [], "the private server must receive nothing")

    def test_pinned_connections_still_reach_an_allowed_host(self):
        url, seen = self.site(good_site)
        client = ready.Client(url, timeout=2, allow_private=True)
        self.assertEqual(client.get("/").status, 200)
        self.assertTrue(seen)

    def test_score_arithmetic(self):
        full = [ready.Check("a", "essential", "pass", ""), ready.Check("b", "recommended", "pass", ""),
                ready.Check("c", "bonus", "pass", "")]
        self.assertEqual(ready.score(full)["score"], 100)
        none = [ready.Check("a", "essential", "fail", ""), ready.Check("b", "recommended", "fail", ""),
                ready.Check("c", "bonus", "fail", "")]
        self.assertEqual(ready.score(none)["score"], 0)
        only_essential = [ready.Check("a", "essential", "pass", ""), ready.Check("b", "recommended", "na", "")]
        self.assertEqual(ready.score(only_essential)["score"], 60, "na checks are left out of the denominator")

    def test_helpers(self):
        self.assertEqual(ready.visible_text("<p>Hi</p><script>var x=1;</script><style>p{}</style> there"), "Hi there")
        self.assertTrue(ready.has_canonical('<link rel="canonical" href="/">'))
        self.assertFalse(ready.has_canonical("<link rel=stylesheet href=/a.css>"))
        self.assertTrue(ready.has_json_ld('<script type="application/ld+json">{}</script>'))


def write_tree(root, files):
    for name, body in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return root


GOOD_PY = '''\
from pydantic import BaseModel

class Answer(BaseModel):
    text: str

@tool(schema=Answer)
def lookup(q: str) -> str:
    return q

def run(client, msgs, max_steps=5):
    for step in range(max_steps):
        raw = client.chat.completions.create(model="m", messages=msgs, timeout=20)
        answer = Answer.model_validate_json(raw.text)
        if answer.text:
            return answer
    return None
'''

BAD_PY = '''\
import json
import subprocess

@tool
def fetch(name):
    return name

def agent(client, msgs):
    while True:
        resp = client.chat.completions.create(model="m", messages=msgs)
        data = json.loads(resp.text)
        subprocess.run(data["cmd"], shell=True)
'''

BAD_GO = '''\
package main

import "context"

func agent(client Client) {
	ctx := context.Background()
	for {
		msg, _ := client.Messages.New(ctx, params)
		json.Unmarshal([]byte(msg.Text), &out)
	}
}
'''

BAD_RUST = '''\
fn agent(client: &Client) {
    loop {
        let reply = client.generate_content(prompt);
        println!("{}", reply);
    }
}
'''

GOOD_TS = '''\
import { streamText, stepCountIs, defineTool } from "ai";
import { z } from "zod";

export const lookup = defineTool({ inputSchema: z.object({ q: z.string() }) });

export async function run(model: string, prompt: string) {
  return streamText({
    model,
    prompt,
    stopWhen: stepCountIs(5),
    abortSignal: AbortSignal.timeout(20000),
  });
}
'''


class CodeScanTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def rules(self, findings):
        return {f.rule for f in findings}

    def scan_text(self, text):
        path = self.root / "agent.py"
        path.write_text(text, encoding="utf-8")
        return [f for f in scan.scan_file(path, text) if f.rule in ("model-call-without-timeout", "unbounded-loop")]

    def test_one_timeout_elsewhere_no_longer_covers_every_call(self):
        text = (
            "import requests\n"
            "requests.get('https://example.com', timeout=5)\n" + "\n" * 30 +
            "def ask(client, msgs):\n"
            "    return client.chat.completions.create(model='m', messages=msgs)\n"
        )
        rules = [f.rule for f in self.scan_text(text)]
        self.assertEqual(rules, ["model-call-without-timeout"])

    def test_a_timeout_on_the_call_or_on_its_client_counts(self):
        on_call = "def ask(c, m):\n    return c.chat.completions.create(\n        model='x', messages=m,\n        timeout=30)\n"
        self.assertEqual(self.scan_text(on_call), [])
        on_client = "from openai import OpenAI\nclient = OpenAI(\n    timeout=20.0)\n" + "\n" * 50 + "client.chat.completions.create(model='x', messages=[])\n"
        self.assertEqual(self.scan_text(on_client), [])

    def test_a_step_limit_must_be_near_the_loop(self):
        far = "MAX_TURNS = 5\n" + "\n" * 60 + "def run(c):\n    while True:\n        c.messages.create(model='m', messages=[], timeout=9)\n"
        self.assertIn("unbounded-loop", [f.rule for f in self.scan_text(far)])
        close = "def run(c, max_turns=5):\n    while True:\n        c.messages.create(model='m', messages=[], timeout=9)\n        max_turns -= 1\n"
        self.assertEqual(self.scan_text(close), [])

    def test_good_python_agent_is_clean(self):
        tree = write_tree(self.root / "good", {"agent.py": GOOD_PY, "test_agent.py": "def test_run():\n    assert True\n"})
        self.assertEqual(scan.scan([tree]), [])

    def test_bad_python_agent_trips_the_loop_timeout_schema_and_shell_rules(self):
        tree = write_tree(self.root / "bad", {"agent.py": BAD_PY})
        found = self.rules(scan.scan([tree]))
        for rule in ("unbounded-loop", "model-call-without-timeout", "tool-without-schema",
                     "unvalidated-model-output", "model-output-to-shell", "no-eval-coverage"):
            self.assertIn(rule, found, rule)

    def test_go_and_rust_are_scanned_too(self):
        go = write_tree(self.root / "go", {"agent.go": BAD_GO})
        self.assertTrue({"unbounded-loop", "model-call-without-timeout", "unvalidated-model-output"} <= self.rules(scan.scan([go])))
        rs = write_tree(self.root / "rs", {"agent.rs": BAD_RUST})
        self.assertTrue({"unbounded-loop", "model-call-without-timeout"} <= self.rules(scan.scan([rs])))

    def test_good_typescript_agent_passes_every_rule(self):
        tree = write_tree(self.root / "ts", {"agent.ts": GOOD_TS, "agent.test.ts": "test('x', () => {});\n"})
        self.assertEqual(scan.scan([tree]), [])

    def test_credentials_are_errors_and_are_redacted(self):
        secret = "sk-" + ("q" * 30)
        tree = write_tree(self.root / "secret", {"settings.py": f'API_KEY = "{secret}"\n', "test_settings.py": "pass\n"})
        findings = scan.scan([tree])
        creds = [f for f in findings if f.rule == "hardcoded-credential"]
        self.assertEqual(len(creds), 1)
        self.assertEqual(creds[0].severity, "error")
        self.assertNotIn("q" * 30, creds[0].message)
        self.assertIn("sk-q", creds[0].message)

    def test_direct_provider_hosts_are_info_unless_configurable(self):
        plain = write_tree(self.root / "host", {"client.py": 'URL = "https://api.openai.com/v1"\n'})
        self.assertEqual(self.rules(scan.scan([plain])), {"direct-provider-endpoint"})
        configurable = write_tree(self.root / "host2", {"client.py": 'BASE = os.environ.get("BASE_URL", "https://api.openai.com/v1")\n'})
        self.assertNotIn("direct-provider-endpoint", self.rules(scan.scan([configurable])))

    def test_dependency_folders_are_skipped(self):
        tree = write_tree(self.root / "deps", {"node_modules/lib/agent.py": BAD_PY, "app.py": "print('ok')\n"})
        self.assertEqual(scan.scan([tree]), [])

    def test_cli_exit_codes_and_strict_mode(self):
        warnings_only = write_tree(self.root / "warn", {"agent.py": BAD_PY, "test_agent.py": "pass\n"})
        script = SKILL / "scripts" / "code_scan.py"
        self.assertEqual(run_script(script, str(warnings_only)).returncode, 0)
        self.assertEqual(run_script(script, str(warnings_only), "--strict").returncode, 4)
        secret_tree = write_tree(self.root / "leak", {"settings.py": 'token = "' + "z" * 26 + '"\n'})
        result = run_script(script, str(secret_tree), "--json")
        self.assertEqual(result.returncode, 4)
        self.assertGreaterEqual(json.loads(result.stdout)["failing"], 1)
        self.assertEqual(run_script(script, str(self.root / "missing")).returncode, 1)


class CodeScanAllowlistTests(unittest.TestCase):
    """Fixture allowlist, visible skip reporting, and the size limit."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.script = SKILL / "scripts" / "code_scan.py"
        self.fixture = "TOKEN = \"caller-token-for-tests-only-0000\"\n"

    def test_fixture_is_an_error_by_default(self):
        tree = write_tree(self.root / "default", {"plan.test.mjs": self.fixture})
        self.assertEqual({f.rule for f in scan.scan([tree]) if f.severity == "error"}, {"hardcoded-credential"})

    def test_allow_regex_turns_a_fixture_into_info(self):
        tree = write_tree(self.root / "allow", {"plan.test.mjs": self.fixture})
        allow = (re.compile("for-tests-only"),)
        findings = scan.scan([tree], allow=allow)
        self.assertEqual([f.rule for f in findings], ["allowed-fixture"])
        self.assertEqual(findings[0].severity, "info")
        self.assertNotIn("0000", findings[0].message[:80], "the value is still redacted")

    def test_allow_does_not_hide_a_real_looking_key(self):
        real = "API_KEY = \"" + "q" * 30 + "\"\n"
        tree = write_tree(self.root / "real", {"settings.py": real})
        findings = scan.scan([tree], allow=(re.compile("for-tests-only"),))
        self.assertEqual({f.rule for f in findings}, {"hardcoded-credential"})

    def test_inline_fixture_marker_allows_one_line(self):
        line = "TOKEN = \"caller-token-for-tests-only-0000\"  # scan: fixture\n"
        tree = write_tree(self.root / "marker", {"fixture.py": line})
        self.assertEqual({f.rule for f in scan.scan([tree])}, {"allowed-fixture"})

    def test_cli_allow_file_and_flags(self):
        tree = write_tree(self.root / "cli", {"plan.test.mjs": self.fixture})
        allow_file = self.root / "allow.txt"
        allow_file.write_text("# test fixtures\nfor-tests-only\n\n", encoding="utf-8")
        result = run_script(self.script, str(tree), "--allow-file", str(allow_file), "--json")
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["failing"], 0)
        result = run_script(self.script, str(tree), "--allow", "for-tests-only", "--strict")
        self.assertEqual(result.returncode, 0)

    def test_cli_rejects_a_bad_regex_and_a_missing_allow_file(self):
        tree = write_tree(self.root / "bad", {"plan.test.mjs": self.fixture})
        self.assertEqual(run_script(self.script, str(tree), "--allow", "(").returncode, 1)
        self.assertEqual(run_script(self.script, str(tree), "--allow-file", str(self.root / "none.txt")).returncode, 1)

    def test_files_over_the_limit_are_reported_not_skipped_silently(self):
        big = "x = 1\n" * 300 + "TOKEN = \"" + "q" * 30 + "\"\n"
        tree = write_tree(self.root / "big", {"generated.py": big})
        findings = scan.scan([tree], max_bytes=1000)
        self.assertEqual([f.rule for f in findings], ["skipped-large-file"])
        self.assertEqual(findings[0].severity, "warning")
        self.assertIn("NOT scanned", findings[0].message)
        result = run_script(self.script, str(tree), "--max-bytes", "1000", "--strict", "--json")
        self.assertEqual(result.returncode, 4, "a skipped file fails --strict")
        self.assertEqual(json.loads(result.stdout)["findings"][0]["rule"], "skipped-large-file")
        self.assertEqual(run_script(self.script, str(tree), "--max-bytes", "0").returncode, 1)


class SkillHygieneTests(unittest.TestCase):
    """The skill must stay brand-neutral and free of local paths."""

    TERMS = [r"vercel", r"\beve\b", r"is-agentic", r"eve\.dev", r"ai-gateway\.vercel", r"/Users/", r"@ai-sdk"]

    def test_no_vendor_terms_or_home_paths_in_the_skill(self):
        offenders = []
        for folder in (SKILL,):
            for path in folder.rglob("*"):
                if not path.is_file() or "__pycache__" in path.parts or path.suffix in (".pyc",):
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
                for term in self.TERMS:
                    if re.search(term, text, re.I):
                        offenders.append(f"{path.relative_to(ROOT)}: {term}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
