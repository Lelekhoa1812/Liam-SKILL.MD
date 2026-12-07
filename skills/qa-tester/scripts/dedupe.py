#!/usr/bin/env python3
"""Merge duplicate candidate findings in a qa-tester run folder.

Reads <run-dir>/findings/*.json, groups records by dedupe_key (falling back to
a computed key "area|angle|normalised title" when the key is missing) and
writes <run-dir>/triage.json. Input files are never modified or deleted.

Each group becomes one merged record: the highest-severity record is kept as
the base, `sources`, `evidence` and `references` are unioned, `merged_from`
lists every original id (nothing is dropped), and `merged_severities` records
what each original claimed. A merged record is simulated only if every
original was simulated, and needs human_review if any original did.

Normalisation for computed keys: lowercase, strip digits-only tokens and hex
ids (8+ hex characters containing a digit, 0x values, UUIDs), collapse
whitespace. Merging by key can join two distinct bugs, so the triager must
confirm that merged records share the failing assertion and the verifier must
replay the surviving record. The key scheme is a recommended default.

Exit codes: 0 ok, 2 bad input (no findings folder, unreadable JSON).
"""
import argparse
import json
import os
import re
import sys
import tempfile

SEV_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
PRI_RANK = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}

_UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b")
_HEX0X = re.compile(r"\b0x[0-9a-f]+\b")
_HEXID = re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{8,}\b")
_DIGITS = re.compile(r"\b\d+\b")


def normalise(text):
    t = str(text).lower()
    for rx in (_UUID, _HEX0X, _HEXID, _DIGITS):
        t = rx.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip(" .,;:!?-_")


def key_for(rec):
    k = rec.get("dedupe_key")
    if isinstance(k, str) and k.strip():
        return re.sub(r"\s+", " ", k.strip().lower()), False
    return "%s|%s|%s" % (normalise(rec.get("area", "")), str(rec.get("angle", "")).lower(),
                         normalise(rec.get("title", ""))), True


def _sort_key(rec):
    rep = rec.get("reproductions") if isinstance(rec.get("reproductions"), dict) else {}
    return (SEV_RANK.get(rec.get("severity"), 9), -int(rep.get("reproduced", 0) or 0), str(rec.get("id", "")))


def _union(recs, getter):
    out = set()
    for r in recs:
        v = getter(r)
        if isinstance(v, list):
            out.update(x for x in v if isinstance(x, str))
    return sorted(out)


def merge_group(key, recs):
    recs = sorted(recs, key=_sort_key)
    base = json.loads(json.dumps(recs[0]))  # deep copy
    ids = sorted(str(r.get("id", "?")) for r in recs)
    base["dedupe_key"] = key
    base["sources"] = _union(recs, lambda r: r.get("sources"))
    base["evidence"] = _union(recs, lambda r: r.get("evidence"))
    refs = base.get("references") if isinstance(base.get("references"), dict) else {}
    refs["cwe"] = _union(recs, lambda r: (r.get("references") or {}).get("cwe") if isinstance(r.get("references"), dict) else None)
    refs["wstg"] = _union(recs, lambda r: (r.get("references") or {}).get("wstg") if isinstance(r.get("references"), dict) else None)
    refs.setdefault("cvss_vector", None)
    base["references"] = refs
    base["priority"] = min((r.get("priority") for r in recs if r.get("priority") in PRI_RANK),
                           key=lambda p: PRI_RANK[p], default=base.get("priority"))
    base["simulated"] = all(r.get("simulated") is True for r in recs)
    if any(r.get("human_review") is True for r in recs):
        base["human_review"] = True
    base["merged_from"] = ids
    base["merged_severities"] = {str(r.get("id", "?")): r.get("severity") for r in sorted(recs, key=lambda r: str(r.get("id", "")))}
    return base


