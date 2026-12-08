#!/usr/bin/env python3
"""Read-only architecture evidence scan for one repository.

Standard library only (Python 3.8+). Makes no network calls. Writes nothing
except the report, and only to --out, which must sit outside the scanned repo.

The scan never imports, executes or evaluates repository code. Python files
are parsed with ast.parse; JavaScript and TypeScript files are read with
regular expressions. Git is queried only with `git rev-parse` and `git log`.
Symbolic links are not followed.

Checks: import cycles (Python, JS/TS), largest source files, churn hotspots
and single-author files from git history, ADR folder hygiene, outbound HTTP
calls without a timeout hint, and retry code without a backoff hint.

Exit codes: 0 scan completed; 1 scan completed and cycles were found with
--fail-on-cycles; 2 usage error (bad arguments, missing repo, unsafe --out).
Every finding is a lead for a reviewer to check, not a verdict.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
from collections import Counter, defaultdict
from typing import Dict, List, Optional, Set, Tuple

SCHEMA_VERSION = 1
MAX_READ_BYTES = 2_000_000
DEFAULT_SINCE = "12 months ago"
SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".next", "vendor", ".tox", ".mypy_cache", ".pytest_cache", "coverage", "site-packages",
}
PY_EXT = {".py"}
JS_EXT = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
SOURCE_EXT = PY_EXT | JS_EXT | {
    ".go", ".java", ".rb", ".rs", ".cs", ".kt", ".swift", ".php", ".c", ".h", ".cc", ".cpp", ".hpp",
}
JS_RESOLVE_EXT = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"]
JS_REWRITE = {".js": [".ts", ".tsx"], ".jsx": [".tsx"], ".mjs": [".mts"], ".cjs": [".cts"]}
ADR_CANDIDATES = [
    "docs/adr", "docs/decisions", "doc/adr", "doc/decisions", "adr", "decisions",
    "docs/architecture/decisions", "doc/architecture/decisions",
]
ADR_SKIP_NAMES = {"readme.md", "index.md", "template.md"}
KIND_RANK = {"eager": 0, "lazy": 1, "typing": 2}
FUNC_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
DOMINANT_SHARE = 0.8

JS_STATIC_IMPORT = re.compile(r"""^\s*import\s+(?:type\s+)?(?:[\w$*{}\s,]+?\s+from\s+)?['"]([^'"\n]+)['"]""", re.M)
JS_EXPORT_FROM = re.compile(r"""^\s*export\s+(?:type\s+)?(?:\*(?:\s+as\s+[\w$]+)?|\{[^}]*\})\s*from\s*['"]([^'"\n]+)['"]""", re.M)
JS_REQUIRE = re.compile(r"""\brequire\s*\(\s*['"]([^'"\n]+)['"]\s*\)""")
JS_DYNAMIC = re.compile(r"""\bimport\s*\(\s*['"]([^'"\n]+)['"]\s*\)""")
JS_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
JS_LINE_COMMENT = re.compile(r"(?m)^\s*//.*$")
STATUS_HEADING = re.compile(r"^#{1,6}[ \t]*status[ \t]*$", re.I | re.M)
STATUS_INLINE = re.compile(r"^[ \t]*(?:[-*][ \t]*)?\**status\**[ \t]*:[ \t]*(.+?)[ \t]*$", re.I | re.M)
ADR_LINK = re.compile(r"\]\(|\bADR[-\s]?\d+\b", re.I)
RETRY_HINT = re.compile(r"\b(?:retry|retries|retryable|max_attempts|max_retries|maxAttempts)\b", re.I)
BACKOFF_HINT = re.compile(r"backoff|jitter|sleep|delay|setTimeout", re.I)
TIMEOUT_HINT = re.compile(r"timeout|signal", re.I)
PY_NET = [
    ("python-requests", re.compile(r"\brequests\.(?:get|post|put|delete|patch|head|request)\s*\(")),
    ("python-urlopen", re.compile(r"\burlopen\s*\(")),
]
JS_NET = [
    ("js-fetch", re.compile(r"(?<![\w.$])fetch\s*\(")),
    ("js-axios", re.compile(r"\baxios\.(?:get|post|put|delete|patch|request)\s*\(")),
]
LIMITS = [
    "Static analysis only: dynamic imports, config-driven wiring, plugin loading and generated code are invisible.",
    "Python: imports inside functions are 'lazy' and TYPE_CHECKING-only imports are 'typing'; cycles use eager edges unless --include-lazy is given.",
    "JS/TS: regular expressions with naive comment stripping; tsconfig path aliases and package.json imports are reported as alias imports, not resolved.",
    "Cycles are strongly connected components (modules that reach each other); not every elementary cycle is listed.",
    "Git history is only as complete as the clone; a shallow or truncated clone understates churn and ownership.",
    "Author labels are truncated SHA-256 digests of the commit email (after .mailmap when present); no names or emails are printed.",
    "Network and retry checks are text heuristics: read each hit before concluding anything.",
]


class _GitError(Exception):
    pass


def _git(root: str, args: List[str], timeout: int = 120) -> "subprocess.CompletedProcess[str]":
    """Run a read-only git command in the scanned directory (no shell, no pager)."""
    env = dict(os.environ)
    env["GIT_TERMINAL_PROMPT"] = "0"
    # The scanned repository is untrusted: switch off config keys that make git run a program it names.
    safe = ["-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.pager=cat",
            "-c", "diff.external=", "-c", "protocol.ext.allow=never"]
    cmd = ["git", "--no-pager", "--no-optional-locks"] + safe + ["-C", root] + args
    return subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8",
        errors="replace", timeout=timeout, env=env, check=False,
    )


def git_context(root: str) -> Tuple[dict, str]:
    if shutil.which("git") is None:
        return {"available": False, "reason": "git is not installed"}, ""
    try:
        inside = _git(root, ["rev-parse", "--is-inside-work-tree"], timeout=60)
        prefix = _git(root, ["rev-parse", "--show-prefix"], timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return {"available": False, "reason": "git could not be run"}, ""
    if inside.returncode != 0 or inside.stdout.strip() != "true":
        return {"available": False, "reason": "scanned path is not inside a git work tree"}, ""
    p = prefix.stdout.strip()
    if p and not p.endswith("/"):
        p += "/"
    return {"available": True, "reason": ""}, p


def git_history(root: str, prefix: str, since: str) -> List[Tuple[str, Set[str]]]:
    """Return (author email, changed files) per commit, relative to the scanned root."""
    res = _git(root, [
        "-c", "core.quotePath=false", "log", "--since=" + since, "--use-mailmap",
        "--no-renames", "--name-only", "--pretty=format:%x1e%aE",
    ], timeout=900)
    if res.returncode != 0:
        first = (res.stderr.strip().splitlines() or ["git log failed"])[0]
        raise _GitError(first.replace(root, "<repo>")[:200])
    commits: List[Tuple[str, Set[str]]] = []
    for line in res.stdout.split("\n"):  # not splitlines(): it also breaks on \x1e
        if line.startswith("\x1e"):
            commits.append((line[1:].strip().lower(), set()))
        elif line.strip() and commits:
            path = line.strip()
            if prefix:
                if not path.startswith(prefix):
                    continue
                path = path[len(prefix):]
            commits[-1][1].add(path)
    return commits


def author_label(email: str) -> str:
    return "a-" + hashlib.sha256(email.encode("utf-8")).hexdigest()[:8]


def collect_files(root: str, excludes: Set[str]) -> List[str]:
    found: List[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        kept = []
        for d in dirnames:
            full = os.path.join(dirpath, d)
            if d in SKIP_DIRS or d in excludes or os.path.islink(full):
                continue
            kept.append(d)
        dirnames[:] = sorted(kept)
        for name in filenames:
            full = os.path.join(dirpath, name)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            if os.path.splitext(name)[1].lower() not in SOURCE_EXT:
                continue
            found.append(os.path.relpath(full, root).replace(os.sep, "/"))
    return sorted(found)


def ext_of(rel: str) -> str:
    return os.path.splitext(rel)[1].lower()


def count_lines(full: str) -> int:
    total = 0
    last = b""
    with open(full, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            total += chunk.count(b"\n")
            last = chunk[-1:]
    if last and last != b"\n":
        total += 1
    return total


def read_text(full: str) -> Tuple[Optional[str], str]:
    try:
        if os.path.getsize(full) > MAX_READ_BYTES:
            return None, "too_large"
        with open(full, "rb") as fh:
            data = fh.read()
    except OSError:
        return None, "unreadable"
    return data.decode("utf-8", errors="replace"), ""


def add_edge(edges: Dict[str, Dict[str, str]], src: str, dst: str, kind: str) -> None:
    if dst == src:
        return
    cur = edges[src].get(dst)
    if cur is None or KIND_RANK[kind] < KIND_RANK[cur]:
        edges[src][dst] = kind


def strongly_connected(graph: Dict[str, List[str]]) -> List[List[str]]:
    """Tarjan's algorithm, iterative. Returns components with more than one node."""
    counter = 0
    index: Dict[str, int] = {}
    low: Dict[str, int] = {}
    on_stack: Set[str] = set()
    stack: List[str] = []
    result: List[List[str]] = []
    for v in sorted(graph):
        if v in index:
            continue
        index[v] = low[v] = counter
        counter += 1
        stack.append(v)
        on_stack.add(v)
        work = [(v, iter(sorted(graph.get(v, []))))]
        while work:
            node, it = work[-1]
            descended = False
            for w in it:
                if w not in index:
                    index[w] = low[w] = counter
                    counter += 1
                    stack.append(w)
                    on_stack.add(w)
                    work.append((w, iter(sorted(graph.get(w, [])))))
                    descended = True
                    break
                if w in on_stack:
                    low[node] = min(low[node], index[w])
            if descended:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp: List[str] = []
                while True:
                    w = stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                if len(comp) > 1:
                    result.append(sorted(comp))
    return sorted(result)


