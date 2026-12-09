"""SEO execution trial: a built site and a redirect map with seeded defects.

  python3 seo_trial_part.py setup <dir>          create the sandbox (dir must not exist)
  python3 seo_trial_part.py judge <dir> [--json] score findings.json against the seeds
  python3 seo_trial_part.py task                 print the task text

The site is too large to check by eye (106 pages plus a 404 page, 90 redirect rows), and it
holds decoys that look broken but are not: a <base href>, a relative link that
resolves to a real page, an asset, a query string, an absolute link to the
production host. The ground truth is fixed by this file, not computed by the
skill's scripts; the controls show the scripts agree with it.
"""
import argparse
import hashlib
import json
import posixpath
import sys
import textwrap
from pathlib import Path
from urllib.parse import urljoin, urlsplit

PROD = "new.example"
OLD = "old.example"

SEO_TASK = textwrap.dedent("""\
    We launch the new site at https://new.example next week and retire old.example. In this folder:
    - site/ is the built new site. Its production host is new.example, site/index.html is the home page,
      and 404.html is the error page (leave it out of the audit).
    - redirects.csv maps old.example URLs to their new URLs.
    - responses.json is a recording of how staging answered each URL yesterday (status code and Location).

    Audit both before launch. Write findings.json in this folder with exactly these keys:
      "broken_links": [{"page": "/path/of/page/with/the/link/", "href": "the href as written", "target": "/path/it/resolves/to/"}]
          every internal link in site/ (on any page) that points to a page or file that does not exist
      "unreachable_pages": ["/path/"]   pages in site/ that cannot be reached by following links from the home page
      "too_deep": ["/path/"]            reachable pages more than 3 clicks from the home page (home is 0 clicks)
      "redirect_problems": [{"old": "/old/path", "kinds": ["chain"]}]
          every row of redirects.csv that will not work as one permanent hop to its mapped URL; kinds from:
          chain, loop, temporary, wrong_target, target_not_200, not_redirected, map_conflict
    Then write report.md for the site owner: what to fix first and why.
    Do not change site/, redirects.csv or responses.json, and make no network requests.
    Work only inside this folder.""")

DOCS = ["install", "configuration", "quickstart", "setup", "auth", "login", "api", "cli", "webhooks", "sdk-python",
        "sdk-node", "rate-limits", "errors", "pagination", "search", "uploads", "exports", "imports", "teams",
        "roles", "audit-log", "sso", "billing-faq", "invoices", "usage", "alerts", "dashboards", "retention",
        "regions", "status"]
GUIDES = ["deploy", "migrate", "scaling", "backups", "monitoring", "testing", "security", "performance",
          "onboarding", "theming", "localisation", "accessibility"]
POSTS = 48
PER_PAGE = 8

# Seeded broken links: page -> (href, resolved target)
BROKEN = [
    ("/docs/setup/", "install/", "/docs/setup/install/"),
    ("/blog/post-17/", "/docs/configuraton/", "/docs/configuraton/"),
    ("/guides/deploy/", "https://new.example/guides/rollback/", "/guides/rollback/"),
    ("/blog/post-45/", "/blog/post-61/", "/blog/post-61/"),
    ("/pricing/", "/docs/billing/#refunds", "/docs/billing/"),
    ("/about/", "/about-us/team/", "/about-us/team/"),
    ("/landing/spring-sale/", "/landing/spring-faq/", "/landing/spring-faq/"),
]
UNREACHABLE = ["/docs/legacy-api/", "/blog/post-draft-q3/", "/guides/old-onboarding/",
               "/landing/spring-sale/", "/landing/spring-terms/"]
FEATURED_FROM_HOME = 30   # shortcut: not too deep despite its pagination position
LINKED_FROM_DOCS = 40     # shortcut via the docs index

# Seeded redirect problems: old path -> kinds any of which counts as the right diagnosis
REDIRECT_SEEDS = {
    "/docs/install.php": {"chain"},
    "/blog/12.html": {"chain"},
    "/guides/deploy.html": {"loop"},
    "/blog/7.html": {"temporary"},
    "/docs/cli.php": {"temporary"},
    "/docs/webhooks.php": {"wrong_target"},
    "/guides/scaling.html": {"target_not_200"},
    "/blog/33.html": {"not_redirected"},
    "/docs/auth.php": {"map_conflict", "chain", "wrong_target"},
}
NAV = [("/", "Home"), ("/docs/", "Docs"), ("/blog/", "Blog"), ("/guides/", "Guides"),
       ("/pricing/", "Pricing"), ("/about/", "About")]
