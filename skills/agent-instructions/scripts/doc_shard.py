#!/usr/bin/env python3
"""Split a long Markdown document by heading level into a folder an agent can navigate.

The original file stays where it is and stays the source of truth. The folder is a
generated, read-only view of it:

  <out>/index.md          contents: every part with its line range and size, plus the
                          sub-headings inside each part as links with anchors
  <out>/<slug>.md         one file per section, cut at headings of the chosen level or
                          higher, each starting with a one-line comment that names the
                          original and the lines it came from
  <out>/.doc_shard.json   manifest: source path and hash, cut level, part order and hashes

Cuts happen only at real headings: lines inside fenced code blocks (``` or ~~~) and HTML
comments are never treated as headings. Setext headings (a line underlined with === or
---) are recognised. Before anything is written, the parts are joined again and compared
with the original byte for byte; a split that would not round-trip is refused.

Commands:
  outline <file>              list headings with sizes and suggest a cut level
  split <file> [--level N]    write the folder (default <file-stem>/ beside the file)
  check <folder>              re-join the parts and compare with the original; also reports
                              parts edited by hand, a missing index entry, or stray files

Usage:
  python3 doc_shard.py outline docs/spec.md
  python3 doc_shard.py split docs/spec.md --level 2 --out docs/spec
  python3 doc_shard.py split docs/spec.md --level 2 --out docs/spec --force   # regenerate
  python3 doc_shard.py check docs/spec --json

Exit codes: 0 ok, 1 the check found problems (stale view, edited part, failed round trip),
2 usage or input error (missing file, not UTF-8, no headings at that level, unsafe folder).
Standard library only; no network access.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

MANIFEST = ".doc_shard.json"
INDEX = "index.md"
HEADER_PREFIX = "<!-- doc_shard: "
ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
FENCE_OPEN = re.compile(r"^( {0,3})(`{3,}|~{3,})(.*)$")
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
BLOCK_START = re.compile(r"^ {0,3}([>|<]|[-*+]([ \t]|$)|\d{1,9}[.)]([ \t]|$))")
LINE = re.compile(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+$")


class InputError(Exception):
    """A usage or input problem: exit code 2."""


@dataclass
class Heading:
    start: int  # 0-based index of the first line of the heading (paragraph start for setext)
    end: int  # 0-based index of the last line of the heading
    level: int
    title: str


@dataclass
class Part:
    file: str
    title: str
    level: int
    start: int  # 0-based, inclusive
    stop: int  # 0-based, exclusive
    chars: int
    sha256: str


# ---------------------------------------------------------------- reading


def read_text(path: Path) -> str:
    if not path.is_file():
        raise InputError(f"{path} is not a file")
    try:
        data = path.read_bytes()
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InputError(f"{path} is not UTF-8 text ({exc.reason} at byte {exc.start})") from exc


def split_lines(text: str) -> list[str]:
    """Split on \\n, \\r\\n or \\r only, keeping the endings, so joining gives the text back."""
    return LINE.findall(text)


def eol_of(text: str) -> str:
    first = re.search(r"\r\n|\n|\r", text)
    return first.group(0) if first else "\n"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def frontmatter_end(lines: list[str]) -> int:
    if not lines or lines[0].rstrip("\r\n") != "---":
        return 0
    for i in range(1, len(lines)):
        if lines[i].rstrip("\r\n") in {"---", "..."}:
            return i + 1
    return 0


def scan_headings(lines: list[str]) -> list[Heading]:
    """Headings outside front matter, fenced code blocks and HTML comments."""
    out: list[Heading] = []
    fence: tuple[str, int] | None = None
    in_comment = False
    paragraph_start: int | None = None
    for i in range(frontmatter_end(lines), len(lines)):
        line = lines[i].rstrip("\r\n")
        if fence is not None:
            stripped = line.strip()
            if (len(line) - len(line.lstrip(" ")) <= 3 and stripped and set(stripped) == {fence[0]}
                    and len(stripped) >= fence[1]):
                fence = None
            continue
        if in_comment:
            if "-->" in line:
                in_comment = False
            paragraph_start = None
            continue
        opened = FENCE_OPEN.match(line)
        if opened and not (opened.group(2)[0] == "`" and "`" in opened.group(3)):
            fence = (opened.group(2)[0], len(opened.group(2)))
            paragraph_start = None
            continue
        if line.lstrip().startswith("<!--") and "-->" not in line:
            in_comment = True
            paragraph_start = None
            continue
        atx = ATX.match(line)
        if atx:
            out.append(Heading(i, i, len(atx.group(1)), (atx.group(2) or "").strip()))
            paragraph_start = None
            continue
        if not line.strip():
            paragraph_start = None
            continue
        setext = SETEXT.match(line)
        if setext and paragraph_start is not None:
            title = " ".join(lines[j].strip() for j in range(paragraph_start, i))
            out.append(Heading(paragraph_start, i, 1 if setext.group(1)[0] == "=" else 2, title))
            paragraph_start = None
            continue
        if BLOCK_START.match(line):
            paragraph_start = None  # a list item, quote, table row or HTML block is not paragraph text
            continue
        if paragraph_start is None:
            indented = len(line) - len(line.lstrip(" ")) >= 4
            paragraph_start = None if indented else i
    return out


# ---------------------------------------------------------------- planning


def slugify(title: str) -> str:
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"`|\*|_|\[|\]|\(.*?\)", " ", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:60].rstrip("-") or "section"


def anchor_slug(title: str) -> str:
    """Heading anchor in the common style: lowercase, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"`|\*\*|__", "", title.strip().lower())
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = "".join(ch for ch in text if ch.isalnum() or ch in " -_")
    return text.replace(" ", "-")


