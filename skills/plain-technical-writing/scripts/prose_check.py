#!/usr/bin/env python3
"""Flag wordy patterns in Markdown prose, or check that an edit kept its facts.

Lint mode (one or more files, or - for standard input):
    prose_check.py notes.md [--max-words 30] [--no-passive] [--json]
reports filler phrases, hedges, vague intensifiers, marketing words, chatbot
openers and closers, sentences longer than --max-words, and likely passive
voice. Front matter, fenced code, inline code, URLs, HTML comments and block
quotes are skipped (quoted text stays as written; --include-quotes checks it).

Compare mode:
    prose_check.py --before draft.md --after edited.md [--json]
lists numbers, links, inline code, file names and caveat words (negations,
conditions, risk words) that appear in the draft but not in the edit.

Findings are prompts to look, not verdicts. Exit codes: 0 no findings,
1 findings, 2 bad input. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Optional

# (pattern, category, suggestion). Patterns are matched case-insensitively on whole words.
PHRASES: list[tuple[str, str, str]] = [
    (r"great question", "opener", "start with the answer"),
    (r"(?:sure|certainly|absolutely|of course)[,!]", "opener", "start with the answer"),
    (r"(?:i'?m |i am )?happy to help", "opener", "start with the answer"),
    (r"just wanted to (?:give|share|let|say|update|check)", "opener", "cut; the message is the update"),
    (r"(?:i )?hope (?:this|that) helps", "closer", "cut"),
    (r"let me know if you have any (?:other |more |further )?questions", "closer", "cut, or name the one decision needed"),
    (r"feel free to (?:reach out|ask|let me know)", "closer", "cut"),
    (r"it'?s (?:important|worth) (?:to note|noting) that", "filler", "state the point; put it first if it matters"),
    (r"it is (?:important|worth) (?:to note|noting) that", "filler", "state the point; put it first if it matters"),
    (r"it should be noted that", "filler", "state the point"),
    (r"please note that", "filler", "state the point"),
    (r"needless to say", "filler", "cut"),
    (r"as (?:mentioned|noted|stated) (?:above|earlier|previously)", "filler", "cut, or link the section"),
    (r"in order to", "wordy", "to"),
    (r"due to the fact that", "wordy", "because"),
    (r"at this point in time", "wordy", "now"),
    (r"in terms of", "wordy", "name the measure"),
    (r"a (?:large |small )?number of", "wordy", "the number, or 'some'"),
    (r"going forward", "wordy", "say when, or cut"),
    (r"(?:basically|essentially)", "filler", "cut"),
    (r"(?:very|really|extremely|highly|incredibly|massively|hugely)", "intensifier", "use the measurement, or cut"),
    (r"(?:significantly|dramatically|substantially|vastly)", "intensifier", "use the measurement, or cut"),
    (r"(?:might|may|could) (?:possibly|perhaps|potentially)", "hedge", "one hedge at most, with its reason"),
    (r"(?:kind of|sort of|somewhat)", "hedge", "be specific, or cut"),
    (r"(?:perhaps|arguably)", "hedge", "state the claim and what it rests on, or cut"),
    (r"(?:seamless(?:ly)?|robust|cutting[- ]edge|best[- ]in[- ]class|world[- ]class|game[- ]chang\w*|"
     r"revolutionary|blazing(?:ly)? fast|next[- ]generation|state[- ]of[- ]the[- ]art)", "marketing",
     "say what it does"),
    (r"(?:leverag\w*|utili[sz]\w*)", "marketing", "use"),
    (r"facilitat\w*", "marketing", "help, let"),
    (r"(?:serves as|boasts)", "wordy", "is, has"),
]
_PHRASE_RES = [(re.compile(rf"(?<![\w'-]){p}(?![\w-])", re.I), c, s) for p, c, s in PHRASES]

_IRREGULAR = (
    "been begun bitten blown broken brought built bought caught chosen cut done drawn driven eaten fallen felt "
    "found forgotten frozen given gone grown held hidden hit hung kept known laid led left lent let lost made meant "
    "met paid put read rewritten ridden run said seen sent set shaken shown shut sold spent split spoken spread "
    "stolen struck sung taken taught thrown told thought understood undone won worn written withdrawn"
).split()
_PASSIVE_RE = re.compile(
    r"\b(?:am|is|are|was|were|be|been|being|is not|are not|was not|were not|isn't|aren't|wasn't|weren't)\s+"
    r"(?:\w+ly\s+)?(?:\w{2,}ed|" + "|".join(_IRREGULAR) + r")\b(?!\s+(?:to|that)\b)",
    re.I,
)
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
_INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
_URL_RE = re.compile(r"https?://[^\s)<>\]\"'`]+")
_MD_LINK_RE = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->")
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_ABBREVIATIONS = re.compile(r"\b(?:e\.g|i\.e|etc|vs|approx|cf|incl)\.", re.I)
_SENTENCE_END_RE = re.compile(r"[.!?]+[\"')\]]*\s+")
_WORD_RE = re.compile(r"[A-Za-z0-9][\w'’-]*")


@dataclass
class Finding:
    file: str
    line: int
    category: str
    text: str
    suggestion: str


class InputError(Exception):
    """Unreadable input or bad arguments; exit code 2."""


def read_text(name: str) -> str:
    if name == "-":
        return sys.stdin.read()
    try:
        return Path(name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise InputError(f"cannot read {name}: {error}") from error


def mask_inline(line: str) -> str:
    """Replace code, links and URLs with neutral tokens so they are neither flagged nor miscounted."""
    line = _HTML_COMMENT_RE.sub(" ", line)
    line = _INLINE_CODE_RE.sub(" CODE ", line)
    line = _MD_LINK_RE.sub(lambda m: m.group(1) or " LINK ", line)
    return _URL_RE.sub(" URL ", line)


def prose_lines(text: str, include_quotes: bool) -> list[tuple[int, str, str]]:
    """Yield (line number, kind, masked text) for lines that hold prose.

    kind is 'heading', 'table', 'item' (list item start) or 'text'.
    """
    lines = text.splitlines()
    out: list[tuple[int, str, str]] = []
    start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() in ("---", "..."):
                start = index + 1
                break
    fence: Optional[str] = None
    in_comment = False
    previous_blank = True
    in_list = False
    for index in range(start, len(lines)):
        raw = lines[index]
        number = index + 1
        match = _FENCE_RE.match(raw)
        if fence:
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence):
                fence = None
            continue
        if match:
            fence = match.group(1)
            continue
        if in_comment:
            if "-->" in raw:
                in_comment = False
                raw = raw.split("-->", 1)[1]
            else:
                continue
        if "<!--" in raw and "-->" not in raw.split("<!--", 1)[1]:
            in_comment = True
            raw = raw.split("<!--", 1)[0]
        stripped = raw.strip()
        if not stripped:
            previous_blank = True
            continue
        indented = raw.startswith("\t") or raw.startswith("    ")
        if indented and previous_blank and not in_list:
            continue  # indented code block
        previous_blank = False
        if stripped.startswith(">") and not include_quotes:
            continue
        if stripped.startswith(">"):
            stripped = stripped.lstrip("> ")
        if not indented:
            in_list = bool(_LIST_ITEM_RE.match(raw))
        if stripped.startswith("#"):
            kind = "heading"
        elif stripped.startswith("|"):
            kind = "table"
        elif _LIST_ITEM_RE.match(raw):
            kind = "item"
            stripped = _LIST_ITEM_RE.sub("", raw, count=1).strip()
        else:
            kind = "text"
        out.append((number, kind, mask_inline(stripped)))
    return out


def paragraphs(lines: list[tuple[int, str, str]]) -> Iterable[list[tuple[int, str]]]:
    """Group consecutive text lines into paragraphs; list items start a new one."""
    current: list[tuple[int, str]] = []
    last = None
    for number, kind, text in lines:
        if kind in ("heading", "table"):
            if current:
                yield current
            current, last = [], None
            continue
        if current and (kind == "item" or last is None or number != last + 1):
            yield current
            current = []
        current.append((number, text))
        last = number
    if current:
        yield current


def sentences(paragraph: list[tuple[int, str]]) -> Iterable[tuple[int, str]]:
    joined = ""
    starts: list[tuple[int, int]] = []
    for number, text in paragraph:
        starts.append((len(joined), number))
        joined += text + " "
    protected = _ABBREVIATIONS.sub(lambda m: m.group(0).replace(".", "_"), joined)

    def line_at(offset: int) -> int:
        found = starts[0][1]
        for begin, number in starts:
            if begin <= offset:
                found = number
        return found

    begin = 0
    for match in _SENTENCE_END_RE.finditer(protected):
        piece = joined[begin:match.end()].strip()
        if piece:
            yield line_at(begin + (len(joined[begin:]) - len(joined[begin:].lstrip()))), piece
        begin = match.end()
    tail = joined[begin:].strip()
    if tail:
        yield line_at(begin), tail


def lint(name: str, text: str, max_words: int, passive: bool, include_quotes: bool) -> list[Finding]:
    findings: list[Finding] = []
    lines = prose_lines(text, include_quotes)
    for number, _kind, masked in lines:
        for pattern, category, suggestion in _PHRASE_RES:
            for match in pattern.finditer(masked):
                findings.append(Finding(name, number, category, match.group(0), suggestion))
    for paragraph in paragraphs(lines):
        for number, sentence in sentences(paragraph):
            words = _WORD_RE.findall(sentence)
            if len(words) > max_words:
                preview = " ".join(sentence.split()[:8]) + " ..."
                findings.append(Finding(name, number, "long-sentence", preview,
                                        f"{len(words)} words; split it (limit {max_words})"))
            if passive:
                match = _PASSIVE_RE.search(sentence)
                if match:
                    findings.append(Finding(name, number, "passive", match.group(0),
                                            "name who does it, unless the actor is unknown or irrelevant"))
    findings.sort(key=lambda f: (f.file, f.line, f.category))
    return findings


# ------------------------------------------------------------------ compare mode

_FILE_RE = re.compile(
    r"(?<![\w/.-])(?:[\w.-]+/)*[\w-]+\.(?:py|md|js|mjs|cjs|ts|tsx|jsx|json|ya?ml|toml|sh|txt|csv|html|css|sql|go|rs|"
    r"rb|java|kt|swift|cfg|ini|lock|env|tf|xml)\b"
)
_NUMBER_RE = re.compile(r"(?<![\d.,])\d+(?:[.,]\d+)*")
_ORDINAL_RE = re.compile(r"^\s*\d+[.)]\s", re.M)
CAVEATS = {
    "negation": r"\b(?:not|never|no|none|cannot|without|\w+n't)\b",
    "condition": r"\b(?:unless|except|until|only|provided)\b",
    "risk": r"\b(?:irreversible|untested|breaking|deprecated|experimental|known issue|caveat|warning|beta|"
            r"data loss|downtime)\b",
}


def split_fences(text: str) -> tuple[str, list[str]]:
    """Return (text outside fenced blocks, non-empty lines inside them)."""
    outside: list[str] = []
    inside: list[str] = []
    fence: Optional[str] = None
    for line in text.splitlines():
        match = _FENCE_RE.match(line)
        if fence:
            if match and match.group(1)[0] == fence[0] and len(match.group(1)) >= len(fence):
                fence = None
            elif line.strip():
                inside.append(line.strip())
            continue
        if match:
            fence = match.group(1)
            continue
        outside.append(line)
    return "\n".join(outside), inside


def facts(text: str) -> dict:
    urls = [u.rstrip(".,;:!?") for u in _URL_RE.findall(text)]
    without_urls = _URL_RE.sub(" ", text)
    prose, block_lines = split_fences(without_urls)
    code = [c.strip() for _, c in _INLINE_CODE_RE.findall(prose)] + block_lines
    files = _FILE_RE.findall(without_urls)
    numbers = []
    for token in _NUMBER_RE.findall(_ORDINAL_RE.sub(" ", without_urls)):
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", token):
            token = token.replace(",", "")
        numbers.append(token)
    caveats = {}
    lowered = text.lower().replace("’", "'")
    for name, pattern in CAVEATS.items():
        caveats[name] = Counter(m.group(0) for m in re.finditer(pattern, lowered))
    return {"numbers": numbers, "links": urls, "code": code, "files": files, "caveats": caveats}


def compare(before: str, after: str) -> dict:
    old, new = facts(before), facts(after)
    lost: dict = {}
    for key in ("numbers", "links", "code", "files"):
        kept = set(new[key])
        missing = sorted(dict.fromkeys(item for item in old[key] if item not in kept))
        if missing:
            lost[key] = missing
    caveat_drops = {}
    for name in CAVEATS:
        before_count = sum(old["caveats"][name].values())
        after_count = sum(new["caveats"][name].values())
        if after_count < before_count:
            dropped = sorted(w for w, n in old["caveats"][name].items() if new["caveats"][name][w] < n)
            caveat_drops[name] = {"before": before_count, "after": after_count, "words": dropped}
    if caveat_drops:
        lost["caveats"] = caveat_drops
    count = sum(len(v) for k, v in lost.items() if k != "caveats") + len(caveat_drops)
    return {"lost": lost, "findings": count,
            "words_before": len(_WORD_RE.findall(before)), "words_after": len(_WORD_RE.findall(after))}


def render_compare(report: dict) -> str:
    lines = [f"Words: {report['words_before']} -> {report['words_after']}"]
    lost = report["lost"]
    if not lost:
        lines.append("Every number, link, code span, file name and caveat word survived.")
    for key in ("numbers", "links", "code", "files"):
        if key in lost:
            lines.append(f"Missing {key}: " + ", ".join(lost[key]))
    for name, info in lost.get("caveats", {}).items():
        lines.append(f"Fewer {name} words: {info['before']} -> {info['after']} ({', '.join(info['words'])}); "
                     "check the condition or caveat survived")
    lines.append(f"Result: {report['findings']} item(s) to check")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Flag filler, hedges, long sentences and passive voice in Markdown, "
                    "or check that an edit kept every number, link, code span, file name and caveat.",
        epilog="Exit codes: 0 no findings, 1 findings, 2 bad input. Findings are prompts to look, not verdicts.",
    )
    parser.add_argument("files", nargs="*", help="Markdown files to check (- for standard input)")
    parser.add_argument("--before", help="original text, for compare mode")
    parser.add_argument("--after", help="edited text, for compare mode")
    parser.add_argument("--max-words", type=int, default=30, help="flag sentences longer than this (default 30)")
    parser.add_argument("--no-passive", action="store_true", help="do not flag passive voice")
    parser.add_argument("--include-quotes", action="store_true", help="also check block quotes")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.before or args.after:
            if not (args.before and args.after) or args.files:
                raise InputError("compare mode needs both --before and --after and no other files")
            report = compare(read_text(args.before), read_text(args.after))
            print(json.dumps(report, indent=2) if args.json else render_compare(report))
            return 1 if report["findings"] else 0
        if not args.files:
            raise InputError("give one or more files, or --before and --after")
        if args.max_words < 5:
            raise InputError("--max-words must be at least 5")
        findings: list[Finding] = []
        for name in args.files:
            findings += lint(name, read_text(name), args.max_words, not args.no_passive, args.include_quotes)
    except InputError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"findings": [asdict(f) for f in findings], "count": len(findings)}, indent=2))
    else:
        for f in findings:
            print(f"{f.file}:{f.line}: {f.category}: \"{f.text}\" ({f.suggestion})")
        print(f"Result: {len(findings)} finding(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
