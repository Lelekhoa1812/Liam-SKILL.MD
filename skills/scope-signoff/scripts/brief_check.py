#!/usr/bin/env python3
"""Check that a scope-pack brief is ready to generate from.

Usage: brief_check.py BRIEF.md [--today YYYY-MM-DD] [--json]

The brief holds one line per field: `- **field** [status]: value`.
Exit codes: 0 ready, 1 blockers found, 2 usage or file error.
A field blocks when it is missing, `unknown`, `inferred`, empty, still holds
template text or a pending word (TBC, TBD, to confirm), is `known` without a
`(source: ...)`, or is a measure field (decision, dates, done-when, length)
with no number, date or rule such as "1 week after approval".
Decision ledger lines `- **D1** [status]: ...` block while `open`, `proposed`
or `skipped`; a `locked` decision must say where it lands with `(files: ...)`
and carry a date. A field may be `[na]` with a reason in a deck-only, document-only or
email-only mode, except the core fields (the script does not check the mode). A `known` value sourced from the local overlay's programme
facts blocks until the person confirms it; house rules are cited as
`(source: overlay house rules)` and pass. With --today, a calendar date in `dates` that has
passed blocks unless the value marks it `(history)` or `(signed)`. A refresh, restyle,
returned or follow-up brief with no decisions blocks: the diff always has some.
Standard library only. Reads the one file named; writes nothing.
"""
import argparse
import json
import re
import sys

REQUIRED = [
    "audience", "decision", "conductor-goal", "tone", "projects", "done-when",
    "client-supplies", "exclusions", "dependencies", "risks", "dates", "costs",
    "length", "style", "never-send", "release-gate", "handoff", "signers", "version",
    "client", "mode", "outputs", "seen",
]
CORE = {"client", "mode", "seen", "audience", "outputs", "never-send", "release-gate", "handoff", "style", "decision", "projects"}
EXCLUDABLE = {"costs", "tone", "risks"}
MODES = {"new", "refresh", "restyle", "returned", "follow-up"}
MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
OBSERVABLE = {"appears", "appear", "shows", "show", "passes", "pass", "matches", "match", "none", "every", "each", "all",
              "listed", "exported", "returns", "opens", "sent", "within", "after"}
# Fields that must hold something a person can check, so a number, a date or a named artefact.
MEASURED = {"done-when", "length", "dates", "decision"}
SUBJECTIVE = {
    "good", "better", "best", "nice", "clean", "simple", "short", "modest", "brief",
    "professional", "polished", "clear", "appropriate", "reasonable", "soon",
    "quick", "easy", "high", "quality", "concise", "lean", "tight", "light",
}
LINE = re.compile(r"^\s*-\s+\*\*([a-z][a-z-]*)\*\*\s*\[([a-z]+)\]\s*:\s*(.*)$")
DECISION = re.compile(r"^\s*-\s+\*\*(D\d+)\*\*\s*\[([a-z]+)\]\s*:\s*(.*)$")
NONANSWER = re.compile(r"\b(whatever you think|whoever|whatever|up to you|you decide|you choose|your call|don't care|do not care|no preference)\b", re.I)
PENDING = re.compile(r"\b(tbc|tbd|tba|to be (?:named|confirmed|decided|agreed)|to confirm|not (?:yet )?(?:sure|confirmed|verified|checked)|unconfirmed|unverified|unknown)\b", re.I)
RULE_WORDS = {"after", "within", "once", "before", "weekly", "monthly", "week", "weeks", "day", "days"}
DECISION_OK = ("locked", "superseded", "dropped")
DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DATE_TEXT = re.compile(r"\b(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?(?:\s+(\d{4}))?\b", re.I)


def dates_in(value, today):
    import datetime
    out = []
    for y, m, d in DATE_ISO.findall(value):
        try:
            out.append(datetime.date(int(y), int(m), int(d)))
        except ValueError:
            pass
    for d, mon, y in DATE_TEXT.findall(value):
        try:
            month = MONTHS[mon.lower()[:3]]
            if y:
                out.append(datetime.date(int(y), month, int(d)))
            else:
                # no year given: a date up to 90 days back counts as past; an older one means next year
                cand = datetime.date(today.year, month, int(d))
                if cand >= today or (today - cand).days <= 90:
                    out.append(cand)
                else:
                    out.append(datetime.date(today.year + 1, month, int(d)))
        except ValueError:
            pass
    return out
