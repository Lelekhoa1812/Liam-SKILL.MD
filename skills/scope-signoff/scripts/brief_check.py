#!/usr/bin/env python3
"""Check that a scope-pack brief is ready to generate from.

Usage: brief_check.py BRIEF.md [--json]

The brief holds one line per field: `- **field** [status]: value`.
Exit codes: 0 ready, 1 blockers found, 2 usage or file error.
A field blocks when it is missing, `unknown`, `inferred`, empty, still holds
template text, or is a measure field written only in subjective words.
Standard library only. Reads the one file named; writes nothing.
"""
import argparse
import json
import re
import sys

REQUIRED = [
    "audience", "decision", "conductor-goal", "tone", "projects", "done-when",
    "client-supplies", "exclusions", "dependencies", "risks", "dates", "costs",
    "length", "style", "never-send", "release-gate", "handoff",
]
# Fields that must hold something a person can check, so a number, a date or a named artefact.
MEASURED = {"done-when", "length", "dates", "decision"}
SUBJECTIVE = {
    "good", "better", "best", "nice", "clean", "simple", "short", "modest", "brief",
    "professional", "polished", "clear", "appropriate", "reasonable", "soon",
    "quick", "easy", "high", "quality", "concise", "lean", "tight", "light",
}
LINE = re.compile(r"^\s*-\s+\*\*([a-z][a-z-]*)\*\*\s*\[([a-z]+)\]\s*:\s*(.*)$")
TEMPLATE_HINTS = ("who reads it at the client", "the one thing the client must", "each project with its code")


def parse(text):
    fields = {}
    for raw in text.splitlines():
        m = LINE.match(raw)
        if m:
            fields[m.group(1)] = (m.group(2), m.group(3).strip())
    return fields


def check(fields):
    problems = []
    for name in REQUIRED:
        if name not in fields:
            problems.append((name, "missing", "add the line to the brief"))
            continue
        status, value = fields[name]
        if status not in ("known", "confirmed"):
            problems.append((name, status, "ask the person, or cite a source, then mark known or confirmed"))
            continue
        if not value or any(h in value.lower() for h in TEMPLATE_HINTS):
            problems.append((name, "empty", "replace the template text with the real value"))
            continue
        if name in MEASURED:
            words = set(re.findall(r"[a-z]+", value.lower()))
            has_measure = bool(re.search(r"\d", value)) or "after" in words or "approval" in words
            if words & SUBJECTIVE and not has_measure:
                problems.append((name, "subjective", "turn the vague word into a number, a date, a named test set or an observable result"))
    return problems


def main(argv):
    ap = argparse.ArgumentParser(description="Gate a scope-pack brief before generating documents or slides.")
    ap.add_argument("brief", help="path to the brief markdown file")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)
    try:
        with open(args.brief, encoding="utf-8") as fh:
            fields = parse(fh.read())
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    problems = check(fields)
    if args.json:
        print(json.dumps({"ready": not problems, "problems": [dict(zip(("field", "state", "fix"), p)) for p in problems]}, indent=2))
    elif problems:
        print("NOT READY: %d field(s) block generation" % len(problems))
        for name, state, fix in problems:
            print("  %-16s %-10s %s" % (name, state, fix))
    else:
        print("READY: all %d required fields are known or confirmed" % len(REQUIRED))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