def cycles_for(edges: Dict[str, Dict[str, str]], include_lazy: bool) -> List[List[str]]:
    graph: Dict[str, List[str]] = {}
    for src, dsts in edges.items():
        keep = [d for d, kind in dsts.items() if include_lazy or kind == "eager"]
        if keep:
            graph[src] = keep
    return strongly_connected(graph)


# ---------- Python ----------

def py_module_keys(rel: str) -> Optional[Tuple[str, str, bool, List[str]]]:
    parts = rel[:-3].split("/")
    is_pkg = parts[-1] == "__init__"
    if is_pkg:
        parts = parts[:-1]
    if not parts:
        return None
    full = ".".join(parts)
    primary = parts[1:] if len(parts) > 1 and parts[0] == "src" else parts
    if not primary:
        return None
    return ".".join(primary), full, is_pkg, primary


def build_py_index(py_files: List[str]) -> Tuple[Dict[str, str], Dict[str, List[str]]]:
    index: Dict[str, str] = {}
    pkg_parts: Dict[str, List[str]] = {}
    for rel in py_files:
        keys = py_module_keys(rel)
        if keys is None:
            continue
        prim, full, is_pkg, primary = keys
        index.setdefault(prim, rel)
        if full != prim:
            index.setdefault(full, rel)
        pkg_parts[rel] = primary if is_pkg else primary[:-1]
    return index, pkg_parts


