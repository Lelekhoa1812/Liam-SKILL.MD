#!/usr/bin/env python3
"""List the likely entry points of a codebase, and the places where static reading breaks.

Tracing starts from where a request, command or event enters, not from the first
file in alphabetical order. This script scans a source tree with regular
expressions and prints candidates by category:

  main       program entry: main functions, `if __name__ == "__main__"`, __main__.py
  route      HTTP routes: route decorators and annotations, router calls, URL tables,
             file-based routes (app/**/page.tsx, app/**/route.ts, pages/api/**)
  cli        command-line definitions: argument parsers, command decorators,
             console-script entries in package manifests
  handler    serverless handlers, queue and event consumers, listeners, background tasks
  scheduled  cron expressions in YAML, crontab files, scheduler calls
  deploy     what a container or process manager actually starts (Dockerfile CMD and
             ENTRYPOINT, Procfile, package.json start scripts)
  dynamic    dynamic imports, reflection, string dispatch and injection: edges that a
             text search for a caller will miss
  generated  files whose header says they are generated; edit the source schema or
             template, not the output

The output is a list of candidates to confirm, not proof that a candidate is
registered or reachable. Test files are skipped unless --include-tests is given.

Usage:
  python3 entry_points.py <repo>
  python3 entry_points.py <repo> --category route --category handler --json

Exit codes: 0 at least one entry point found (main, route, cli, handler, scheduled or
deploy), 1 none found, 2 usage error. Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path

CATEGORIES = ("main", "route", "cli", "handler", "scheduled", "deploy", "dynamic", "generated")
ENTRY_CATEGORIES = {"main", "route", "cli", "handler", "scheduled", "deploy"}

SKIP_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build", "out", "target",
    ".venv", "venv", "env", "__pycache__", ".tox", ".mypy_cache", ".pytest_cache", ".next",
    ".nuxt", "coverage", "site-packages", ".gradle", ".idea", ".terraform",
    "bower_components", "Pods", ".cache", ".turbo", ".svelte-kit",
}
MAX_BYTES = 512 * 1024

LANGUAGES = {
    ".py": "python", ".pyi": "python",
    ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".mts": "typescript", ".cts": "typescript",
    ".go": "go", ".rs": "rust",
    ".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".scala": "scala",
    ".rb": "ruby", ".php": "php", ".cs": "csharp",
    ".c": "c", ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp",
    ".yml": "yaml", ".yaml": "yaml",
}
JS = ("javascript", "typescript")
JVM = ("java", "kotlin", "scala")

# (category, languages, pattern). A pattern runs on each line of a file in one of the languages.
LINE_RULES: list[tuple[str, tuple[str, ...], re.Pattern]] = [
    # main
    ("main", ("python",), re.compile(r"^\s*if\s+__name__\s*==\s*['\"]__main__['\"]\s*:")),
    ("main", ("go",), re.compile(r"^func\s+main\s*\(\s*\)")),
    ("main", ("rust",), re.compile(r"^\s*(pub\s+)?(async\s+)?fn\s+main\s*\(")),
    ("main", JVM, re.compile(r"\bstatic\s+void\s+main\s*\(|^\s*fun\s+main\s*\(|\bdef\s+main\s*\(\s*args")),
    ("main", ("csharp",), re.compile(r"\bstatic\s+(async\s+)?(void|int|Task(<int>)?)\s+Main\s*\(")),
    ("main", ("c", "cpp"), re.compile(r"^\s*(int|void)\s+main\s*\(")),
    ("main", JS, re.compile(r"require\.main\s*===?\s*module|import\.meta\.main\b")),
    ("main", ("ruby",), re.compile(r"if\s+(__FILE__\s*==\s*\$0|\$0\s*==\s*__FILE__|\$PROGRAM_NAME\s*==\s*__FILE__)")),
    # route
    ("route", ("python",), re.compile(
        r"^\s*@\s*[\w.]+\.(get|post|put|patch|delete|head|options|route|api_route|websocket)\s*\(")),
    ("route", ("python",), re.compile(r"\badd_url_rule\s*\(|\badd_api_route\s*\(|\badd_route\s*\(")),
    ("route", JS, re.compile(
        r"\b(app|router|server|api|routes?|fastify|r)\.(get|post|put|patch|delete|all|options|head|route)"
        r"\s*\(\s*['\"`]/")),
    ("route", JS, re.compile(r"^\s*@(Get|Post|Put|Patch|Delete|All|Options|Head|Controller)\s*\(")),
    ("route", ("go",), re.compile(
        r"\.(HandleFunc|Handle|GET|POST|PUT|PATCH|DELETE|Get|Post|Put|Patch|Delete|Any|Group|Route)"
        r"\s*\(\s*\"(/|[A-Z]+ /)")),
    ("route", ("rust",), re.compile(r"#\[(get|post|put|patch|delete|route)\s*\(\s*\"|\.route\s*\(\s*\"/")),
    ("route", JVM, re.compile(r"@(Get|Post|Put|Patch|Delete|Request)Mapping\b|@(GET|POST|PUT|PATCH|DELETE|Path)\b")),
    ("route", ("csharp",), re.compile(r"\[(Http(Get|Post|Put|Patch|Delete)|Route)\b|\.Map(Get|Post|Put|Patch|Delete|Methods)\s*\(")),
    ("route", ("php",), re.compile(r"\bRoute::(get|post|put|patch|delete|any|match|resource|apiResource)\s*\(")),
    # cli
    ("cli", ("python",), re.compile(r"\bArgumentParser\s*\(|^\s*@\s*[\w.]*\.?(command|group)\s*\(")),
    ("cli", JS, re.compile(r"\.command\s*\(\s*['\"`]|\bparseArgs\s*\(|process\.argv\.slice\s*\(")),
    ("cli", ("go",), re.compile(r"\bflag\.Parse\s*\(\s*\)|&[\w.]*Command\s*\{")),
    ("cli", ("rust",), re.compile(r"#\[derive\([^)]*\bParser\b|#\[command\b")),
    # handler
    ("handler", ("python",), re.compile(
        r"^\s*@\s*[\w.]*\b(task|shared_task|periodic_task|job|actor|consumer|subscriber|listener"
        r"|receiver|on_event|event_handler|handler|scheduled_job)\b")),
    ("handler", ("python",), re.compile(r"^\s*(async\s+)?def\s+\w*handler\s*\(\s*event\s*,\s*context\b")),
    ("handler", JS, re.compile(
        r"\bexports\.handler\s*=|\bexport\s+(async\s+)?function\s+handler\b|\bexport\s+(const|let)\s+handler\b"
        r"|addEventListener\s*\(\s*['\"](fetch|message|scheduled)['\"]"
        r"|\.on\s*\(\s*['\"](message|job|event)['\"]|\.subscribe\s*\(|\.process\s*\(\s*['\"]"
        r"|\bnew\s+Worker\s*\(|export\s+default\s*\{\s*(async\s+)?(fetch|scheduled|queue)\b")),
    ("handler", ("go",), re.compile(r"\blambda\.Start\s*\(|\.Subscribe\s*\(|\.Consume\s*\(|\.QueueSubscribe\s*\(")),
    ("handler", JVM, re.compile(r"@\w*(Listener|Consumer|Subscriber|Handler)\b(?!\s*\.)")),
    ("handler", ("csharp",), re.compile(r"\[(FunctionName|Function)\s*\(|:\s*(BackgroundService|IHostedService)\b")),
    ("handler", ("ruby",), re.compile(r"^\s*def\s+perform\b")),
    # scheduled
    ("scheduled", ("yaml",), re.compile(
        r"^\s*-?\s*(cron|schedule)\s*:\s*['\"]?(@(hourly|daily|weekly|monthly|yearly)|([\d*/,?LW#-]+\s+){4}[\d*/,?LW#A-Za-z-]+)")),
    ("scheduled", JVM, re.compile(r"@Scheduled\b")),
    ("scheduled", JS, re.compile(r"\bcron\.schedule\s*\(|\bschedule\.scheduleJob\s*\(")),
    ("scheduled", ("python",), re.compile(r"\badd_job\s*\(|\bcrontab\s*\(|\bschedule\.every\s*\(")),
    # dynamic: edges a text search for callers will not find
    ("dynamic", ("python",), re.compile(
        r"\bimportlib\.import_module\s*\(|\b__import__\s*\(|\bgetattr\s*\(\s*[\w.]+\s*,\s*(?![\"'])\w"
        r"|\bglobals\s*\(\s*\)\s*\[|\bentry_points\s*\(")),
    ("dynamic", JS, re.compile(r"\bimport\s*\(\s*(?![\"'`])\w|\brequire\s*\(\s*(?![\"'`])\w")),
    ("dynamic", ("go",), re.compile(r"\breflect\.\w+\s*\(|\bplugin\.Open\s*\(")),
    ("dynamic", JVM, re.compile(r"\bClass\.forName\s*\(|\.getMethod\s*\(|\.invoke\s*\(|\bServiceLoader\b|@(Autowired|Inject)\b")),
    ("dynamic", ("csharp",), re.compile(r"\bActivator\.CreateInstance\b|\bType\.GetType\s*\(|\.GetMethod\s*\(")),
    ("dynamic", ("ruby",), re.compile(r"\.(public_)?send\s*\(\s*(?![:\"'])\w|\bconst_get\s*\(|\bdefine_method\b|\bconstantize\b")),
    ("dynamic", ("php",), re.compile(r"\bcall_user_func(_array)?\s*\(|\$\w+\s*\(|new\s+\$\w+")),
]

GENERATED = re.compile(
    r"code generated .* do not edit|@generated\b|auto-?generated|do not edit|generated by\b"
    r"|this file (was|is) (automatically )?generated",
    re.I,
)
TEST_NAME = re.compile(
    r"(^test_.*\.py$|_test\.(py|go)$|\.(test|spec)\.[cm]?[jt]sx?$|Tests?\.(java|kt|cs)$|_spec\.rb$)"
)
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "testdata", "fixtures", "__mocks__"}
FILE_ROUTES = [
    re.compile(r"(^|/)app/(.+/)?(page|route)\.[cm]?[jt]sx?$"),
    re.compile(r"(^|/)pages/api/.+\.[cm]?[jt]sx?$"),
    re.compile(r"(^|/)src/routes/(.+/)?\+(page|server)\.(svelte|[jt]s)$"),
]
SCRIPT_SECTIONS = re.compile(r"^\s*\[(project\.scripts|project\.gui-scripts|tool\.poetry\.scripts)\]\s*$")
START_SCRIPTS = {"start", "serve", "server", "dev", "worker", "main"}


def is_test(rel: str) -> bool:
    parts = rel.split("/")
    return bool(TEST_NAME.search(parts[-1])) or any(p in TEST_DIRS for p in parts[:-1])


def excluded(rel: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel.split("/")[-1], p) for p in patterns)


def walk(root: Path, include_tests: bool, exclude: list[str], max_files: int):
    count = 0
    stack = [root]
    while stack:
        directory = stack.pop()
        try:
            entries = sorted(directory.iterdir(), key=lambda p: p.name, reverse=True)
        except OSError:
            continue
        for entry in entries:
            rel = entry.relative_to(root).as_posix()
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if entry.name not in SKIP_DIRS and not excluded(rel, exclude):
                    stack.append(entry)
                continue
            if excluded(rel, exclude) or (not include_tests and is_test(rel)):
                continue
            count += 1
            if count > max_files:
                return
            yield entry, rel


def read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_BYTES:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data[:2048]:
        return None
    return data.decode("utf-8", errors="replace")


def hit(category: str, rel: str, line: int, language: str, text: str) -> dict:
    return {"category": category, "path": rel, "line": line, "language": language,
            "text": text.strip()[:160]}


def line_of(text: str, needle: str) -> int:
    for number, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return number
    return 1


def scan_package_json(rel: str, text: str) -> list[dict]:
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    hits = []
    if isinstance(data.get("main"), str):
        hits.append(hit("main", rel, line_of(text, '"main"'), "json", f"main: {data['main']}"))
    bins = data.get("bin")
    if isinstance(bins, str):
        hits.append(hit("cli", rel, line_of(text, '"bin"'), "json", f"bin: {bins}"))
    elif isinstance(bins, dict):
        for name, target in bins.items():
            hits.append(hit("cli", rel, line_of(text, f'"{name}"'), "json", f"bin {name}: {target}"))
    scripts = data.get("scripts")
    if isinstance(scripts, dict):
        for name, command in scripts.items():
            if name in START_SCRIPTS and isinstance(command, str):
                hits.append(hit("deploy", rel, line_of(text, f'"{name}"'), "json", f"script {name}: {command}"))
    return hits


def scan_manifest(rel: str, name: str, text: str) -> list[dict]:
    hits = []
    lines = text.splitlines()
    if name == "pyproject.toml":
        in_scripts = False
        for number, line in enumerate(lines, 1):
            if line.strip().startswith("["):
                in_scripts = bool(SCRIPT_SECTIONS.match(line))
                continue
            if in_scripts and re.match(r"^\s*[\w.-]+\s*=\s*['\"]", line):
                hits.append(hit("cli", rel, number, "toml", line))
    elif name in {"setup.py", "setup.cfg"}:
        for number, line in enumerate(lines, 1):
            if "console_scripts" in line:
                hits.append(hit("cli", rel, number, name.rsplit(".", 1)[-1], line))
    elif name == "Procfile":
        for number, line in enumerate(lines, 1):
            if re.match(r"^[\w-]+\s*:\s*\S", line):
                hits.append(hit("deploy", rel, number, "procfile", line))
    elif name.startswith(("Dockerfile", "Containerfile")) or name.endswith(".dockerfile"):
        for number, line in enumerate(lines, 1):
            if re.match(r"^\s*(CMD|ENTRYPOINT)\b", line, re.I):
                hits.append(hit("deploy", rel, number, "dockerfile", line))
    elif name == "crontab" or name.endswith(".cron"):
        for number, line in enumerate(lines, 1):
            if re.match(r"^\s*(@\w+|([\d*/,-]+\s+){5})\S", line):
                hits.append(hit("scheduled", rel, number, "crontab", line))
    return hits


def scan_file(path: Path, rel: str) -> list[dict]:
    text = read_text(path)
    if text is None:
        return []
    name = path.name
    hits: list[dict] = []
    head = text.splitlines()[:5]
    for number, line in enumerate(head, 1):
        if GENERATED.search(line):
            hits.append(hit("generated", rel, number, LANGUAGES.get(path.suffix.lower(), "text"), line))
            break
    if name == "package.json":
        return hits + scan_package_json(rel, text)
    manifest = scan_manifest(rel, name, text)
    if manifest:
        return hits + manifest
    language = LANGUAGES.get(path.suffix.lower())
    if language is None:
        return hits
    if language == "python" and name == "__main__.py":
        hits.append(hit("main", rel, 1, language, "__main__.py: runs with python -m <package>"))
    if language == "python" and name == "urls.py":
        for number, line in enumerate(text.splitlines(), 1):
            if re.match(r"^\s*(re_)?path\s*\(\s*r?['\"]", line):
                hits.append(hit("route", rel, number, language, line))
    if language == "ruby" and rel.endswith("config/routes.rb"):
        for number, line in enumerate(text.splitlines(), 1):
            if re.match(r"^\s*(get|post|put|patch|delete|resources?|root|match|mount)\b", line):
                hits.append(hit("route", rel, number, language, line))
    if language in JS or rel.endswith((".svelte",)):
        for pattern in FILE_ROUTES:
            if pattern.search(rel):
                hits.append(hit("route", rel, 1, language, "file-based route"))
                break
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        # Skip comment lines; a commented-out route is not an entry point. Rust attributes
        # start with "#[" and are code.
        if stripped.startswith(("#", "//", "*", "/*", "<!--")) and not stripped.startswith("#["):
            continue
        for category, languages, pattern in LINE_RULES:
            if language in languages and pattern.search(line):
                hits.append(hit(category, rel, number, language, line))
                break
    return hits


def scan(root: Path, *, include_tests: bool = False, exclude: list[str] | None = None,
         max_files: int = 20000, categories: list[str] | None = None) -> list[dict]:
    hits: list[dict] = []
    for path, rel in walk(root, include_tests, exclude or [], max_files):
        hits.extend(scan_file(path, rel))
    if categories:
        hits = [h for h in hits if h["category"] in categories]
    order = {c: i for i, c in enumerate(CATEGORIES)}
    hits.sort(key=lambda h: (order[h["category"]], h["path"], h["line"]))
    return hits


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="List likely entry points (main, routes, CLI, handlers, schedules, deploy "
                    "commands) and dynamic or generated code, as path:line candidates to confirm.",
    )
    parser.add_argument("root", type=Path, help="repository or subsystem folder to scan")
    parser.add_argument("--category", action="append", choices=CATEGORIES,
                        help="only show this category (repeatable)")
    parser.add_argument("--include-tests", action="store_true", help="scan test files too")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                        help="skip paths or file names matching this glob (repeatable)")
    parser.add_argument("--limit", type=int, default=40,
                        help="most hits to print per category in text output (default 40; 0 = all)")
    parser.add_argument("--max-files", type=int, default=20000,
                        help="stop after scanning this many files (default 20000)")
    parser.add_argument("--json", action="store_true", help="print JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.root.is_dir():
        print(f"entry_points: {args.root} is not a directory", file=sys.stderr)
        return 2
    if args.limit < 0 or args.max_files < 1:
        print("entry_points: --limit must be >= 0 and --max-files >= 1", file=sys.stderr)
        return 2
    hits = scan(args.root, include_tests=args.include_tests, exclude=args.exclude,
                max_files=args.max_files, categories=args.category)
    found_entry = any(h["category"] in ENTRY_CATEGORIES for h in hits)
    if args.json:
        counts = {c: sum(1 for h in hits if h["category"] == c) for c in CATEGORIES}
        print(json.dumps({"root": str(args.root), "counts": counts, "hits": hits}, indent=2))
    else:
        for category in CATEGORIES:
            group = [h for h in hits if h["category"] == category]
            if not group:
                continue
            print(f"{category} ({len(group)})")
            shown = group if args.limit == 0 else group[: args.limit]
            for h in shown:
                print(f"  {h['path']}:{h['line']}  {h['language']}  {h['text']}")
            if len(shown) < len(group):
                print(f"  ... {len(group) - len(shown)} more (use --limit 0 or --json)")
        if not found_entry:
            print("no entry points found: the entry may be wired in configuration, a framework "
                  "convention or code outside this folder; start from an observable behaviour instead")
    return 0 if found_entry else 1


if __name__ == "__main__":
    sys.exit(main())
