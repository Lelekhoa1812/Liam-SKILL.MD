#!/usr/bin/env python3
"""Check citations and search the scholarly record through free public APIs.

Catches the commonest literature failure of research agents: citing a paper that does not exist, or whose
title, year or authors do not match the citation. Standard library only (Python 3.8+).

Commands:
  verify --doi 10.1038/nature14539 [--title "Deep learning"]    Crossref lookup (+ OpenAlex retraction flag)
  verify --arxiv 1706.03762 [--title "Attention is all you need"] arXiv API lookup
  verify --title "Attention is all you need" [--year 2017]       OpenAlex title search, best match
  batch refs.jsonl                                              one JSON object per line with doi/arxiv/title
  search "query words" --source openalex|arxiv|crossref [--limit 10]

Verdicts: verified (found, and the title matches when one is given), exists (found, no title to compare,
  or the retraction check could not run),
mismatch (found, but the title does not match), retracted, not_found, error. A verified citation still has
to be READ before a claim relies on it: this script checks existence, not that the paper says what you claim.

Politeness: a truthful generic user agent, one request at a time, at least 3 s between arXiv calls,
back-off on HTTP 429 using Retry-After. Optional key from the environment: OPENALEX_API_KEY. Never send the user's email or other personal data
to obtain a key: ask the user to do that themselves.

Exit codes: 0 every citation verified or exists, 1 usage or network problem, 5 at least one citation is
mismatch, retracted or not_found.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

USER_AGENT = "agentic-researcher-scholar/1.0 (citation checker; standard library urllib)"
MIN_INTERVAL = {"export.arxiv.org": 3.1, "api.crossref.org": 0.25, "api.openalex.org": 0.15}
CROSSREF_QUERY_INTERVAL = 1.05
TITLE_MATCH = 0.85
EXIT_OK, EXIT_USAGE, EXIT_BAD_CITATION = 0, 1, 5
ATOM = "{http://www.w3.org/2005/Atom}"
_last_call: dict[str, float] = {}


class NetError(Exception):
    pass


def norm(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = re.sub(r"[^0-9a-z]+", " ", text.lower())
    return " ".join(text.split())


def similarity(a: str, b: str) -> float:
    return round(difflib.SequenceMatcher(None, norm(a), norm(b)).ratio(), 3)


def fetch(url: str, retries: int = 3) -> tuple[int, str]:
    """GET a URL politely. Returns (status, body). Tests replace this function."""
    host = urllib.parse.urlparse(url).netloc
    interval = MIN_INTERVAL.get(host, 0.5)
    if host == "api.crossref.org" and "?" in url:
        interval = max(interval, CROSSREF_QUERY_INTERVAL)  # public pool: queries 1/s, DOI lookups 5/s
    for attempt in range(retries + 1):
        wait = interval - (time.monotonic() - _last_call.get(host, 0.0))
        if wait > 0:
            time.sleep(wait)
        headers = {"User-Agent": USER_AGENT, "Accept": "application/json, application/atom+xml;q=0.9"}
        req = urllib.request.Request(url, headers=headers)
        _last_call[host] = time.monotonic()
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < retries:
                retry_after = exc.headers.get("Retry-After", "")
                time.sleep(float(retry_after) if retry_after.isdigit() else 2 ** (attempt + 1))
                continue
            return exc.code, exc.read().decode("utf-8", "replace") if exc.fp else ""
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            if attempt < retries:
                time.sleep(2 ** attempt)
                continue
            raise NetError(f"{host}: {exc}") from exc
    raise NetError(f"{host}: gave up after {retries} retries")


def with_key(url: str) -> str:
    key = os.environ.get("OPENALEX_API_KEY")
    if key and "api.openalex.org" in url:
        url += ("&" if "?" in url else "?") + "api_key=" + urllib.parse.quote(key)
    return url


def title_verdict(found_title: str, claimed: str | None) -> tuple[str, float | None]:
    if not claimed:
        return "exists", None
    score = similarity(found_title, claimed)
    return ("verified" if score >= TITLE_MATCH else "mismatch"), score


def openalex_retracted(doi: str) -> bool | None:
    try:
        status, body = fetch(with_key(f"https://api.openalex.org/works/doi:{urllib.parse.quote(doi)}?select=id,is_retracted"))
    except NetError:
        return None
    if status != 200:
        return None
    try:
        return bool(json.loads(body).get("is_retracted"))
    except json.JSONDecodeError:
        return None


NOTICE_RETRACTS = {"retraction", "withdrawal", "removal"}
NOTICE_CONCERN = {"expression_of_concern", "expression-of-concern"}


def verify_doi(doi: str, title: str | None, check_retraction: bool = True) -> dict:
    doi = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", doi.strip(), flags=re.I)
    status, body = fetch(f"https://api.crossref.org/works/{urllib.parse.quote(doi)}")
    if status == 404:
        return {"kind": "doi", "id": doi, "verdict": "not_found", "source": "crossref"}
    if status != 200:
        return {"kind": "doi", "id": doi, "verdict": "error", "source": "crossref", "http": status}
    try:
        msg = json.loads(body)["message"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return {"kind": "doi", "id": doi, "verdict": "error", "source": "crossref", "detail": "unexpected response body"}
    found = (msg.get("title") or [""])[0]
    verdict, score = title_verdict(found, title)
    year = None
    for key in ("published", "issued", "published-print", "published-online"):
        parts = (msg.get(key) or {}).get("date-parts") or []
        if parts and parts[0] and parts[0][0]:
            year = parts[0][0]
            break
    result = {
        "kind": "doi", "id": doi, "verdict": verdict, "source": "crossref", "title": found, "title_match": score,
        "year": year, "authors": [a.get("family") or a.get("name") for a in msg.get("author", [])][:8],
        "venue": (msg.get("container-title") or [None])[0], "type": msg.get("type"),
        "url": f"https://doi.org/{doi}",
    }
    notices = [n for n in (msg.get("update-to") or []) if isinstance(n, dict)]
    if notices:
        result["update_to"] = msg["update-to"]
    # Crossref's own notice is decisive even when OpenAlex cannot be reached: a retraction, withdrawal or
    # removal notice on this DOI means the record is not usable as evidence.
    notice_types = {str(n.get("type", "")).lower() for n in notices}
    notice_retracted = bool(notice_types & NOTICE_RETRACTS)
    if notice_types & NOTICE_CONCERN:
        result["note"] = "publisher or Retraction Watch notice: expression of concern; read the notice before relying on it"
    if notice_retracted:
        result["retracted"] = True
        result["retraction_source"] = "crossref-notice"
        result["verdict"] = "retracted"
    elif check_retraction:
        retracted = openalex_retracted(doi)
        result["retracted"] = retracted
        if retracted:
            result["verdict"] = "retracted"
        elif retracted is None:
            # fail closed: an unchecked retraction status is not a clean bill of health
            result["retraction_check"] = "unavailable"
            if result["verdict"] == "verified":
                result["verdict"] = "exists"
                result["note"] = ("title matches, but the retraction check could not run; re-check later or "
                                  "confirm on the publisher page before treating it as verified")
    return result


def parse_arxiv(body: str) -> list[dict]:
    root = ET.fromstring(body)
    entries = []
    for entry in root.findall(f"{ATOM}entry"):
        title = " ".join((entry.findtext(f"{ATOM}title") or "").split())
        ident = entry.findtext(f"{ATOM}id") or ""
        if title.lower() == "error" or "api/errors" in ident:
            continue
        entries.append({
            "id": ident.rsplit("/abs/", 1)[-1], "title": title,
            "year": int((entry.findtext(f"{ATOM}published") or "0000")[:4] or 0) or None,
            "authors": [a.findtext(f"{ATOM}name") for a in entry.findall(f"{ATOM}author")][:8],
            "url": ident,
        })
    return entries


def verify_arxiv(arxiv_id: str, title: str | None) -> dict:
    arxiv_id = re.sub(r"^(arxiv:|https?://arxiv\.org/(abs|pdf)/)", "", arxiv_id.strip(), flags=re.I)
    arxiv_id = re.sub(r"\.pdf$", "", arxiv_id)
    status, body = fetch(f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(arxiv_id)}")
    if status != 200:
        return {"kind": "arxiv", "id": arxiv_id, "verdict": "error", "source": "arxiv", "http": status}
    try:
        entries = parse_arxiv(body)
    except ET.ParseError:
        return {"kind": "arxiv", "id": arxiv_id, "verdict": "error", "source": "arxiv", "detail": "unparseable response"}
    if not entries:
        return {"kind": "arxiv", "id": arxiv_id, "verdict": "not_found", "source": "arxiv"}
    e = entries[0]
    verdict, score = title_verdict(e["title"], title)
    return {"kind": "arxiv", "id": arxiv_id, "verdict": verdict, "source": "arxiv", "title": e["title"],
            "title_match": score, "year": e["year"], "authors": e["authors"], "url": e["url"]}


def openalex_search(query: str, limit: int, title_only: bool = False) -> list[dict]:
    q = urllib.parse.quote(query)
    flt = f"filter=title.search:{q}" if title_only else f"search={q}"
    status, body = fetch(with_key(f"https://api.openalex.org/works?{flt}&per-page={limit}"
                                  "&select=id,title,doi,publication_year,is_retracted,authorships,cited_by_count"))
    if status != 200:
        raise NetError(f"openalex HTTP {status}")
    try:
        works = json.loads(body).get("results", [])
    except (json.JSONDecodeError, AttributeError) as exc:
        raise NetError("openalex returned an unexpected body") from exc
    out = []
    for w in works:
        out.append({"title": w.get("title") or "", "year": w.get("publication_year"), "doi": w.get("doi"),
                    "openalex": w.get("id"), "retracted": w.get("is_retracted"), "cited_by": w.get("cited_by_count"),
                    "authors": [((a.get("author") or {}).get("display_name")) for a in (w.get("authorships") or [])][:8]})
    return out


def verify_title(title: str, year: int | None) -> dict:
    candidates = openalex_search(title, 5, title_only=True)
    if not candidates:
        return {"kind": "title", "id": title, "verdict": "not_found", "source": "openalex"}
    for c in candidates:
        c["title_match"] = similarity(c["title"], title)
    best = max(candidates, key=lambda c: (c["title_match"], c.get("cited_by") or 0))
    verdict = "verified" if best["title_match"] >= TITLE_MATCH else "not_found"
    if verdict == "verified" and year and best.get("year") and abs(best["year"] - year) > 1:
        verdict = "mismatch"
    if verdict == "verified" and best.get("retracted"):
        verdict = "retracted"
    return {"kind": "title", "id": title, "verdict": verdict, "source": "openalex", "best": best,
            "title_match": best["title_match"]}


def arxiv_search(query: str, limit: int) -> list[dict]:
    status, body = fetch("https://export.arxiv.org/api/query?search_query=" + urllib.parse.quote(f"all:{query}")
                         + f"&start=0&max_results={limit}")
    if status != 200:
        raise NetError(f"arxiv HTTP {status}")
    return parse_arxiv(body)


def crossref_search(query: str, limit: int) -> list[dict]:
    status, body = fetch(f"https://api.crossref.org/works?query.bibliographic={urllib.parse.quote(query)}&rows={limit}")
    if status != 200:
        raise NetError(f"crossref HTTP {status}")
    try:
        items = json.loads(body)["message"].get("items", [])
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError) as exc:
        raise NetError("crossref returned an unexpected body") from exc
    out = []
    for m in items:
        parts = ((m.get("issued") or {}).get("date-parts") or [[None]])[0]
        out.append({"title": (m.get("title") or [""])[0], "year": parts[0] if parts else None, "doi": m.get("DOI"),
                    "venue": (m.get("container-title") or [None])[0]})
    return out


def verify_one(item: dict, check_retraction: bool) -> dict:
    if not isinstance(item, dict):
        return {"verdict": "error", "detail": "each batch line must be a JSON object"}
    title = item.get("title")
    if item.get("doi"):
        return verify_doi(item["doi"], title, check_retraction)
    if item.get("arxiv"):
        return verify_arxiv(item["arxiv"], title)
    if title:
        return verify_title(title, item.get("year"))
    return {"verdict": "error", "detail": "give doi, arxiv or title"}


BAD = ("mismatch", "retracted", "not_found")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="scholar.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify")
    v.add_argument("--doi")
    v.add_argument("--arxiv")
    v.add_argument("--title")
    v.add_argument("--year", type=int)
    v.add_argument("--no-retraction-check", action="store_true")
    b = sub.add_parser("batch")
    b.add_argument("file", help="JSON Lines: {\"doi\": ...} or {\"arxiv\": ...} or {\"title\": ..., \"year\": ...}")
    b.add_argument("--no-retraction-check", action="store_true")
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--source", choices=("openalex", "arxiv", "crossref"), default="openalex")
    s.add_argument("--limit", type=int, default=10)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.cmd == "search":
            if not 1 <= args.limit <= 50:
                print("error: --limit must be 1-50", file=sys.stderr)
                return EXIT_USAGE
            fn = {"openalex": openalex_search, "arxiv": arxiv_search, "crossref": crossref_search}[args.source]
            print(json.dumps({"source": args.source, "query": args.query, "results": fn(args.query, args.limit)}, indent=2))
            return EXIT_OK
        if args.cmd == "verify":
            if not (args.doi or args.arxiv or args.title):
                print("error: give --doi, --arxiv or --title", file=sys.stderr)
                return EXIT_USAGE
            items = [{"doi": args.doi, "arxiv": args.arxiv, "title": args.title, "year": args.year}]
        else:
            items = []
            with open(args.file, encoding="utf-8") as handle:
                for n, line in enumerate(handle, start=1):
                    if line.strip():
                        try:
                            items.append(json.loads(line))
                        except json.JSONDecodeError:
                            print(f"error: {args.file} line {n} is not JSON", file=sys.stderr)
                            return EXIT_USAGE
        results = [verify_one(i, not args.no_retraction_check) for i in items]
    except NetError as exc:
        print(f"error: network: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    bad = [r for r in results if r.get("verdict") in BAD]
    errors = [r for r in results if r.get("verdict") == "error"]
    print(json.dumps({"results": results, "bad": len(bad), "errors": len(errors)}, indent=2))
    if bad:
        return EXIT_BAD_CITATION
    return EXIT_USAGE if errors else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