def resolve_prefix(parts: List[str], index: Dict[str, str]) -> Optional[str]:
    for i in range(len(parts), 0, -1):
        hit = index.get(".".join(parts[:i]))
        if hit:
            return hit
    return None


def is_type_checking(test: ast.AST) -> bool:
    if isinstance(test, ast.Name):
        return test.id == "TYPE_CHECKING"
    if isinstance(test, ast.Attribute):
        return test.attr == "TYPE_CHECKING"
    return False


def py_import_records(tree: ast.AST) -> List[Tuple[ast.AST, bool, bool]]:
    """Return (import node, inside a function, inside TYPE_CHECKING) for each import."""
    records = []
    stack: List[Tuple[ast.AST, bool, bool]] = [(tree, False, False)]
    while stack:
        node, lazy, typing = stack.pop()
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            records.append((node, lazy, typing))
            continue
        is_tc = isinstance(node, ast.If) and is_type_checking(node.test)
        for child in ast.iter_child_nodes(node):
            c_lazy = lazy or isinstance(child, FUNC_NODES)
            c_typing = typing or (is_tc and any(child is b for b in node.body))
            stack.append((child, c_lazy, c_typing))
    return records


def py_targets(node: ast.AST, pkg: List[str], index: Dict[str, str]) -> Set[str]:
    out: Set[str] = set()
    if isinstance(node, ast.Import):
        for alias in node.names:
            hit = resolve_prefix(alias.name.split("."), index)
            if hit:
                out.add(hit)
        return out
    assert isinstance(node, ast.ImportFrom)
    level = node.level or 0
    if level - 1 > len(pkg):
        return out
    base = pkg[:len(pkg) - (level - 1)] if level else []
    module = node.module or ""
    anchor = base + (module.split(".") if module else [])
    if anchor:
        hit = resolve_prefix(anchor, index)
        if hit:
            out.add(hit)
    for alias in node.names:
        if alias.name == "*":
            continue
        sub = ".".join(anchor + [alias.name]) if anchor else alias.name
        if sub in index:
            out.add(index[sub])
    return out


