#!/usr/bin/env python3
"""Find the skills that fit a request, and check ordered skill pipelines.

Standard library only (Python 3.8+). It reads the SKILL.md files in the skills
folder that contains this script, so it works from the repository and from an
installed copy alike. It does not load skill bodies; the agent reads the full
SKILL.md of any skill it chooses.

Usage:
  find_skill.py "fix a bug and open a pull request"        rank matching skills
  find_skill.py --top 3 "release a new version"            show the best three
  find_skill.py --list                                     list every skill and its trigger text
  find_skill.py --pipeline bugfix-with-failing-test,git-commit-hygiene,pr-review-and-description
                                                           check names and print the ordered plan
  find_skill.py --self-test                                run the built-in checks

Exit codes: 0 ok, 1 a pipeline name is unknown or a self-test failed, 2 usage error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKILLS_DIR = Path(__file__).resolve().parents[2]
SELF = "find-skill"
STOP = {
    "the", "and", "for", "with", "that", "this", "use", "when", "from", "into", "your", "you",
    "any", "are", "not", "but", "its", "their", "they", "them", "can", "will", "has", "have",
    "a", "an", "of", "to", "in", "on", "or", "by", "as", "is", "it", "be", "at", "if", "so",
    "all", "use", "uses", "such", "more", "than", "also", "only", "each", "every", "about",
    # Question words and generic verbs appear in almost every request and in many
    # descriptions, so on their own they say nothing about which skill fits.
    "what", "which", "who", "whom", "whose", "where", "when", "why", "how", "does", "did",
    "do", "done", "doing", "should", "would", "could", "might", "may", "shall", "must",
    "write", "make", "explain", "help", "need", "needs", "want", "wants", "get", "got",
    "let", "lets", "please", "show", "tell", "give", "find", "look", "take", "put", "like",
    "just", "some", "something", "anything", "everything", "one", "next", "new", "good",
    "best", "way", "thing", "things", "work", "works", "working", "here", "there", "our",
    "my", "me", "we", "us", "he", "she", "him", "her", "his", "out", "over", "very", "much",
    "many", "other", "another", "first", "last", "now", "still", "then", "than", "yet",
}
WORD = re.compile(r"[a-z][a-z0-9]+")
# A skill must reach this much evidence before it is listed. One name hit scores 3,
# a shared phrase 2, a description-only term 1, so a single generic word is never
# enough to suggest a skill. Normalised scores stay for display only.
MIN_EVIDENCE = 2


def tokens(text: str) -> set[str]:
    out = set()
    for w in WORD.findall(text.lower()):
        if len(w) < 3 or w in STOP:
            continue
        out.add(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def frontmatter(text: str) -> dict:
    """Return name and description from the YAML frontmatter; folded text is joined."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    data: dict = {}
    key = None
    buf: list[str] = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        m = re.match(r"^([a-zA-Z_-]+):\s*(.*)$", line)
        if m and not line.startswith(" "):
            if key:
                data[key] = " ".join(buf).strip()
            key = m.group(1)
            rest = m.group(2).strip()
            buf = [] if rest in (">", ">-", "|", "|-", "") else [rest]
        elif key and (line.startswith(" ") or line.startswith("\t")):
            buf.append(line.strip())
    if key:
        data[key] = " ".join(buf).strip()
    return data


def load() -> dict[str, dict]:
    skills: dict[str, dict] = {}
    for path in sorted(SKILLS_DIR.glob("*/SKILL.md")):
        folder = path.parent.name
        text = path.read_text(encoding="utf-8")
        meta = frontmatter(text)
        desc = meta.get("description", "")
        skills[folder] = {
            "name": folder,
            "description": desc,
            "declared": meta.get("name", ""),
            "terms_name": tokens(folder.replace("-", " ")),
            "terms_desc": tokens(desc),
        }
    return skills


def term_hits(query_terms: set[str], skill_terms: set[str]) -> set[str]:
    """Query terms that match a skill term exactly, or as a prefix (bug -> bugfix)."""
    hits = set()
    for qt in query_terms:
        for st in skill_terms:
            if qt == st or (len(qt) >= 3 and st.startswith(qt)) or (len(st) >= 4 and qt.startswith(st)):
                hits.add(qt)
                break
    return hits


def phrase_hits(query: str, desc: str) -> list[str]:
    """Adjacent word pairs from the request that also appear, in order, in the description."""
    words = WORD.findall(query.lower())
    desc_l = " ".join(WORD.findall(desc.lower()))
    found = []
    for a, b in zip(words, words[1:]):
        if a in STOP and b in STOP:
            continue
        pair = f"{a} {b}"
        if pair in desc_l:
            found.append(pair)
    return found


def rank(query: str, skills: dict[str, dict], top: int) -> list[dict]:
    q = tokens(query)
    if not q:
        return []
    scored = []
    for s in skills.values():
        if s["name"] == SELF:
            continue
        in_name = term_hits(q, s["terms_name"])
        in_desc = term_hits(q, s["terms_desc"])
        phrases = phrase_hits(query, s["description"])
        if not (in_name or in_desc or phrases):
            continue
        # Name hits count three times, description hits once, a shared phrase twice;
        # the total is normalised by the size of the request so scores compare across queries.
        raw = 3 * len(in_name) + len(in_desc - in_name) + 2 * len(phrases)
        if raw < MIN_EVIDENCE:
            continue
        scored.append({
            "name": s["name"],
            "score": round(raw / (len(q) * 3), 3),
            "matched": sorted(in_name | in_desc) + [f'"{p}"' for p in phrases],
        })
    scored.sort(key=lambda r: (-r["score"], r["name"]))
    return scored[:top]