TEMPLATE_HINTS = ("who reads it at the client", "the one thing the client must", "each project with its code")


def parse(text):
    fields, decisions = {}, {}
    for raw in text.splitlines():
        d = DECISION.match(raw)
        if d:
            decisions[d.group(1)] = (d.group(2), d.group(3).strip())
            continue
        m = LINE.match(raw)
        if m:
            fields[m.group(1)] = (m.group(2), m.group(3).strip())
    return fields, decisions


def check(fields, decisions=None, today=None):
    problems = []
    for name in REQUIRED:
        if name not in fields:
            problems.append((name, "missing", "add the line to the brief"))
            continue
        status, value = fields[name]
        if status in ("na", "excluded"):
            if status == "na" and name in ("costs", "signers", "dates"):
                problems.append((name, "na", "ask the person: costs, signers and dates are never 'not applicable'; if none, say so as a confirmed value (for example 'no costs shown to the client')"))
            elif status == "excluded" and name not in EXCLUDABLE:
                problems.append((name, "excluded", "only costs, tone or risks can be left out at the lock; this field is needed for sign-off"))
            elif name in CORE:
                problems.append((name, status, "this field applies in every mode: fill it"))
            elif not value:
                problems.append((name, status, "say why: 'deck-only restyle' for na, 'skipped at lock, left out of the pack' for excluded"))
            elif status == "excluded" and not re.search(r"declined" if name == "costs" else r"skipped at lock|person declined|declined", value, re.I):
                problems.append((name, "excluded", "excluded only after the person was asked: say 'person declined' (for costs a skip is not a decline: ask again as its own question)"))
            continue
        if status not in ("known", "confirmed"):
            problems.append((name, status, "ask the person, or cite a source, then mark known or confirmed"))
            continue
        if not value or any(h in value.lower() for h in TEMPLATE_HINTS):
            problems.append((name, "empty", "replace the template text with the real value"))
            continue
        if re.search(r"<[a-z][a-z -]*>", value):
            problems.append((name, "placeholder", "replace the <placeholder> with the real value"))
            continue
        if NONANSWER.search(value) or re.fullmatch(r"\s*(?:fine|ok|okay|sure|whatever)\s*", value, re.I):
            problems.append((name, "non-answer", "that is a delegated or vague answer, not a decision: ask again with named options"))
            continue
        if PENDING.search(value):
            problems.append((name, "pending", "the value is still open (TBC, to confirm): ask the person for the real value"))
            continue
        if status == "known" and "(source:" not in value.lower():
            problems.append((name, "unsourced", "name the file, slide or message it came from as (source: ...), or ask and mark confirmed"))
            continue
        if status == "known" and re.search(r"\(source:[^)]*overlay", value.lower()) and "house" not in value.lower():
            problems.append((name, "overlay", "overlay programme facts are dated context: confirm with the person, then mark confirmed"))
            continue
        if name == "mode" and re.split(r"[\s:;,.]+", value.strip().lower())[0] not in MODES:
            problems.append((name, "unknown-mode", "use one of: " + ", ".join(sorted(MODES))))
            continue
        if name == "never-send" and not re.search(r"[\"\u201c][^\"\u201d]+[\"\u201d]|\bnone\b", value, re.I):
            problems.append((name, "no-terms", "list the literal terms in quotes (each internal name, other clients' names, code names) so pack_check --never can search them, or write 'none'"))
            continue
        if name == "style" and re.search(r"\bbanned\s*:\s*none\b", value, re.I) and status != "confirmed":
            problems.append((name, "banned-none", "'banned: none' must be the person's answer: ask, then mark the style confirmed"))
            continue
        if name == "style" and not re.search(r"\bbanned\s*:", value, re.I):
            problems.append((name, "no-banned", "add 'banned: <words>' (or 'banned: none') so the house word list is checked or stated as empty"))
            continue
        if name == "style" and not re.search(r"\brequired\s*:", value, re.I):
            problems.append((name, "no-required", "add 'required: <words>' (or 'required: none') for words the house never drops, so pack_check --required can search for them"))
            continue
        if name == "dates" and status != "confirmed" and not (status == "known" and re.search(r"\(source:[^)]*\bsigned\b", value, re.I)):
            problems.append((name, "unconfirmed-dates", "dates must be the person's answer: ask, then mark confirmed (a date in a draft is context, not agreement; a date the client signed may be `known (source: signed v1)`)"))
            continue
        TITLE = {"Chief", "Financial", "Officer", "Managing", "Director", "Executive", "Head", "Manager", "Board", "Chair", "Chairman", "President", "Operating", "Technology", "General", "Finance", "Commercial", "Client", "Supplier", "Company", "Group"}
        pairs = re.findall(r"\b([A-Z][a-z]+) ([A-Z][a-z]+)\b", value) if name == "signers" else []
        if name == "signers" and status == "known" and re.search(r"\(source:[^)]*\bsigned\b", value, re.I):
            pass
        elif name == "signers" and not (any(a not in TITLE and b not in TITLE for a, b in pairs) or re.search(r"at signing|names? (?:at|to be given at) signing|no signature", value)):
            problems.append((name, "role-only", "name each signer, or write 'name at signing' for a party that fills it in then"))
            continue
        if name == "costs" and re.search(r"\bunknown\b", value, re.I):
            problems.append((name, "costs-open", "a cost line is still unknown (an added project or step): ask it, never copy another project's figure"))
            continue
        if name == "costs" and status != "confirmed" and not (status == "known" and re.search(r"\(source:[^)]*\bsigned\b", value, re.I)):
            problems.append((name, "not-confirmed", "costs are commercial: the person must confirm them, a source is not enough (costs the client already signed may be `known (source: signed file)`)"))
            continue
        if name == "projects":
            low = value.lower()
            if not re.search(r"works today|for sign-off|changes requested|finishing|gathering context|later phase", low):
                problems.append((name, "no-status", "give each project its status word (status-and-symbols.md) so the pack does not invent one"))
                continue
            if "finishing" in low and not re.search(r"\b\d{1,2}[A-Z]\.\d{1,2}\b", value):
                problems.append((name, "no-open-steps", "a Finishing project names its open steps by ID (for example 1B.2, 1B.3)"))
                continue
            if "changes requested" in low and not re.search(r"\b\d{1,2}[A-Z]\.\d{1,2}\b", value):
                problems.append((name, "no-rows", "Changes requested names the returned rows by ID"))
            if ("works today" in low or "for sign-off" in low) and not re.search(r"\b(demo|demoed|seen|saw|confirmed|signed off|signed (?:file|pack|docx|pptx|document|deck|text)|as signed|run log|log)\b", low):
                problems.append((name, "no-evidence", "Works today and For sign-off need evidence: who saw it work (a demo, a confirmed run) and when"))
                continue
        if name == "tone" and not re.search(r"[\"\u201c\u2018]|(?:^|\s)'", value):
            problems.append((name, "no-example", "quote one example sentence the person likes"))
            continue
        if name == "dates" and today:
            live = re.sub(r"\(source:[^)]*\)", " ", re.sub(r"[^;,]*\((?:history|signed)\)", " ", value, flags=re.I))
            past = [d for d in dates_in(live, today) if d < today]
            if past:
                problems.append((name, "past", "%s is before %s: move it, mark that date '(history)' (or '(signed)' if the client signed it), or switch to a rule (in a restyle only the '(history)' label is allowed)" % (past[0].isoformat(), today.isoformat())))
                continue
        if name in MEASURED:
            words = set(re.findall(r"[a-z]+", value.lower()))
            number_words = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "twelve", "fifteen", "twenty"}
            unlabelled = re.sub(r"\b(?:\d{1,2}[A-Z]\.\d{1,2}|[ADQ]\d{1,2}|[vV]\d+)\b", " ", re.sub(r"\(source:[^)]*\)", " ", value))
            has_measure = bool(re.search(r"\d", unlabelled)) or bool(words & RULE_WORDS) or "approval" in words or bool(words & number_words)
            if name == "done-when":
                has_measure = has_measure or bool(words & OBSERVABLE)
            if name == "dates":
                # a bare "after" or "before" is not a rule: the trigger must be one the supplier controls
                has_measure = bool(re.search(r"\d", unlabelled)) or bool(words & number_words) or bool(words & {"approval", "access", "signing", "signoff"}) or bool(re.search(r"\bno (calendar )?dates?\b", value.lower())) or bool(re.search(r"\bkeep(?:ing)?\s+(?:the\s+)?(?:signed\s+|v\d+\s+|existing\s+|current\s+)?dates\b", value.lower()))
            if name == "decision" and re.search(r"\bno re-?sign\b|\bgoverns\b|\bno decision\b|\bno (?:calendar )?dates?\b", value.lower()):
                has_measure = True
            if name == "dates" and re.search(r"\badded\b|\bnew (?:project|step)\b", fields.get("projects", ("", ""))[1], re.I) and re.search(r"\bkeep", value, re.I) and not re.search(r"\d", unlabelled):
                problems.append((name, "added-dates", "a project or step was added: give its own date or rule; 'keep the dates' covers only the dates already in the pack"))
                continue
            if not has_measure:
                problems.append((name, "subjective" if words & SUBJECTIVE else "no-measure",
                                 "give a number, a date, a named test set, an observable result or a rule such as '1 week after approval'"))
    for did, (status, value) in sorted((decisions or {}).items(), key=lambda kv: int(kv[0][1:])):
        if status in ("confirmed", "proposed"):
            problems.append((did, status, "settled in the lock call: the person's click there marks it locked"))
        elif status not in DECISION_OK:
            problems.append((did, status, "ask it again or mark it locked, superseded or dropped; a skipped question is not a yes"))
        elif status in ("dropped", "superseded") and not re.search(r"\((?:by D\d+|skipped at lock|person's action|reason:[^)]+)\)", value, re.I):
            problems.append((did, "no-reason", "say why in brackets: (skipped at lock), (person's action), (reason: ...) or (by Dn)"))
        elif status == "locked" and not re.search(r"->\s*(?:[^\s(]{2}|[^\s(]\s+[^\s(])", value):
            problems.append((did, "no-answer", "record the answer after '->' (the option the person clicked, or their words)"))
        elif status == "locked" and (NONANSWER.search(value.split("->", 1)[-1].split("(files:")[0]) or re.fullmatch(r"\s*(?:fine|ok|okay|sure|k|yep|nope|whatever|whatever you think)\s*", value.split("->", 1)[-1].split("(files:")[0], re.I)):
            problems.append((did, "non-answer", "'fine', 'whatever' and 'you decide' are not answers: ask again with options"))
        elif status == "locked" and re.search(r"\bjust send\b|\bsend it\b", value.split("->", 1)[-1], re.I) and "@" not in value:
            problems.append((did, "send-no-recipient", "'send it' names no recipient and no final text: ask the recipient and show the text first"))
        elif status == "locked" and "(files:" not in value.lower():
            problems.append((did, "no-files", "say which outputs the decision changes, as (files: doc, doc copy, deck, email)"))
        elif status == "locked" and not (DATE_ISO.search(value) or DATE_TEXT.search(value)):
            problems.append((did, "no-date", "add the date it was locked, for example (2026-12-20)"))
    mode = re.split(r"[\s:;,.]+", fields.get("mode", ("", ""))[1].strip().lower())[0]
    if mode in MODES - {"new"} and not decisions:
        problems.append(("ledger", "empty", "a %s always has decisions from the diff: record them as D1, D2 ..." % mode))
    return problems