def plan_parts(lines: list[str], level: int, min_chars: int) -> tuple[list[Part], list[Heading]]:
    heads = scan_headings(lines)
    cuts = [h for h in heads if h.level <= level]
    if not cuts:
        raise InputError(f"no headings at level {level} or higher outside code blocks; run outline to pick a level")
    bounds: list[tuple[int, int, str, int]] = []
    if cuts[0].start > 0:
        bounds.append((0, cuts[0].start, "Preamble", 0))
    for n, head in enumerate(cuts):
        stop = cuts[n + 1].start if n + 1 < len(cuts) else len(lines)
        bounds.append((head.start, stop, head.title or f"Section at line {head.start + 1}", head.level))
    # Merge a part smaller than min_chars into the part before it (or after it, for the first).
    merged: list[list] = [list(b) for b in bounds]
    changed = True
    while changed and len(merged) > 1:
        changed = False
        for n, (start, stop, _title, _lvl) in enumerate(merged):
            if sum(len(x) for x in lines[start:stop]) >= min_chars:
                continue
            if n > 0:
                merged[n - 1][1] = stop
            else:
                merged[1][0] = start
            del merged[n]
            changed = True
            break
    parts: list[Part] = []
    used: set[str] = {"index"}
    for start, stop, title, lvl in merged:
        base = "preamble" if title == "Preamble" and lvl == 0 else slugify(title)
        name, k = base, 2
        while name in used:
            name, k = f"{base}-{k}", k + 1
        used.add(name)
        body = "".join(lines[start:stop])
        parts.append(Part(f"{name}.md", title, lvl, start, stop, len(body), sha(body)))
    return parts, heads


def header_line(source_name: str, part: Part, eol: str) -> str:
    return (f"{HEADER_PREFIX}generated from {source_name} lines {part.start + 1}-{part.stop}; "
            f"edit the original, then run split again -->{eol}")


def index_text(source_rel: str, title: str, level: int, parts: list[Part], heads: list[Heading], depth: int, eol: str) -> str:
    rows = [
        f"{HEADER_PREFIX}index for {source_rel}; generated, do not edit -->",
        "",
        f"# {title}: contents",
        "",
        f"Source of truth: [{Path(source_rel).name}]({source_rel}). The files listed here are a "
        f"generated, read-only view of it, cut at heading level {level}. To change the text, edit "
        f"the original and run `doc_shard.py split` again with `--force`; `doc_shard.py check` "
        f"reports a view that has fallen behind.",
        "",
        "Open only the part you need. Line numbers refer to the original.",
        "",
    ]
    for part in parts:
        kb = f"{part.chars} chars" if part.chars < 1000 else f"{part.chars / 1000:.1f} KB"
        rows.append(f"- [{part.title}]({part.file}) (lines {part.start + 1}-{part.stop}, {kb})")
        seen: dict[str, int] = {}
        for head in heads:
            if not part.start <= head.start < part.stop:
                continue
            slug = anchor_slug(head.title)
            count = seen.get(slug, 0)
            seen[slug] = count + 1
            anchor = slug if count == 0 else f"{slug}-{count}"
            if head.start == part.start or head.level > depth:
                continue
            indent = "  " * max(1, head.level - level)
            rows.append(f"{indent}- [{head.title}]({part.file}#{anchor}) (line {head.start + 1})")
    return eol.join(rows) + eol


def doc_title(lines: list[str], heads: list[Heading], fallback: str) -> str:
    for head in heads:
        if head.level == 1 and head.title:
            return head.title
    return fallback


# ---------------------------------------------------------------- commands


