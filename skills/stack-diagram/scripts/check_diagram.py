#!/usr/bin/env python3
"""Check that a diagram HTML file is self-contained and, with --spec, that its spec is sound.

HTML checks (always). A finding is any reference that would make the browser fetch
something when the file is opened:
  - an http(s) or protocol-relative (//host) URL in src, href, xlink:href, srcset,
    poster, data, action, formaction or background
  - <script src>, <img src>, <link rel=stylesheet>, <iframe>, <object>, <embed>,
    <audio>, <video>, <source> or <meta http-equiv=refresh> loading anything that is
    not an inline data: URL
  - @import, or url(...) pointing anywhere except #fragment or data:, in <style>
    blocks and style attributes

Spec checks (with --spec): the same rules build_diagram.py enforces, so every node
is labelled and connected, every edge has a kind and a label, references resolve and
the node count stays readable; plus every node and edge label must appear in the HTML,
which catches a stale file built from an older spec.

Exit codes: 0 pass, 1 findings, 2 usage error or unreadable input.
Standard library only.

  python3 check_diagram.py diagram.html
  python3 check_diagram.py diagram.html --spec spec.json --json
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_diagram import HARD_NODE_LIMIT, validate_spec  # noqa: E402

URL_ATTRS = {"src", "href", "xlink:href", "srcset", "poster", "data", "action", "formaction", "background"}
LOADING_TAGS = {"script", "img", "iframe", "object", "embed", "audio", "video", "source", "track", "frame", "portal"}
REMOTE = re.compile(r"^\s*(?:https?:)?//", re.I)
CSS_IMPORT = re.compile(r"@import\b", re.I)
CSS_URL = re.compile(r"url\(\s*([\"']?)(.*?)\1\s*\)", re.I | re.S)


def css_findings(css: str, where: str) -> list[str]:
    found = []
    if CSS_IMPORT.search(css):
        found.append(f"{where}: @import loads another stylesheet at view time")
    for _, target in CSS_URL.findall(css):
        target = target.strip()
        if not (target.startswith("#") or target.lower().startswith("data:")):
            found.append(f"{where}: url({target}) loads a resource at view time")
    return found


class ResourceScanner(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.findings: list[str] = []
        self.text: list[str] = []
        self._in_style = False
        self._style: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        line = self.getpos()[0]
        where = f"line {line} <{tag}>"
        for name, value in a.items():
            if name in URL_ATTRS:
                candidates = [p.strip().split(" ")[0] for p in value.split(",")] if name == "srcset" else [value]
                for c in candidates:
                    if REMOTE.match(c):
                        self.findings.append(f"{where}: {name}=\"{c}\" points at an external URL")
            if name == "style":
                self.findings += css_findings(value, f"{where} style attribute")
        if tag in LOADING_TAGS:
            for name in ("src", "data", "srcset"):
                value = a.get(name, "").strip()
                if value and not value.lower().startswith("data:") and not REMOTE.match(value):
                    self.findings.append(f"{where}: {name}=\"{value}\" loads a separate file; inline it so the diagram is one file")
            if tag in ("iframe", "object", "embed", "frame", "portal") and not any(a.get(n) for n in ("src", "data")):
                self.findings.append(f"{where}: embedded frames and objects are not allowed in a self-contained diagram")
        if tag == "link":
            rel = a.get("rel", "").lower().split()
            href = a.get("href", "").strip()
            loads = {"stylesheet", "preload", "prefetch", "modulepreload", "icon", "manifest", "preconnect", "dns-prefetch"}
            if set(rel) & loads and href and not href.lower().startswith("data:") and not REMOTE.match(href):
                self.findings.append(f"{where}: <link rel=\"{' '.join(rel)}\"> loads \"{href}\" at view time")
        if tag == "meta" and a.get("http-equiv", "").lower() == "refresh":
            self.findings.append(f"{where}: meta refresh navigates or loads at view time")
        if tag == "style":
            self._in_style = True
            self._style = []

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag == "style":
            self._in_style = False

    def handle_endtag(self, tag: str) -> None:
        if tag == "style" and self._in_style:
            self._in_style = False
            self.findings += css_findings("".join(self._style), f"<style> block ending line {self.getpos()[0]}")

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self._style.append(data)
        else:
            self.text.append(data)


def check_html(text: str) -> tuple[list[str], str]:
    """Return (findings, visible and SVG text) for an HTML document."""
    scanner = ResourceScanner()
    scanner.feed(text)
    scanner.close()
    return scanner.findings, " ".join(" ".join(scanner.text).split())


def check_spec_against_html(spec: dict, page_text: str) -> list[str]:
    findings = []
    for n in spec.get("nodes", []) or []:
        if isinstance(n, dict) and str(n.get("label", "")).strip():
            label = " ".join(str(n["label"]).split())
            if label not in page_text:
                findings.append(f"node \"{n.get('id')}\" label \"{label}\" is not in the HTML; rebuild from the current spec")
    for i, e in enumerate(spec.get("edges", []) or []):
        if isinstance(e, dict) and str(e.get("label", "")).strip():
            label = " ".join(str(e["label"]).split())
            if label not in page_text:
                findings.append(f"edge {i + 1} label \"{label}\" is not in the HTML; rebuild from the current spec")
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Fail if a diagram HTML file loads anything at view time, or if its spec has unlabelled or unconnected nodes.",
        epilog="Exit 0: pass. Exit 1: findings. Exit 2: usage error or unreadable input.",
    )
    parser.add_argument("html", type=Path, help="diagram HTML file")
    parser.add_argument("--spec", type=Path, help="the JSON spec the diagram was built from")
    parser.add_argument("--max-nodes", type=int, default=HARD_NODE_LIMIT,
                        help=f"node limit for one view (default {HARD_NODE_LIMIT})")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    args = parser.parse_args(argv)
    try:
        page = args.html.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"check_diagram: cannot read {args.html}: {exc}", file=sys.stderr)
        return 2
    spec = None
    if args.spec:
        try:
            spec = json.loads(args.spec.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"check_diagram: cannot read {args.spec}: {exc}", file=sys.stderr)
            return 2

    findings, page_text = check_html(page)
    page_text = html.unescape(page_text)
    warnings: list[str] = []
    if spec is not None:
        errors, warnings = validate_spec(spec, args.max_nodes)
        findings += [f"spec: {e}" for e in errors]
        if isinstance(spec, dict):
            findings += check_spec_against_html(spec, page_text)

    if args.json:
        print(json.dumps({"pass": not findings, "findings": findings, "warnings": warnings}, indent=2))
    else:
        for f in findings:
            print(f"FAIL  {f}")
        for w in warnings:
            print(f"note  {w}")
        print("PASS" if not findings else f"{len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
