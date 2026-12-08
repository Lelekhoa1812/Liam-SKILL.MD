#!/usr/bin/env python3
"""Read-only scan of Kubernetes manifests and Dockerfiles.

Kubernetes: checks container and pod settings against the Pod Security Standards
Restricted profile (privileged, host namespaces, hostPath, allowPrivilegeEscalation,
runAsNonRoot, runAsUser 0, seccomp, capabilities), plus resources, probes, image
pinning, Secret objects, literal secrets in env, and repo-level hints (PDB,
NetworkPolicy). Dockerfiles: final-stage user, remote ADD, secrets in ENV/ARG,
apt hygiene and base image pinning.

Standard library only (Python 3.8+). It reads the paths given. It never executes,
imports or renders them, never follows symlinks, never fetches anything, and
writes a file only when --out is given. Comments in scanned files are ignored, so
no comment can suppress a finding. Secret values are never printed; only names.

This is a line-based reader, not a YAML parser. Its limits are printed in every
report and explained in references/checks.md.

Exit codes: 0 no finding at or above --fail-on; 1 at least one such finding;
2 usage error; 3 no scannable input, or a path that does not exist.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import sys
from dataclasses import asdict, dataclass
from dataclasses import field as dc_field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SEVERITIES = ["Critical", "High", "Medium", "Low", "Info"]
RANK = {name: 5 - i for i, name in enumerate(SEVERITIES)}
MAX_BYTES = 2 * 1024 * 1024
SKIP_DIRS = {".git", "node_modules", ".terraform", ".venv", "venv", "__pycache__"}
SAFE_SECCOMP = {"RuntimeDefault", "Localhost"}
CONTAINER_KEYS = {"containers", "initContainers", "ephemeralContainers"}
WORKLOAD_KINDS = {"Pod", "Deployment", "StatefulSet", "DaemonSet", "ReplicaSet", "Job", "CronJob"}
FLOW_SENSITIVE = {"securityContext", "capabilities", "seccompProfile", "resources",
                  "env", "readinessProbe", "livenessProbe"}
UNPARSED = "<flow-style, not parsed>"
SECRET_NAME = re.compile(r"PASSWORD|PASSWD|SECRET|TOKEN|API_?KEY|ACCESS_?KEY|PRIVATE_?KEY|CREDENTIAL", re.I)
TEMPLATE_MARK = re.compile(r"\{\{|\{%")
DOC_SEP = re.compile(r"^(---|\.\.\.)(\s|$)")
DASH = re.compile(r"^-(\s+|$)")
KEY = re.compile(r"^(?:\"([^\"]+)\"|'([^']+)'|([A-Za-z0-9_.\-/]+)):(?:\s+(.*))?$")
BLOCK_SCALAR = re.compile(r":\s*[|>][-+0-9]*$|^-\s*[|>][-+0-9]*$")
ANCHOR = re.compile(r":\s+[&*][A-Za-z0-9_-]+")

LIMITS = [
    "Line-based reader, not a YAML parser: anchors and aliases are not resolved, flow-style "
    "items are reported and skipped, and block scalar contents are ignored.",
    "Helm, Kustomize and other templates are scanned as written. Render them first and scan "
    "the output; results for an unrendered file are partial.",
    "A missing field is reported as Likely: an overlay, a mutating admission webhook, a Helm "
    "value or a cluster default may set it, and this scan cannot see those.",
    "Comments are ignored. No suppression comment is honoured; treat each one as a finding to review.",
    "Secret values are never printed. Only key and variable names appear in the report.",
    "Nothing is applied, fetched, rendered or executed. Image contents, registry tags, cluster "
    "state and namespace Pod Security Admission labels are not checked.",
    "Severity levels are the suggested scheme in references/checks.md; the Restricted-profile "
    "mapping is from the Pod Security Standards. Host-namespace rules are Baseline controls and "
    "were not read from the Baseline page: check before citing.",
]


def strip_comment(s: str) -> str:
    """Remove a trailing comment that starts outside quotes."""
    quote = ""
    for i, ch in enumerate(s):
        if quote:
            if ch == quote:
                quote = ""
        elif ch in "\"'" and (i == 0 or s[i - 1] in " \t[{,:-"):
            quote = ch
        elif ch == "#" and (i == 0 or s[i - 1] in " \t"):
            return s[:i].rstrip()
    return s.rstrip()


def unquote(v: str) -> str:
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


@dataclass
class Line:
    no: int
    indent: int
    text: str

    @property
    def is_dash(self) -> bool:
        return DASH.match(self.text) is not None

    @property
    def content(self) -> str:
        m = DASH.match(self.text)
        return self.text[m.end():] if m else self.text

    @property
    def eff(self) -> int:
        """Column where this line's key sits: a list item's key starts after '- '."""
        m = DASH.match(self.text)
        return self.indent + (m.end() if m else 0)


@dataclass
class Doc:
    lines: List[Line]
    tabs: bool = False


def split_docs(text: str) -> List[Doc]:
    docs = [Doc([])]
    block_indent: Optional[int] = None
    for no, raw in enumerate(text.splitlines(), start=1):
        if DOC_SEP.match(raw):
            docs.append(Doc([]))
            block_indent = None
            continue
        body = raw.lstrip(" \t")
        indent = len(raw) - len(body)
        if "\t" in raw[:indent]:
            docs[-1].tabs = True
        if block_indent is not None:
            if not body or indent > block_indent:
                continue  # content of a | or > block scalar: never structure
            block_indent = None
        clean = strip_comment(body)
        if not clean:
            continue
        if BLOCK_SCALAR.search(clean):
            block_indent = indent
        docs[-1].lines.append(Line(no, indent, clean))
    return [d for d in docs if d.lines or d.tabs]


def key_of(line: Line) -> Optional[Tuple[str, str]]:
    m = KEY.match(line.content)
    if not m:
        return None
    key = next(g for g in m.groups()[:3] if g)
    return key, unquote((m.group(4) or "").strip())


def block_end(lines: List[Line], i: int) -> int:
    """Index just past the lines nested under lines[i]."""
    base, item = lines[i].indent, lines[i].is_dash
    j = i + 1
    while j < len(lines):
        ln = lines[j]
        if ln.indent > base or (ln.indent == base and not item and ln.is_dash):
            j += 1
        else:
            break
    return j


def block(lines: List[Line], i: int) -> Tuple[int, int]:
    return i + 1, block_end(lines, i)


def children(lines: List[Line], s: int, e: int) -> List[int]:
    if s >= e:
        return []
    level = lines[s].eff
    return [j for j in range(s, e) if lines[j].eff == level]


def get_child(lines: List[Line], s: int, e: int, key: str) -> Optional[int]:
    for j in children(lines, s, e):
        kv = key_of(lines[j])
        if kv and kv[0] == key:
            return j
    return None


def fval(lines: List[Line], s: int, e: int, key: str) -> Tuple[Optional[str], Optional[int]]:
    j = get_child(lines, s, e, key)
    if j is None:
        return None, None
    value = key_of(lines[j])[1]
    if value.startswith(("{", "[")):
        return UNPARSED, lines[j].no
    return value, lines[j].no


def top(lines: List[Line], key: str) -> Optional[int]:
    for j, ln in enumerate(lines):
        if ln.indent == 0 and not ln.is_dash:
            kv = key_of(ln)
            if kv and kv[0] == key:
                return j
    return None


def list_vals(lines: List[Line], s: int, e: int, key: str) -> Tuple[Optional[int], List[str]]:
    j = get_child(lines, s, e, key)
    if j is None:
        return None, []
    value = key_of(lines[j])[1]
    if value.startswith("["):
        return lines[j].no, [unquote(x.strip()) for x in value.strip("[]").split(",") if x.strip()]
    if value.startswith("{"):
        return lines[j].no, [UNPARSED]
    bs, be = block(lines, j)
    return lines[j].no, [unquote(lines[k].content.strip()) for k in range(bs, be) if lines[k].is_dash]


def dash_items(lines: List[Line], s: int, e: int) -> List[int]:
    idx = [j for j in range(s, e) if lines[j].is_dash]
    if not idx:
        return []
    level = lines[idx[0]].indent
    return [j for j in idx if lines[j].indent == level]


def seccomp_of(lines: List[Line], s: int, e: int) -> Tuple[Optional[str], Optional[int]]:
    j = get_child(lines, s, e, "seccompProfile")
    if j is None:
        return None, None
    if key_of(lines[j])[1].startswith(("{", "[")):
        return UNPARSED, lines[j].no
    bs, be = block(lines, j)
    return fval(lines, bs, be, "type")


@dataclass
class Finding:
    check: str
    severity: str
    confidence: str
    path: str
    line: int
    message: str


@dataclass
class State:
    findings: List[Finding] = dc_field(default_factory=list)
    scanned: List[str] = dc_field(default_factory=list)
    skipped: List[str] = dc_field(default_factory=list)
    workloads: int = 0
    multi_replica: bool = False
    pdb: bool = False
    netpol: bool = False

    def add(self, check: str, sev: str, conf: str, path, line: int, msg: str) -> None:
        self.findings.append(Finding(check, sev, conf, str(path), line, msg))


def image_issues(ref: str) -> List[Tuple[str, str, str, str]]:
    """Return (check, severity, confidence, message) tuples for one image reference."""
    if TEMPLATE_MARK.search(ref) or "$" in ref:
        return [("K-IMG-TEMPLATED", "Info", "Unverified",
                 f"image reference is templated and cannot be evaluated here ({ref})")]
    if ref.lower() == "scratch":
        return []
    issues = []
    name = ref.split("@", 1)[0]
    last = name.rsplit("/", 1)[-1]  # a registry port such as host:5000 is before the last slash
    tag = last.split(":", 1)[1] if ":" in last else None
    if tag is None and "@" not in ref:
        issues.append(("K-IMG-UNTAGGED", "Medium", "Confirmed",
                       f"image '{ref}' has no tag, so its version is not pinned"))
    elif tag == "latest":
        issues.append(("K-IMG-LATEST", "Medium", "Confirmed",
                       f"image '{ref}' uses the latest tag, so its version is not pinned"))
    if "@" not in ref:
        issues.append(("K-IMG-NODIGEST", "Low", "Confirmed",
                       f"image '{ref}' is not pinned by digest"))
    return issues


def check_pod(path, lines: List[Line], ps: int, pe: int, st: State) -> dict:
    ctx: dict = {"unparsed": False}
    for key in ("hostNetwork", "hostPID", "hostIPC"):
        v, ln = fval(lines, ps, pe, key)
        if v and v.lower() == "true":
            st.add("K-HOSTNS", "High", "Confirmed", path, ln,
                   f"{key} is true, which shares a host namespace with the pod "
                   "(Baseline control; confirm the citation on the PSS Baseline page)")
    for q in range(ps, pe):
        kv = key_of(lines[q])
        if kv and kv[0] == "hostPath":
            st.add("K-HOSTPATH", "High", "Confirmed", path, lines[q].no,
                   "hostPath volume mounts a host path; Restricted allows only the listed volume types")
    sc = get_child(lines, ps, pe, "securityContext")
    if sc is not None:
        if key_of(lines[sc])[1].startswith(("{", "[")):
            ctx["unparsed"] = True
            st.add("K-PARSE", "Info", "Unverified", path, lines[sc].no,
                   "pod securityContext is flow style and was not parsed; container checks that "
                   "depend on it are skipped")
        else:
            s, e = block(lines, sc)
            ctx["runAsNonRoot"] = fval(lines, s, e, "runAsNonRoot")
            ctx["runAsUser"] = fval(lines, s, e, "runAsUser")
            ctx["seccomp"] = seccomp_of(lines, s, e)
    return ctx


def check_container(path, lines: List[Line], s: int, e: int, pod: dict, st: State) -> None:
    head = lines[s].no
    name = fval(lines, s, e, "name")[0] or "unnamed"
    tag = f"container '{name}'"
    image, il = fval(lines, s, e, "image")
    if image and image != UNPARSED:
        for cid, sev, conf, msg in image_issues(image):
            st.add(cid, sev, conf, path, il, f"{tag}: {msg}")
    for q in range(s, e):
        kv = key_of(lines[q])
        if kv and kv[0] in FLOW_SENSITIVE and kv[1].startswith(("{", "[")):
            st.add("K-PARSE", "Info", "Unverified", path, lines[q].no,
                   f"{tag}: '{kv[0]}' is flow style and was not parsed; review this container by hand")
            return

    sc = get_child(lines, s, e, "securityContext")
    ss, se = block(lines, sc) if sc is not None else (0, 0)

    priv, pl = fval(lines, ss, se, "privileged")
    if priv and priv.lower() == "true":
        st.add("K-PRIV", "Critical", "Confirmed", path, pl,
               f"{tag}: privileged is true, which removes most container isolation")

    pe_val, pel = fval(lines, ss, se, "allowPrivilegeEscalation")
    if pe_val is None:
        st.add("K-PE-MISSING", "Medium", "Likely", path, head,
               f"{tag}: allowPrivilegeEscalation is not set; Restricted requires an explicit false")
    elif pe_val.lower() != "false":
        st.add("K-PE-TRUE", "High", "Confirmed", path, pel,
               f"{tag}: allowPrivilegeEscalation is '{pe_val}'; Restricted requires false")

    rn = fval(lines, ss, se, "runAsNonRoot")
    if rn[0] is None:
        rn = pod.get("runAsNonRoot", (None, None))
    if rn[0] is None:
        if not pod["unparsed"]:
            st.add("K-NONROOT-MISSING", "Medium", "Likely", path, head,
                   f"{tag}: runAsNonRoot is not set at pod or container level; Restricted requires true")
    elif rn[0].lower() != "true":
        st.add("K-NONROOT-FALSE", "High", "Confirmed", path, rn[1],
               f"{tag}: runAsNonRoot is '{rn[0]}'; Restricted requires true")

    ru = fval(lines, ss, se, "runAsUser")
    if ru[0] is None:
        ru = pod.get("runAsUser", (None, None))
    if ru[0] == "0":
        st.add("K-UID0", "High", "Confirmed", path, ru[1],
               f"{tag}: runAsUser is 0 (root); Restricted forbids 0")

    sp = seccomp_of(lines, ss, se)
    if sp[0] is None:
        sp = pod.get("seccomp", (None, None))
    if sp[0] is None:
        if not pod["unparsed"]:
            st.add("K-SECCOMP-MISSING", "Medium", "Likely", path, head,
                   f"{tag}: no seccompProfile at pod or container level; Restricted requires RuntimeDefault or Localhost")
    elif sp[0] == "Unconfined":
        st.add("K-SECCOMP-UNCONF", "High", "Confirmed", path, sp[1],
               f"{tag}: seccompProfile is Unconfined; Restricted requires RuntimeDefault or Localhost")
    elif sp[0] not in SAFE_SECCOMP and sp[0] != UNPARSED:
        st.add("K-SECCOMP-OTHER", "Medium", "Confirmed", path, sp[1],
               f"{tag}: seccompProfile type '{sp[0]}' is not RuntimeDefault or Localhost")

    cap = get_child(lines, ss, se, "capabilities")
    cs, ce = block(lines, cap) if cap is not None else (0, 0)
    dl, drops = list_vals(lines, cs, ce, "drop")
    if not any(d.upper() == "ALL" for d in drops):
        st.add("K-CAP-DROP", "Medium", "Likely", path, dl or head,
               f"{tag}: capabilities.drop does not include ALL; Restricted requires drop ALL")
    al, adds = list_vals(lines, cs, ce, "add")
    extra = [a for a in adds if a.upper() != "NET_BIND_SERVICE"]
    if extra:
        st.add("K-CAP-ADD", "High", "Confirmed", path, al,
               f"{tag}: capabilities.add has {', '.join(extra)}; Restricted allows only NET_BIND_SERVICE")

    res = get_child(lines, s, e, "resources")
    rs, rend = block(lines, res) if res is not None else (0, 0)
    has_req = get_child(lines, rs, rend, "requests") is not None
    has_lim = get_child(lines, rs, rend, "limits") is not None
    if not has_req and not has_lim:
        st.add("K-RES-REQ", "Medium", "Likely", path, head,
               f"{tag}: no resources.requests and no resources.limits; the scheduler cannot size this container")
    # If only limits are set, Kubernetes copies them to requests, so no requests finding.
    if not has_lim:
        st.add("K-RES-LIM", "Low", "Likely", path, head,
               f"{tag}: no resources.limits; one container can use more than its share")

    if get_child(lines, s, e, "readinessProbe") is None:
        st.add("K-PROBE-READY", "Medium", "Likely", path, head,
               f"{tag}: no readinessProbe; traffic can reach the container before it is ready")
    if get_child(lines, s, e, "livenessProbe") is None:
        st.add("K-PROBE-LIVE", "Low", "Likely", path, head,
               f"{tag}: no livenessProbe; a hung process is not restarted automatically")

    ej = get_child(lines, s, e, "env")
    if ej is not None:
        es, ee = block(lines, ej)
        for j in dash_items(lines, es, ee):
            ie = block_end(lines, j)
            nm, _ = fval(lines, j, ie, "name")
            vl, vln = fval(lines, j, ie, "value")
            if nm and SECRET_NAME.search(nm) and vl not in (None, "", UNPARSED):
                st.add("K-ENV-SECRET", "High", "Confirmed", path, vln,
                       f"{tag}: env '{nm}' is set to a literal value in the manifest (value not printed)")


def check_secret(path, lines: List[Line], st: State) -> None:
    for key in ("data", "stringData"):
        j = top(lines, key)
        if j is None:
            continue
        bs, be = block(lines, j)
        names = [key_of(lines[k])[0] for k in children(lines, bs, be) if key_of(lines[k])]
        st.add("K-SECRET-OBJECT", "High", "Confirmed", path, lines[j].no,
               f"Secret object carries {key} with keys [{', '.join(names) or 'none listed'}] (values not printed)")


def scan_k8s(path, doc: Doc, st: State) -> None:
    lines = doc.lines
    if doc.tabs:
        st.add("K-PARSE", "Info", "Unverified", path, 0,
               "tab character in indentation; YAML forbids tabs, so the reader may misread this file")
    ki = top(lines, "kind")
    kind = key_of(lines[ki])[1] if ki is not None else ""
    if kind == "Secret":
        check_secret(path, lines, st)
    if kind in WORKLOAD_KINDS:
        st.workloads += 1
    if kind == "PodDisruptionBudget":
        st.pdb = True
    if kind == "NetworkPolicy":
        st.netpol = True
    if kind in ("Deployment", "StatefulSet"):
        si = top(lines, "spec")
        if si is not None:
            s, e = block(lines, si)
            v, _ = fval(lines, s, e, "replicas")
            if v and v.isdigit() and int(v) > 1:
                st.multi_replica = True

    pods: Dict[int, dict] = {}
    for k, ln in enumerate(lines):
        kv = key_of(ln)
        if ln.is_dash or not kv or kv[0] not in CONTAINER_KEYS:
            continue
        if kv[1]:
            st.add("K-PARSE", "Info", "Unverified", path, ln.no,
                   f"'{kv[0]}' is written inline (flow style); not parsed, review by hand")
            continue
        parent = None
        for q in range(k - 1, -1, -1):
            if lines[q].indent < ln.indent:
                parent = q
                break
        if parent is None:
            continue
        if parent not in pods:
            ps, pe = block(lines, parent)
            pods[parent] = check_pod(path, lines, ps, pe, st)
        cs, ce = block(lines, k)
        for j in dash_items(lines, cs, ce):
            check_container(path, lines, j, block_end(lines, j), pods[parent], st)


def is_dockerfile(path: Path) -> bool:
    n = path.name.lower()
    return n == "dockerfile" or n.startswith("dockerfile.") or n.endswith(".dockerfile")


def dockerfile_instructions(text: str) -> List[Tuple[int, str, str]]:
    out: List[Tuple[int, str, str]] = []
    buf, start = "", None
    for no, raw in enumerate(text.splitlines(), start=1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if start is None:
            start = no
        if s.endswith("\\"):
            buf += s[:-1] + " "
            continue
        buf += s
        parts = buf.split(None, 1)
        out.append((start, parts[0].upper(), parts[1] if len(parts) > 1 else ""))
        buf, start = "", None
    if buf.strip() and start is not None:
        parts = buf.split(None, 1)
        out.append((start, parts[0].upper(), parts[1] if len(parts) > 1 else ""))
    return out


def env_pairs(kw: str, args: str) -> List[Tuple[str, str]]:
    try:
        toks = shlex.split(args)
    except ValueError:
        toks = args.split()
    if not toks:
        return []
    if "=" in toks[0]:
        return [tuple(t.split("=", 1)) if "=" in t else (t, "") for t in toks]
    if kw == "ENV":
        return [(toks[0], " ".join(toks[1:]))]
    return [(toks[0], "")]


def scan_dockerfile(path, text: str, st: State) -> None:
    ins = dockerfile_instructions(text)
    froms = [i for i, x in enumerate(ins) if x[1] == "FROM"]
    if not froms:
        st.add("K-PARSE", "Info", "Unverified", path, 0, "no FROM instruction; the file was not checked")
        return
    aliases = set()
    for i in froms:
        line_no, _, args = ins[i]
        toks = [t for t in args.split() if not t.startswith("--")]
        if not toks:
            continue
        img = toks[0]
        if img.lower() not in aliases:
            for cid, sev, conf, msg in image_issues(img):
                st.add(cid, sev, conf, path, line_no, f"base image: {msg}")
        if len(toks) >= 3 and toks[1].upper() == "AS":
            aliases.add(toks[2].lower())

    last = froms[-1]
    users = [x for x in ins[last:] if x[1] == "USER"]
    if not users:
        st.add("K-DF-ROOT", "High", "Likely", path, ins[last][0],
               "final stage has no USER; the process runs as the base image's default user "
               "(root unless the base image sets one). The base image was not inspected.")
    else:
        uline, _, uargs = users[-1]
        val = uargs.split()[0].split(":")[0] if uargs.split() else ""
        if val in ("root", "0"):
            st.add("K-DF-ROOT", "High", "Confirmed", path, uline,
                   f"final stage sets USER {uargs.strip()}; the process runs as root")
        elif val.startswith("$"):
            st.add("K-PARSE", "Info", "Unverified", path, uline,
                   "USER is a variable and cannot be evaluated here")

    for no, kw, args in ins:
        if kw == "ADD":
            toks = [t for t in args.split() if not t.startswith("--")]
            if any(t.lower().startswith(("http://", "https://")) for t in toks):
                st.add("K-DF-ADD-URL", "Medium", "Confirmed", path, no,
                       "ADD fetches a remote URL with no checksum; download in RUN with checksum verification instead")
        if kw in ("ENV", "ARG"):
            for name, value in env_pairs(kw, args):
                if value.strip() and SECRET_NAME.search(name):
                    st.add("K-DF-SECRET", "Critical", "Confirmed", path, no,
                           f"{kw} '{name}' sets a value in the image (value not printed); "
                           "ENV values persist in the image config; check ARG defaults with docker history")
        if kw == "RUN" and re.search(r"\bapt(?:-get)?\b[^&|;]*\binstall\b", args):
            if "--no-install-recommends" not in args:
                st.add("K-DF-APT-REC", "Low", "Confirmed", path, no,
                       "apt install without --no-install-recommends pulls extra packages into the image")
            if not re.search(r"rm\s+-rf\s+/var/lib/apt/lists|apt-get\s+clean", args):
                st.add("K-DF-APT-CLEAN", "Low", "Confirmed", path, no,
                       "apt install has no list cleanup in the same RUN, so the cache stays in that layer")


def scan_file(path: Path, st: State) -> None:
    try:
        raw = path.read_bytes()
    except OSError as exc:
        st.skipped.append(f"{path} (unreadable: {exc.strerror})")
        return
    if len(raw) > MAX_BYTES:
        st.skipped.append(f"{path} (larger than 2 MB)")
        return
    text = raw.decode("utf-8", errors="replace")
    st.scanned.append(str(path))
    if is_dockerfile(path):
        scan_dockerfile(path, text, st)
        return
    if TEMPLATE_MARK.search(text):
        st.add("K-TEMPLATE", "Info", "Unverified", path, 0,
               "template tags found; the file is scanned as written, so results are partial until it is rendered")
    if ANCHOR.search(text):
        st.add("K-PARSE", "Info", "Unverified", path, 0,
               "YAML anchors or aliases found; they are not resolved, so values that come from them are not checked")
    for doc in split_docs(text):
        scan_k8s(path, doc, st)


def is_candidate(p: Path) -> bool:
    return p.suffix.lower() in (".yaml", ".yml") or is_dockerfile(p)


def collect(targets: List[str], st: State) -> List[Path]:
    files: List[Path] = []
    for raw in targets:
        p = Path(raw)
        if p.is_symlink():
            st.skipped.append(f"{p} (symlink not followed)")
        elif p.is_dir():
            for root, dirs, names in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                for n in sorted(names):
                    fp = Path(root) / n
                    if fp.is_symlink():
                        st.skipped.append(f"{fp} (symlink not followed)")
                    elif is_candidate(fp):
                        files.append(fp)
        elif p.is_file():
            files.append(p)
    return files


def finalize(st: State) -> None:
    if st.workloads and not st.netpol:
        st.add("K-NETPOL-HINT", "Medium", "Likely", "(scanned files)", 0,
               "workloads found but no NetworkPolicy in the scanned files; one may exist elsewhere, "
               "so confirm with the read-only kubectl check in SKILL.md")
    if st.multi_replica and not st.pdb:
        st.add("K-PDB-HINT", "Medium", "Likely", "(scanned files)", 0,
               "a Deployment or StatefulSet has more than one replica and no PodDisruptionBudget is in the scanned files")


def report_dict(st: State, fail_on: str, failed: bool) -> dict:
    counts = {s: 0 for s in SEVERITIES}
    for f in st.findings:
        counts[f.severity] += 1
    return {
        "verdict": "FAIL" if failed else "PASS",
        "fail_on": fail_on,
        "counts": counts,
        "files_scanned": st.scanned,
        "files_skipped": st.skipped,
        "findings": [asdict(f) for f in st.findings],
        "limits": LIMITS,
    }


def render_text(st: State, fail_on: str, failed: bool) -> str:
    counts = {s: 0 for s in SEVERITIES}
    for f in st.findings:
        counts[f.severity] += 1
    out = [
        f"Kubernetes and container audit (read-only): {len(st.scanned)} file(s) scanned, {len(st.skipped)} skipped.",
        "Counts: " + ", ".join(f"{s} {counts[s]}" for s in SEVERITIES),
        f"Gate: --fail-on {fail_on}; verdict {'FAIL' if failed else 'PASS'}",
        "",
    ]
    for f in sorted(st.findings, key=lambda x: (-RANK[x.severity], x.path, x.line)):
        loc = f"{f.path}:{f.line}" if f.line else f.path
        out.append(f"[{f.severity}] {f.check} {loc} ({f.confidence}) {f.message}")
    if st.skipped:
        out += ["", "Skipped:"] + [f"- {s}" for s in st.skipped]
    out += ["", "Limits of this scan:"] + [f"- {x}" for x in LIMITS]
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only audit of Kubernetes manifests and Dockerfiles. Reports findings; changes nothing.",
        epilog="Exit codes: 0 nothing at or above --fail-on; 1 a finding at or above it; "
               "2 usage error; 3 no scannable input or a missing path.",
    )
    parser.add_argument("paths", nargs="+",
                        help="files or directories to scan; directories are walked, symlinks are not followed")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--fail-on", default="High", choices=["Critical", "High", "Medium", "Low"],
                        help="lowest severity that makes the exit code 1 (default: High)")
    parser.add_argument("--out", metavar="FILE",
                        help="also write the report to FILE, the only file this script writes")
    args = parser.parse_args(argv)

    if args.out:
        out_path = Path(args.out)
        if out_path.is_dir() or not out_path.parent.is_dir():
            parser.error("--out must name a file inside an existing directory")

    missing = [p for p in args.paths if not Path(p).exists() and not Path(p).is_symlink()]
    if missing:
        print(f"path not found: {', '.join(missing)}", file=sys.stderr)
        return 3

    st = State()
    files = collect(args.paths, st)
    for f in files:
        scan_file(f, st)
    if not st.scanned:
        print("no scannable Kubernetes or Dockerfile input found", file=sys.stderr)
        return 3
    finalize(st)

    failed = any(RANK[f.severity] >= RANK[args.fail_on] for f in st.findings)
    if args.json:
        text = json.dumps(report_dict(st, args.fail_on, failed), indent=2) + "\n"
    else:
        text = render_text(st, args.fail_on, failed)
    sys.stdout.write(text)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