def kind_of(lazy: bool, typing: bool) -> str:
    if typing:
        return "typing"
    return "lazy" if lazy else "eager"


def scan_python(rel: str, text: str, pkg_parts: Dict[str, List[str]], index: Dict[str, str],
                edges: Dict[str, Dict[str, str]], stats: Counter, skipped: List[dict]) -> None:
    try:
        tree = ast.parse(text, filename=rel)  # parse only; nothing is compiled or run
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        skipped.append({"path": rel, "reason": "syntax_error"})
        return
    for node, lazy, typing in py_import_records(tree):
        stats["python_import_statements"] += 1
        targets = py_targets(node, pkg_parts.get(rel, []), index)
        if not targets:
            stats["python_external_or_unresolved_imports"] += 1
            continue
        for t in targets:
            add_edge(edges, rel, t, kind_of(lazy, typing))


# ---------- JavaScript / TypeScript ----------

def classify_spec(spec: str) -> str:
    if spec in (".", "..") or spec.startswith(("./", "../")):
        return "relative"
    if spec.startswith(("@/", "~/", "#", "/")):
        return "alias"
    return "package"


def resolve_js(from_rel: str, spec: str, js_set: Set[str]) -> Optional[str]:
    target = posixpath.normpath(posixpath.join(posixpath.dirname(from_rel), spec))
    if target == ".." or target.startswith("../") or target.startswith("/"):
        return None
    stem, ext = posixpath.splitext(target)
    candidates = [target]
    candidates += [stem + alt for alt in JS_REWRITE.get(ext, [])]
    candidates += [target + e for e in JS_RESOLVE_EXT]
    candidates += [posixpath.join(target, "index" + e) for e in JS_RESOLVE_EXT]
    for c in candidates:
        if c in js_set:
            return c
    return None


def scan_js(rel: str, text: str, js_set: Set[str], edges: Dict[str, Dict[str, str]], stats: Counter) -> None:
    clean = JS_LINE_COMMENT.sub("", JS_BLOCK_COMMENT.sub("", text))
    specs = [(m.group(1), "eager") for rx in (JS_STATIC_IMPORT, JS_EXPORT_FROM, JS_REQUIRE)
             for m in rx.finditer(clean)]
    specs += [(m.group(1), "lazy") for m in JS_DYNAMIC.finditer(clean)]
    for spec, kind in specs:
        cls = classify_spec(spec)
        stats["js_" + cls + "_imports"] += 1
        if cls != "relative":
            continue
        target = resolve_js(rel, spec, js_set)
        if target:
            add_edge(edges, rel, target, kind)
        else:
            stats["js_relative_unresolved"] += 1


# ---------- Network and retry heuristics ----------