def load_findings(run_dir):
    fdir = os.path.join(run_dir, "findings")
    if not os.path.isdir(fdir):
        raise ValueError("no findings/ folder in %s" % run_dir)
    recs = []
    for name in sorted(os.listdir(fdir)):
        if not name.endswith(".json"):
            continue
        try:
            with open(os.path.join(fdir, name), encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            raise ValueError("cannot read findings/%s: %s" % (name, exc))
        for rec in (data if isinstance(data, list) else [data]):
            if not isinstance(rec, dict):
                raise ValueError("findings/%s: record is not a JSON object" % name)
            recs.append(rec)
    return recs


def dedupe(run_dir):
    recs = load_findings(run_dir)
    groups = {}
    computed = set()
    for r in recs:
        k, was_computed = key_for(r)
        groups.setdefault(k, []).append(r)
        if was_computed:
            computed.add(k)
    merged = [merge_group(k, groups[k]) for k in sorted(groups)]
    merged.sort(key=lambda r: (SEV_RANK.get(r.get("severity"), 9), str(r.get("id", ""))))
    seen = {}
    for r in recs:
        seen[str(r.get("id"))] = seen.get(str(r.get("id")), 0) + 1
    dup_ids = sorted(i for i, n in seen.items() if n > 1)
    triage = {
        "generated_by": "dedupe.py",
        "input_count": len(recs),
        "group_count": len(groups),
        "duplicates_merged": len(recs) - len(groups),
        "computed_keys": sorted(computed),
        "duplicate_ids_across_files": dup_ids,
        "groups": [{"key": k, "ids": sorted(str(r.get("id", "?")) for r in groups[k])} for k in sorted(groups)],
        "records": merged,
    }
    with open(os.path.join(run_dir, "triage.json"), "w", encoding="utf-8") as fh:
        json.dump(triage, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    return triage


def self_test():
    ok = True

    def expect(c, m):
        nonlocal ok
        if not c:
            ok = False
            print("SELF-TEST FAIL: " + m)

    expect(normalise("Order 1234 failed 0xDEADBEEF id 9f8e7d6c5b4a") == "order failed id", "normalise: %r" % normalise("Order 1234 failed 0xDEADBEEF id 9f8e7d6c5b4a"))
    expect(normalise("  Cart   Total  ") == "cart total", "whitespace")
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "findings"))

        def w(i, **kw):
            rec = {"id": i, "title": "T", "area": "checkout", "angle": "functional", "severity": "low",
                   "priority": "P3", "sources": ["s-" + i], "evidence": [], "simulated": False,
                   "references": {"cwe": [], "wstg": [], "cvss_vector": None}, "dedupe_key": "k1"}
            rec.update(kw)
            with open(os.path.join(td, "findings", i + ".json"), "w") as fh:
                json.dump(rec, fh)

        w("F-001", severity="low", simulated=True, evidence=["evidence/F-001/a.txt"])
        w("F-002", severity="high", priority="P1", evidence=["evidence/F-002/b.txt"], human_review=True)
        w("F-003", title="Search returns 500 for query 77", dedupe_key="")
        w("F-004", title="Search returns 500 for query 912", dedupe_key="")
        before = sorted(os.listdir(os.path.join(td, "findings")))
        t = dedupe(td)
        expect(t["input_count"] == 4 and t["group_count"] == 2, "counts %s/%s" % (t["input_count"], t["group_count"]))
        rec = [r for r in t["records"] if r["dedupe_key"] == "k1"][0]
        expect(rec["id"] == "F-002" and rec["severity"] == "high", "highest severity not kept")
        expect(rec["merged_from"] == ["F-001", "F-002"], "merged_from %s" % rec["merged_from"])
        expect(rec["sources"] == ["s-F-001", "s-F-002"], "sources union")
        expect(rec["simulated"] is False and rec["priority"] == "P1", "simulated or priority merge")
        expect(len(rec["evidence"]) == 2, "evidence union")
        expect(len([r for r in t["records"] if r["merged_from"] == ["F-003", "F-004"]]) == 1, "computed key merge")
        expect(before == sorted(os.listdir(os.path.join(td, "findings"))), "input files changed")
        expect(os.path.isfile(os.path.join(td, "triage.json")), "triage.json missing")
        t2 = json.dumps(dedupe(td), sort_keys=True)
        expect(t2 == json.dumps(t, sort_keys=True), "not deterministic")
    try:
        dedupe(tempfile.gettempdir() + os.sep + "qa-no-such-run-dir")
        expect(False, "missing run dir should raise")
    except ValueError:
        pass
    print("self-test %s" % ("ok" if ok else "FAILED"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", nargs="?", help="run folder containing findings/")
    ap.add_argument("--self-test", action="store_true", help="run built-in tests and exit")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.run_dir:
        ap.error("run_dir is required")
    try:
        t = dedupe(a.run_dir)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    print("read %d finding(s); %d group(s); %d duplicate(s) merged; wrote triage.json" %
          (t["input_count"], t["group_count"], t["duplicates_merged"]))
    if t["computed_keys"]:
        print("computed key used for %d group(s) because dedupe_key was missing" % len(t["computed_keys"]))
    if t["duplicate_ids_across_files"]:
        print("warning: id reused across files: %s" % ", ".join(t["duplicate_ids_across_files"]))
    for g in t["groups"]:
        if len(g["ids"]) > 1:
            print("  merged %s  (key: %s)" % (", ".join(g["ids"]), g["key"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
