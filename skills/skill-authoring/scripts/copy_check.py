#!/usr/bin/env python3
"""Measure how much of a new text was copied from a source text.

Use it before recording that an adapted skill took "ideas only" from outside
material. For each candidate file it reports, against all source files combined:

  overlap   share of the candidate's 8-word shingles that also occur in a source
  longest   longest run of consecutive words the candidate shares with one source

A candidate fails when overlap >= --max-overlap (default 0.10) or
longest >= --max-run (default 12). Words are compared lowercase with punctuation,
markup and code fences stripped, so reformatting does not hide a copy.

Exit codes: 0 every candidate passes, 1 at least one fails, 2 usage error.
Standard library only.

  python3 copy_check.py --source upstream/ --candidate skills/new-skill/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TEXT_SUFFIXES = {".md", ".txt", ".py", ".js", ".mjs", ".ts", ".tsx", ".html", ".css", ".json", ".sh", ".yaml", ".yml"}
SHINGLE = 8
_WORD = re.compile(r"[a-z0-9]+")
_APOSTROPHES = re.compile(r"['\u2018\u2019\u02bc]")
_HTML_TAG = re.compile(r"</?[a-z][^<>\n]*>")
_LINK_TARGET = re.compile(r"\]\([^()\s]*\)")


def words_of(text: str) -> list[str]:
    # Drop HTML tags and Markdown link targets, which add words that a copier can
    # insert to break up a shared run. Drop apostrophes (straight or curly) so
    # "don't", "don\u2019t" and "dont" compare equal. Every other
    # non-alphanumeric character splits words.
    text = text.lower()
    text = _HTML_TAG.sub(" ", text)
    text = _LINK_TARGET.sub("] ", text)
    return _WORD.findall(_APOSTROPHES.sub("", text))


def collect(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files += sorted(p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_SUFFIXES)
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(str(path))
    return files


def read_words(path: Path) -> list[str]:
    try:
        return words_of(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, OSError):
        return []


def shingles(words: list[str], size: int = SHINGLE) -> set[tuple[str, ...]]:
    return {tuple(words[i:i + size]) for i in range(len(words) - size + 1)}


def longest_shared_run(a: list[str], b: list[str]) -> int:
    """Longest common substring measured in words (dynamic programming, O(len(a)*len(b)))."""
    if not a or not b:
        return 0
    index: dict[str, list[int]] = {}
    for j, word in enumerate(b):
        index.setdefault(word, []).append(j)
    best = 0
    previous: dict[int, int] = {}
    for word in a:
        current: dict[int, int] = {}
        for j in index.get(word, ()):
            length = previous.get(j - 1, 0) + 1
            current[j] = length
            if length > best:
                best = length
        previous = current
    return best


def check(candidates: list[Path], sources: list[Path], max_overlap: float, max_run: int) -> list[dict]:
    source_words = {path: read_words(path) for path in sources}
    pool: set[tuple[str, ...]] = set()
    for words in source_words.values():
        pool |= shingles(words)
    results = []
    for path in candidates:
        words = read_words(path)
        own = shingles(words)
        overlap = (len(own & pool) / len(own)) if own else 0.0
        run, where = 0, ""
        for source, swords in source_words.items():
            length = longest_shared_run(words, swords)
            if length > run:
                run, where = length, str(source)
        results.append({
            "candidate": str(path),
            "words": len(words),
            "overlap": round(overlap, 4),
            "longest_run": run,
            "longest_run_source": where,
            "pass": overlap < max_overlap and run < max_run,
        })
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report word-level copying from source files into candidate files.")
    parser.add_argument("--source", action="append", type=Path, required=True, help="source file or folder (repeatable)")
    parser.add_argument("--candidate", action="append", type=Path, required=True, help="candidate file or folder (repeatable)")
    parser.add_argument("--max-overlap", type=float, default=0.10, help="fail at or above this shingle overlap (default 0.10)")
    parser.add_argument("--max-run", type=int, default=12, help="fail at or above this shared word run (default 12)")
    parser.add_argument("--json", action="store_true", help="print results as JSON")
    args = parser.parse_args(argv)
    try:
        sources = collect(args.source)
        candidates = collect(args.candidate)
    except FileNotFoundError as missing:
        print(f"copy_check: no such file or folder: {missing}", file=sys.stderr)
        return 2
    if not sources or not candidates:
        print("copy_check: no readable text files found", file=sys.stderr)
        return 2
    results = check(candidates, sources, args.max_overlap, args.max_run)
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for row in results:
            verdict = "PASS" if row["pass"] else "FAIL"
            print(f"{verdict} {row['candidate']}: overlap {row['overlap']:.1%}, longest shared run {row['longest_run']} words")
    return 0 if all(row["pass"] for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())
