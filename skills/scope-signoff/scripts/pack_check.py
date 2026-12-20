#!/usr/bin/env python3
"""Consistency pass across every file of a scope pack.

Usage: pack_check.py SOURCE [FILE ...] [--banned WORD,WORD] [--never TERM,TERM] [--required WORD,WORD] [--no-em-dash] [--status-words] [--json]

Reads .docx, .pptx, .md, .txt and .html with the standard library only (a
docx or pptx is a zip of XML). Reports, per file and location:
  banned      a banned word (case-insensitive, whole word)
  never       a term that must never reach the client (internal names, another
              client's name), searched in slide text, speaker notes, Word and PowerPoint comments and their authors
              and document properties (author, company, title, subject)
  em-dash     an em dash, when --no-em-dash is given
  punctuation doubled full stops or question marks, a space before a comma
  question    a line that reads as a question but does not end with "?"
  rate        with --no-rates: an hourly or daily rate or hours estimate
              ("$150/h", "day rate", "40 hours")
  filename    a file name with a character that breaks Windows or shared
              drives: : ? * < > | " \\ / # %
  placeholder template text left in (<client>, TODO, TBD, XX, lorem)
  count       the same counted thing ("steps to finish") with different
              numbers in different places
  id-stale    an ID in a later file that the first file (the source of
              truth, normally the document) no longer has: a dropped or
              renumbered step, question or ask left behind
  status-word with --status-words: a short label, pill or table cell that is
              a known synonym for a status (In progress, Blocked, Done, Complete,
              Information gathering, Ready for sign-off ...) instead of the status
              table's word (status-and-symbols.md section 1). Not for a restyle of a
              signed file, where the signed words stand.
  id-missing  an ID in the source that a doc copy (.md, .html, .txt, .docx)
              lacks; decks may leave IDs out on purpose, so they are skipped
Exit codes: 0 clean, 1 findings, 2 usage or file error. Writes nothing.
"""
import argparse
import html
import json
import os
import re
import sys
import zipfile

NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}
COUNT = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+"
    r"((?:[a-z]+\s+){0,2}?(?:steps?|parts?|items?|questions?|projects?|asks?|slides?|pages?))"
    r"(\s+(?:(?:are|is)\s+)?(?:still\s+)?(?:to finish|left|remaining|to go|outstanding|open|to build))?\b",
    re.I,
)
COUNT_IN = re.compile(
    r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+"
    r"(steps?|parts?|items?|questions?|asks?|slides?)\s+(?:in|for)\s+(\d{1,2}[A-Z])\b",
    re.I,
)
ID = re.compile(r"\b(?:\d{1,2}[A-Z]\.\d{1,2}|A\d{1,2}|Q\d{1,2}|D\d{1,2})\b")
QUESTION_START = re.compile(
    r"^(?:\d{1,2}[A-Z]\.\d{1,2}\s+|[AQD]\d{1,2}\s+)?(should|do|does|did|is|are|can|could|will|would|have|has)\s+(you|we|it|this|they|the|your|our|there|a|an)\b",
    re.I,
)
PLACEHOLDER = re.compile(r"<(client|supplier|engine|provider|project|date|name)>|\bTODO\b|\bTBD\b|\bXX+\b|lorem ipsum", re.I)
ODD_NAME = re.compile(r'[:?*<>|"\\/#%]')
RATE = re.compile(
    r"[$\u00a3\u20ac]\s?\d[\d,.]*\s*(?:/|per\s+)(?:h|hr|hour|day|d)\b"
    r"|\b(?:day|hourly|daily)\s+rates?\b"
    r"|\b\d+(?:\.\d+)?\s*(?:hours|hrs|person[- ]days|man[- ]days)\b",
    re.I,
)
STATUS_SYNONYMS = {
    "in progress", "blocked", "done", "complete", "completed", "information gathering",
    "mostly works today", "mostly built", "ready for sign-off", "ready for signoff",
    "awaiting sign-off", "awaiting signoff", "to do", "todo", "not started", "wip",
    "live", "delivered", "gathering", "pending sign-off", "pending",
}
DOUBLE = re.compile(r"(?<!\.)\.\.(?!\.)|\?\?|\s,")


