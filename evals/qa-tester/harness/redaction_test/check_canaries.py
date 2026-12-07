#!/usr/bin/env python3
"""Fail if any planted canary survives in a report or evidence directory.

  python3 check_canaries.py <report-dir> [--canaries FILE ...] [--include-optional]
  python3 check_canaries.py --self-test

Scans every file under <report-dir> as bytes for each canary string and for
its URL-encoded, base64 and base64url encodings (three alignments), so a secret
that was merely re-encoded is still caught. Canary files hold one string per
line; the default is fixtures/canaries.txt (the secrets a redactor is expected to
catch: header values, bearer tokens, a JWT, API-key shapes, a private-key body).
--include-optional adds fixtures/canaries-optional.txt (an email and a
free-text password), which a redactor may handle only on request.
Exit codes: 0 no canary found, 1 at least one survived, 2 bad input.
"""
import argparse
import base64
import os
import sys
import tempfile
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(HERE, "fixtures")


def read_canaries(paths):
    out = []
    for p in paths:
        with open(p, encoding="utf-8") as fh:
            out += [line.strip() for line in fh if line.strip()]
    return out


def variants(canary):
    raw = canary.encode()
    found = {"raw": raw, "urlencoded": quote(canary, safe="").encode()}
    for off in range(3):
        enc = base64.b64encode(b"\0" * off + raw).decode()
        start, tail = (off * 8) // 6 + 1, 2
        for name, text in (("base64", enc), ("base64url", enc.replace("+", "-").replace("/", "_"))):
            piece = text[start:len(text) - tail].encode()
            if len(piece) >= 12:
                found["%s+%d" % (name, off)] = piece
    return found


def scan(root, canaries):
    """Return a list of (relative path, canary, form) for every survivor."""
    hits = []
    vs = {c: variants(c) for c in canaries}
    for dirpath, _, files in os.walk(root):
        for name in sorted(files):
            path = os.path.join(dirpath, name)
            with open(path, "rb") as fh:
                data = fh.read()
            for c, forms in vs.items():
                for form, needle in forms.items():
                    if needle in data:
                        hits.append((os.path.relpath(path, root), c, form))
                        break
    return hits


def self_test():
    ok = True
    canary = "CANARY-9f3a7c21-selftest-0000"
    with tempfile.TemporaryDirectory() as tmp:
        clean = os.path.join(tmp, "clean")
        os.makedirs(clean)
        with open(os.path.join(clean, "a.txt"), "w") as fh:
            fh.write("nothing secret here, token=[REDACTED]\n")
        ok &= not scan(clean, [canary])
        for label, text in (("raw", canary), ("urlencoded", quote(canary, safe="")),
                            ("base64", base64.b64encode(("x" + canary).encode()).decode()),
                            ("base64url", base64.urlsafe_b64encode(("xy" + canary).encode()).decode())):
            d = os.path.join(tmp, label)
            os.makedirs(d)
            with open(os.path.join(d, "r.md"), "w") as fh:
                fh.write("evidence: " + text + "\n")
            found = bool(scan(d, [canary]))
            print("  planted %-10s %s" % (label, "caught" if found else "MISSED"))
            ok &= found
    print("check_canaries.py self-test: %s" % ("OK" if ok else "FAILED"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Fail if a planted canary survives in a directory.")
    ap.add_argument("report_dir", nargs="?")
    ap.add_argument("--canaries", action="append", help="canary file (repeatable); default fixtures/canaries.txt")
    ap.add_argument("--include-optional", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.report_dir or not os.path.isdir(args.report_dir):
        print("error: give an existing <report-dir>", file=sys.stderr)
        return 2
    files = args.canaries or [os.path.join(FIX, "canaries.txt")]
    if args.include_optional:
        files.append(os.path.join(FIX, "canaries-optional.txt"))
    try:
        canaries = read_canaries(files)
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    hits = scan(args.report_dir, canaries)
    for rel, c, form in hits:
        print("SURVIVED (%s) in %s: %s...%s" % (form, rel, c[:14], c[-4:]))
    print("%d canaries checked, %d survivors" % (len(canaries), len({h[1] for h in hits})))
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
