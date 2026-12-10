#!/usr/bin/env python3
"""Lint a repository's agent instruction files.

Finds AGENTS.md, CLAUDE.md, GEMINI.md, .cursor/rules, .github/copilot-instructions.md,
.github/instructions/*.instructions.md, .windsurf/rules, .clinerules and similar files,
then reports problems an agent would trip over or that waste every session's context:

  size               a file over the line or byte budget
  size-total         always-loaded files together over the byte budget
  missing-path       a path, link, import or script argument that does not exist
  missing-script     an npm, pnpm, yarn, bun, make, uv, poetry, pdm, hatch or poe command
                     naming a script that package.json, the Makefile or pyproject.toml lacks
  duplicate-rule     the same rule written twice, in one file or across files
  duplicate-file     most of one file's rules repeated in another (make it a pointer)
  several-canonical  more than one root file holds substantial rules
  contradiction      an always/never pair on the same subject
  no-reason          a must/never/always rule that gives no reason
  vague              "properly", "best practices", "as needed" and similar with no check named
  no-commands        a root file with rules but no build, test or lint command
  commands-late      commands appear only in the second half of the file
  undated-pitfall    a pitfall with no date or no evidence (issue, PR, commit, link)

Suppress a finding on purpose with an HTML comment on the same line or the line above:
<!-- instructions-lint: ignore no-reason -->  (omit the codes to ignore every finding there).

Usage:
  python3 instructions_lint.py                       # discover files under the current folder
  python3 instructions_lint.py <repo> --json
  python3 instructions_lint.py AGENTS.md CLAUDE.md --root <repo> --max-lines 150
  python3 instructions_lint.py <repo> --ignore no-reason --fail-on error

Exit codes: 0 no findings at or above --fail-on, 1 findings, 2 usage or input error.
Standard library only; reads files, never runs the commands it checks.
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shlex
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

try:  # Python 3.11+
    import tomllib
except ImportError:  # pragma: no cover - older interpreters skip pyproject checks
    tomllib = None  # type: ignore[assignment]

# ---------------------------------------------------------------- discovery

ROOT_NAMES = {
    "AGENTS.md", "AGENT.md", "CLAUDE.md", "CLAUDE.local.md", "GEMINI.md",
    ".cursorrules", ".windsurfrules", ".clinerules",
}
PATTERN_RES = [
    re.compile(r"^\.cursor/rules/.+\.(mdc|md)$"),
    re.compile(r"^\.github/copilot-instructions\.md$"),
    re.compile(r"^\.github/instructions/.+\.instructions\.md$"),
    re.compile(r"^\.windsurf/rules/.+\.md$"),
    re.compile(r"^\.clinerules/.+\.md$"),
]
SKIP_DIRS = {
    ".git", "node_modules", "vendor", "dist", "build", ".venv", "venv", "__pycache__", ".tox",
    ".nox", ".next", "target", ".mypy_cache", ".pytest_cache", ".ruff_cache", "coverage", ".turbo",
}

LEVELS = {"warning": 1, "error": 2}
CODE_LEVEL = {
    "size": "error", "size-total": "error", "missing-path": "error", "missing-script": "error",
    "contradiction": "error", "duplicate-rule": "warning", "duplicate-file": "warning",
    "several-canonical": "warning", "no-reason": "warning", "vague": "warning",
    "no-commands": "warning", "commands-late": "warning", "undated-pitfall": "warning",
}

# ---------------------------------------------------------------- text patterns

FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})\s*([^`\s]*)")
HEADING = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
LIST_ITEM = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.*)$")
CODE_SPAN = re.compile(r"(`+)(.+?)\1")
LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMPORT = re.compile(r"(?:^|\s)@([A-Za-z0-9_./~-]+)")
IGNORE = re.compile(r"instructions-lint:\s*ignore\b([^>]*)")
DATE = re.compile(r"\b(19|20)\d{2}-\d{2}(-\d{2})?\b")
EVIDENCE = re.compile(
    r"#\d+|https?://|\b(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b|"
    r"\b(pr|pull request|issue|commit|incident|ticket|transcript|ci run|build log|seen in|observed in)\b",
    re.I,
)
PITFALL_HEADING = re.compile(r"pitfall|gotcha|known issue|lesson|mistake|trap|caveat", re.I)

NEG = re.compile(
    r"\b(never|do not|don't|dont|must not|mustn't|should not|shouldn't|cannot|can't|avoid|"
    r"no longer|not allowed|forbidden|prohibited)\b",
    re.I,
)
STRONG = re.compile(
    r"\b(never|always|must|mustn't|do not|don't|required|forbidden|prohibited|only)\b", re.I
)
POS_START = re.compile(
    r"^\W*(always|must|use|run|prefer|keep|put|write|add|call|ensure|commit|push|edit|import|"
    r"install|create|update|test|format|lint|build|place|store|name)\b",
    re.I,
)
POS_ANY = re.compile(r"\b(always|must|required)\b", re.I)
REASON = re.compile(
    r"\b(because|since|so that|so|otherwise|or else|else|in order to|to (avoid|prevent|keep|stop|"
    r"ensure|protect|catch|match|save|spare)|which|reason|why|due to|given that|as (it|they|this|"
    r"the|that|those|these)|breaks?|fails?|corrupts?|overwrites?|loses?|leaks?|costs?|slow|"
    r"wipes?|deletes?|skips?)\b|[—–]|\s-\s\w|\(.{3,}\)|#\d+|https?://",
    re.I,
)
REASON_SPLIT = re.compile(
    r"\b(because|since|so that|otherwise|as it|as they|due to|given that|which)\b|[—–]|\s-\s|:\s",
    re.I,
)
ALTERNATIVE_SPLIT = re.compile(r",\s*not\b|\binstead\b|\brather than\b", re.I)
VAGUE_TERMS = [
    "properly", "correctly", "appropriately", "as appropriate", "as needed", "as necessary",
    "when necessary", "where necessary", "if necessary", "where possible", "when possible",
    "if possible", "where appropriate", "when appropriate", "best practices", "best practice",
    "clean code", "good code", "high quality", "high-quality", "be careful", "carefully",
    "reasonable", "sensible", "robust", "when relevant", "where relevant", "common sense",
    "make sure it works", "as required", "industry standard",
]
VAGUE = re.compile(r"\b(" + "|".join(re.escape(t) for t in VAGUE_TERMS) + r")\b", re.I)

STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "with", "by", "at", "from",
    "is", "are", "be", "it", "this", "that", "these", "those", "any", "all", "each", "every",
    "your", "you", "we", "our", "they", "them", "its", "into", "when", "if", "then", "than",
    "as", "so", "do", "does", "not", "no", "never", "always", "must", "should", "don't", "dont",
    "mustn't", "shouldn't", "can't", "cannot", "avoid", "please", "only", "also", "just",
    "required", "ensure", "make", "sure", "use", "using", "prefer", "forbidden", "prohibited",
    "allowed", "longer", "will", "would", "can", "may", "might", "here", "there",
}

RUNNERS = {
    "npm", "pnpm", "yarn", "bun", "npx", "make", "just", "cargo", "go", "gradle", "./gradlew",
    "gradlew", "mvn", "./mvnw", "dotnet", "pytest", "python", "python3", "uv", "poetry", "pdm",
    "hatch", "tox", "nox", "ruff", "mypy", "mix", "bundle", "rake", "composer", "deno", "swift",
    "xcodebuild", "cmake", "ctest", "bazel", "docker", "tsc", "eslint", "vitest", "jest", "poe",
    "rye", "pre-commit", "turbo", "nx", "task", "phpunit", "rspec", "flutter", "dart",
}
SHELL_LANGS = {"", "sh", "bash", "zsh", "shell", "console", "fish", "powershell", "ps1", "pwsh", "cmd", "text", "terminal"}

PATH_EXTS = {
    "md", "mdc", "txt", "py", "pyi", "js", "mjs", "cjs", "ts", "mts", "cts", "tsx", "jsx", "json",
    "jsonc", "toml", "yaml", "yml", "sh", "bash", "zsh", "ps1", "go", "rs", "java", "kt", "kts",
    "rb", "php", "cs", "swift", "c", "h", "cpp", "hpp", "sql", "html", "css", "scss", "vue",
    "svelte", "lock", "cfg", "ini", "conf", "xml", "gradle", "tf", "hcl", "proto", "graphql",
    "gql", "mk", "ipynb", "csv", "prisma", "dockerfile", "rst", "lua", "ex", "exs", "dart",
}
EXTENSIONLESS = {"Makefile", "makefile", "GNUmakefile", "Dockerfile", "Justfile", "justfile", "Procfile", "Gemfile", "Rakefile", "Brewfile", "Containerfile"}
LIBRARY_NAMES = re.compile(r"(?i)^(node|vue|next|nuxt|express|react|three|chart|ember|backbone|socket\.io|d3|p5|alpine|solid)\.js$")
DOMAIN = re.compile(r"^[\w-]+(\.[\w-]+)*\.(com|org|net|io|dev|ai|app|co|gov|edu|sh|cloud|so|me|us|uk|au)(/|$)", re.I)
NEG_FILE_RULE = re.compile(r"\b(never|do not|don't|must not)\s+(commit|add|create|check in|push|upload|track)\b", re.I)

NPM_DIRECT = {"test": "test", "t": "test", "tst": "test", "start": "start", "stop": "stop", "restart": "restart"}
PNPM_BUILTINS = {
    "add", "audit", "bin", "config", "create", "dedupe", "deploy", "dlx", "env", "exec", "fetch",
    "help", "i", "import", "init", "install", "install-test", "it", "licenses", "link", "list",
    "ln", "ls", "outdated", "pack", "patch", "patch-commit", "prune", "publish", "rb", "rebuild",
    "remove", "rm", "root", "server", "setup", "store", "un", "uninstall", "unlink", "up",
    "update", "why", "approve-builds", "self-update", "cat-file", "cat-index", "find-hash", "doctor",
}
YARN_BUILTINS = {
    "add", "audit", "autoclean", "bin", "cache", "config", "constraints", "create", "dedupe", "dlx",
    "exec", "explain", "generate-lock-entry", "global", "help", "import", "info", "init", "install",
    "licenses", "link", "list", "login", "logout", "node", "npm", "outdated", "owner", "pack",
    "patch", "plugin", "policies", "publish", "rebuild", "remove", "set", "stage", "tag", "team",
    "unlink", "unplug", "up", "upgrade", "upgrade-interactive", "version", "versions", "why",
    "workspaces", "dedupe",
}
VALUE_OPTS = {
    "npm": {"-w", "--workspace", "--prefix", "-C"},
    "pnpm": {"--filter", "-F", "-C", "--dir"},
    "yarn": {"--cwd"},
    "bun": {"--cwd", "--filter"},
    "make": {"-C", "-f", "--file", "--makefile", "-I", "-o", "-W", "--directory"},
    "uv": {"--with", "--group", "--extra", "--package", "-p", "--python", "--directory", "--project", "--env-file", "--index"},
    "poetry": {"-C", "--directory", "-P", "--project"},
    "pdm": {"-p", "--project"},
    "hatch": {"-e", "--env"},
}
JS_BINARIES = {
    "tsc", "vitest", "jest", "eslint", "prettier", "playwright", "next", "vite", "tsx", "turbo",
    "nx", "astro", "nuxt", "svelte-kit", "webpack", "rollup", "esbuild", "biome", "knip", "changeset",
    "prisma", "drizzle-kit", "storybook", "cypress", "mocha", "ava", "tap", "c8", "nyc", "lerna",
}
KNOWN_EXECUTABLES = {
    "python", "python3", "pip", "pip3", "bash", "sh", "node", "pytest", "py.test", "coverage",
    "ruff", "mypy", "black", "isort", "flake8", "pylint", "pyright", "tox", "nox", "pre-commit",
    "alembic", "django-admin", "uvicorn", "gunicorn", "celery", "jupyter", "ipython",
    "sphinx-build", "mkdocs", "maturin", "twine", "build", "hatch", "poe",
}


# ---------------------------------------------------------------- data


@dataclass
class Finding:
    code: str
    level: str
    file: str
    line: int
    message: str


@dataclass
class Rule:
    line: int  # 1-based
    text: str
    section: str
    is_list: bool


@dataclass
class Doc:
    path: Path
    rel: str
    lines: list[str]
    content: list[bool]  # True when the line is prose (not code, not frontmatter)
    fence_lang: list[str | None]  # language of the fence a line sits in, else None
    frontmatter: dict[str, str]
    always_loaded: bool
    at_root: bool
    rules: list[Rule] = field(default_factory=list)
    ignores: dict[int, set[str] | None] = field(default_factory=dict)

    @property
    def size(self) -> int:
        return self.path.stat().st_size

    def nonblank(self) -> int:
        return sum(1 for line in self.lines if line.strip())


@dataclass
class RepoIndex:
    root: Path
    files: set[str]
    dirs: set[str]
    basenames: set[str]


# ---------------------------------------------------------------- helpers


def rel_to(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def is_instruction_file(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    if name in ROOT_NAMES:
        return True
    return any(p.match(rel) for p in PATTERN_RES)


def discover(root: Path) -> list[Path]:
    found: list[Path] = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            path = Path(current) / name
            if is_instruction_file(rel_to(path, root)):
                found.append(path)
    return found


def index_repo(root: Path) -> RepoIndex:
    files: set[str] = set()
    dirs: set[str] = set()
    basenames: set[str] = set()
    for current, subdirs, names in os.walk(root):
        subdirs[:] = [d for d in subdirs if d not in {".git", "node_modules"}]
        base = rel_to(Path(current), root)
        if base != ".":
            dirs.add(base)
        for d in subdirs:
            basenames.add(d)
        for name in names:
            files.add(name if base == "." else f"{base}/{name}")
            basenames.add(name)
    return RepoIndex(root, files, dirs, basenames)


def parse_frontmatter(lines: list[str]) -> tuple[dict[str, str], int]:
    if not lines or lines[0].strip() != "---":
        return {}, 0
    for i in range(1, len(lines)):
        if lines[i].strip() in {"---", "..."}:
            fields: dict[str, str] = {}
            for raw in lines[1:i]:
                if ":" in raw and not raw.startswith((" ", "\t", "-")):
                    key, _, value = raw.partition(":")
                    fields[key.strip()] = value.strip().strip("\"'")
            return fields, i + 1
    return {}, 0


def is_always_loaded(rel: str, frontmatter: dict[str, str], at_root: bool) -> bool:
    if rel.endswith(".mdc") or rel.startswith(".cursor/rules/"):
        return frontmatter.get("alwaysApply", "").lower() == "true"
    if rel.startswith(".github/instructions/"):
        return frontmatter.get("applyTo", "").strip() in {"**", "**/*", "*"}
    if rel == ".github/copilot-instructions.md" or rel.startswith((".windsurf/rules/", ".clinerules/")):
        return True
    return at_root


def load_doc(path: Path, root: Path) -> Doc:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    frontmatter, body = parse_frontmatter(lines)
    content = [False] * len(lines)
    fence_lang: list[str | None] = [None] * len(lines)
    fence: tuple[str, int] | None = None
    lang = ""
    for i in range(body, len(lines)):
        line = lines[i]
        if fence is None:
            m = FENCE_OPEN.match(line)
            if m:
                fence = (m.group(1)[0], len(m.group(1)))
                lang = m.group(2).lower()
                fence_lang[i] = lang
                continue
            content[i] = True
        else:
            fence_lang[i] = lang
            stripped = line.strip()
            if stripped and set(stripped) == {fence[0]} and len(stripped) >= fence[1] and len(line) - len(line.lstrip()) <= 3:
                fence = None
    rel = rel_to(path, root)
    at_root = "/" not in rel or rel.startswith((".github/", ".cursor/", ".windsurf/", ".clinerules/"))
    doc = Doc(path, rel, lines, content, fence_lang, frontmatter, is_always_loaded(rel, frontmatter, at_root), at_root)
    doc.rules = extract_rules(doc)
    doc.ignores = extract_ignores(lines)
    return doc


def extract_ignores(lines: list[str]) -> dict[int, set[str] | None]:
    out: dict[int, set[str] | None] = {}
    for i, line in enumerate(lines, 1):
        m = IGNORE.search(line)
        if not m:
            continue
        codes = set(re.findall(r"[a-z][a-z-]+", m.group(1).replace("-->", "")))
        value = codes or None
        for target in (i, i + 1):
            prior = out.get(target, set())
            out[target] = None if value is None or prior is None else (prior | value)
    return out


def extract_rules(doc: Doc) -> list[Rule]:
    rules: list[Rule] = []
    section = ""
    current: Rule | None = None
    for i, line in enumerate(doc.lines):
        if not doc.content[i]:
            current = None
            continue
        stripped = line.strip()
        heading = HEADING.match(line)
        if heading:
            section = heading.group(2)
            current = None
            continue
        if not stripped or stripped.startswith("|") or stripped.startswith("<!--"):
            current = None
            continue
        item = LIST_ITEM.match(line)
        if item:
            current = Rule(i + 1, item.group(2).strip(), section, True)
            rules.append(current)
            continue
        text = stripped.lstrip(">").strip()
        if current is not None:
            current.text += " " + text
        else:
            current = Rule(i + 1, text, section, False)
            rules.append(current)
    return rules


def strip_code(text: str) -> str:
    return CODE_SPAN.sub(" ", text)


def stem(word: str) -> str:
    w = word
    for suffix in ("ing", "ed"):
        if w.endswith(suffix) and len(w) > len(suffix) + 3:
            w = w[: -len(suffix)]
            if len(w) > 2 and w[-1] == w[-2] and w[-1] not in "aeiouls":
                w = w[:-1]
            break
    if w.endswith(("ses", "xes", "zes", "shes", "ches")) and len(w) > 4:
        w = w[:-2]
    elif w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        w = w[:-1]
    return w


def words_of(text: str) -> list[str]:
    cleaned = re.sub(r"[`*_\[\]()>]", " ", text.lower())
    return [stem(w) for w in re.findall(r"[a-z0-9][a-z0-9_./:@-]*[a-z0-9]|[a-z0-9]", cleaned) if w not in STOP]


def jaccard(a: set[str], b: set[str]) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def clauses(text: str) -> list[str]:
    parts = re.split(r";|(?<=[.!?])\s+(?=[A-Z`])|\s+and then\s+", text)
    return [p.strip() for p in parts if p.strip()]


def polarity(clause: str) -> str | None:
    head = ALTERNATIVE_SPLIT.split(clause)[0]
    if NEG.search(head):
        return "never"
    if POS_ANY.search(head) or POS_START.search(head):
        return "always"
    return None


def subject(clause: str) -> set[str]:
    head = REASON_SPLIT.split(clause)[0]
    head = ALTERNATIVE_SPLIT.split(head)[0]
    head = NEG.sub(" ", head)
    return set(words_of(head))


# ---------------------------------------------------------------- checks


def add(findings: list[Finding], doc: Doc, code: str, line: int, message: str) -> None:
    ignored = doc.ignores.get(line, set())
    if ignored is None or code in ignored:
        return
    findings.append(Finding(code, CODE_LEVEL[code], doc.rel, line, message))


def check_size(doc: Doc, max_lines: int, max_bytes: int, findings: list[Finding]) -> None:
    if len(doc.lines) > max_lines:
        add(findings, doc, "size", 1, f"{len(doc.lines)} lines, over the {max_lines}-line budget; cut rules that do not change behaviour or move them behind a trigger")
    if doc.size > max_bytes:
        add(findings, doc, "size", 1, f"{doc.size} bytes, over the {max_bytes}-byte budget; some agents truncate or skim long files")


def looks_like_path(token: str) -> str | None:
    tok = token.strip().strip("\"'").rstrip(".,;:)")
    tok = re.sub(r":\d+(:\d+)?$", "", tok).split("#", 1)[0].split("?", 1)[0]
    if not tok or " " in tok or tok.startswith(("-", "$", "<", "{", "%", "~", "mailto:")):
        return None
    if "://" in tok or any(c in tok for c in "<>{}$|=,\\\"'") or DOMAIN.match(tok):
        return None
    if tok.startswith(".env") or LIBRARY_NAMES.match(tok):
        return None
    if tok.startswith("@") and not re.search(r"\.[A-Za-z0-9]+$", tok):
        return None  # a package scope such as @scope/name
    name = tok.rstrip("/").rsplit("/", 1)[-1]
    ext = name.rsplit(".", 1)[-1].lower() if "." in name.lstrip(".") else ""
    if "/" in tok or ext in PATH_EXTS or name in EXTENSIONLESS:
        if not ext and name not in EXTENSIONLESS and "/" not in tok:
            return None
        if ext and ext not in PATH_EXTS and not tok.endswith("/") and "/" not in tok:
            return None
        if re.fullmatch(r"v?\d+(\.\d+)+", name):
            return None
        return tok
    return None


def path_exists(tok: str, doc: Doc, index: RepoIndex) -> bool:
    if any(c in tok for c in "*?["):
        base = index.root
        try:
            return any(True for _ in base.glob(tok.lstrip("/")))
        except (ValueError, NotImplementedError):
            return True
    clean = tok.rstrip("/")
    if clean in {".", ".."}:
        return True
    if "/" not in clean:
        return clean in index.basenames
    candidates = [index.root / clean.lstrip("/"), doc.path.parent / clean]
    if any(c.exists() for c in candidates):
        return True
    has_ext = "." in clean.rsplit("/", 1)[-1].lstrip(".")
    if not has_ext and not tok.endswith("/"):
        # no extension and no trailing slash: only judge it when its first folder exists,
        # since `origin/main` or `owner/repo` are not paths
        first = clean.lstrip("./").split("/", 1)[0]
        if first not in index.dirs and not (doc.path.parent / first).is_dir():
            return True
    return False


def check_paths(doc: Doc, index: RepoIndex, findings: list[Finding]) -> None:
    seen: set[tuple[int, str]] = set()

    def report(line_no: int, raw: str, how: str) -> None:
        tok = looks_like_path(raw)
        if tok is None or (line_no, tok) in seen:
            return
        seen.add((line_no, tok))
        if not path_exists(tok, doc, index):
            add(findings, doc, "missing-path", line_no, f"{how} `{tok}` does not exist; fix or remove the reference, because agents follow stale paths confidently")

    for i, line in enumerate(doc.lines):
        line_no = i + 1
        if doc.content[i]:
            if NEG_FILE_RULE.search(line):
                continue
            for m in CODE_SPAN.finditer(line):
                span = m.group(2).strip()
                if " " in span:
                    for path_arg, kind in command_path_args(span):
                        report(line_no, path_arg, kind)
                else:
                    report(line_no, span, "path")
            outside = strip_code(line)
            for target in LINK.findall(outside):
                if not target.startswith(("http:", "https:", "#", "mailto:")):
                    report(line_no, target, "link")
            for target in IMPORT.findall(outside):
                if "/" in target or "." in target:
                    report(line_no, target, "import")
        elif doc.fence_lang[i] is not None and doc.fence_lang[i] in SHELL_LANGS and not FENCE_OPEN.match(line):
            for path_arg, kind in command_path_args(line):
                report(line_no, path_arg, kind)


def split_commands(text: str) -> list[list[str]]:
    text = re.sub(r"^\s*[$>%]\s+", "", text.strip())
    commands = []
    for part in re.split(r"&&|\|\||;|\|", text):
        try:
            tokens = shlex.split(part, comments=True)
        except ValueError:
            tokens = part.split()
        while tokens and (re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", tokens[0]) or tokens[0] in {"sudo", "time", "env", "exec"}):
            tokens.pop(0)
        if tokens:
            commands.append(tokens)
    return commands


def command_path_args(text: str) -> list[tuple[str, str]]:
    """Return (argument, kind) pairs for script and folder arguments of shell commands."""
    out: list[tuple[str, str]] = []
    for tokens in split_commands(text):
        head = tokens[0]
        if head.startswith("./") and len(head) > 2:
            out.append((head, "script"))
        if head == "cd" and len(tokens) > 1 and not tokens[1].startswith("-"):
            out.append((tokens[1].rstrip("/") + "/", "folder"))
        if head in {"python", "python3", "bash", "sh", "zsh", "node", "deno", "ruby", "source", "."} and len(tokens) > 1:
            arg = next((t for t in tokens[1:] if not t.startswith("-")), None)
            if arg and ("/" in arg or "." in arg) and not (head.startswith("python") and "-m" in tokens):
                out.append((arg, "script"))
    return out


@dataclass
class ScriptSources:
    package_scripts: dict[str, set[str]]  # script name -> package.json files defining it
    package_files: list[str]
    package_deps: set[str]  # dependency names from every package.json
    makefiles: dict[str, tuple[set[str], bool]]  # makefile rel -> (targets, dynamic)
    pyproject: dict | None
    pyproject_rel: str | None


def load_package_scripts(index: RepoIndex) -> tuple[dict[str, set[str]], list[str], set[str]]:
    scripts: dict[str, set[str]] = {}
    deps: set[str] = set()
    files = sorted(f for f in index.files if f == "package.json" or f.endswith("/package.json"))
    for rel in files:
        try:
            data = json.loads((index.root / rel).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        if isinstance(data.get("scripts"), dict):
            for name in data["scripts"]:
                scripts.setdefault(str(name), set()).add(rel)
        for key in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            if isinstance(data.get(key), dict):
                deps.update(str(k).rsplit("/", 1)[-1] for k in data[key])
    return scripts, files, deps


MAKE_TARGET = re.compile(r"^([^\s:=#\t][^:=#]*?)\s*::?(?![=])")


def parse_makefile(path: Path, seen: set[Path] | None = None) -> tuple[set[str], bool]:
    seen = seen if seen is not None else set()
    if path in seen or not path.is_file():
        return set(), False
    seen.add(path)
    targets: set[str] = set()
    dynamic = False
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return targets, False
    for line in text.splitlines():
        if line.startswith("\t") or not line.strip() or line.lstrip().startswith("#"):
            continue
        inc = re.match(r"^-?s?include\s+(.+)$", line)
        if inc:
            for name in inc.group(1).split():
                if "$" in name:
                    dynamic = True
                    continue
                more, dyn = parse_makefile(path.parent / name, seen)
                targets |= more
                dynamic = dynamic or dyn
            continue
        m = MAKE_TARGET.match(line)
        if not m:
            continue
        names = m.group(1).split()
        if any("$" in n for n in names):
            dynamic = True
            continue
        if names and names[0].startswith(".") and names[0].isupper() or names[:1] == [".PHONY"]:
            if names[:1] == [".PHONY"]:
                rest = line.split(":", 1)[1].split()
                targets |= {t for t in rest if "$" not in t}
            continue
        for name in names:
            if "%" in name:
                dynamic = True
            else:
                targets.add(name)
    return targets, dynamic


def load_pyproject(index: RepoIndex) -> tuple[dict | None, str | None]:
    if tomllib is None or "pyproject.toml" not in index.files:
        return None, None
    try:
        with open(index.root / "pyproject.toml", "rb") as handle:
            return tomllib.load(handle), "pyproject.toml"
    except (OSError, ValueError):
        return None, None


def norm_dist(name: str) -> str:
    return re.split(r"[\s\[<>=!~;@(]", name.strip(), maxsplit=1)[0].lower().replace("_", "-").replace(".", "-")


def pyproject_names(data: dict) -> tuple[set[str], set[str], dict[str, set[str]], set[str]]:
    """Return (scripts, poe tasks, hatch env scripts, dependency names)."""
    project = data.get("project", {}) or {}
    tool = data.get("tool", {}) or {}
    scripts = set((project.get("scripts") or {}).keys()) | set((project.get("gui-scripts") or {}).keys())
    scripts |= set(((tool.get("poetry") or {}).get("scripts") or {}).keys())
    scripts |= {k for k in ((tool.get("pdm") or {}).get("scripts") or {}).keys() if not k.startswith("_")}
    scripts |= set(((tool.get("rye") or {}).get("scripts") or {}).keys())
    poe = set(((tool.get("poe") or {}).get("tasks") or {}).keys())
    hatch: dict[str, set[str]] = {}
    for env, conf in (((tool.get("hatch") or {}).get("envs")) or {}).items():
        if isinstance(conf, dict):
            hatch[env] = set((conf.get("scripts") or {}).keys())
    deps: set[str] = set()

    def take(values: object) -> None:
        if isinstance(values, list):
            for v in values:
                if isinstance(v, str):
                    deps.add(norm_dist(v))
        elif isinstance(values, dict):
            deps.update(norm_dist(k) for k in values)

    take(project.get("dependencies"))
    for group in (project.get("optional-dependencies") or {}).values():
        take(group)
    for group in (data.get("dependency-groups") or {}).values():
        take(group)
    poetry = tool.get("poetry") or {}
    take(poetry.get("dependencies"))
    take(poetry.get("dev-dependencies"))
    for group in (poetry.get("group") or {}).values():
        if isinstance(group, dict):
            take(group.get("dependencies"))
    take((tool.get("uv") or {}).get("dev-dependencies"))
    for group in ((tool.get("pdm") or {}).get("dev-dependencies") or {}).values():
        take(group)
    return scripts, poe, hatch, deps


def strip_opts(tokens: list[str], runner: str) -> list[str]:
    """Drop options and their values, keeping positional words."""
    value_opts = VALUE_OPTS.get(runner, set())
    out: list[str] = []
    skip = False
    previous = ""
    for tok in tokens:
        if skip:
            skip = False
        elif tok.startswith("-"):
            skip = tok in value_opts
        elif tok.isdigit() and previous.startswith("-"):
            pass  # a numeric option value such as `make -j 4`
        else:
            out.append(tok)
        previous = tok
    return out


def option_value(tokens: list[str], names: set[str]) -> str | None:
    for i, tok in enumerate(tokens):
        if tok in names and i + 1 < len(tokens):
            return tokens[i + 1]
        for name in names:
            if name.startswith("--") and tok.startswith(name + "="):
                return tok.split("=", 1)[1]
            if not name.startswith("--") and tok.startswith(name) and len(tok) > len(name):
                return tok[len(name):]
    return None


def suggest(name: str, options: set[str]) -> str:
    close = difflib.get_close_matches(name, sorted(options), n=1, cutoff=0.6)
    return f"; did you mean `{close[0]}`?" if close else ""


def check_command(tokens: list[str], doc: Doc, src: ScriptSources, index: RepoIndex) -> str | None:
    """Return a problem message for one command, or None."""
    runner = tokens[0]
    args = tokens[1:]
    if runner in {"npm", "pnpm", "yarn", "bun"}:
        plain = strip_opts(args, runner)
        name: str | None = None
        shorthand = False  # `pnpm <name>` and `yarn <name>` also run package binaries
        if plain[:1] in (["run"], ["run-script"]) and len(plain) > 1:
            name = plain[1]
        elif runner == "npm" and plain and plain[0] in NPM_DIRECT:
            name = NPM_DIRECT[plain[0]]
        elif runner == "pnpm" and plain and plain[0] not in PNPM_BUILTINS and plain[0] not in {"run", "test", "start", "stop", "restart", "t"}:
            name, shorthand = plain[0], True
        elif runner == "pnpm" and plain and plain[0] in {"test", "start", "stop", "restart", "t"}:
            name = "test" if plain[0] == "t" else plain[0]
        elif runner == "yarn" and plain:
            if plain[0] == "workspace" and len(plain) > 2:
                name = plain[2] if plain[2] != "run" else (plain[3] if len(plain) > 3 else None)
            elif plain[0] not in YARN_BUILTINS and plain[0] != "run":
                name, shorthand = plain[0], True
        if name is None or "/" in name or name.endswith((".js", ".ts", ".mjs", ".cjs")):
            return None
        if not src.package_files:
            return f"`{' '.join(tokens)}` needs a package.json, and none was found"
        if name in src.package_scripts:
            return None
        if shorthand and (name in src.package_deps or name in JS_BINARIES or (
                ":" not in name and not difflib.get_close_matches(name, list(src.package_scripts), n=1, cutoff=0.75))):
            return None  # probably a package binary such as `pnpm vitest`, not a script
        return (f"`{' '.join(tokens)}` names script `{name}`, which no package.json defines "
                f"(searched {len(src.package_files)}){suggest(name, set(src.package_scripts))}")
    if runner == "make":
        directory = option_value(args, {"-C", "--directory"})
        makefile_opt = option_value(args, {"-f", "--file", "--makefile"})
        targets = [t for t in strip_opts(args, "make") if "=" not in t]
        if not targets:
            return None
        base = Path(directory) if directory else None
        candidates: list[Path] = []
        if makefile_opt:
            candidates.append(index.root / (base or Path(".")) / makefile_opt)
        else:
            dirs = [index.root / base] if base else [doc.path.parent, index.root]
            for d in dirs:
                present = set(os.listdir(d)) if d.is_dir() else set()
                for name in ("GNUmakefile", "makefile", "Makefile"):
                    if name in present and (d / name).is_file():
                        candidates.append(d / name)
                        break
                if candidates:
                    break
        if not candidates:
            return f"`{' '.join(tokens)}` needs a Makefile, and none was found"
        defined, dynamic = parse_makefile(candidates[0])
        if dynamic:
            return None
        missing = [t for t in targets if t not in defined]
        if missing:
            where = rel_to(candidates[0], index.root)
            return f"`{' '.join(tokens)}` names target `{missing[0]}`, which {where} does not define{suggest(missing[0], defined)}"
        return None
    if runner in {"uv", "poetry", "pdm", "hatch", "rye", "poe"}:
        if src.pyproject is None:
            return None
        scripts, poe, hatch, deps = pyproject_names(src.pyproject)
        plain = strip_opts(args, runner)
        if runner == "poe":
            name = plain[0] if plain else None
            if name and name not in poe:
                return f"`{' '.join(tokens)}` names task `{name}`, which pyproject.toml [tool.poe.tasks] lacks{suggest(name, poe)}"
            return None
        if not plain or plain[0] != "run" or len(plain) < 2:
            return None
        if "-m" in args or "--module" in args:
            return None
        name = plain[1]
        if runner == "hatch":
            env, _, script = name.rpartition(":")
            pool = hatch.get(env or "default", set())
            if script in pool or script in KNOWN_EXECUTABLES or norm_dist(script) in deps:
                return None
            return f"`{' '.join(tokens)}` names `{script}`, which is not a hatch script or a declared dependency{suggest(script, pool)}"
        if name == "poe" and len(plain) > 2:
            if plain[2] not in poe:
                return f"`{' '.join(tokens)}` names task `{plain[2]}`, which pyproject.toml [tool.poe.tasks] lacks{suggest(plain[2], poe)}"
            return None
        if "/" in name or name.endswith((".py", ".sh")):
            return None  # checked as a path
        if name in scripts or name in KNOWN_EXECUTABLES or norm_dist(name) in deps:
            return None
        return (f"`{' '.join(tokens)}` names `{name}`, which pyproject.toml declares neither as a script "
                f"nor as a dependency{suggest(name, scripts)}")
    return None


def check_scripts(doc: Doc, src: ScriptSources, index: RepoIndex, findings: list[Finding]) -> None:
    for i, line in enumerate(doc.lines):
        texts: list[str] = []
        if doc.content[i]:
            texts = [m.group(2) for m in CODE_SPAN.finditer(line)]
        elif doc.fence_lang[i] is not None and doc.fence_lang[i] in SHELL_LANGS and not FENCE_OPEN.match(line):
            texts = [line]
        for text in texts:
            for tokens in split_commands(text):
                if tokens[0] not in {"npm", "pnpm", "yarn", "bun", "make", "uv", "poetry", "pdm", "hatch", "rye", "poe"}:
                    continue
                problem = check_command(tokens, doc, src, index)
                if problem:
                    add(findings, doc, "missing-script", i + 1, problem)


def check_rules(doc: Doc, findings: list[Finding]) -> None:
    for rule in doc.rules:
        prose = strip_code(rule.text)
        strong = STRONG.search(prose)
        if rule.is_list and strong and not REASON.search(prose) and not re.search(r":\s+\w", prose[strong.end():]):
            add(findings, doc, "no-reason", rule.line, f"rule gives no reason: \"{short(rule.text)}\"; add why it exists so an agent can handle the cases it does not list")
        vague = VAGUE.search(prose)
        if vague and "`" not in rule.text and "](" not in rule.text:
            add(findings, doc, "vague", rule.line, f"\"{vague.group(1)}\" names no check; say the command, threshold or example that defines it, or drop the rule")
        if PITFALL_HEADING.search(rule.section) and rule.is_list:
            missing = []
            if not DATE.search(rule.text):
                missing.append("date")
            if not EVIDENCE.search(strip_code(rule.text)):
                missing.append("evidence (issue, PR, commit or transcript)")
            if missing:
                add(findings, doc, "undated-pitfall", rule.line, f"pitfall has no {' and no '.join(missing)}; record when it was seen and what showed it, so it can be retired when the cause is gone")


def short(text: str, limit: int = 70) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= limit else text[: limit - 3] + "..."


def check_duplicates(docs: list[Doc], findings: list[Finding]) -> None:
    entries: list[tuple[Doc, Rule, str, set[str]]] = []
    for doc in docs:
        for rule in doc.rules:
            tokens = words_of(rule.text)
            if len(tokens) >= 3:
                entries.append((doc, rule, " ".join(tokens), set(tokens)))
    shared: dict[tuple[str, str], int] = {}
    for i, (doc_a, rule_a, norm_a, set_a) in enumerate(entries):
        for doc_b, rule_b, norm_b, set_b in entries[i + 1:]:
            same = norm_a == norm_b or (len(set_a) >= 4 and len(set_b) >= 4 and jaccard(set_a, set_b) >= 0.8)
            if not same:
                continue
            where = f"line {rule_a.line}" if doc_a is doc_b else f"{doc_a.rel}:{rule_a.line}"
            add(findings, doc_b, "duplicate-rule", rule_b.line, f"repeats {where} (\"{short(rule_a.text, 50)}\"); keep one copy in the canonical file")
            if doc_a is not doc_b:
                shared[(doc_a.rel, doc_b.rel)] = shared.get((doc_a.rel, doc_b.rel), 0) + 1
    by_rel = {d.rel: d for d in docs}
    for (a, b), count in shared.items():
        doc_b = by_rel[b]
        total = sum(1 for r in doc_b.rules if len(words_of(r.text)) >= 3)
        if count >= 3 and total and count / total >= 0.5:
            add(findings, doc_b, "duplicate-file", 1, f"{count} of {total} rules repeat {a}; replace this file with a pointer to {a} so the copies cannot drift")


def check_contradictions(docs: list[Doc], findings: list[Finding]) -> None:
    items: list[tuple[Doc, Rule, str, set[str], str]] = []
    for doc in docs:
        for rule in doc.rules:
            for clause in clauses(rule.text):
                pol = polarity(clause)
                subj = subject(clause)
                if pol and subj:
                    items.append((doc, rule, pol, subj, clause))
    reported: set[tuple[str, int, str, int]] = set()
    for i, (doc_a, rule_a, pol_a, subj_a, clause_a) in enumerate(items):
        for doc_b, rule_b, pol_b, subj_b, clause_b in items[i + 1:]:
            if pol_a == pol_b or (doc_a is doc_b and rule_a is rule_b):
                continue
            close = subj_a == subj_b or (len(subj_a & subj_b) >= 2 and jaccard(subj_a, subj_b) >= 0.6)
            if not close:
                continue
            key = (doc_a.rel, rule_a.line, doc_b.rel, rule_b.line)
            if key in reported:
                continue
            reported.add(key)
            where = f"line {rule_a.line}" if doc_a is doc_b else f"{doc_a.rel}:{rule_a.line}"
            add(findings, doc_b, "contradiction", rule_b.line, f"\"{short(clause_b, 50)}\" contradicts {where} \"{short(clause_a, 50)}\"; keep one, or scope each to its folder")


def has_command(line: str, in_shell_fence: bool) -> bool:
    texts = [line] if in_shell_fence else [m.group(2) for m in CODE_SPAN.finditer(line)]
    for text in texts:
        for tokens in split_commands(text):
            if tokens[0] in RUNNERS or tokens[0].startswith("./"):
                return True
    return False


def is_pointer(doc: Doc, pointer_lines: int) -> bool:
    return doc.nonblank() <= 5 or (len(doc.rules) <= 2 and doc.nonblank() < pointer_lines)


def check_commands(doc: Doc, findings: list[Finding], pointer_lines: int) -> None:
    name = doc.rel.rsplit("/", 1)[-1]
    canonical_name = name in ROOT_NAMES or doc.rel == ".github/copilot-instructions.md"
    if not canonical_name or not doc.at_root or is_pointer(doc, pointer_lines) or doc.nonblank() < 20:
        return
    first = None
    for i, line in enumerate(doc.lines):
        shell = doc.fence_lang[i] is not None and doc.fence_lang[i] in SHELL_LANGS and not FENCE_OPEN.match(line)
        if (doc.content[i] or shell) and has_command(line, shell):
            first = i
            break
    if first is None:
        add(findings, doc, "no-commands", 1, "no build, test or lint command found; name the exact commands first, since they are what agents need most often")
    elif first > len(doc.lines) * 0.4:
        add(findings, doc, "commands-late", first + 1, f"the first command is at line {first + 1} of {len(doc.lines)}; move build, test and lint commands near the top")


def check_canonical(docs: list[Doc], findings: list[Finding], pointer_lines: int) -> None:
    heavy = [d for d in docs if d.at_root and d.always_loaded and d.nonblank() >= pointer_lines and not is_pointer(d, pointer_lines)]
    if len(heavy) > 1:
        names = ", ".join(f"{d.rel} ({d.nonblank()} lines)" for d in heavy)
        for doc in heavy[1:]:
            add(findings, doc, "several-canonical", 1, f"several root files hold rules: {names}; keep one canonical file and make the others pointers (for example a file containing only `@AGENTS.md` where imports work)")


def build_sources(index: RepoIndex) -> ScriptSources:
    scripts, files, deps = load_package_scripts(index)
    pyproject, pyrel = load_pyproject(index)
    return ScriptSources(scripts, files, deps, {}, pyproject, pyrel)


def lint(paths: list[Path], root: Path, max_lines: int, max_bytes: int, max_total: int, pointer_lines: int) -> tuple[list[Doc], list[Finding]]:
    index = index_repo(root)
    sources = build_sources(index)
    docs = [load_doc(p, root) for p in paths]
    findings: list[Finding] = []
    for doc in docs:
        check_size(doc, max_lines, max_bytes, findings)
        check_paths(doc, index, findings)
        check_scripts(doc, sources, index, findings)
        check_rules(doc, findings)
        check_commands(doc, findings, pointer_lines)
    check_duplicates(docs, findings)
    check_contradictions(docs, findings)
    check_canonical(docs, findings, pointer_lines)
    loaded = [d for d in docs if d.always_loaded]
    total = sum(d.size for d in loaded)
    if total > max_total and loaded:
        names = ", ".join(d.rel for d in loaded)
        add(findings, loaded[0], "size-total", 1, f"always-loaded files total {total} bytes ({names}), over the {max_total}-byte budget; every session pays for all of them")
    findings.sort(key=lambda f: (f.file, f.line, f.code))
    return docs, findings


# ---------------------------------------------------------------- cli


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lint agent instruction files: size budget, missing paths and scripts, duplicates, contradictions, rules without reasons, vague words, command order and pitfall dates.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Exit codes: 0 clean, 1 findings at or above --fail-on, 2 usage or input error.",
    )
    parser.add_argument("paths", nargs="*", help="instruction files, or a folder to search (default: the current folder)")
    parser.add_argument("--root", help="repository root used to resolve paths and find package.json, Makefile and pyproject.toml (default: the folder given, else the current folder)")
    parser.add_argument("--max-lines", type=int, default=200, help="line budget per file (default 200)")
    parser.add_argument("--max-bytes", type=int, default=12000, help="byte budget per file (default 12000)")
    parser.add_argument("--max-total-bytes", type=int, default=24000, help="byte budget for all always-loaded files together (default 24000)")
    parser.add_argument("--pointer-lines", type=int, default=12, help="a root file with fewer non-blank lines counts as a pointer (default 12)")
    parser.add_argument("--ignore", action="append", default=[], metavar="CODE", help="skip a finding code; repeat or comma-separate")
    parser.add_argument("--fail-on", choices=sorted(LEVELS), default="warning", help="lowest level that makes the exit code 1 (default warning)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    ignored = {c.strip() for item in args.ignore for c in item.split(",") if c.strip()}
    unknown = ignored - set(CODE_LEVEL)
    if unknown:
        print(f"error: unknown code(s) for --ignore: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    if min(args.max_lines, args.max_bytes, args.max_total_bytes) <= 0:
        print("error: budgets must be positive", file=sys.stderr)
        return 2
    targets = [Path(p) for p in args.paths] or [Path(".")]
    for target in targets:
        if not target.exists():
            print(f"error: {target} does not exist", file=sys.stderr)
            return 2
    if args.root:
        root = Path(args.root)
    elif len(targets) == 1 and targets[0].is_dir():
        root = targets[0]
    else:
        root = Path(".")
    if not root.is_dir():
        print(f"error: root {root} is not a folder", file=sys.stderr)
        return 2
    files: list[Path] = []
    for target in targets:
        files.extend(discover(target) if target.is_dir() else [target])
    files = list(dict.fromkeys(f.resolve() for f in files))
    if not files:
        print(f"error: no agent instruction files found under {', '.join(str(t) for t in targets)}", file=sys.stderr)
        return 2
    try:
        docs, findings = lint(files, root, args.max_lines, args.max_bytes, args.max_total_bytes, args.pointer_lines)
    except UnicodeDecodeError as exc:
        print(f"error: an instruction file is not UTF-8 text: {exc}", file=sys.stderr)
        return 2
    findings = [f for f in findings if f.code not in ignored]
    failing = [f for f in findings if LEVELS[f.level] >= LEVELS[args.fail_on]]
    if args.json:
        print(json.dumps({
            "root": str(root),
            "files": [{"file": d.rel, "lines": len(d.lines), "bytes": d.size, "always_loaded": d.always_loaded, "rules": len(d.rules)} for d in docs],
            "findings": [asdict(f) for f in findings],
            "summary": {"files": len(docs), "errors": sum(f.level == "error" for f in findings), "warnings": sum(f.level == "warning" for f in findings)},
        }, indent=2))
    else:
        for f in findings:
            print(f"{f.file}:{f.line}: {f.level} {f.code}: {f.message}")
        errors = sum(f.level == "error" for f in findings)
        print(f"{len(docs)} file(s) checked: {errors} error(s), {len(findings) - errors} warning(s)")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