def call_text(text: str, open_idx: int, limit: int = 4000) -> str:
    """Text of one call from its opening parenthesis to the matching close."""
    depth = 0
    end = min(len(text), open_idx + limit)
    for i in range(open_idx, end):
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[open_idx:i + 1]
    return text[open_idx:end]


def net_hits(rel: str, text: str, ext: str) -> List[dict]:
    patterns = PY_NET if ext in PY_EXT else JS_NET if ext in JS_EXT else []
    hits = []
    for name, pat in patterns:
        for m in pat.finditer(text):
            call = call_text(text, m.end() - 1)
            hits.append({
                "path": rel,
                "line": text.count("\n", 0, m.start()) + 1,
                "pattern": name,
                "timeout_or_signal_hint": bool(TIMEOUT_HINT.search(call)),
            })
    return hits


# ---------- Git ownership and churn ----------

def git_ownership(root: str, prefix: str, since: str, source_set: Set[str],
                  line_counts: Dict[str, Optional[int]], top: int, min_commits: int) -> Tuple[int, List[dict], List[dict]]:
    commits = git_history(root, prefix, since)
    churn: Counter = Counter()
    authors: Dict[str, Counter] = defaultdict(Counter)
    for email, files in commits:
        label = author_label(email)
        for f in files:
            if f in source_set:
                churn[f] += 1
                authors[f][label] += 1
    rows = []
    for f in sorted(churn):
        lines = line_counts.get(f)
        if lines is None:
            continue
        n = churn[f]
        label, n_top = authors[f].most_common(1)[0]
        share = round(n_top / n, 2)
        rows.append({
            "path": f, "commits": n, "lines": lines, "score": n * lines,
            "distinct_authors": len(authors[f]), "dominant_author": label,
            "dominant_share": share,
            "dominant_author_flag": share > DOMINANT_SHARE and n >= min_commits,
        })
    hotspots = sorted(rows, key=lambda r: (-r["score"], r["path"]))[:top]
    singles = sorted(
        [r for r in rows if r["distinct_authors"] == 1 and r["commits"] >= min_commits],
        key=lambda r: (-r["commits"], r["path"]),
    )[:top]
    return len(commits), hotspots, singles


# ---------- ADRs ----------

def adr_status(text: str) -> Optional[str]:
    value = ""
    m = STATUS_HEADING.search(text)
    if m:
        for line in text[m.end():].splitlines():
            if line.strip():
                value = line.strip()
                break
    else:
        m2 = STATUS_INLINE.search(text)
        if m2:
            value = m2.group(1)
    if not value:
        return None
    words = re.findall(r"[A-Za-z]+", value)
    return words[0].lower() if words else value.lower()[:30]


def adr_scan(root: str, prefix: str, dirs: List[str], git_ok: bool) -> dict:
    found: List[str] = []
    for cand in dirs:
        full = os.path.join(root, cand)
        if os.path.isdir(full) and not os.path.islink(full) and cand not in found:
            found.append(cand)
    files: List[dict] = []
    for d in found:
        full_dir = os.path.join(root, d)
        for name in sorted(os.listdir(full_dir)):
            low = name.lower()
            if not low.endswith(".md") or low in ADR_SKIP_NAMES or low.endswith("template.md"):
                continue
            full = os.path.join(full_dir, name)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            rel = posixpath.join(d, name)
            text, reason = read_text(full)
            if text is None:
                files.append({"path": rel, "status": None, "commits": None, "superseded_without_link": False, "note": reason})
                continue
            status = adr_status(text)
            commits = None
            if git_ok:
                res = _git(root, ["log", "--format=%H", "--", prefix + rel], timeout=120)
                if res.returncode == 0:
                    commits = len([x for x in res.stdout.splitlines() if x.strip()])
            files.append({
                "path": rel,
                "status": status,
                "commits": commits,
                "superseded_without_link": status == "superseded" and not ADR_LINK.search(text),
                "note": "",
            })
    status_counts = Counter(f["status"] or "missing" for f in files)
    return {
        "dirs_found": found,
        "adr_files": len(files),
        "status_counts": dict(sorted(status_counts.items())),
        "missing_status": [f["path"] for f in files if f["status"] is None and not f["note"]],
        "superseded_without_link": [f["path"] for f in files if f["superseded_without_link"]],
        "accepted_with_multiple_commits": [
            {"path": f["path"], "commits": f["commits"]}
            for f in files if f["status"] == "accepted" and f["commits"] and f["commits"] > 1
        ],
        "note": "" if found else "no ADR directory among candidates; pass --adr-dir for a custom location",
        "files": files,
    }


