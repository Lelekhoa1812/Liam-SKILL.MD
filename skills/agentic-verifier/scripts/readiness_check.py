#!/usr/bin/env python3
"""Readiness check for a public website or API: how easily an AI agent can find and use it.

Makes a small number of read-only HTTP GET requests to one base URL (and one JSON-RPC probe only when
--probe-mcp is given). It sends no credentials and tries no logins. Standard library only.

It checks public sites. A host that resolves to a loopback, private, link-local or otherwise non-public address
is refused, and so is a redirect to one, unless --allow-private is given for a site on your own network.
Each connection goes to an address checked in the same DNS lookup, so a rebinding DNS answer cannot move
it onto a private host, and proxy settings are ignored unless --allow-private is given.

Scoring (this skill's own rubric, not an external score): each check is pass (full credit), partial (half),
fail (none) or na (left out). Essential checks are worth 60 points, recommended 30, and bonus adds up to 10.

Usage: readiness_check.py https://example.com [--json] [--timeout 10] [--probe-mcp] [--allow-private]
Exit codes: 0 scored, 1 usage (including a non-public address), 3 target unreachable.
"""

from __future__ import annotations

import argparse
import http.client
import ipaddress
import json
import math
import re
import secrets
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass

USER_AGENT = "agentic-verifier-readiness/1.0"
WEIGHTS = {"essential": 60, "recommended": 30}
BONUS_MAX = 10
EXIT_OK, EXIT_USAGE, EXIT_UNREACHABLE = 0, 1, 3
POINTS = {"pass": 1.0, "partial": 0.5, "fail": 0.0}


@dataclass
class Response:
    status: int
    headers: dict
    body: bytes

    @property
    def content_type(self) -> str:
        return self.headers.get("content-type", "").split(";")[0].strip().lower()

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


@dataclass
class Check:
    id: str
    tier: str
    result: str
    details: str
    recommendation: str = ""


class Unreachable(Exception):
    pass


def non_public_reason(host: str) -> str | None:
    """Why a host is not a public address, or None when every address it resolves to is public.

    A name that does not resolve returns None: the request itself then reports it as unreachable.
    Literal IP addresses are checked without a DNS lookup.
    """
    try:
        infos = socket.getaddrinfo(host, None)
    except (socket.gaierror, UnicodeError, ValueError):
        return None
    for info in infos:
        address = info[4][0].split("%")[0]
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if not ip.is_global or ip.is_multicast:
            return f"{host} resolves to {address}, which is not a public address"
    return None


def public_addresses(host: str, port: int) -> list:
    """Resolve once and return the addresses to connect to, refusing if any is not public.

    The connection is then made to one of these exact addresses. Checking a name and connecting by
    name would resolve it twice, and a DNS server that answers "public" first and "private" second
    (DNS rebinding) could slip the request onto a private host between the two lookups.
    """
    infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    for info in infos:
        address = info[4][0].split("%")[0]
        ip = ipaddress.ip_address(address)
        if not ip.is_global or ip.is_multicast:
            raise OSError(f"{host} resolves to {address}, which is not a public address")
    return infos


class _PinnedHTTPConnection(http.client.HTTPConnection):
    """Connects only to an address that passed the public-address check in the same lookup."""

    def connect(self):
        last_error = OSError(f"{self.host} did not resolve")
        for family, socktype, proto, _, sockaddr in public_addresses(self.host, self.port):
            sock = socket.socket(family, socktype, proto)
            try:
                if isinstance(self.timeout, (int, float)):
                    sock.settimeout(self.timeout)
                sock.connect(sockaddr)
            except OSError as exc:
                sock.close()
                last_error = exc
                continue
            self.sock = sock
            return
        raise last_error


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def connect(self):
        _PinnedHTTPConnection.connect(self)
        # Certificate and name checks still apply to the original host name.
        self.sock = self._context.wrap_socket(self.sock, server_hostname=self.host)


class _PinnedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_PinnedHTTPConnection, req)


class _PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_PinnedHTTPSConnection, req, context=self._context)