def check_pipeline(names: list[str], skills: dict[str, dict]) -> tuple[list[str], list[str]]:
    unknown = [n for n in names if n not in skills]
    problems = []
    if len(names) != len(set(names)):
        problems.append("a skill appears more than once in the pipeline")
    if len(names) > 6:
        problems.append("more than six stages; split it or justify each stage")
    if SELF in names:
        problems.append("find-skill is the router; do not put it in its own pipeline")
    return unknown, problems


def cmd_list(skills: dict[str, dict]) -> None:
    for name in sorted(skills):
        print(f"{name}: {skills[name]['description'][:140]}")


def cmd_rank(query: str, skills: dict[str, dict], top: int, as_json: bool) -> int:
    results = rank(query, skills, top)
    if as_json:
        print(json.dumps({"query": query, "matches": results}, indent=2))
        return 0
    if not results:
        print("No skill shares terms with that request. Read the catalogue by hand, or do the work without a skill.")
        return 0
    for i, r in enumerate(results, 1):
        print(f"{i}. {r['name']}  (score {r['score']}; matched: {', '.join(r['matched'])})")
        print(f"   {skills[r['name']]['description'][:200]}")
    print("A shortlist, not a decision: read the full SKILL.md of the one you choose.")
    return 0


def cmd_pipeline(spec: str, skills: dict[str, dict]) -> int:
    names = [n.strip() for n in spec.split(",") if n.strip()]
    if not names:
        print("pipeline is empty", file=sys.stderr)
        return 2
    unknown, problems = check_pipeline(names, skills)
    if unknown:
        print("unknown skill(s): " + ", ".join(unknown), file=sys.stderr)
        return 1
    if problems:
        for p in problems:
            print("problem: " + p, file=sys.stderr)
        return 1
    for i, n in enumerate(names, 1):
        print(f"{i}. {n}: {skills[n]['description'][:160]}")
    print("Each stage: read its SKILL.md when the stage starts, stop when its gate fails, and confirm before any outward action.")
    return 0


def self_test() -> int:
    skills = load()
    failures = []

    def expect(label: bool, what: str) -> None:
        if not label:
            failures.append(what)

    expect(SELF in skills, "find-skill is not in the skills folder")
    expect(len(skills) >= 20, f"expected at least 20 skills, found {len(skills)}")
    top = rank("fix this bug with a failing test", skills, 3)
    expect(bool(top) and top[0]["name"] == "bugfix-with-failing-test", f"bug query ranked {top[:1]}")
    top = rank("write a handoff for a fresh session", skills, 3)
    expect(bool(top) and top[0]["name"] == "handoff", f"handoff query ranked {top[:1]}")
    expect(rank("", skills, 3) == [], "empty query should match nothing")
    # Near misses: generic words alone must not suggest a skill (the "no skill fits" branch).
    for query in ("what is the weather in Sydney tomorrow", "write a poem about autumn",
                  "explain how this function works", "what should I do next"):
        expect(rank(query, skills, 3) == [], f"near miss matched a skill: {query!r} -> {[r['name'] for r in rank(query, skills, 3)]}")
    top = rank("release a new version and write the changelog", skills, 3)
    expect(bool(top) and top[0]["name"] == "release-and-changelog", f"release query ranked {top[:1]}")
    unknown, _ = check_pipeline(["bugfix-with-failing-test", "no-such-skill"], skills)
    expect(unknown == ["no-such-skill"], "unknown pipeline name not reported")
    _, problems = check_pipeline(["handoff", "handoff"], skills)
    expect(any("more than once" in p for p in problems), "duplicate stage not reported")
    expect(frontmatter("---\nname: x\ndescription: >-\n  one\n  two\n---\n").get("description") == "one two",
           "folded description not joined")
    if failures:
        for f in failures:
            print("FAIL: " + f, file=sys.stderr)
        return 1
    print(f"self-test passed: {len(skills)} skills, ranking and pipeline checks ok")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Find skills for a request and check skill pipelines.")
    ap.add_argument("query", nargs="?", help="the request, in plain words")
    ap.add_argument("--top", type=int, default=5, help="how many matches to show (default 5)")
    ap.add_argument("--json", action="store_true", help="print matches as JSON")
    ap.add_argument("--list", action="store_true", help="list every skill")
    ap.add_argument("--pipeline", help="comma-separated skill names in order")
    ap.add_argument("--self-test", action="store_true", help="run the built-in checks")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    skills = load()
    if not skills:
        print("no skills found next to this script", file=sys.stderr)
        return 2
    if args.list:
        cmd_list(skills)
        return 0
    if args.pipeline:
        return cmd_pipeline(args.pipeline, skills)
    if args.query:
        return cmd_rank(args.query, skills, max(1, args.top), args.json)
    ap.print_usage(sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
