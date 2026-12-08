#!/usr/bin/env python3
"""Lint one or more agent skill folders against the portable Agent Skills rules.

Works on any skill folder (a folder holding SKILL.md), not only this repository.
Standard library only (Python 3.8+). Reads files and writes nothing. No network.

Errors (exit 1):
  * SKILL.md has a terminated YAML frontmatter block
  * frontmatter keys are only: name, description, license, compatibility, metadata, allowed-tools
  * name is 1-64 characters of lowercase letters, digits and single hyphens, not starting
    or ending with a hyphen, and equal to the folder name
  * description is present and at most 1024 characters
  * compatibility, when present, is 1-500 characters
  * SKILL.md has fewer than 500 lines
  * every relative markdown link in a skill file resolves to a file inside the skill folder
  * a file under references/ longer than 150 lines has a table of contents (a "Contents" heading)
  * no absolute home-directory paths, no personal e-mail addresses, no secret-shaped strings
  * every .py file in the folder parses (ast only; nothing is imported or executed)

Warnings (exit 0, exit 1 with --strict):
  * the description has no "use when" cue, so the agent may not know when to load the skill
  * the description is under 120 characters, usually too thin to trigger reliably
  * SKILL.md has 300 lines or more; move detail into references/
  * a file under references/ is not linked from SKILL.md, so the agent will never load it
  * a reference file links to another reference file; keep references one level from SKILL.md

Not checked here, because they are repository rules: the Git attribution ending, the README
catalogue and CHANGELOG entries. The repository's own validator (scripts/validate.py) checks those.

The frontmatter reader handles the subset skills use: `key: value`, quoted values, and folded
(>) or literal (|) block scalars. It is not a full YAML parser, so check exotic YAML by hand.

Exit codes: 0 no errors, 1 errors found (or warnings with --strict), 2 usage error.
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

ALLOWED_KEYS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
USE_WHEN_RE = re.compile(r"\buse\b[^.\n]{0,40}?\bwhen\b", re.IGNORECASE)
TOC_RE = re.compile(r"^#{1,6}\s*(?:table of contents|contents)\s*$", re.IGNORECASE | re.MULTILINE)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
BLOCK_MARKERS = (">", ">-", ">+", "|", "|-", "|+")
TEXT_SUFFIXES = {".md", ".py", ".sh", ".json", ".txt", ".yml", ".yaml", ".toml", ".js", ".ts", ".mjs"}
SKIP_DIRS = {"__pycache__", ".git"}

PATH_PATTERNS = [
    (re.compile(r"/Users/[A-Za-z0-9._-]+/"), "absolute macOS home path"),
    (re.compile(r"/home/[A-Za-z0-9._-]+/"), "absolute Linux home path"),
    (re.compile(r"[A-Za-z]:\\Users\\"), "absolute Windows home path"),
]
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
EMAIL_OK = ("noreply", "example.")
SECRET_PATTERNS = [
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AWS access key id"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"), "GitHub token"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"), "API key shaped string"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "Slack token"),
    (re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"), "private key"),
]


class Findings:
    """Collects (level, path, message) tuples for one skill folder."""

    def __init__(self) -> None:
        self.items: List[Tuple[str, Path, str]] = []

    def error(self, path: Path, msg: str) -> None:
        self.items.append(("ERROR", path, msg))

    def warn(self, path: Path, msg: str) -> None:
        self.items.append(("WARN", path, msg))

    @property
    def errors(self) -> List[Tuple[str, Path, str]]:
        return [i for i in self.items if i[0] == "ERROR"]

    @property
    def warnings(self) -> List[Tuple[str, Path, str]]:
        return [i for i in self.items if i[0] == "WARN"]


def read_frontmatter(text: str) -> Tuple[Optional[Dict[str, str]], str]:
    """Return (fields, body) for a SKILL.md, or (None, text) when no block is terminated."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None, text
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return None, text
    entries: List[list] = []  # [key, block_mode, parts]
    for raw in lines[1:end]:
        if not raw.strip():
            continue
        if raw[0] not in " \t" and ":" in raw:
            key, _, value = raw.partition(":")
            value = value.strip()
            if value in BLOCK_MARKERS:
                entries.append([key.strip(), value[0], []])
            else:
                entries.append([key.strip(), "", [value.strip().strip("\"'")] if value else []])
        elif entries:
            entries[-1][2].append(raw.strip())
    fields: Dict[str, str] = {}
    for key, mode, parts in entries:
        joiner = "\n" if mode == "|" else " "
        fields[key] = joiner.join(p for p in parts if p).strip()
    return fields, "\n".join(lines[end + 1:])


def local_link_targets(text: str) -> Iterator[str]:
    """Yield relative file targets of markdown links, without anchors or queries."""
    for match in LINK_RE.finditer(text):
        target = match.group(1).strip("<>")
        if target.startswith("#") or "://" in target or target.startswith("mailto:"):
            continue
        path = target.split("#", 1)[0].split("?", 1)[0]
        if path:
            yield path


