#!/usr/bin/env python3
"""Find orphan pages, broken internal links and click depth for a website.

Input is either a folder of built HTML files (--site, no network) or a list of
page URLs (--urls), which needs --allow-network because it sends requests to
the hosts in the list. Ask the site owner before using --urls.

Pages are keyed by host and normalised path, so /a, /a/, /a.html and
/a/index.html are one page. External links are counted and otherwise ignored.

Exit codes: 0 no findings, 1 findings, 2 bad input or refused request.
Standard library only.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import sys
import urllib.error
import urllib.request
from collections import deque
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import unquote, urljoin, urlsplit

MAX_FILE_BYTES = 10 * 1024 * 1024
LOCAL_HOST = "site.invalid"
DEFAULT_EXCLUDES = ["/404", "/500"]
IGNORED_SCHEMES = {"mailto", "tel", "javascript", "data", "ftp", "sms", "file", "blob"}
USER_AGENT = "link-graph-audit/1.0 (+site owner requested)"

Fetcher = Callable[[str, str], "tuple[int, dict, bytes]"]


class InputError(Exception):
    """Raised for bad arguments or unreadable input; maps to exit code 2."""


@dataclass
class Link:
    source: str
    href: str
    target: Optional[str]  # normalised key, or None when the href is malformed
    nofollow: bool


@dataclass
class Page:
    key: str
    origin: str  # file path or URL the page was read from
    noindex: bool = False
    links: list = field(default_factory=list)


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.base: Optional[str] = None
        self.anchors: list[tuple[str, bool]] = []
        self.noindex = False

    def handle_starttag(self, tag: str, attrs: list) -> None:
        values = {name.lower(): (value or "") for name, value in attrs}
        if tag == "base" and self.base is None and values.get("href"):
            self.base = values["href"].strip()
        elif tag in ("a", "area") and "href" in values:
            rels = values.get("rel", "").lower().split()
            self.anchors.append((values["href"].strip(), "nofollow" in rels))
        elif tag == "meta":
            name = values.get("name", "").lower()
            if name in ("robots", "googlebot") and "noindex" in values.get("content", "").lower():
                self.noindex = True

    handle_startendtag = handle_starttag


def normalise_path(path: str) -> str:
    """Collapse the spellings of one page into a single path."""
    path = unquote(path or "/")
    path = re.sub(r"/{2,}", "/", path)
    if not path.startswith("/"):
        path = "/" + path
    lowered = path.lower()
    for suffix in ("/index.html", "/index.htm"):
        if lowered.endswith(suffix):
            path = path[: -len(suffix) + 1]
            break
    else:
        for suffix in (".html", ".htm"):
            if lowered.endswith(suffix):
                path = path[: -len(suffix)]
                break
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/") or "/"
    return path


def host_of(parts) -> str:
    """Lowercase host plus any non-default port, so 127.0.0.1:8000 and 127.0.0.1 differ."""
    host = (parts.hostname or "").lower()
    port = parts.port
    if port and not (parts.scheme == "http" and port == 80) and not (parts.scheme == "https" and port == 443):
        host = f"{host}:{port}"
    return host


def page_key(host: str, path: str) -> str:
    return f"{host.lower()}{normalise_path(path)}"


def resolve_href(page_url: str, href: str, site_hosts: set[str]) -> tuple[str, Optional[str]]:
    """Classify an href: ('skip'|'external'|'internal'|'broken', key or None)."""
    if not href or href.startswith("#"):
        return "skip", None
    scheme = href.split(":", 1)[0].lower() if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", href) else ""
    if scheme in IGNORED_SCHEMES:
        return "skip", None
    try:
        absolute = urljoin(page_url, href)
        parts = urlsplit(absolute)
        host = host_of(parts)  # raises ValueError for a malformed port
    except ValueError:
        return "broken", None
    if parts.scheme not in ("http", "https"):
        return "skip", None
    if host not in site_hosts:
        return "external", None
    return "internal", page_key(host, parts.path)


def parse_page(key: str, origin: str, page_url: str, html: str, site_hosts: set[str], stats: dict) -> Page:
    parser = _LinkParser()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # html.parser is lenient; anything left is a broken document
        pass
    page = Page(key=key, origin=origin, noindex=parser.noindex)
    base_url = urljoin(page_url, parser.base) if parser.base else page_url
    for href, nofollow in parser.anchors:
        kind, target = resolve_href(base_url, href, site_hosts)
        if kind == "skip":
            continue
        if kind == "external":
            stats["external"] += 1
            continue
        page.links.append(Link(source=key, href=href, target=target, nofollow=nofollow))
    return page


# ---------------------------------------------------------------- site folder mode

def read_site(root: Path, base_url: Optional[str]) -> tuple[dict, set, dict]:
    if not root.is_dir():
        raise InputError(f"site folder not found: {root}")
    root = root.resolve()
    host = LOCAL_HOST
    if base_url:
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            raise InputError(f"--base-url must be an http or https URL: {base_url}")
        host = host_of(parts)
    hosts = {host}
    stats = {"external": 0, "skipped": [], "files": set()}
    pages: dict[str, Page] = {}
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        for name in sorted(filenames):
            path = Path(dirpath) / name
            rel = path.relative_to(root).as_posix()
            try:
                real = path.resolve()
                real.relative_to(root)
            except (OSError, ValueError):
                stats["skipped"].append(f"{rel}: resolves outside the site folder")
                continue
            stats["files"].add(rel)
            if not name.lower().endswith((".html", ".htm")):
                continue
            if real.stat().st_size > MAX_FILE_BYTES:
                stats["skipped"].append(f"{rel}: larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
                continue
            key = page_key(host, "/" + rel)
            url = f"https://{host}/{rel}"
            html = real.read_text(encoding="utf-8", errors="replace")
            if key in pages:
                stats["skipped"].append(f"{rel}: same page as {pages[key].origin}")
                continue
            pages[key] = parse_page(key, rel, url, html, hosts, stats)
    if not pages:
        raise InputError(f"no .html files found under {root}")
    return pages, hosts, stats


def site_file_exists(stats: dict, key: str, host: str) -> bool:
    """True when an internal link points at a non-HTML file that exists (an asset)."""
    path = key[len(host):].lstrip("/")
    return path in stats["files"]


# ---------------------------------------------------------------- URL list mode

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D401
        return None


def http_fetch(timeout: float) -> Fetcher:
    opener = urllib.request.build_opener(_NoRedirect)

    def fetch(url: str, method: str) -> tuple[int, dict, bytes]:
        request = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
        try:
            with opener.open(request, timeout=timeout) as response:
                body = response.read(MAX_FILE_BYTES) if method == "GET" else b""
                return response.status, {k.lower(): v for k, v in response.headers.items()}, body
        except urllib.error.HTTPError as error:
            return error.code, {k.lower(): v for k, v in error.headers.items()}, b""

    return fetch


def check_url_allowed(url: str, hosts: set[str]) -> str:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise InputError(f"only http and https URLs are allowed: {url}")
    if parts.username or parts.password:
        raise InputError(f"URLs with credentials are refused: {url}")
    if host_of(parts) not in hosts:
        raise InputError(f"host not allowed: {url}")
    return url


def read_urls(urls: list[str], fetch: Fetcher, extra_hosts: list[str], max_requests: int) -> tuple[dict, set, dict]:
    if not urls:
        raise InputError("the URL list is empty")
    try:
        hosts = {host_of(urlsplit(u)) for u in urls} | {h.lower() for h in extra_hosts}
    except ValueError as error:
        raise InputError(f"malformed URL in the list: {error}") from error
    hosts.discard("")
    for url in urls:
        check_url_allowed(url, hosts)
    stats = {"external": 0, "skipped": [], "files": set(), "requests": 0, "head": {}, "scheme": {}}
    for url in urls:
        parts = urlsplit(url)
        stats["scheme"].setdefault(host_of(parts), parts.scheme)
    pages: dict[str, Page] = {}
    for url in urls:
        if stats["requests"] >= max_requests:
            stats["skipped"].append(f"{url}: request budget used up")
            continue
        stats["requests"] += 1
        try:
            status, headers, body = fetch(url, "GET")
        except Exception as error:  # network errors are reported, not raised
            stats["skipped"].append(f"{url}: request failed ({error.__class__.__name__})")
            continue
        parts = urlsplit(url)
        key = page_key(host_of(parts), parts.path)
        if status != 200:
            stats["skipped"].append(f"{url}: status {status}; listed URLs should answer 200")
            continue
        if "html" not in headers.get("content-type", "text/html"):
            stats["skipped"].append(f"{url}: not HTML")
            continue
        html = body.decode("utf-8", errors="replace")
        if key not in pages:
            pages[key] = parse_page(key, url, url, html, hosts, stats)
    if not pages:
        raise InputError("none of the listed URLs returned an HTML page")
    return pages, hosts, stats


def head_status(key: str, fetch: Fetcher, stats: dict, max_requests: int) -> Optional[int]:
    """Status for an internal URL that is not in the list; None when not checked."""
    if key in stats["head"]:
        return stats["head"][key]
    if stats["requests"] >= max_requests:
        return None
    stats["requests"] += 1
    host = key.split("/", 1)[0]
    url = f"{stats['scheme'].get(host, 'https')}://{key}"
    try:
        status, _, _ = fetch(url, "HEAD")
        if status in (405, 501):
            stats["requests"] += 1
            status, _, _ = fetch(url, "GET")
    except Exception:
        status = 0
    stats["head"][key] = status
    return status


# ---------------------------------------------------------------- analysis

def display(key: str, hosts: set[str]) -> str:
    if len(hosts) == 1:
        host = next(iter(hosts))
        if key.startswith(host):
            return key[len(host):] or "/"
    return key


def analyse(pages: dict, hosts: set, stats: dict, home_key: str, *, excludes: list[str],
            max_depth: Optional[int], fetch: Optional[Fetcher] = None, max_requests: int = 0) -> dict:
    if home_key not in pages:
        raise InputError(f"home page not found among the pages read: {display(home_key, hosts)}")
    inbound: dict[str, set] = {key: set() for key in pages}
    edges: dict[str, set] = {key: set() for key in pages}
    broken, redirected, unchecked, nofollow = [], [], [], []
    internal_links = 0
    single_host = next(iter(hosts)) if len(hosts) == 1 else None
    for page in pages.values():
        for link in page.links:
            internal_links += 1
            source = display(page.key, hosts)
            if link.target is None:
                broken.append({"from": source, "href": link.href, "reason": "malformed URL"})
                continue
            target = display(link.target, hosts)
            if link.target in pages:
                if link.target != page.key:
                    inbound[link.target].add(page.key)
                    edges[page.key].add(link.target)
                if link.nofollow:
                    nofollow.append({"from": source, "to": target})
                continue
            if fetch is None:
                if single_host and site_file_exists(stats, link.target, single_host):
                    continue
                broken.append({"from": source, "href": link.href, "to": target, "reason": "no such page or file"})
                continue
            status = head_status(link.target, fetch, stats, max_requests)
            if status is None:
                unchecked.append({"from": source, "to": target})
            elif 200 <= status < 300:
                continue
            elif 300 <= status < 400:
                redirected.append({"from": source, "to": target, "status": status})
            else:
                broken.append({"from": source, "href": link.href, "to": target,
                               "reason": f"status {status}" if status else "request failed"})

    depth = {home_key: 0}
    frontier = deque([home_key])
    while frontier:
        page_now = frontier.popleft()
        for linked in sorted(edges[page_now]):
            if linked not in depth:
                depth[linked] = depth[page_now] + 1
                frontier.append(linked)

    def excluded(key: str) -> bool:
        shown = display(key, hosts)
        return any(fnmatch.fnmatchcase(shown, pattern) for pattern in excludes)

    orphans = sorted(display(k, hosts) for k in pages
                     if k != home_key and not inbound[k] and not excluded(k))
    unreachable = sorted(display(k, hosts) for k in pages
                         if k not in depth and inbound[k] and not excluded(k))
    histogram: dict[str, int] = {}
    for value in depth.values():
        histogram[str(value)] = histogram.get(str(value), 0) + 1
    too_deep = []
    if max_depth is not None:
        too_deep = sorted(({"page": display(k, hosts), "depth": d} for k, d in depth.items()
                           if d > max_depth and not excluded(k)), key=lambda item: (-item["depth"], item["page"]))
    deepest = sorted(({"page": display(k, hosts), "depth": d} for k, d in depth.items()),
                     key=lambda item: (-item["depth"], item["page"]))[:5]
    findings = len(broken) + len(orphans) + len(unreachable) + len(too_deep) + len(redirected)
    return {
        "home": display(home_key, hosts),
        "pages": len(pages),
        "internal_links": internal_links,
        "external_links_ignored": stats["external"],
        "broken_links": sorted(broken, key=lambda item: (item["from"], item["href"])),
        "orphans": orphans,
        "unreachable_from_home": unreachable,
        "redirected_links": redirected,
        "unchecked_links": unchecked,
        "nofollow_internal_links": sorted(nofollow, key=lambda item: (item["from"], item["to"])),
        "depth_histogram": dict(sorted(histogram.items(), key=lambda item: int(item[0]))),
        "deepest_pages": deepest,
        "max_depth": max_depth,
        "too_deep": too_deep,
        "noindex_pages": sorted(display(k, hosts) for k, p in pages.items() if p.noindex),
        "skipped": stats["skipped"],
        "findings": findings,
    }


def render_text(report: dict) -> str:
    lines = [
        f"Pages: {report['pages']} (home: {report['home']})",
        f"Internal links: {report['internal_links']}; external links ignored: {report['external_links_ignored']}",
    ]

    def block(title: str, items: list, fmt: Callable[[object], str]) -> None:
        lines.append(f"{title}: {len(items)}")
        lines.extend("  " + fmt(item) for item in items)

    block("Broken internal links", report["broken_links"],
          lambda b: f"{b['from']} -> {b.get('to', b['href'])} ({b['reason']}; href \"{b['href']}\")")
    block("Orphan pages (no internal link points to them)", report["orphans"], str)
    block("Unreachable from home (linked only from pages home cannot reach)", report["unreachable_from_home"], str)
    if report["redirected_links"]:
        block("Links to redirects (link to the final URL instead)", report["redirected_links"],
              lambda r: f"{r['from']} -> {r['to']} ({r['status']})")
    if report["unchecked_links"]:
        block("Links not checked (request budget used up)", report["unchecked_links"],
              lambda u: f"{u['from']} -> {u['to']}")
    hist = ", ".join(f"{d}: {n}" for d, n in report["depth_histogram"].items())
    lines.append(f"Click depth from home (depth: pages): {hist}")
    lines.append("Deepest pages: " + (", ".join(f"{d['page']} ({d['depth']})" for d in report["deepest_pages"]) or "none"))
    if report["max_depth"] is not None:
        block(f"Deeper than {report['max_depth']} clicks", report["too_deep"], lambda d: f"{d['page']} ({d['depth']})")
    block("Internal nofollow links (warning)", report["nofollow_internal_links"], lambda n: f"{n['from']} -> {n['to']}")
    block("Pages marked noindex (information)", report["noindex_pages"], str)
    if report["skipped"]:
        block("Skipped", report["skipped"], str)
    lines.append(f"Result: {report['findings']} finding(s)")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Report orphan pages, broken internal links and click depth from the home page.",
        epilog="Exit codes: 0 no findings, 1 findings, 2 bad input or refused request. "
               "Pages matching /404 and /500 are excluded from orphan and depth findings unless "
               "--no-default-excludes is given.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--site", type=Path, help="folder of built HTML files (no network)")
    source.add_argument("--urls", type=Path, help="text file with one page URL per line; needs --allow-network")
    parser.add_argument("--base-url", help="production origin, so absolute links to it count as internal (site mode)")
    parser.add_argument("--home", help="home page path or URL (default / in site mode, the first URL in URL mode)")
    parser.add_argument("--max-depth", type=int, help="report pages deeper than this many clicks as findings")
    parser.add_argument("--exclude", action="append", default=[], metavar="PATTERN",
                        help="glob of page paths to leave out of orphan and depth findings (repeatable)")
    parser.add_argument("--no-default-excludes", action="store_true", help="do not exclude /404 and /500")
    parser.add_argument("--allow-network", action="store_true",
                        help="permit requests in URL mode; only use after the site owner agrees")
    parser.add_argument("--allow-host", dest="allow_host", metavar="HOST", action="append", default=[],
                        help="in URL mode, another host to treat as part of the same site (repeatable)")
    parser.add_argument("--max-requests", type=int, default=500, help="request budget in URL mode (default 500)")
    parser.add_argument("--timeout", metavar="SECONDS", type=float, default=10.0,
                        help="time limit for each URL-mode request (default 10)")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    return parser


def run(args: argparse.Namespace, fetch: Optional[Fetcher] = None) -> dict:
    excludes = list(args.exclude) + ([] if args.no_default_excludes else DEFAULT_EXCLUDES)
    if args.max_depth is not None and args.max_depth < 0:
        raise InputError("--max-depth must be zero or more")
    if args.site is not None:
        pages, hosts, stats = read_site(args.site, args.base_url)
        host = next(iter(hosts))
        home = args.home or "/"
        home_key = page_key(host, urlsplit(home).path if "://" in home else home)
        return analyse(pages, hosts, stats, home_key, excludes=excludes, max_depth=args.max_depth)
    if not args.allow_network:
        raise InputError("URL mode sends requests to the listed hosts; ask the site owner, then pass --allow-network")
    try:
        lines = args.urls.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise InputError(f"cannot read {args.urls}: {error}") from error
    urls = []
    for entry in (raw.strip() for raw in lines):
        if entry and not entry.startswith("#"):
            urls.append(entry)
    fetch = fetch or http_fetch(args.timeout)
    pages, hosts, stats = read_urls(urls, fetch, args.allow_host, args.max_requests)
    home = args.home or urls[0]
    parts = urlsplit(home)
    home_key = page_key(host_of(parts) if parts.hostname else host_of(urlsplit(urls[0])), parts.path)
    return analyse(pages, hosts, stats, home_key, excludes=excludes, max_depth=args.max_depth,
                   fetch=fetch, max_requests=args.max_requests)


def main(argv: Optional[list[str]] = None, fetch: Optional[Fetcher] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = run(args, fetch)
    except InputError as error:
        sys.stderr.write(f"error: {error}\n")
        return 2
    if args.json:
        sys.stdout.write(json.dumps(report, indent=2) + "\n")
    else:
        sys.stdout.write(render_text(report) + "\n")
    return 0 if report["findings"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
