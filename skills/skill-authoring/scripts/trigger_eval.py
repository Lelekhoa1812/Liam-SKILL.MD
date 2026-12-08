#!/usr/bin/env python3
"""Offline PROXY for skill trigger accuracy: word overlap between queries and a skill's description.

This is a proxy, not a test. The script does not run any agent and cannot see how an agent
chooses a skill. It counts the content words (after light stemming and stop-word removal) that
each query shares with the skill's description (ignoring a "Not for ..." clause, which names a
neighbour's job), predicts "trigger" when the count reaches
--min-hits, and compares the prediction with the label. Use it to catch obvious gaps, such as a
should-trigger query that shares no vocabulary with the description, and to compare wording
changes cheaply. The true test is to run each query through an agent that has the skill
installed, three times each, and count how often the agent loads SKILL.md (see references/evaluation.md).

Queries file (JSON), both lists required and non-empty:
    {"should_trigger": ["...", "..."], "should_not": ["...", "..."]}

Standard library only (Python 3.8+). Reads files, writes nothing, no network.

Exit codes: 0 every query matched its label, 1 at least one query did not, 2 usage or input error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skill_lint import read_frontmatter  # noqa: E402  (sibling script in the same folder)

PROXY_NOTICE = (
    "PROXY: keyword overlap only. No agent was run. A real trigger test runs each query "
    "through an agent with the skill installed, several times."
)
STOPWORDS = set(
    """a about above after again all also am an and any are as at be because been before being
    below between both but by can could did do does doing done down during each few for from further
    get got had has have having he her here hers him his how i if in into is it its itself just let
    lets like me more most my no nor not now of off on once only or other our ours out over own
    please same she should so some such than that the their them then there these they this those
    through to too under until up us very want wants was we were what when where which while who
    whom why will with would you your yours need needs make makes help
    use when skill skills""".split()
)
# "use when" is the cue every good description carries, and "skill(s)" is in every
# description and every query about skills, so neither can tell one skill from another.


def stem(word: str) -> str:
    """Crude suffix stripping so that invoice, invoices and invoiced share one term."""
    for suffix in ("ing", "ed", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            if suffix == "s" and word.endswith("ss"):
                break
            word = word[: -len(suffix)]
            break
    if word.endswith("e") and len(word) >= 5:
        word = word[:-1]
    return word


def terms(text: str) -> Set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {stem(w) for w in words if len(w) > 1 and w not in STOPWORDS}


NEIGHBOUR_CLAUSE_RE = re.compile(r"\bNot (?:for|when|if)\b.*$", re.IGNORECASE | re.DOTALL)


def positive_scope(description: str) -> str:
    """Drop the "Not for ..." clause: it names a neighbouring skill's job, not this one's."""
    return NEIGHBOUR_CLAUSE_RE.sub("", description)


def load_description(skill_dir: Path) -> str:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        raise ValueError(f"no SKILL.md in {skill_dir}")
    fields, _ = read_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
    if not fields or not fields.get("description"):
        raise ValueError(f"{skill_md} has no frontmatter description")
    return fields["description"]


def load_queries(path: Path) -> Dict[str, List[str]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"cannot read queries file {path}: {exc}")
    if not isinstance(data, dict):
        raise ValueError("queries file must be a JSON object with should_trigger and should_not")
    result: Dict[str, List[str]] = {}
    for key in ("should_trigger", "should_not"):
        values = data.get(key)
        if not isinstance(values, list) or not values:
            raise ValueError(f"'{key}' must be a non-empty list of strings")
        if not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError(f"every item in '{key}' must be a non-empty string")
        result[key] = values
    return result


def evaluate(description: str, queries: Dict[str, List[str]], min_hits: int) -> List[dict]:
    desc_terms = terms(positive_scope(description))
    rows = []
    for label, expected in (("should_trigger", True), ("should_not", False)):
        for query in queries[label]:
            q_terms = terms(query)
            hits = sorted(q_terms & desc_terms)
            predicted = len(hits) >= min_hits
            rows.append({
                "label": label,
                "query": query,
                "hits": len(hits),
                "shared_terms": hits,
                "predicted_trigger": predicted,
                "passed": predicted == expected,
            })
    return rows


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=PROXY_NOTICE + " Compares each query with a skill description by shared content words.",
        epilog="Example: python3 trigger_eval.py path/to/my-skill trigger-queries.json --min-hits 2",
    )
    parser.add_argument("skill_dir", metavar="SKILL_DIR", help="skill folder containing SKILL.md")
    parser.add_argument("queries", metavar="QUERIES_JSON", help="JSON file with should_trigger and should_not lists")
    parser.add_argument("--min-hits", type=int, default=2,
                        help="shared content words needed to predict a trigger (default: 2)")
    parser.add_argument("--json", action="store_true", help="print the rows as JSON instead of a table")
    args = parser.parse_args(argv)

    if args.min_hits < 1:
        print("error: --min-hits must be at least 1", file=sys.stderr)
        return 2
    try:
        description = load_description(Path(args.skill_dir))
        queries = load_queries(Path(args.queries))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    rows = evaluate(description, queries, args.min_hits)
    all_passed = all(r["passed"] for r in rows)

    if args.json:
        print(json.dumps({"notice": PROXY_NOTICE, "min_hits": args.min_hits, "rows": rows,
                          "all_passed": all_passed}, indent=2))
    else:
        print(PROXY_NOTICE)
        print(f"description content terms (excluding any 'Not for' clause): "
              f"{len(terms(positive_scope(description)))}; min shared terms: {args.min_hits}")
        print(f"{'label':<15} {'hits':>4}  {'verdict':<7} query")
        for r in rows:
            verdict = "PASS" if r["passed"] else "FAIL"
            print(f"{r['label']:<15} {r['hits']:>4}  {verdict:<7} {r['query']}")
        total = len(rows)
        passed = sum(1 for r in rows if r["passed"])
        print(f"agreement: {passed}/{total} ({100 * passed // total}%)")
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