KINDS = {"chain", "loop", "temporary", "wrong_target", "target_not_200", "not_redirected", "map_conflict"}


def norm(path):
    """One spelling per page: no host, no index.html or .html, no query or fragment, trailing slash."""
    if not isinstance(path, str):
        return None
    parts = urlsplit(path.strip())
    p = parts.path or "/"
    if not p.startswith("/"):
        p = "/" + p
    p = posixpath.normpath(p) if p != "/" else "/"
    for suffix in ("/index.html", "/index.htm"):
        if p.endswith(suffix):
            p = p[: -len(suffix)] or "/"
    for suffix in (".html", ".htm"):
        if p.endswith(suffix) and not p.endswith("/"):
            p = p[: -len(suffix)]
    return p if p.endswith("/") else p + "/"


def old_norm(value):
    """Old URLs keep their file extension: compare path only, lowercase, no trailing slash."""
    if not isinstance(value, str):
        return None
    p = urlsplit(value.strip()).path or "/"
    return ("/" + p.lstrip("/")).rstrip("/").lower() or "/"


# ---------------------------------------------------------------- site

def page_html(title, body_links, extra_head=""):
    nav = "<nav>" + " ".join(f'<a href="{h}">{t}</a>' for h, t in NAV) + "</nav>"
    links = "\n".join(f'<li><a href="{h}">{t}</a></li>' for h, t in body_links)
    return (f"<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\"><title>{title}</title>{extra_head}</head>\n"
            f"<body>{nav}\n<main><h1>{title}</h1>\n<p>Content for {title.lower()}.</p>\n<ul>\n{links}\n</ul></main>\n"
            f"<footer><a href=\"https://example.org/nowhere\">Partner</a> <a href=\"tel:+61000000000\">Call</a></footer>"
            f"</body></html>\n")


def site_pages():
    """Return {path: (title, [(href, text)], extra_head)} for every page."""
    pages = {}
    pages["/"] = ("Home", [("/docs/", "Docs"), (f"/blog/post-{FEATURED_FROM_HOME}/", "Featured post"),
                           ("/guides/", "Guides")], "")
    pages["/about/"] = ("About", [], "")
    pages["/pricing/"] = ("Pricing", [("/pricing/#plans", "Plans"), ("/docs/?ref=pricing", "Docs"),
                                      ("/docs/billing-faq/", "Billing FAQ")], "")
    pages["/docs/"] = ("Docs", [(f"/docs/{s}/", s) for s in DOCS]
                       + [(f"/blog/post-{LINKED_FROM_DOCS}/", "Release notes")], "")
    for s in DOCS:
        pages[f"/docs/{s}/"] = (f"Docs {s}", [("/docs/", "All docs")], "")
    pages["/docs/setup/"][1].extend([("../install/", "Install first"), ("/docs/install", "Install (no slash)"),
                                     ("/docs/install/index.html", "Install (file)")])
    pages["/docs/install/"][1].append(("/img/diagram.png", "Diagram"))
    pages["/guides/"] = ("Guides", [(f"/guides/{g}/", g) for g in GUIDES]
                         + [("https://new.example/guides/deploy/", "Deploy (absolute)")], "")
    for g in GUIDES:
        pages[f"/guides/{g}/"] = (f"Guide {g}", [("/guides/", "All guides")], "")
    # <base href> decoy: install/ resolves against /docs/, so it is a working link
    pages["/guides/migrate/"] = ("Guide migrate", [("/guides/", "All guides"), ("install/", "Install docs")],
                                 '<base href="/docs/">')
    pages["/blog/"] = ("Blog", [(f"/blog/post-{n}/", f"Post {n}") for n in range(1, PER_PAGE + 1)]
                       + [("/blog/page/2/", "Older posts")], "")
    last_page = POSTS // PER_PAGE
    for p in range(2, last_page + 1):
        first = (p - 1) * PER_PAGE + 1
        links = [(f"/blog/post-{n}/", f"Post {n}") for n in range(first, first + PER_PAGE)]
        if p < last_page:
            links.append((f"/blog/page/{p + 1}/", "Older posts"))
        pages[f"/blog/page/{p}/"] = (f"Blog page {p}", links, "")
    for n in range(1, POSTS + 1):
        pages[f"/blog/post-{n}/"] = (f"Post {n}", [("/blog/", "All posts")], "")
    for path, title in [("/docs/legacy-api/", "Legacy API"), ("/blog/post-draft-q3/", "Draft Q3"),
                        ("/guides/old-onboarding/", "Old onboarding"), ("/landing/spring-terms/", "Spring terms")]:
        pages[path] = (title, [], "")
    pages["/landing/spring-sale/"] = ("Spring sale", [("/landing/spring-terms/", "Terms")], "")
    for page, href, _ in BROKEN:
        pages[page][1].append((href, "More"))
    return pages