def cmd_outline(args: argparse.Namespace) -> int:
    path = Path(args.file)
    text = read_text(path)
    lines = split_lines(text)
    heads = scan_headings(lines)
    entries = []
    for n, head in enumerate(heads):
        stop = next((h.start for h in heads[n + 1:] if h.level <= head.level), len(lines))
        entries.append({"line": head.start + 1, "level": head.level, "title": head.title,
                        "chars": sum(len(x) for x in lines[head.start:stop])})
    levels = []
    for level in range(1, max((h.level for h in heads), default=0) + 1):
        cuts = [h.start for h in heads if h.level <= level]
        if not cuts:
            continue
        edges = ([0] if cuts[0] > 0 else []) + cuts + [len(lines)]
        sizes = [sum(len(x) for x in lines[a:b]) for a, b in zip(edges, edges[1:])]
        levels.append({"level": level, "parts": len(sizes), "largest_chars": max(sizes)})
    fitting = [lv for lv in levels if lv["parts"] >= 2 and lv["largest_chars"] <= args.target_chars]
    suggested = fitting[0]["level"] if fitting else (levels[-1]["level"] if levels else None)
    worth = len(text) >= args.min_doc_chars
    result = {"file": str(path), "chars": len(text), "lines": len(lines), "headings": entries,
              "levels": levels, "suggested_level": suggested, "worth_splitting": worth}
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for e in entries:
            print(f"{e['line']:>6}  {'#' * e['level']:<6} {e['title']}  ({e['chars']} chars)")
        for lv in levels:
            print(f"level {lv['level']}: {lv['parts']} parts, largest {lv['largest_chars']} chars")
        print(f"{len(text)} chars, {len(lines)} lines; suggested level: {suggested}")
        if not worth:
            print(f"under {args.min_doc_chars} chars: small enough for an agent to read whole; splitting adds an index to maintain")
    return 0


def safe_out_folder(out: Path, source: Path, force: bool) -> dict | None:
    """Return the old manifest when regenerating; raise InputError for an unsafe folder."""
    if out.resolve() == source.resolve().parent:
        raise InputError("the output folder is the source's own folder; choose a new folder such as <stem>/")
    if out.resolve() in source.resolve().parents:
        raise InputError("the source file is inside the output folder; choose a different folder")
    if not out.exists():
        return None
    if not out.is_dir():
        raise InputError(f"{out} exists and is not a folder")
    entries = [p for p in out.iterdir()]
    if not entries:
        return None
    manifest_path = out / MANIFEST
    if not manifest_path.is_file():
        raise InputError(f"{out} is not empty and was not made by this script; choose an empty folder")
    if not force:
        raise InputError(f"{out} already holds a split; pass --force to regenerate it from the original")
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise InputError(f"{manifest_path} is not valid JSON: {exc}") from exc