# ---------- Scan ----------

def scan(root: str, opts: dict) -> dict:
    since, top, min_commits = opts["since"], opts["top"], opts["min_commits"]
    excludes, include_lazy = set(opts["exclude"]), opts["include_lazy"]
    skipped: List[dict] = []
    files = collect_files(root, excludes)

    line_counts: Dict[str, Optional[int]] = {}
    for rel in files:
        try:
            line_counts[rel] = count_lines(os.path.join(root, rel))
        except OSError:
            line_counts[rel] = None
            skipped.append({"path": rel, "reason": "unreadable"})

    py_files = [f for f in files if ext_of(f) in PY_EXT]
    js_set = {f for f in files if ext_of(f) in JS_EXT}
    py_index, py_pkg = build_py_index(py_files)
    py_edges: Dict[str, Dict[str, str]] = defaultdict(dict)
    js_edges: Dict[str, Dict[str, str]] = defaultdict(dict)
    stats: Counter = Counter()
    hits: List[dict] = []
    retry_rows: List[dict] = []

    for rel in files:
        if line_counts.get(rel) is None:
            continue
        text, reason = read_text(os.path.join(root, rel))
        if text is None:
            skipped.append({"path": rel, "reason": reason})
            continue
        e = ext_of(rel)
        if e in PY_EXT:
            stats["python_files"] += 1
            scan_python(rel, text, py_pkg, py_index, py_edges, stats, skipped)
        elif e in JS_EXT:
            stats["js_ts_files"] += 1
            scan_js(rel, text, js_set, js_edges, stats)
        hits.extend(net_hits(rel, text, e))
        if RETRY_HINT.search(text) and not BACKOFF_HINT.search(text):
            retry_rows.append({"path": rel, "retry_mentions": len(RETRY_HINT.findall(text))})

    py_cycles = cycles_for(py_edges, include_lazy)
    js_cycles = cycles_for(js_edges, include_lazy)
    edge_kinds: Counter = Counter()
    for edges in (py_edges, js_edges):
        for dsts in edges.values():
            edge_kinds.update(dsts.values())

    largest = sorted(
        [{"path": f, "lines": n, "bytes": os.path.getsize(os.path.join(root, f))}
         for f, n in line_counts.items() if n is not None],
        key=lambda r: (-r["lines"], r["path"]),
    )[:top]

    git_info, prefix = git_context(root)
    git_info.update({"window": since, "commits_scanned": 0})
    hotspots: List[dict] = []
    singles: List[dict] = []
    if git_info["available"]:
        try:
            n_commits, hotspots, singles = git_ownership(
                root, prefix, since, set(files), line_counts, top, min_commits)
            git_info["commits_scanned"] = n_commits
        except (_GitError, OSError, subprocess.TimeoutExpired) as exc:
            git_info["available"] = False
            git_info["reason"] = "git history could not be read: " + str(exc)[:200]
    git_ok = git_info["available"]

    adr = adr_scan(root, prefix, ADR_CANDIDATES + list(opts["adr_dir"]), git_ok)

    unbounded = [h for h in hits if not h["timeout_or_signal_hint"]]
    return {
        "tool": "arch_scan",
        "schema_version": SCHEMA_VERSION,
        "repo_name": os.path.basename(root),
        "limits": LIMITS,
        "scope": {
            "source_files": len(files),
            "python_files": stats["python_files"],
            "js_ts_files": stats["js_ts_files"],
            "excluded_dir_names": sorted(excludes),
            "skipped": sorted(skipped, key=lambda s: (s["path"], s["reason"])),
        },
        "cycles": {
            "mode": "eager+lazy+typing" if include_lazy else "eager",
            "python": py_cycles,
            "js_ts": js_cycles,
            "edge_counts": dict(sorted(edge_kinds.items())),
            "python_import_statements": stats["python_import_statements"],
            "python_external_or_unresolved_imports": stats["python_external_or_unresolved_imports"],
            "js_relative_imports_unresolved": stats["js_relative_unresolved"],
            "js_alias_imports_not_resolved": stats["js_alias_imports"],
            "js_package_imports_ignored": stats["js_package_imports"],
        },
        "largest_files": largest,
        "git": git_info,
        "hotspots": hotspots,
        "single_author_files": singles,
        "adr": adr,
        "network_calls": {
            "hits": sorted(hits, key=lambda h: (h["path"], h["line"], h["pattern"])),
            "without_timeout_or_signal_hint": len(unbounded),
        },
        "retry_without_backoff_hint": sorted(retry_rows, key=lambda r: r["path"]),
        "summary": {
            "python_cycle_groups": len(py_cycles),
            "js_ts_cycle_groups": len(js_cycles),
            "hotspots_listed": len(hotspots),
            "single_author_files_listed": len(singles),
            "dominant_author_hotspots": sum(1 for h in hotspots if h["dominant_author_flag"]),
            "adr_missing_status": len(adr["missing_status"]),
            "adr_superseded_without_link": len(adr["superseded_without_link"]),
            "network_calls_without_timeout_hint": len(unbounded),
            "files_retry_without_backoff_hint": len(retry_rows),
        },
    }