def xml_paragraphs(xml, para_tag, text_tag):
    out = []
    for para in re.findall(r"<%s[ >].*?</%s>" % (para_tag, para_tag), xml, re.S):
        bits = re.findall(r"<(?:%s|w:delText)(?: [^>]*)?>(.*?)</(?:%s|w:delText)>" % (text_tag, text_tag), para, re.S)
        text = html.unescape("".join(bits)).strip()
        if text:
            out.append(text)
    return out


def slide_number(name):
    m = re.search(r"(\d+)\.xml$", name)
    return int(m.group(1)) if m else 0


def extract(path):
    """Return a list of (location, text) pairs."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
            out = [("para %d" % (i + 1), t) for i, t in enumerate(xml_paragraphs(xml, "w:p", "w:t"))]
            for part in sorted(z.namelist()):
                m = re.match(r"word/(comments|header\d*|footer\d*|footnotes|endnotes)\.xml$", part)
                if m:
                    kind = re.sub(r"\d+$", "", m.group(1)).rstrip("s")
                    pxml = z.read(part).decode("utf-8")
                    out += [(kind, t) for t in xml_paragraphs(pxml, "w:p", "w:t")]
                    if part == "word/comments.xml":
                        out += [("comment author", html.unescape(a)) for a in re.findall(r'\bw:author="([^"]+)"', pxml)]
            return out + properties(z)
    if ext == ".pptx":
        out = []
        with zipfile.ZipFile(path) as z:
            names = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)), key=slide_number)
            for n in names:
                xml = z.read(n).decode("utf-8")
                out += [("slide %d" % slide_number(n), t) for t in xml_paragraphs(xml, "a:p", "a:t")]
            notes = sorted((n for n in z.namelist() if re.match(r"ppt/notesSlides/notesSlide\d+\.xml$", n)), key=slide_number)
            for n in notes:
                xml = z.read(n).decode("utf-8")
                out += [("notes %d" % slide_number(n), t) for t in xml_paragraphs(xml, "a:p", "a:t")]
            for n in sorted(z.namelist()):
                m = re.match(r"ppt/(slideMasters/slideMaster|slideLayouts/slideLayout)(\d+)\.xml$", n)
                if m:
                    xml = z.read(n).decode("utf-8")
                    kind = "master" if "Master" in m.group(1) else "layout"
                    out += [("%s %s" % (kind, m.group(2)), t) for t in xml_paragraphs(xml, "a:p", "a:t")]
            if "ppt/authors.xml" in z.namelist():
                xml = z.read("ppt/authors.xml").decode("utf-8")
                out += [("comment author", html.unescape(a)) for a in re.findall(r'\bname="([^"]+)"', xml)]
            for n in sorted(z.namelist()):
                if re.match(r"ppt/comments/[^/]+\.xml$", n):
                    xml = z.read(n).decode("utf-8")
                    texts = re.findall(r"<p:text>(.*?)</p:text>", xml, re.S) + re.findall(r"<a:t>(.*?)</a:t>", xml, re.S)
                    out += [("comment %s" % os.path.basename(n), html.unescape(t.strip())) for t in texts if t.strip()]
                    out += [("comment %s author" % os.path.basename(n), html.unescape(a)) for a in re.findall(r'\bauthor="([^"]+)"', xml)]
            if "ppt/commentAuthors.xml" in z.namelist():
                xml = z.read("ppt/commentAuthors.xml").decode("utf-8")
                out += [("comment author", html.unescape(a)) for a in re.findall(r'\bname="([^"]+)"', xml)]
            return out + properties(z)
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    if ext in (".html", ".htm"):
        text = re.sub(r"<(script|style)\b.*?</\1>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<br\s*/?>|</(p|li|h\d|tr|div|td|th)>", "\n", text, flags=re.I)
        text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return [("line %d" % (i + 1), l.strip()) for i, l in enumerate(text.splitlines()) if l.strip()]


PROPERTY_TAGS = ("dc:creator", "cp:lastModifiedBy", "dc:title", "dc:subject", "dc:description", "cp:keywords", "Company", "Manager")


def properties(z):
    out = []
    for part in ("docProps/core.xml", "docProps/app.xml"):
        if part in z.namelist():
            xml = z.read(part).decode("utf-8")
            for tag in PROPERTY_TAGS:
                for value in re.findall(r"<%s(?: [^>]*)?>(.*?)</%s>" % (tag, tag), xml, re.S):
                    if value.strip():
                        out.append(("property %s" % tag.split(":")[-1], html.unescape(value.strip())))
    return out


def to_int(word):
    return NUMBER_WORDS.get(word.lower(), None) if not word.isdigit() else int(word)


def check(files, banned, no_em_dash, never=(), no_rates=False, status_words=False):
    findings = []
    counts = {}
    ids = {}
    for path in files:
        name = os.path.basename(path)
        ids[name] = set()
        if ODD_NAME.search(name):
            findings.append(("filename", name, "remove the characters that break Windows and shared drives: : ? * < > | \" \\ / # %"))
        for term in never:
            if re.search(r"\b%s\b" % re.escape(term.lower()), name.lower()):
                findings.append(("never", name, "'%s' in the file name" % term))
        for loc, text in extract(path):
            where = "%s: %s" % (name, loc)
            low = text.lower()
            for term in never:
                if re.search(r"\b%s\b" % re.escape(term.lower()), low):
                    findings.append(("never", where, "'%s' in: %s" % (term, text[:90])))
            if loc.startswith(("notes", "comment", "property")):
                continue  # notes, comments and properties: only the never list applies
            for word in banned:
                if re.search(r"\b%s\b" % re.escape(word.lower()), low):
                    findings.append(("banned", where, "'%s' in: %s" % (word, text[:90])))
            if status_words and loc.startswith(("slide", "para", "line")):
                label = re.sub(r"[^a-z\- ]", "", text.lower()).strip()
                if label in STATUS_SYNONYMS:
                    findings.append(("status-word", where, "'%s' is not a status word; use Works today, For sign-off, Finishing, Gathering context or Changes requested" % text[:40]))
            if no_rates and RATE.search(text):
                findings.append(("rate", where, text[:90]))
            if no_em_dash and "\u2014" in text:
                findings.append(("em-dash", where, text[:90]))
            if DOUBLE.search(text):
                findings.append(("punctuation", where, text[:90]))
            plain = re.sub(r"^[\-\*\u2022\s]+|\[[ xX]\]\s*", "", text).strip()
            if QUESTION_START.match(plain) and not plain.rstrip(" *_").endswith("?") and len(plain.split()) <= 25 and not plain.endswith(":"):
                findings.append(("question", where, plain[:90]))
            if PLACEHOLDER.search(text):
                findings.append(("placeholder", where, text[:90]))
            for m in COUNT.finditer(text):
                n = to_int(m.group(1))
                if n is None:
                    continue
                suffix = re.sub(r"^(?:are|is)\s+|still\s+", "", (m.group(3) or "").strip().lower())
                key = m.group(2).lower().split()[-1].rstrip("s") + (" still open" if suffix else "")
                if m.group(3):
                    counts.setdefault(key, {}).setdefault(n, []).append(where)
            for m in COUNT_IN.finditer(text):
                n = to_int(m.group(1))
                if n is not None:
                    key = "%s in %s" % (m.group(2).lower().rstrip("s"), m.group(3).upper())
                    counts.setdefault(key, {}).setdefault(n, []).append(where)
            if not loc.startswith(("slide", "para", "line")):
                continue  # headers, footers, masters: style checks only, no IDs or counts
            ids[name] |= set(ID.findall(text))
    for key, by_n in sorted(counts.items()):
        if len(by_n) > 1:
            detail = "; ".join("%d at %s" % (n, ", ".join(w[:3])) for n, w in sorted(by_n.items()))
            findings.append(("count", key, detail))
    if len(files) > 1:
        source = os.path.basename(files[0])
        for path in files[1:]:
            name = os.path.basename(path)
            for i in sorted(ids[name] - ids[source]):
                findings.append(("id-stale", i, "in %s, not in %s" % (name, source)))
            if os.path.splitext(path)[1].lower() not in (".pptx", ".txt"):  # decks and the cover email may leave IDs out
                for i in sorted(ids[source] - ids[name]):
                    findings.append(("id-missing", i, "in %s, not in %s" % (source, name)))
    return findings


def main(argv):
    ap = argparse.ArgumentParser(description="Consistency pass across a scope pack's files.")
    ap.add_argument("files", nargs="*", help="the source-of-truth document first, then its copies and decks (.docx, .pptx, .md, .txt, .html)")
    ap.add_argument("--banned", default="", help="comma-separated banned words, from the house style")
    ap.add_argument("--never", default="", help="comma-separated terms that must never reach the client (internal names, other clients)")
    ap.add_argument("--no-em-dash", action="store_true", help="flag em dashes")
    ap.add_argument("--required", default="", help="comma-separated words that must appear somewhere in the pack (for example a rating the house never drops)")
    ap.add_argument("--no-rates", action="store_true", help="flag hourly or daily rates and hour estimates")
    ap.add_argument("--status-words", action="store_true", help="flag a short label or cell that is a synonym for a status instead of the status table's word (not for a restyle of a signed file)")
    ap.add_argument("--json", action="store_true", help="print findings as JSON")
    ap.add_argument("--compare", nargs=2, metavar=("OLD", "NEW"), help="print the text lines only in OLD and only in NEW (whitespace-normalised) and exit; for a restyle's no-content-change check")
    ap.add_argument("--ignore", action="append", default=[], help="with --compare, ignore lines containing this text (for example an approved summary)")
    ap.add_argument("--dump", action="store_true", help="print each file's extracted text (location, text) and exit, for diffing against a baseline")
    args = ap.parse_args(argv)
    if not args.files and not args.compare:
        ap.error("give the pack files to check, or --compare OLD NEW")
    banned = [w.strip() for w in args.banned.split(",") if w.strip()]
    if args.compare:
        short = [i for i in args.ignore if len(i.strip()) < 20]
        if short:
            print("warning: --ignore text %s is short and may hide real changes to signed text; use a full sentence of the approved summary" % short, file=sys.stderr)
        try:
            def lines(path):
                out = []
                for _, text in extract(path):
                    t = " ".join(text.split())
                    if t and not any(i in t for i in args.ignore):
                        out.append(t)
                return out
            old, new = lines(args.compare[0]), lines(args.compare[1])
        except (OSError, KeyError, zipfile.BadZipFile, UnicodeDecodeError) as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 2
        only_old = [t for t in old if t not in new]
        only_new = [t for t in new if t not in old]
        for t in only_old:
            print("- " + t)
        for t in only_new:
            print("+ " + t)
        print("SAME TEXT" if not (only_old or only_new) else "DIFFERENT: %d removed or changed, %d added or changed" % (len(only_old), len(only_new)))
        return 0 if not (only_old or only_new) else 1
    if args.dump:
        try:
            for path in args.files:
                print("=== %s" % os.path.basename(path))
                for where, text in extract(path):
                    print("%s: %s" % (where, text))
        except (OSError, KeyError, zipfile.BadZipFile, UnicodeDecodeError) as exc:
            print("error: %s" % exc, file=sys.stderr)
            return 2
        return 0
    try:
        never = [w.strip() for w in args.never.split(",") if w.strip()]
        findings = check(args.files, banned, args.no_em_dash, never, args.no_rates, args.status_words)
        required = [w.strip() for w in args.required.split(",") if w.strip()]
        if required:
            alltext = " ".join(t for f in args.files for _, t in extract(f)).lower()
            for w in required:
                if w.lower() not in alltext:
                    findings.append(("required", "pack", "'%s' is in no file" % w))
    except (OSError, KeyError, zipfile.BadZipFile, UnicodeDecodeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps([dict(zip(("kind", "where", "detail"), f)) for f in findings], indent=2))
    elif findings:
        print("FINDINGS: %d" % len(findings))
        for kind, where, detail in findings:
            print("  %-12s %-28s %s" % (kind, where, detail))
    else:
        print("CLEAN: %d file(s) checked" % len(args.files))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