def cmd_split(args: argparse.Namespace) -> int:
    source = Path(args.file)
    text = read_text(source)
    if not 1 <= args.level <= 6:
        raise InputError("--level must be between 1 and 6")
    lines = split_lines(text)
    eol = eol_of(text)
    parts, heads = plan_parts(lines, args.level, args.min_chars)
    if "".join("".join(lines[p.start:p.stop]) for p in parts) != text:
        print("error: the planned parts do not join back into the original; nothing written", file=sys.stderr)
        return 1
    out = Path(args.out) if args.out else source.with_suffix("")
    if out.resolve() == source.resolve():
        out = source.parent / (source.name + ".parts")
    source_rel = os.path.relpath(source.resolve(), out.resolve()).replace(os.sep, "/")
    title = doc_title(lines, heads, source.stem)
    plan = {"source": source_rel, "out": str(out), "level": args.level,
            "parts": [{"file": p.file, "title": p.title, "lines": f"{p.start + 1}-{p.stop}", "chars": p.chars} for p in parts]}
    if args.dry_run:
        if args.json:
            print(json.dumps(plan, indent=2))
        else:
            for p in parts:
                print(f"{p.file:<40} lines {p.start + 1}-{p.stop} ({p.chars} chars)")
        return 0
    old = safe_out_folder(out, source, args.force)
    out.mkdir(parents=True, exist_ok=True)
    if old:
        for entry in old.get("parts", []):
            name = str(entry.get("file", ""))
            if name and "/" not in name and "\\" not in name and (out / name).is_file():
                (out / name).unlink()
        if (out / INDEX).is_file():
            (out / INDEX).unlink()
    for part in parts:
        body = "".join(lines[part.start:part.stop])
        with open(out / part.file, "w", encoding="utf-8", newline="") as handle:
            handle.write(header_line(source.name, part, eol) + body)
    with open(out / INDEX, "w", encoding="utf-8", newline="") as handle:
        handle.write(index_text(source_rel, title, args.level, parts, heads, args.level + args.toc_depth, eol))
    manifest = {"tool": "doc_shard", "version": 1, "source": source_rel, "source_sha256": sha(text),
                "level": args.level, "eol": eol, "parts": [asdict(p) for p in parts]}
    (out / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    problems = check_folder(out)
    if args.json:
        print(json.dumps({**plan, "problems": problems}, indent=2))
    else:
        print(f"wrote {len(parts)} parts and {INDEX} to {out}; round trip {'ok' if not problems else 'FAILED'}")
        for problem in problems:
            print(f"  {problem}")
    return 1 if problems else 0


def first_difference(a: str, b: str) -> int:
    """Index of the first character where a and b differ (the shorter length if one is a prefix)."""
    limit = min(len(a), len(b))
    for i in range(limit):
        if a[i] != b[i]:
            return i
    return limit


def check_folder(out: Path) -> list[str]:
    manifest_path = out / MANIFEST
    if not manifest_path.is_file():
        raise InputError(f"{out} has no {MANIFEST}; it was not made by doc_shard.py split")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        parts = manifest["parts"]
        source = (out / manifest["source"]).resolve()
    except (ValueError, KeyError, TypeError) as exc:
        raise InputError(f"{manifest_path} is not a valid manifest: {exc}") from exc
    problems: list[str] = []
    bodies: list[str] = []
    for entry in parts:
        path = out / str(entry.get("file", ""))
        if not path.is_file():
            problems.append(f"{entry.get('file')}: listed in the manifest but missing; run split again")
            continue
        raw = read_text(path)
        first, _sep, rest = raw.partition(str(manifest.get("eol") or "\n"))
        if not first.startswith(HEADER_PREFIX):
            problems.append(f"{entry['file']}: the generated header line is gone, so the part was edited by hand; edit the original instead")
            bodies.append(raw)
            continue
        body = rest
        bodies.append(body)
        if sha(body) != entry.get("sha256"):
            problems.append(f"{entry['file']}: edited by hand since the split; move the change into the original and run split again")
    if not source.is_file():
        problems.append(f"the original {manifest['source']} is missing; the view has no source of truth")
    elif not problems:
        current = read_text(source)
        joined = "".join(bodies)
        if joined != current:
            line = 1 + current[: first_difference(joined, current)].count("\n")
            problems.append(f"the original changed since the split (first difference near line {line}); run split again with --force")
    index_path = out / INDEX
    if not index_path.is_file():
        problems.append(f"{INDEX} is missing; run split again")
    else:
        index = index_path.read_text(encoding="utf-8")
        for entry in parts:
            if f"]({entry.get('file')})" not in index:
                problems.append(f"{INDEX} does not link {entry.get('file')}")
    listed = {str(e.get("file")) for e in parts} | {INDEX, MANIFEST}
    for path in sorted(out.iterdir()):
        if path.is_file() and path.suffix == ".md" and path.name not in listed:
            problems.append(f"{path.name}: not part of the split; content added here is invisible to the original")
    return problems


def cmd_check(args: argparse.Namespace) -> int:
    out = Path(args.folder)
    if not out.is_dir():
        raise InputError(f"{out} is not a folder")
    problems = check_folder(out)
    if args.json:
        print(json.dumps({"folder": str(out), "ok": not problems, "problems": problems}, indent=2))
    else:
        for problem in problems:
            print(f"{out}: {problem}")
        print(f"{out}: {'ok, the parts join back into the original' if not problems else f'{len(problems)} problem(s)'}")
    return 1 if problems else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Split a long Markdown document by heading level into an indexed folder, and check that the parts still join back into the original.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Exit codes: 0 ok, 1 problems found, 2 usage or input error.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("outline", help="list headings with sizes and suggest a cut level")
    p.add_argument("file")
    p.add_argument("--target-chars", type=int, default=12000, help="largest part you want (default 12000 chars)")
    p.add_argument("--min-doc-chars", type=int, default=40000, help="below this the document is left whole (default 40000)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_outline)
    p = sub.add_parser("split", help="write the indexed folder")
    p.add_argument("file")
    p.add_argument("--level", type=int, default=2, help="cut at headings of this level or higher (default 2)")
    p.add_argument("--out", help="output folder (default: <file-stem>/ beside the file)")
    p.add_argument("--min-chars", type=int, default=0, help="merge a part smaller than this into its neighbour (default 0, no merging)")
    p.add_argument("--toc-depth", type=int, default=1, help="heading levels below the cut level to list in the index (default 1)")
    p.add_argument("--force", action="store_true", help="regenerate a folder this script made earlier")
    p.add_argument("--dry-run", action="store_true", help="print the plan and write nothing")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_split)
    p = sub.add_parser("check", help="verify a folder still matches its original")
    p.add_argument("folder")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_check)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