def check_frontmatter(fields: Dict[str, str], folder: Path, skill_md: Path, f: Findings) -> None:
    extra = sorted(set(fields) - ALLOWED_KEYS)
    if extra:
        f.error(skill_md, f"unsupported frontmatter keys: {', '.join(extra)}")

    name = fields.get("name", "")
    if not name:
        f.error(skill_md, "frontmatter `name` is missing")
    else:
        if len(name) > 64 or not NAME_RE.match(name):
            f.error(skill_md, f"name '{name}' must be 1-64 lowercase letters, digits and single hyphens")
        if name != folder.name:
            f.error(skill_md, f"name '{name}' must equal the folder name '{folder.name}'")

    description = fields.get("description", "")
    if not description:
        f.error(skill_md, "frontmatter `description` is missing or empty")
    elif len(description) > 1024:
        f.error(skill_md, f"description is {len(description)} characters; the limit is 1024")
    else:
        if not USE_WHEN_RE.search(description):
            f.warn(skill_md, "description has no 'use when' cue; say when the agent should load the skill")
        if len(description) < 120:
            f.warn(skill_md, f"description is only {len(description)} characters; short ones tend to under-trigger")

    if "compatibility" in fields and not 1 <= len(fields["compatibility"]) <= 500:
        f.error(skill_md, "compatibility must be 1-500 characters when present")


def check_links(folder: Path, f: Findings) -> None:
    """Every relative link in a markdown file of the skill must resolve inside the folder."""
    root = folder.resolve()
    for md in sorted(folder.rglob("*.md")):
        if any(part in SKIP_DIRS for part in md.parts):
            continue
        for target in local_link_targets(md.read_text(encoding="utf-8", errors="replace")):
            resolved = (md.parent / target).resolve()
            try:
                resolved.relative_to(root)
            except ValueError:
                f.error(md, f"link '{target}' leaves the skill folder")
                continue
            if not resolved.exists():
                f.error(md, f"broken link to '{target}'")


def check_references(folder: Path, skill_md: Path, f: Findings) -> None:
    refs = folder / "references"
    if not refs.is_dir():
        return
    linked_from_skill = {
        (skill_md.parent / t).resolve()
        for t in local_link_targets(skill_md.read_text(encoding="utf-8", errors="replace"))
    }
    refs_root = refs.resolve()
    for ref in sorted(refs.rglob("*.md")):
        text = ref.read_text(encoding="utf-8", errors="replace")
        lines = len(text.splitlines())
        if lines > 150 and not TOC_RE.search(text):
            f.error(ref, f"{lines} lines and no table of contents; add a 'Contents' heading near the top")
        if ref.resolve() not in linked_from_skill:
            f.warn(ref, "not linked from SKILL.md, so the agent will never load it")
        for target in local_link_targets(text):
            resolved = (ref.parent / target).resolve()
            if resolved != ref.resolve() and refs_root in resolved.parents and resolved.suffix == ".md":
                f.warn(ref, f"links to another reference '{target}'; keep references one level from SKILL.md")


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def check_hygiene(folder: Path, f: Findings) -> None:
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix not in TEXT_SUFFIXES and path.name != "SKILL.md":
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for pattern, label in PATH_PATTERNS:
            for m in pattern.finditer(text):
                f.error(path, f"line {line_of(text, m.start())}: {label}")
        for m in EMAIL_RE.finditer(text):
            if not any(ok in m.group(0).lower() for ok in EMAIL_OK):
                f.error(path, f"line {line_of(text, m.start())}: personal e-mail address")
        for pattern, label in SECRET_PATTERNS:
            for m in pattern.finditer(text):
                f.error(path, f"line {line_of(text, m.start())}: {label}")
        if path.suffix == ".py":
            try:
                ast.parse(text, filename=str(path))
            except (SyntaxError, ValueError) as exc:
                line = getattr(exc, "lineno", "?")
                f.error(path, f"does not parse as Python (line {line})")


def lint_skill(folder: Path) -> Findings:
    f = Findings()
    if not folder.is_dir():
        f.error(folder, "not a directory")
        return f
    folder = folder.resolve()
    skill_md = folder / "SKILL.md"
    if not skill_md.is_file():
        f.error(skill_md, "missing SKILL.md")
        return f
    text = skill_md.read_text(encoding="utf-8", errors="replace")

    fields, _body = read_frontmatter(text)
    if fields is None:
        f.error(skill_md, "missing or unterminated YAML frontmatter block")
    else:
        check_frontmatter(fields, folder, skill_md, f)

    line_count = len(text.splitlines())
    if line_count >= 500:
        f.error(skill_md, f"{line_count} lines; SKILL.md must stay under 500")
    elif line_count >= 300:
        f.warn(skill_md, f"{line_count} lines; move detail into references/")

    check_links(folder, f)
    check_references(folder, skill_md, f)
    check_hygiene(folder, f)
    return f


def display(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(Path.cwd().resolve()))
    except (ValueError, OSError):
        return str(path)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint agent skill folders against the portable Agent Skills rules. Read-only.",
        epilog="Example: python3 skill_lint.py path/to/my-skill --strict",
    )
    parser.add_argument("skill_dirs", nargs="+", metavar="SKILL_DIR",
                        help="one or more skill folders; each must contain SKILL.md")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as errors")
    args = parser.parse_args(argv)

    exit_code = 0
    for raw in args.skill_dirs:
        findings = lint_skill(Path(raw))
        for level, path, msg in findings.items:
            print(f"{level:<5} {display(path)}: {msg}")
        errors, warnings = len(findings.errors), len(findings.warnings)
        failed = errors > 0 or (args.strict and warnings > 0)
        print(f"{'FAIL' if failed else 'PASS'} {raw}: {errors} error(s), {warnings} warning(s)")
        if failed:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
