#!/usr/bin/env python3
"""Build report.md for a qa-tester run folder.

Inputs in <run-dir>: verified/*.json (verifier output), plan.md, auth.md, and
optionally triage.json or findings/*.json (for the unverified appendix).
Output: <run-dir>/report.md, laid out from assets/report-template.md (an
embedded copy of the same layout is used if that file is not found).

Rules the report follows (recommended defaults, not a standard):
  * Only records with status "verified" that pass the gate (attempts >= 3,
    reproduced 1..attempts, evidence, oracle, human_review for security or
    high or critical, not simulated) are reported as findings. Anything else,
    and every candidate with no verified record, goes to Appendix A and is
    never counted toward severity or the recommendation.
  * Release recommendation, computed from verified findings only:
      do not ship          any verified critical or high finding
      ship with conditions any verified medium finding, or no blockers but
                           missing "## Not tested" section or checks
                           designed but not executed
      ship                 only verified low or info findings (or none) and
                           complete coverage information
    The text states its limits: absence of findings is not absence of
    defects, and a person decides.
  * "Not tested" comes from a "## Not tested" heading in plan.md; the report
    flags it when the heading is missing.
  * If plan.md has lines such as "designed: 40", "executed: 36", "passed: 33"
    the report states them; otherwise it claims no pass rate.
  * plan.md may hold a markdown table (header cells Area and Risk) used for
    the coverage map; areas that appear only in findings are added.

Exit codes: 0 report written, 2 bad input (run folder or verified/ missing,
unreadable JSON).
"""
import argparse
import json
import os
import re
import sys
import tempfile

SEV_ORDER = ["critical", "high", "medium", "low", "info"]
SEV_RANK = {s: i for i, s in enumerate(SEV_ORDER)}

DEFAULT_TEMPLATE = """# QA report: {{run_name}}

## Release recommendation

{{recommendation}}

## Executive summary

{{executive_summary}}

## Scope and authorisation

{{scope_and_authorisation}}

## Coverage map versus risk

{{coverage_map}}

## Verified findings

{{findings_table}}

### Finding detail

{{findings_detail}}

## Not tested, and why

{{not_tested}}

## Residual risk

{{residual_risk}}

## Appendix A: unverified candidates

These candidates did not pass the verification gate. They are listed so nothing is lost. They never count toward severity, the findings table or the release recommendation.

{{unverified}}

## Appendix B: run metadata

{{metadata}}
"""


# ---------- loading ----------
def read_json_dir(path):
    out = []
    if not os.path.isdir(path):
        return out
    for name in sorted(os.listdir(path)):
        if name.endswith(".json"):
            try:
                with open(os.path.join(path, name), encoding="utf-8") as fh:
                    data = json.load(fh)
            except (OSError, ValueError) as exc:
                raise ValueError("cannot read %s/%s: %s" % (os.path.basename(path), name, exc))
            out.extend(r for r in (data if isinstance(data, list) else [data]) if isinstance(r, dict))
    return out