# ---------- Rendering ----------

def _table(headers: List[str], rows: List[List[object]]) -> List[str]:
    if not rows:
        return ["_None found._", ""]
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    for r in rows:
        out.append("| " + " | ".join(str(c).replace("|", "\\|") for c in r) + " |")
    return out + [""]


def render_markdown(rep: dict) -> str:
    g = rep["git"]
    lines = [
        f"# Architecture evidence scan: {rep['repo_name']}", "",
        f"Schema {rep['schema_version']}. Read-only static scan. Leads for review, not verdicts.", "",
        "## Limits", *[f"- {x}" for x in rep["limits"]], "",
        "## Scope", f"- Source files: {rep['scope']['source_files']} "
        f"(Python {rep['scope']['python_files']}, JS/TS {rep['scope']['js_ts_files']})",
        f"- Skipped: {len(rep['scope']['skipped'])}", "",
        "## Import cycles", f"Mode: {rep['cycles']['mode']}", "",
        "### Python", *_table(["Modules in a loop"], [[", ".join(c)] for c in rep["cycles"]["python"]]),
        "### JS/TS", *_table(["Modules in a loop"], [[", ".join(c)] for c in rep["cycles"]["js_ts"]]),
        f"Edge counts by kind: {rep['cycles']['edge_counts']}. Alias imports not resolved: "
        f"{rep['cycles']['js_alias_imports_not_resolved']}.", "",
        "## Largest files", *_table(["Path", "Lines", "Bytes"],
                                   [[r["path"], r["lines"], r["bytes"]] for r in rep["largest_files"]]),
        "## Git history", f"Available: {g['available']}" + (f" ({g['reason']})" if g["reason"] else ""),
        f"Window: {g['window']}. Commits scanned: {g['commits_scanned']}", "",
        "## Hotspots (commits x lines)", *_table(
            ["Path", "Commits", "Lines", "Score", "Authors", "Dominant share", "Flag"],
            [[h["path"], h["commits"], h["lines"], h["score"], h["distinct_authors"],
              h["dominant_share"], "dominant author" if h["dominant_author_flag"] else ""]
             for h in rep["hotspots"]]),
        "## Single-author files (bus factor)", *_table(
            ["Path", "Commits", "Author label"],
            [[r["path"], r["commits"], r["dominant_author"]] for r in rep["single_author_files"]]),
        "## ADRs", f"Directories: {', '.join(rep['adr']['dirs_found']) or 'none'}. "
        f"Files: {rep['adr']['adr_files']}. {rep['adr']['note']}", "",
        "Status counts: " + json.dumps(rep["adr"]["status_counts"], sort_keys=True), "",
        "Missing Status section: " + (", ".join(rep["adr"]["missing_status"]) or "none"), "",
        "Superseded without a link: " + (", ".join(rep["adr"]["superseded_without_link"]) or "none"), "",
        "Accepted with more than one commit (check the body was not edited after acceptance): "
        + (", ".join(f"{x['path']} ({x['commits']})" for x in rep["adr"]["accepted_with_multiple_commits"]) or "none"),
        "",
        "## Network calls", f"Hits: {len(rep['network_calls']['hits'])}; without timeout or signal hint: "
        f"{rep['network_calls']['without_timeout_or_signal_hint']}", "",
        *_table(["Path", "Line", "Pattern", "Timeout or signal hint"],
                [[h["path"], h["line"], h["pattern"], "yes" if h["timeout_or_signal_hint"] else "no"]
                 for h in rep["network_calls"]["hits"] if not h["timeout_or_signal_hint"]]),
        "## Retry code without backoff hint", *_table(
            ["Path", "Retry mentions"], [[r["path"], r["retry_mentions"]] for r in rep["retry_without_backoff_hint"]]),
    ]
    return "\n".join(lines).rstrip() + "\n"