def main(argv):
    ap = argparse.ArgumentParser(description="Gate a scope-pack brief before generating documents or slides.")
    ap.add_argument("brief", help="path to the brief markdown file")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    ap.add_argument("--today", help="today's date as YYYY-MM-DD, to catch milestones that have passed")
    args = ap.parse_args(argv)
    today = None
    import datetime
    if not args.today:
        today = datetime.date.today()
        print("note: --today not given, using %s" % today.isoformat(), file=sys.stderr)
    if args.today:
        try:
            today = datetime.date.fromisoformat(args.today)
        except ValueError:
            print("error: --today must be YYYY-MM-DD", file=sys.stderr)
            return 2
    try:
        with open(args.brief, encoding="utf-8") as fh:
            fields, decisions = parse(fh.read())
    except OSError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    problems = check(fields, decisions, today)
    if args.json:
        print(json.dumps({"ready": not problems, "problems": [dict(zip(("field", "state", "fix"), p)) for p in problems]}, indent=2))
    elif problems:
        print("NOT READY: %d field(s) block generation" % len(problems))
        for name, state, fix in problems:
            print("  %-16s %-10s %s" % (name, state, fix))
    else:
        locked = sum(1 for st, _ in decisions.values() if st == "locked")
        print("READY: all %d required fields are known or confirmed; %d decision(s) locked, %d superseded or dropped" % (len(REQUIRED), locked, len(decisions) - locked))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