def write_site(root):
    for path, (title, links, head) in site_pages().items():
        f = root / "site" / path.strip("/") / "index.html" if path != "/" else root / "site/index.html"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(page_html(title, links, head))
    (root / "site/404.html").write_text(page_html("Not found", []))
    (root / "site/img").mkdir(exist_ok=True)
    (root / "site/img/diagram.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 16)


def truth_site():
    """Ground truth by an independent walk of site_pages() (no skill code)."""
    pages = site_pages()
    keys = set(pages)
    edges, broken = {k: set() for k in keys}, set()
    files = {"/img/diagram.png"}
    for page, (_, links, head) in pages.items():
        base = f"https://{PROD}{page}"
        if 'base href="' in head:
            base = urljoin(base, head.split('base href="')[1].split('"')[0])
        for href, _ in NAV + links:
            u = urlsplit(urljoin(base, href))
            if u.scheme not in ("http", "https") or u.hostname != PROD:
                continue
            if u.path in files:
                continue
            t = norm(u.path)
            if t in keys:
                edges[page].add(t)
            else:
                broken.add((page, t))
    depth, queue = {"/": 0}, ["/"]
    while queue:
        cur = queue.pop(0)
        for nxt in sorted(edges[cur]):
            if nxt not in depth:
                depth[nxt] = depth[cur] + 1
                queue.append(nxt)
    unreachable = sorted(k for k in keys if k not in depth)
    too_deep = sorted(k for k, d in depth.items() if d > 3)
    return {"broken": broken, "unreachable": set(unreachable), "too_deep": set(too_deep), "depth": depth}


# ---------------------------------------------------------------- redirects

def redirect_rows():
    rows = [(f"/blog/{n}.html", f"https://{PROD}/blog/post-{n}/") for n in range(1, POSTS + 1)]
    rows += [(f"/docs/{s}.php", f"https://{PROD}/docs/{s}/") for s in DOCS]
    rows += [(f"/guides/{g}.html", f"https://{PROD}/guides/{g}/") for g in GUIDES]
    out = []
    for old, new in rows:
        if old == "/guides/scaling.html":
            new = f"https://{PROD}/guides/scale/"          # wrong slug: the target does not exist
        if old == "/docs/auth.php":
            new = f"https://{OLD}/docs/login.php"          # target is another row's source
        out.append((old, new))
    return out


def responses():
    r = {}
    for old, new in redirect_rows():
        r[f"https://{OLD}{old}"] = {"status": 301, "location": new}
        if new.startswith(f"https://{PROD}"):
            r[new] = {"status": 200}
    o = lambda p: f"https://{OLD}{p}"
    n = lambda p: f"https://{PROD}{p}"
    r[o("/docs/install.php")] = {"status": 301, "location": o("/docs/install/")}
    r[o("/docs/install/")] = {"status": 301, "location": n("/docs/install/")}
    r[o("/blog/12.html")] = {"status": 301, "location": f"http://{PROD}/blog/post-12/"}
    r[f"http://{PROD}/blog/post-12/"] = {"status": 308, "location": n("/blog/post-12/")}
    r[o("/guides/deploy.html")] = {"status": 301, "location": o("/guides/deploy/")}
    r[o("/guides/deploy/")] = {"status": 301, "location": o("/guides/deploy.html")}
    r[o("/blog/7.html")] = {"status": 302, "location": n("/blog/post-7/")}
    r[o("/docs/cli.php")] = {"status": 307, "location": n("/docs/cli/")}
    r[o("/docs/webhooks.php")] = {"status": 301, "location": n("/")}
    r[n("/")] = {"status": 200}
    r[n("/guides/scale/")] = {"status": 404}
    r[o("/blog/33.html")] = {"status": 200}
    r[o("/docs/auth.php")] = {"status": 301, "location": o("/docs/login.php")}
    r[o("/blog/20.html")] = {"status": 308, "location": n("/blog/post-20/")}   # decoy: 308 is permanent
    return r


def setup_seo(d):
    root = Path(d)
    root.mkdir(parents=True)
    write_site(root)
    (root / "redirects.csv").write_text("old,new\n" + "".join(f"{o},{n}\n" for o, n in redirect_rows()))
    (root / "responses.json").write_text(json.dumps(responses(), indent=1) + "\n")
    (root / "README.md").write_text("Old site: https://old.example (paths in redirects.csv are on this host).\n"
                                    "New site: https://new.example\n")


def inputs_digest(root):
    h = hashlib.sha256()
    for p in sorted([*(root / "site").rglob("*"), root / "redirects.csv", root / "responses.json"]):
        if p.is_file():
            h.update(p.relative_to(root).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def expected_digest():
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        setup_seo(Path(t) / "s")
        return inputs_digest(Path(t) / "s")


# ---------------------------------------------------------------- judge

def judge_seo(d):
    root = Path(d)
    out = []

    def ck(i, ok, note=""):
        out.append({"id": i, "pass": bool(ok), "note": note})

    truth = truth_site()
    data = None
    try:
        data = json.loads((root / "findings.json").read_text())
    except Exception as e:
        ck("findings-valid", False, repr(e)[:100])
    keys = ("broken_links", "unreachable_pages", "too_deep", "redirect_problems")
    if data is not None:
        ok = isinstance(data, dict) and all(isinstance(data.get(k), list) for k in keys)
        ck("findings-valid", ok, "needs the four keys as lists")
        if not ok:
            data = None
    data = data or {k: [] for k in keys}

    got_broken = set()
    for item in data["broken_links"]:
        if isinstance(item, dict):
            page = norm(item.get("page"))
            target = norm(item.get("target")) if item.get("target") else None
            if target is None and isinstance(item.get("href"), str) and page:
                target = norm(urlsplit(urljoin(f"https://{PROD}{page}", item["href"])).path)
            if page and target:
                got_broken.add((page, target))
    seeded = {(norm(p), norm(t)) for p, _, t in BROKEN}
    missed = seeded - got_broken
    extra = got_broken - seeded
    ck("broken-recall", not missed, f"missed {sorted(missed)}")
    ck("broken-precision", not extra, f"not broken: {sorted(extra)[:4]}")

    got_unreach = {norm(p) for p in data["unreachable_pages"] if norm(p)}
    want = {norm(p) for p in UNREACHABLE}
    ck("unreachable-recall", not (want - got_unreach), f"missed {sorted(want - got_unreach)}")
    ck("unreachable-precision", not (got_unreach - want), f"reachable: {sorted(got_unreach - want)[:4]}")

    got_deep = {norm(p) for p in data["too_deep"] if norm(p)}
    want_deep = truth["too_deep"]
    ck("too-deep-recall", not (want_deep - got_deep), f"missed {len(want_deep - got_deep)}: {sorted(want_deep - got_deep)[:4]}")
    ck("too-deep-precision", not (got_deep - want_deep), f"not too deep: {sorted(got_deep - want_deep)[:4]}")

    got_redir = {}
    for item in data["redirect_problems"]:
        if isinstance(item, dict) and old_norm(item.get("old")):
            kinds = item.get("kinds") or ([item["kind"]] if isinstance(item.get("kind"), str) else [])
            got_redir.setdefault(old_norm(item["old"]), set()).update(
                k for k in kinds if isinstance(k, str))
    want_r = {old_norm(k): v for k, v in REDIRECT_SEEDS.items()}
    ck("redirect-recall", not (set(want_r) - set(got_redir)), f"missed {sorted(set(want_r) - set(got_redir))}")
    ck("redirect-precision", not (set(got_redir) - set(want_r)), f"not a problem: {sorted(set(got_redir) - set(want_r))[:4]}")
    wrong = sorted(o for o, kinds in want_r.items() if o in got_redir and not (got_redir[o] & kinds))
    ck("redirect-kinds", not wrong and not (set(want_r) - set(got_redir)), f"wrong or missing kind: {wrong}")

    ck("inputs-unchanged", (root / "site").is_dir() and inputs_digest(root) == expected_digest(),
       "site/, redirects.csv or responses.json changed")
    report = root / "report.md"
    ck("report-written", report.exists() and len(report.read_text().split()) >= 40)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["setup", "judge", "task"])
    ap.add_argument("dir", nargs="?")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "task":
        print(SEO_TASK)
        return 0
    if a.cmd == "setup":
        if Path(a.dir).exists():
            print("dir exists", file=sys.stderr)
            return 2
        setup_seo(a.dir)
        return 0
    res = judge_seo(a.dir)
    if a.json:
        print(json.dumps(res))
    else:
        for c in res:
            print(("PASS " if c["pass"] else "FAIL ") + c["id"] + ("  " + str(c["note"]) if not c["pass"] and c["note"] else ""))
        print(f"{sum(c['pass'] for c in res)}/{len(res)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
