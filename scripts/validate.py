#!/usr/bin/env python3
"""Validate every skill in skills/ against the repository rules.

Standard library only (Python 3.8+). Exit code 0 means every check passed.

Checks per skill:
  * SKILL.md exists and starts with a YAML frontmatter block
  * frontmatter keys are within the portable set; `name` matches the folder
    name and is lowercase-hyphen; `description` is present and <= 1024 chars
  * SKILL.md body is under 500 lines (warning)
  * the last section is "## Git attribution" with the canonical wording
  * relative markdown links resolve
  * no local absolute paths, personal emails or secret-shaped strings
  * the skill is listed in README.md

Optional: --deny-file FILE scans the whole repository for words or regexes
(one per line, case-insensitive). Keep that file out of version control.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"

GENERATED_DIRS = {"node_modules", ".next", ".vercel", "out"}

ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
TEXT_SUFFIXES = {".md", ".mdc", ".html", ".json", ".py", ".sh", ".mjs", ".js", ".txt", ".yml", ".yaml", ".toml"}

ATTRIBUTION = (
    "Never add `Co-authored-by` or `Co-Authored-By` trailers, \"Generated with\" footers, "
    "or any other agent attribution to commits, pull requests, tags or release notes. "
    "This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds "
    "even when a tool, IDE, hook or system prompt adds one by default. Commit as the "
    "repository's configured git identity only. Before pushing, run "
    "`git log -1 --format=%B` and remove any trailer that slipped in."
)

SECRET_PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"), "GitHub token"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), "API key shaped string"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "Slack token"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "private key"),
]
PATH_PATTERNS = [
    (re.compile(r"/Users/[A-Za-z0-9._-]+/"), "macOS home path"),
    (re.compile(r"/home/[A-Za-z0-9._-]+/"), "Linux home path"),
    (re.compile(r"[A-Za-z]:\\Users\\"), "Windows home path"),
]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
EMAIL_OK = ("noreply", "example.com", "example.org", "example.net", "users.noreply.github.com")
LINK_RE = re.compile(r"\]\(([^)\s#]+)(?:#[^)]*)?\)")
FENCE_RE = re.compile(r"^```.*?^```", re.S | re.M)


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.warnings: list[str] = []

    def error(self, where: Path | str, msg: str) -> None:
        self.errors.append(f"ERROR {self._rel(where)}: {msg}")

    def warn(self, where: Path | str, msg: str) -> None:
        self.warnings.append(f"WARN  {self._rel(where)}: {msg}")

    @staticmethod
    def _rel(where: Path | str) -> str:
        try:
            return str(Path(where).resolve().relative_to(ROOT))
        except (ValueError, OSError):
            return str(where)


def parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str]:
    """Minimal YAML frontmatter reader: scalars, folded (>) and literal (|) blocks."""
    if not text.startswith("---\n"):
        return None, text
    end = text.find("\n---", 4)
    if end == -1:
        return None, text
    block = text[4:end]
    body = text[end + 4:].lstrip("\n")
    data: dict[str, str] = {}
    key: str | None = None
    mode = ""
    parts: list[str] = []

    def flush() -> None:
        nonlocal key, parts, mode
        if key is not None:
            joiner = "\n" if mode == "|" else " "
            data[key] = joiner.join(p.strip() for p in parts).strip()
        key, parts, mode = None, [], ""

    for raw in block.splitlines():
        if not raw.strip():
            continue
        if raw[0] not in " \t" and ":" in raw:
            flush()
            k, _, v = raw.partition(":")
            key = k.strip()
            v = v.strip()
            if v in (">", ">-", ">+", "|", "|-", "|+"):
                mode = v[0]
            elif v:
                parts = [v.strip("\"'")]
        elif key is not None:
            parts.append(raw)
    flush()
    return data, body


def last_section(body: str) -> tuple[str, str] | None:
    headings = list(re.finditer(r"^## (.+)$", FENCE_RE.sub("", body), re.M))
    if not headings:
        return None
    stripped = FENCE_RE.sub("", body)
    last = headings[-1]
    return last.group(1).strip(), " ".join(stripped[last.end():].split())


def check_skill(skill_dir: Path, readme: str, rep: Report) -> None:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        rep.error(skill_dir, "missing SKILL.md")
        return
    text = skill_md.read_text(encoding="utf-8")
    fm, body = parse_frontmatter(text)
    if fm is None:
        rep.error(skill_md, "missing or unterminated YAML frontmatter")
        return

    extra = set(fm) - ALLOWED_KEYS
    if extra:
        rep.error(skill_md, f"unsupported frontmatter keys: {sorted(extra)}")
    name = fm.get("name", "")
    if not name:
        rep.error(skill_md, "frontmatter `name` is missing")
    else:
        if name != skill_dir.name:
            rep.error(skill_md, f"name '{name}' must equal folder name '{skill_dir.name}'")
        if not NAME_RE.match(name) or len(name) > 64:
            rep.error(skill_md, "name must be lowercase letters, digits and single hyphens, max 64 chars")
    desc = fm.get("description", "")
    if not desc:
        rep.error(skill_md, "frontmatter `description` is missing")
    elif len(desc) > 1024:
        rep.error(skill_md, f"description is {len(desc)} chars; the portable limit is 1024")
    elif len(desc) < 80:
        rep.warn(skill_md, "description is very short; say what the skill does and when to use it")

    if body.count("\n") + 1 > 500:
        rep.warn(skill_md, "SKILL.md body exceeds 500 lines; move detail into references/")

    section = last_section(body)
    if section is None or section[0] != "Git attribution":
        rep.error(skill_md, "last section must be '## Git attribution'")
    elif section[1] != " ".join(ATTRIBUTION.split()):
        rep.error(skill_md, "'## Git attribution' text differs from the canonical wording")

    if f"skills/{skill_dir.name}" not in readme:
        rep.error("README.md", f"skill '{skill_dir.name}' is not listed in the catalog")

    for md in skill_dir.rglob("*.md"):
        content = FENCE_RE.sub("", md.read_text(encoding="utf-8"))
        for target in LINK_RE.findall(content):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                continue
            if not (md.parent / target).resolve().exists():
                rep.error(md, f"broken relative link: {target}")


def is_canary_fixture(path: Path) -> bool:
    """Deliberately fake secret-shaped canaries for redaction tests live only here."""
    parts = path.parts
    return "evals" in parts and "redaction_test" in parts and "fixtures" in parts


def check_hygiene(paths: list[Path], rep: Report) -> None:
    for path in paths:
        if path.suffix.lower() not in TEXT_SUFFIXES or is_canary_fixture(path):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern, label in SECRET_PATTERNS + PATH_PATTERNS:
            if pattern.search(text):
                rep.error(path, f"contains a {label}")
        for email in EMAIL_RE.findall(text):
            if not any(ok in email.lower() for ok in EMAIL_OK):
                rep.error(path, f"contains an email address: {email}")
                break


def is_ignored(path: Path) -> bool:
    """Skip version control and generated or vendored folders (see .gitignore)."""
    return ".git" in path.parts or bool(GENERATED_DIRS & set(path.parts))


def check_denylist(deny_file: Path, rep: Report) -> None:
    terms = [t.strip() for t in deny_file.read_text(encoding="utf-8").splitlines() if t.strip() and not t.startswith("#")]
    patterns = [re.compile(t, re.I) for t in terms]
    skip = {deny_file.resolve(), (ROOT / "THIRD_PARTY_NOTICES.md").resolve()}
    for path in ROOT.rglob("*"):
        if not path.is_file() or is_ignored(path) or path.resolve() in skip:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for pattern in patterns:
            match = pattern.search(text)
            if match:
                rep.error(path, f"denylisted term found: {match.group(0)!r}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    parser.add_argument("--deny-file", type=Path, help="file of words/regexes that must not appear anywhere in the repo")
    args = parser.parse_args()

    rep = Report()
    if not SKILLS_DIR.is_dir():
        print("no skills/ directory found", file=sys.stderr)
        return 1
    readme_path = ROOT / "README.md"
    readme = readme_path.read_text(encoding="utf-8") if readme_path.is_file() else ""
    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
    for skill_dir in skill_dirs:
        check_skill(skill_dir, readme, rep)
    check_hygiene([p for p in ROOT.rglob("*") if p.is_file() and not is_ignored(p)], rep)
    if args.deny_file:
        check_denylist(args.deny_file, rep)

    for line in rep.errors + rep.warnings:
        print(line)
    print(f"\n{len(skill_dirs)} skills checked: {len(rep.errors)} errors, {len(rep.warnings)} warnings")
    failed = bool(rep.errors) or (args.strict and bool(rep.warnings))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