# ---------- CLI ----------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="arch_scan.py",
        description="Read-only architecture evidence scan. Never runs repository code, never writes into the repo.",
    )
    p.add_argument("repo", help="root directory of the repository to scan")
    p.add_argument("--format", choices=["json", "markdown"], default="json", help="report format (default json)")
    p.add_argument("--out", help="write the report to this file instead of stdout; must be outside the repo")
    p.add_argument("--since", default=DEFAULT_SINCE,
                   help='git history window passed to git log --since (default: "12 months ago")')
    p.add_argument("--top", type=int, default=20, help="rows per ranked list (default 20)")
    p.add_argument("--min-commits", type=int, default=3,
                   help="minimum commits before an ownership flag is raised (default 3)")
    p.add_argument("--exclude", action="append", default=[], metavar="DIR",
                   help="directory name to skip; repeatable")
    p.add_argument("--adr-dir", action="append", default=[], metavar="REL_DIR",
                   help="extra ADR directory, relative to the repo root; repeatable")
    p.add_argument("--include-lazy", action="store_true",
                   help="also use function-level and TYPE_CHECKING imports as cycle edges")
    p.add_argument("--fail-on-cycles", action="store_true",
                   help="exit 1 when any import cycle is found")
    return p


def _fail(msg: str) -> int:
    print(f"arch_scan: {msg}", file=sys.stderr)
    return 2


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.top < 1 or args.min_commits < 1:
        return _fail("--top and --min-commits must be at least 1")
    if not args.since or args.since.startswith("-"):
        return _fail("--since must be a non-empty window that does not start with '-'")
    root = os.path.realpath(args.repo)
    if not os.path.isdir(root):
        return _fail("repo is not a directory")
    for d in args.adr_dir:
        norm = posixpath.normpath(d.replace(os.sep, "/"))
        if posixpath.isabs(norm) or norm == "." or norm == ".." or norm.startswith("../"):
            return _fail("--adr-dir must be a relative path inside the repo")
    out_path = None
    if args.out:
        out_path = os.path.realpath(args.out)
        if out_path == root or out_path.startswith(root + os.sep):
            return _fail("--out must be outside the scanned repository")
        if os.path.isdir(out_path):
            return _fail("--out must be a file path, not a directory")
        if not os.path.isdir(os.path.dirname(out_path)):
            return _fail("the directory for --out does not exist")

    opts = {
        "since": args.since, "top": args.top, "min_commits": args.min_commits,
        "exclude": args.exclude, "adr_dir": args.adr_dir, "include_lazy": args.include_lazy,
    }
    report = scan(root, opts)
    text = render_markdown(report) if args.format == "markdown" else json.dumps(report, indent=2, sort_keys=True) + "\n"
    if out_path:
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    has_cycles = bool(report["cycles"]["python"] or report["cycles"]["js_ts"])
    return 1 if (args.fail_on_cycles and has_cycles) else 0


if __name__ == "__main__":
    sys.exit(main())