class _GuardedRedirects(urllib.request.HTTPRedirectHandler):
    """Refuses a redirect to a non-public address, so a public URL cannot bounce the check onto a private host."""

    def __init__(self, allow_private: bool):
        self.allow_private = allow_private

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not self.allow_private:
            reason = non_public_reason(urllib.parse.urlsplit(newurl).hostname or "")
            if reason:
                raise urllib.error.URLError(f"redirect refused: {reason}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    """Read-only HTTP client with a request budget, so a check can never crawl a site."""

    def __init__(self, base: str, timeout: float = 10.0, max_bytes: int = 300_000, budget: int = 16,
                 allow_private: bool = False):
        self.base = base.rstrip("/") + "/"
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.budget = budget
        self.sent = 0
        if allow_private:
            self.opener = urllib.request.build_opener(_GuardedRedirects(allow_private))
        else:
            # Pinned connections, and no proxy: a proxy would resolve the name itself, out of reach
            # of the public-address check.
            self.opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}), _PinnedHTTPHandler(), _PinnedHTTPSHandler(),
                _GuardedRedirects(allow_private))

    def _send(self, request: urllib.request.Request) -> Response:
        if self.sent >= self.budget:
            raise RuntimeError("request budget exhausted")
        self.sent += 1
        try:
            with self.opener.open(request, timeout=self.timeout) as reply:
                return Response(reply.status, {k.lower(): v for k, v in reply.headers.items()}, reply.read(self.max_bytes))
        except urllib.error.HTTPError as exc:
            body = exc.read(self.max_bytes) if exc.fp else b""
            return Response(exc.code, {k.lower(): v for k, v in exc.headers.items()}, body)
        except (urllib.error.URLError, socket.timeout, OSError) as exc:
            raise Unreachable(str(getattr(exc, "reason", exc))) from exc

    def get(self, path: str, accept: str = "*/*") -> Response:
        url = urllib.parse.urljoin(self.base, path.lstrip("/"))
        return self._send(urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept}))

    def post_json(self, path: str, payload: dict) -> Response:
        url = urllib.parse.urljoin(self.base, path.lstrip("/"))
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"User-Agent": USER_AGENT, "Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
        return self._send(request)


def visible_text(markup: str) -> str:
    markup = re.sub(r"(?is)<(script|style|noscript|template)\b.*?</\1>", " ", markup)
    markup = re.sub(r"(?s)<[^>]+>", " ", markup)
    return re.sub(r"\s+", " ", markup).strip()


def is_text_file(reply: Response) -> bool:
    """A real text file, not an app shell served as HTML for every path."""
    return reply.status == 200 and reply.content_type.startswith("text/") and "<html" not in reply.text().lower()


def is_json_file(reply: Response) -> bool:
    """A JSON document, not an app shell served as HTML for every path."""
    return reply.status == 200 and reply.content_type.endswith("json") and "<html" not in reply.text().lower()


def has_canonical(markup: str) -> bool:
    return bool(re.search(r'(?is)<link[^>]+rel=["\']?canonical', markup))


def has_json_ld(markup: str) -> bool:
    return bool(re.search(r'(?is)<script[^>]+type=["\']application/ld\+json', markup))


def check_https(base: str) -> Check:
    if urllib.parse.urlsplit(base).scheme == "https":
        return Check("https", "essential", "pass", "the target is served over HTTPS")
    return Check("https", "essential", "partial", "the target is served over plain HTTP",
                 "serve every page over HTTPS and redirect HTTP to it")


def run_checks(client: Client, base: str, probe_mcp: bool = False) -> list[Check]:
    home = client.get("/", accept="text/html")
    markup = home.text()
    text_length = len(visible_text(markup))
    missing = client.get(f"/agentic-verifier-probe-{secrets.token_hex(6)}")
    checks: list[Check] = [check_https(base)]

    if home.status == 200:
        checks.append(Check("reachable-home", "essential", "pass", "the home page returns 200"))
    else:
        checks.append(Check("reachable-home", "essential", "fail", f"the home page returns {home.status}",
                            "make the home page return 200 to agents that send a plain GET"))

    if text_length >= 400:
        result, note = "pass", f"{text_length} characters of text in the first HTML response"
    elif text_length >= 120:
        result, note = "partial", f"only {text_length} characters of text in the first HTML response"
    else:
        result, note = "fail", f"only {text_length} characters of text; the content probably needs JavaScript to appear"
    checks.append(Check("content-in-html", "essential", result, note,
                        "server-render the main content so agents that do not run scripts can read it"))

    if missing.status == 404:
        checks.append(Check("honest-404", "essential", "pass", "unknown paths return 404"))
    elif missing.status == 200:
        checks.append(Check("honest-404", "essential", "fail", "unknown paths return 200 (soft 404)",
                            "return 404 for paths that do not exist, instead of the app shell"))
    else:
        checks.append(Check("honest-404", "essential", "partial", f"unknown paths return {missing.status}",
                            "return 404 for paths that do not exist"))

    if missing.status >= 400 and missing.content_type in ("application/problem+json", "application/json"):
        checks.append(Check("structured-errors", "essential", "pass", f"errors are {missing.content_type}"))
    elif missing.status >= 400 and missing.content_type == "text/html":
        checks.append(Check("structured-errors", "essential", "partial", "errors are HTML pages",
                            "return errors as application/problem+json (RFC 9457) when the client asks for JSON"))
    else:
        checks.append(Check("structured-errors", "essential", "fail", f"error content type is '{missing.content_type or 'none'}'",
                            "return a machine-readable error body with a stable code and a resolution hint"))

    robots = client.get("/robots.txt", accept="text/plain")
    robots_ok = is_text_file(robots)
    robots_sitemap = robots_ok and bool(re.search(r"(?im)^sitemap:\s*\S+", robots.text()))
    if robots_ok:
        checks.append(Check("robots-txt", "recommended", "pass", "robots.txt is served as text"))
    else:
        checks.append(Check("robots-txt", "recommended", "partial", f"robots.txt returns {robots.status} {robots.content_type or ''}".strip(),
                            "publish robots.txt as plain text and state the crawling and agent policy in it"))

    sitemap = client.get("/sitemap.xml", accept="application/xml")
    sitemap_ok = sitemap.status == 200 and ("<urlset" in sitemap.text() or "<sitemapindex" in sitemap.text())
    if sitemap_ok or robots_sitemap:
        checks.append(Check("sitemap", "recommended", "pass", "a sitemap is available"))
    else:
        checks.append(Check("sitemap", "recommended", "partial", "no sitemap found",
                            "publish sitemap.xml and list it in robots.txt"))

    llms = client.get("/llms.txt", accept="text/plain")
    if is_text_file(llms) and llms.text().strip():
        checks.append(Check("llms-txt", "recommended", "pass", "llms.txt describes the site for models"))
    else:
        checks.append(Check("llms-txt", "recommended", "partial", f"llms.txt returns {llms.status}",
                            "publish /llms.txt: a short map of the site and its most useful pages in plain text"))

    markdown = client.get("/", accept="text/markdown")
    if markdown.status == 200 and markdown.content_type == "text/markdown":
        checks.append(Check("markdown-negotiation", "recommended", "pass", "the home page honours Accept: text/markdown"))
    else:
        checks.append(Check("markdown-negotiation", "recommended", "partial", "pages ignore Accept: text/markdown",
                            "serve a markdown version of content pages when the client asks for text/markdown"))

    if has_canonical(markup):
        checks.append(Check("canonical-url", "recommended", "pass", "the home page declares a canonical URL"))
    else:
        checks.append(Check("canonical-url", "recommended", "partial", "no canonical link on the home page",
                            "add <link rel=\"canonical\"> so each page has one address"))

    if has_json_ld(markup):
        checks.append(Check("structured-data", "bonus", "pass", "JSON-LD structured data is present"))
    else:
        checks.append(Check("structured-data", "bonus", "fail", "no JSON-LD structured data",
                            "add schema.org JSON-LD describing the organisation, product or articles"))

    bonus_paths = [
        ("agent-card", "/.well-known/agent-card.json", "publish an A2A agent card if the site offers an agent"),
        ("oauth-metadata", "/.well-known/oauth-protected-resource", "publish protected-resource metadata if an API needs OAuth"),
        ("openapi", "/openapi.json", "publish an OpenAPI description of the public API"),
    ]
    for check_id, path, advice in bonus_paths:
        reply = client.get(path, accept="application/json")
        if is_json_file(reply):
            checks.append(Check(check_id, "bonus", "pass", f"{path} is served"))
        else:
            checks.append(Check(check_id, "bonus", "fail", f"{path} returns {reply.status}", advice))

    if probe_mcp:
        payload = {"jsonrpc": "2.0", "id": "readiness", "method": "initialize",
                   "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                              "clientInfo": {"name": "agentic-verifier", "version": "1.0"}}}
        reply = client.post_json("/mcp", payload)
        if reply.status == 200 and b'"jsonrpc"' in reply.body:
            checks.append(Check("mcp-endpoint", "recommended", "pass", "/mcp answers a JSON-RPC initialize"))
        elif reply.status in (401, 403) and "www-authenticate" in reply.headers:
            checks.append(Check("mcp-endpoint", "recommended", "pass", "/mcp exists and asks for authentication"))
        elif reply.status == 404:
            checks.append(Check("mcp-endpoint", "recommended", "na", "no /mcp endpoint"))
        else:
            checks.append(Check("mcp-endpoint", "recommended", "partial", f"/mcp returns {reply.status} without a JSON-RPC answer",
                                "answer MCP initialize requests, or reject unauthenticated ones with WWW-Authenticate"))
    return checks


def score(checks: list[Check]) -> dict:
    tiers: dict[str, dict] = {}
    for tier in ("essential", "recommended", "bonus"):
        counted = [c for c in checks if c.tier == tier and c.result != "na"]
        earned = sum(POINTS[c.result] for c in counted)
        tiers[tier] = {"earned": earned, "available": len(counted), "passing": sum(c.result == "pass" for c in counted)}
    total = 0.0
    for tier, weight in WEIGHTS.items():
        available = tiers[tier]["available"]
        total += weight * tiers[tier]["earned"] / available if available else 0.0
    bonus = tiers["bonus"]["available"]
    total += BONUS_MAX * tiers["bonus"]["earned"] / bonus if bonus else 0.0
    return {"score": min(100, math.floor(total + 0.5)), "breakdown": tiers}


def report(base: str, checks: list[Check]) -> dict:
    result = score(checks)
    issues = [asdict(c) for c in checks if c.result in ("fail", "partial")]
    tier_order = {"essential": 0, "recommended": 1, "bonus": 2}
    issues.sort(key=lambda i: (tier_order[i["tier"]], 0 if i["result"] == "fail" else 1))
    return {"target": base, "score": result["score"], "breakdown": result["breakdown"], "issues": issues,
            "checks": [asdict(c) for c in checks], "error": None}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check how ready a public site or API is for AI agents.")
    parser.add_argument("url", help="base URL, for example https://example.com")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--timeout", type=float, default=10.0, help="seconds per request")
    parser.add_argument("--probe-mcp", action="store_true", help="send one JSON-RPC initialize to /mcp")
    parser.add_argument("--allow-private", action="store_true",
                        help="allow loopback and private addresses, for a site on your own network only")
    args = parser.parse_args(argv)
    parts = urllib.parse.urlsplit(args.url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        print("usage: give a public http or https URL", file=sys.stderr)
        return EXIT_USAGE
    if not args.allow_private:
        reason = non_public_reason(parts.hostname or "")
        if reason:
            print(f"usage: refusing to check a non-public address ({reason}). "
                  "Use --allow-private only for a site on your own network.", file=sys.stderr)
            return EXIT_USAGE
    base = f"{parts.scheme}://{parts.netloc}{parts.path}".rstrip("/")
    client = Client(base, timeout=args.timeout, allow_private=args.allow_private)
    try:
        checks = run_checks(client, base, probe_mcp=args.probe_mcp)
    except Unreachable as exc:
        result = {"target": base, "score": None, "breakdown": {}, "issues": [], "checks": [],
                  "error": f"unreachable: {exc}"}
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"{base}: unreachable ({exc})", file=sys.stderr)
        return EXIT_UNREACHABLE
    result = report(base, checks)
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{base}: score {result['score']}/100 ({client.sent} requests)")
        for issue in result["issues"]:
            print(f"  [{issue['tier']}] {issue['id']}: {issue['result']} - {issue['details']}")
            if issue["recommendation"]:
                print(f"      fix: {issue['recommendation']}")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