def read_text(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


def sections(md):
    """Map lower-cased '## ' heading -> body text."""
    out, cur, buf = {}, None, []
    for line in (md or "").splitlines():
        m = re.match(r"^##\s+(.*?)\s*#*\s*$", line)
        if m and not line.startswith("###"):
            if cur is not None:
                out[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1).strip().lower(), []
        elif cur is not None:
            buf.append(line)
    if cur is not None:
        out[cur] = "\n".join(buf).strip()
    return out


def parse_tables(md):
    """Yield (header_cells_lower, rows) for each markdown table."""
    lines = (md or "").splitlines()
    i = 0
    while i < len(lines) - 1:
        if lines[i].lstrip().startswith("|") and re.match(r"^\s*\|?\s*:?-{2,}", lines[i + 1]):
            header = [c.strip().lower() for c in lines[i].strip().strip("|").split("|")]
            rows, j = [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            yield header, rows
            i = j
        else:
            i += 1


def cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ").strip()


# ---------- gate ----------
def evidence_problems(rec, run_dir):
    out = []
    # realpath, not normpath: normpath("." ) made every path look like it left the folder when the
    # run folder was given as ".", and it let an evidence symlink point outside the run folder.
    root = os.path.realpath(run_dir)
    for e in rec.get("evidence") or []:
        n = str(e).replace("\\", "/")
        full = os.path.realpath(os.path.join(root, n))
        if n.startswith(("/", "~")) or ".." in n.split("/") or not full.startswith(root + os.sep):
            out.append("unsafe evidence path %s" % e)
        elif not os.path.exists(full):
            out.append("evidence file missing: %s" % e)
    return out


def gate_problems(rec, run_dir=None):
    """Reasons a record claiming status verified fails the gate (empty list = passes)."""
    p = []
    rep = rec.get("reproductions") if isinstance(rec.get("reproductions"), dict) else {}
    a, r = rep.get("attempts"), rep.get("reproduced")
    if not isinstance(a, int) or not isinstance(r, int) or a < 3:
        p.append("fewer than 3 reproduction attempts")
    elif not (1 <= r <= a):
        p.append("reproduced count out of range")
    if not rec.get("evidence"):
        p.append("no evidence")
    if not str(rec.get("oracle", "")).strip():
        p.append("no oracle")
    if rec.get("simulated") is True:
        p.append("simulated finding")
    if (rec.get("angle") == "security" or rec.get("severity") in ("high", "critical")) and rec.get("human_review") is not True:
        p.append("no human review")
    if run_dir:
        p.extend(evidence_problems(rec, run_dir))
    return p


def split_records(verified_recs, candidate_recs, run_dir=None):
    """Return (verified_ok, unverified list of (rec, reason))."""
    ok, unv, covered = [], [], set()
    for r in sorted(verified_recs, key=lambda x: str(x.get("id", ""))):
        covered.add(str(r.get("id")))
        covered.update(str(x) for x in (r.get("merged_from") or []))
        if r.get("status") == "verified":
            probs = gate_problems(r, run_dir)
            if probs:
                unv.append((r, "claimed verified but failed the gate: " + ", ".join(probs)))
            else:
                ok.append(r)
        else:
            unv.append((r, "verifier result: %s" % r.get("status", "unknown")))
    for r in sorted(candidate_recs, key=lambda x: str(x.get("id", ""))):
        ids = [str(r.get("id"))] + [str(x) for x in (r.get("merged_from") or [])]
        if not any(i in covered for i in ids):
            unv.append((r, "not verified (no verifier record)"))
    ok.sort(key=lambda r: (SEV_RANK.get(r.get("severity"), 9), str(r.get("id", ""))))
    return ok, unv


# ---------- plan and auth parsing ----------
def parse_counts(plan):
    got = {}
    for m in re.finditer(r"(?im)^\s*(?:[-*+]\s*)?(?:\*\*)?(?:checks?\s+)?(designed|executed|passed)(?:\*\*)?\s*[:=]\s*(\d+)", plan or ""):
        got[m.group(1).lower()] = int(m.group(2))
    return got if len(got) == 3 else None


def parse_auth(auth):
    keys = {"target": "targets", "targets": "targets", "environment": "environment", "window": "window",
            "max_rps": "max_rps", "max_vus": "max_vus", "max_duration_s": "max_duration_s",
            "kill_switch": "kill switch", "stop_conditions": "stop conditions", "scope": "scope"}
    found = {}
    for line in (auth or "").splitlines():
        m = re.match(r"^\s*(?:[-*+]\s*)?(?:\*\*)?([A-Za-z][A-Za-z _-]*?)(?:\*\*)?\s*[:=]\s*(?:\*\*)?(.+?)\s*$", line)
        if not m:
            cells = [c.strip() for c in line.strip().strip("|").split("|")] if line.lstrip().startswith("|") else []
            if len(cells) >= 2:
                name, val = cells[0], cells[1]
            else:
                continue
        else:
            name, val = m.group(1), m.group(2)
        k = re.sub(r"[\s-]+", "_", name.strip().strip("*").lower())
        if k in keys and val and not re.match(r"^(<.*>|tbd|n/?a|none|-+)$", val.strip(), re.I) and keys[k] not in found:
            found[keys[k]] = val.strip().strip("*")
    return found


def coverage_rows(plan, ok, unv):
    risk = {}
    for header, rows in parse_tables(plan):
        if "area" in header and any("risk" in h for h in header):
            ai = header.index("area")
            ri = [i for i, h in enumerate(header) if "risk" in h][0]
            for row in rows:
                if len(row) > max(ai, ri) and row[ai]:
                    risk[row[ai]] = row[ri]
    areas = set(risk) | {str(r.get("area", "?")) for r in ok} | {str(r.get("area", "?")) for r, _ in unv}
    out = []
    for a in sorted(areas, key=lambda x: x.lower()):
        v = [r for r in ok if str(r.get("area", "?")) == a]
        u = [r for r, _ in unv if str(r.get("area", "?")) == a]
        top = min((r.get("severity") for r in v), key=lambda s: SEV_RANK.get(s, 9), default="none")
        out.append((a, risk.get(a, "not stated in plan.md"), len(v), len(u), top))
    return out, bool(risk)


# ---------- recommendation ----------
def recommend(ok, has_not_tested, counts):
    sev = {s: sum(1 for r in ok if r.get("severity") == s) for s in SEV_ORDER}
    reasons = []
    incomplete = []
    if not has_not_tested:
        incomplete.append('plan.md has no "## Not tested" section')
    if counts and counts["executed"] < counts["designed"]:
        incomplete.append("%d of %d designed checks were not executed" % (counts["designed"] - counts["executed"], counts["designed"]))
    if sev["critical"] or sev["high"]:
        rec = "do not ship"
        reasons.append("%d verified critical and %d verified high finding(s)" % (sev["critical"], sev["high"]))
    elif sev["medium"]:
        rec = "ship with conditions"
        reasons.append("%d verified medium finding(s) must be fixed or explicitly accepted" % sev["medium"])
    elif incomplete:
        rec = "ship with conditions"
        reasons.append("no verified blockers, but coverage information is incomplete: " + "; ".join(incomplete))
    else:
        rec = "ship"
        reasons.append("no verified finding above low severity (%d low, %d info)" % (sev["low"], sev["info"]))
    return rec, reasons, incomplete


# ---------- rendering ----------
def render(run_dir, template):
    verified = read_json_dir(os.path.join(run_dir, "verified"))
    cand = []
    tri = read_text(os.path.join(run_dir, "triage.json"))
    if tri:
        try:
            cand = [r for r in json.loads(tri).get("records", []) if isinstance(r, dict)]
        except ValueError:
            raise ValueError("cannot read triage.json")
    else:
        cand = read_json_dir(os.path.join(run_dir, "findings"))
    plan = read_text(os.path.join(run_dir, "plan.md"))
    auth = read_text(os.path.join(run_dir, "auth.md"))
    ok, unv = split_records(verified, cand, run_dir)
    secs = sections(plan)
    nt_key = next((k for k in secs if k.startswith("not tested")), None)
    counts = parse_counts(plan)
    rec, reasons, incomplete = recommend(ok, nt_key is not None, counts)

    # recommendation text
    n_unv = len(unv)
    rec_txt = ("**%s**\n\nBasis: %s.\n\nLimits: this is a recommended default rule applied to verified findings only "
               "(%d finding(s) passed the verification gate; %d unverified candidate(s) are excluded and never counted). "
               "It reflects only what was tested in this run, on the stated build and environment. "
               "No findings does not mean no defects. A person must make the release decision."
               % (rec.upper(), "; ".join(reasons), len(ok), n_unv))

    # executive summary
    sev_counts = ", ".join("%d %s" % (sum(1 for r in ok if r.get("severity") == s), s) for s in SEV_ORDER)
    lines = ["- Release recommendation: %s." % rec,
             "- Verified findings: %d (%s)." % (len(ok), sev_counts)]
    top = ok[:5]
    if top:
        lines.append("- Findings that drive the recommendation:")
        for r in top:
            rp = r.get("reproductions", {})
            lines.append("  - %s (%s): %s, reproduced %s of %s." % (r.get("id"), r.get("severity"), r.get("title"), rp.get("reproduced"), rp.get("attempts")))
    lines.append("- Unverified candidates: %d (Appendix A, not counted)." % n_unv)
    if counts:
        lines.append("- Checks: %d designed, %d executed, %d passed; %d designed but not executed." %
                     (counts["designed"], counts["executed"], counts["passed"], max(0, counts["designed"] - counts["executed"])))
    else:
        lines.append("- Checks: designed, executed and passed counts were not provided in plan.md, so no pass rate is claimed.")
    if nt_key is None:
        lines.append('- WARNING: plan.md has no "## Not tested" section, so the not-tested list below is missing.')
    exec_txt = "\n".join(lines)

    # scope and authorisation
    if auth is None:
        scope = "No auth.md in the run folder. Treat the run as having no written authorisation for disruptive or production load testing."
    else:
        info = parse_auth(auth)
        scope_lines = ["Authorisation record found (auth.md). Fields read from it:"]
        for k in ("targets", "environment", "window", "max_rps", "max_vus", "max_duration_s", "kill switch", "stop conditions", "scope"):
            scope_lines.append("- %s: %s" % (k, info[k] if k in info else "not stated in a machine-readable line"))
        scope_lines.append("- contacts: not reproduced in this report (see auth.md)")
        scope = "\n".join(scope_lines)

    # coverage map
    crow, had_risk = coverage_rows(plan, ok, unv)
    cm = ["| Area | Risk (from plan.md) | Verified findings | Unverified candidates | Highest verified severity |",
          "|---|---|---|---|---|"]
    for a, rk, v, u, t in crow:
        cm.append("| %s | %s | %d | %d | %s |" % (cell(a), cell(rk), v, u, t))
    if not crow:
        cm.append("| (no areas recorded) | | 0 | 0 | none |")
    cov_txt = "\n".join(cm)
    if not had_risk:
        cov_txt += "\n\nNo risk register table (columns Area and Risk) was found in plan.md, so risk levels are not shown. Add one so coverage can be compared with risk."
    cov_txt += "\n\nThis table shows where findings were reported, not how much of each area was exercised. Coverage claims need a named coverage item from plan.md."

    # findings table and detail
    if ok:
        ft = ["| ID | Severity | Priority | Area | Angle | Title | Reproduced (n of m) | Human review |", "|---|---|---|---|---|---|---|---|"]
        for r in ok:
            rp = r.get("reproductions", {})
            ft.append("| %s | %s | %s | %s | %s | %s | %s of %s | %s |" % (
                cell(r.get("id")), r.get("severity"), r.get("priority"), cell(r.get("area")), r.get("angle"),
                cell(r.get("title")), rp.get("reproduced"), rp.get("attempts"), "yes" if r.get("human_review") is True else "no"))
        table = "\n".join(ft)
    else:
        table = "No finding passed the verification gate in this run."
    det = []
    for r in ok:
        rp = r.get("reproductions", {})
        env = r.get("environment", {})
        refs = r.get("references") if isinstance(r.get("references"), dict) else {}
        det.append("#### %s: %s" % (r.get("id"), r.get("title")))
        det.append("")
        det.append("- Severity and priority: %s, %s. Safety class: %s." % (r.get("severity"), r.get("priority"), r.get("safety_class")))
        det.append("- Reproduced %s of %s attempts." % (rp.get("reproduced"), rp.get("attempts")))
        det.append("- Environment: target %s, build %s, client %s." % (env.get("target", "?"), env.get("build", "?"), env.get("client", "?")))
        det.append("- Oracle: %s" % r.get("oracle"))
        det.append("- Steps:")
        for i, s in enumerate(r.get("steps") or [], 1):
            det.append("  %d. %s" % (i, s))
        det.append("- Expected: %s" % r.get("expected"))
        det.append("- Actual: %s" % r.get("actual"))
        det.append("- Evidence: %s" % (", ".join("`%s`" % e for e in r.get("evidence", [])) or "none"))
        if refs.get("cwe") or refs.get("wstg") or refs.get("cvss_vector"):
            det.append("- References: CWE %s; WSTG %s; CVSS %s" % (", ".join(refs.get("cwe") or []) or "n/a", ", ".join(refs.get("wstg") or []) or "n/a", refs.get("cvss_vector") or "n/a"))
        if r.get("merged_from") and len(r["merged_from"]) > 1:
            det.append("- Merged from: %s; sources: %s" % (", ".join(r["merged_from"]), ", ".join(r.get("sources", []))))
        if str(r.get("notes", "")).strip():
            det.append("- Notes: %s" % r["notes"])
        det.append("")
    detail = "\n".join(det).rstrip() or "No verified findings."

    # not tested
    if nt_key is None:
        not_tested = ('**MISSING:** plan.md has no `## Not tested` section. Add one that lists every area, angle or check that was not run and the reason '
                      '(environment, access, time, out of scope). Until then, assume anything not listed in the coverage map was not tested.')
    else:
        not_tested = secs[nt_key] or "The `## Not tested` heading exists in plan.md but is empty. Confirm that nothing was left untested."

    # residual risk
    res = ["- Verified findings above are the only confirmed defects. Everything in Appendix A (%d) is unconfirmed and may still be real." % n_unv,
           "- Areas and checks in the Not tested section carry unknown risk.",
           "- Passing checks show the checked behaviour worked in this environment on this build; they do not show the absence of other defects."]
    if incomplete:
        res.append("- Incomplete coverage information: " + "; ".join(incomplete) + ".")
    hi_unv = [str(r.get("id")) for r, _ in unv if r.get("severity") in ("critical", "high") or r.get("angle") == "security"]
    if hi_unv:
        res.append("- Unverified candidates with high, critical or security potential (not counted, review before release): " + ", ".join(sorted(hi_unv)) + ".")
    res.append("- Owners and acceptance: record who accepts each residual risk in plan.md or the release ticket.")
    residual = "\n".join(res)

    # unverified appendix
    if unv:
        ul = ["| ID | Severity (claimed) | Area | Title | Why unverified |", "|---|---|---|---|---|"]
        for r, why in unv:
            ul.append("| %s | %s | %s | %s | %s |" % (cell(r.get("id")), r.get("severity", "?"), cell(r.get("area", "?")), cell(r.get("title", "")), cell(why)))
        unv_txt = "\n".join(ul)
    else:
        unv_txt = "None."

    # metadata
    envs = sorted({"%s / %s / %s" % (r.get("environment", {}).get("target", "?"), r.get("environment", {}).get("build", "?"), r.get("environment", {}).get("client", "?"))
                   for r in ok + [x for x, _ in unv] if isinstance(r.get("environment"), dict)})
    meta = ["- Run folder: %s" % os.path.basename(os.path.normpath(run_dir)),
            "- Environments seen in findings (target / build / client): %s" % ("; ".join(envs) or "none recorded"),
            "- Records read: %d verifier record(s), %d candidate record(s)." % (len(verified), len(cand)),
            "- Generated by build_report.py from verified/*.json, plan.md and auth.md. Tool versions and skill version: record them in plan.md."]

    values = {"run_name": os.path.basename(os.path.normpath(run_dir)), "recommendation": rec_txt,
              "executive_summary": exec_txt, "scope_and_authorisation": scope, "coverage_map": cov_txt,
              "findings_table": table, "findings_detail": detail, "not_tested": not_tested,
              "residual_risk": residual, "unverified": unv_txt, "metadata": "\n".join(meta)}
    text = template
    for k, v in values.items():
        text = text.replace("{{%s}}" % k, v)
    return text, rec, ok, unv


def load_template():
    here = os.path.dirname(os.path.abspath(__file__))
    t = read_text(os.path.join(here, "..", "assets", "report-template.md"))
    if t and "{{recommendation}}" in t:
        # drop the instruction line that sits under the title in the asset
        return "\n".join(l for l in t.splitlines() if not l.startswith("Read this when")) + "\n"
    return DEFAULT_TEMPLATE


def _redact_text(text):
    """Pass the finished report through redact.py's text redactor (same folder)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import redact
    return redact.Redactor().text(text)


def build(run_dir, template=None):
    text, rec, ok, unv = render(run_dir, template or load_template())
    text = _redact_text(text)  # defence in depth: finding text is free-form
    with open(os.path.join(run_dir, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    return rec, ok, unv


def self_test():
    ok = True

    def expect(c, m):
        nonlocal ok
        if not c:
            ok = False
            print("SELF-TEST FAIL: " + m)

    def rec(i, **kw):
        r = {"id": i, "title": "T " + i, "area": "checkout", "angle": "functional", "severity": "medium",
             "priority": "P2", "status": "verified", "safety_class": "passive",
             "environment": {"target": "<target-url>", "build": "abc", "client": "chromium"},
             "steps": ["a", "b"], "expected": "e", "actual": "x", "oracle": "spec", "evidence": ["evidence/F-001/o.txt"],
             "reproductions": {"attempts": 3, "reproduced": 3}, "human_review": None, "simulated": False,
             "references": {"cwe": [], "wstg": [], "cvss_vector": None}, "sources": ["t"], "notes": ""}
        r.update(kw)
        return r

    with tempfile.TemporaryDirectory() as td:
        os.makedirs(os.path.join(td, "verified"))
        os.makedirs(os.path.join(td, "findings"))

        def put(d, r):
            with open(os.path.join(td, d, r["id"] + ".json"), "w") as fh:
                json.dump(r, fh)

        plan = ("# Plan\n\n## Risk register\n\n| Area | Risk |\n|---|---|\n| checkout | high |\n| search | low |\n\n"
                "designed: 10\nexecuted: 9\npassed: 8\n\n## Not tested\n\n- load: no staging capacity\n")
        with open(os.path.join(td, "plan.md"), "w") as fh:
            fh.write(plan)
        os.makedirs(os.path.join(td, "evidence", "F-001"))
        open(os.path.join(td, "evidence", "F-001", "o.txt"), "w").write("x")
        put("verified", rec("F-001"))
        put("verified", rec("F-002", status="verified", reproductions={"attempts": 1, "reproduced": 1}))  # fails gate
        put("findings", rec("F-003", status="candidate", reproductions={"attempts": 0, "reproduced": 0}, severity="critical"))
        r, oks, unv = build(td)
        text = open(os.path.join(td, "report.md")).read()
        expect(r == "ship with conditions", "expected ship with conditions, got %s" % r)
        expect(len(oks) == 1 and len(unv) == 2, "split %d/%d" % (len(oks), len(unv)))
        for needle in ("## Release recommendation", "## Not tested, and why", "load: no staging capacity", "Appendix A",
                       "F-003", "10 designed, 9 executed, 8 passed", "reproduced 3 of 3", "| checkout | high |", "failed the gate"):
            expect(needle in text, "report missing %r" % needle)
        expect("{{" not in text, "unfilled placeholder")
        # unverified critical must not drive recommendation
        expect("DO NOT SHIP" not in text, "unverified critical changed recommendation")
        put("verified", rec("F-004", severity="high", human_review=True, evidence=["evidence/F-004/gone.txt"]))
        expect(build(td)[0] == "ship with conditions", "missing evidence file must demote a verified high")
        put("verified", rec("F-004", severity="high", human_review=True))
        expect(build(td)[0] == "do not ship", "verified high should block")
        os.remove(os.path.join(td, "plan.md"))
        os.remove(os.path.join(td, "verified", "F-004.json"))
        os.remove(os.path.join(td, "verified", "F-001.json"))
        build(td)
        t2 = open(os.path.join(td, "report.md")).read()
        expect("MISSING" in t2 and "no `## Not tested`" in t2 or 'no "## Not tested"' in t2, "missing Not tested not flagged")
        expect(build(td)[0] == "ship with conditions", "no verified findings and no not-tested must not be plain ship")
    print("self-test %s" % ("ok" if ok else "FAILED"))
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_dir", nargs="?", help="run folder with verified/, plan.md, auth.md")
    ap.add_argument("--self-test", action="store_true", help="run built-in tests and exit")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.run_dir:
        ap.error("run_dir is required")
    if not os.path.isdir(os.path.join(a.run_dir, "verified")):
        print("error: %s has no verified/ folder (run the verifier first)" % a.run_dir, file=sys.stderr)
        return 2
    try:
        rec, ok, unv = build(a.run_dir)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    print("wrote report.md: %d verified finding(s), %d unverified candidate(s), recommendation: %s" % (len(ok), len(unv), rec))
    if read_text(os.path.join(a.run_dir, "plan.md")) is None:
        print("warning: plan.md missing; coverage, counts and Not tested are empty")
    elif not any(k.startswith("not tested") for k in sections(read_text(os.path.join(a.run_dir, "plan.md")))):
        print('warning: plan.md has no "## Not tested" section (flagged in the report)')
    return 0


if __name__ == "__main__":
    sys.exit(main())
