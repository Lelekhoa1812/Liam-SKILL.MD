#!/usr/bin/env python3
"""Static, read-only scan of Terraform and OpenTofu source for common IaC risks.

Scans .tf and .tfvars files under a directory, or one file. The scan is read-only:
it never runs terraform, never runs provider or module code, never follows symlinks,
and writes a file only when --out is given. It never prints the value of a secret;
a secret-shaped string is reported by file and line only.

Findings are "Likely" evidence. They come from source text, not from deployed state,
and they cannot see values Terraform computes at plan time. A clean run means the
checked rules passed, not that the system is secure. Use plan_summary.py on a saved
plan for plan-time results.

Standard library only (Python 3.8+).

Exit codes: 0 no finding at or above --fail-on; 1 at least one finding at or above
--fail-on; 2 usage error or unreadable input.
"""
from __future__ import annotations

import argparse
import bisect
import json
import os
import re
import sys
from typing import Dict, List, Optional, Tuple

VERSION = "1.0"
SEVERITIES = ("critical", "high", "medium", "low", "info")
RANK = {name: index for index, name in enumerate(SEVERITIES)}
SCAN_SUFFIXES = (".tf", ".tfvars")
SKIP_DIRS = {".git", ".terraform", "node_modules"}
MAX_FILE_BYTES = 2_000_000
LOCK_FILE = ".terraform.lock.hcl"

WEB_PORTS = {80, 443}
ADMIN_PORTS = {22: "SSH", 3389: "RDP", 2375: "Docker API", 2376: "Docker API (TLS)"}
DATA_PORTS = {3306: "MySQL", 5432: "PostgreSQL", 1433: "MSSQL", 1521: "Oracle",
              27017: "MongoDB", 6379: "Redis", 9200: "Elasticsearch", 11211: "Memcached"}
STATEFUL_SUFFIXES = ("_db_instance", "_rds_cluster", "_sql_database_instance", "_s3_bucket",
                     "_storage_bucket", "_storage_account", "_kms_key", "_dynamodb_table",
                     "_efs_file_system", "_ebs_volume", "_iam_role")
TAGGABLE_TYPES = {"aws_s3_bucket", "aws_instance", "aws_db_instance", "aws_rds_cluster",
                  "aws_lambda_function", "aws_ebs_volume", "aws_kms_key", "aws_iam_role",
                  "aws_dynamodb_table", "aws_sqs_queue", "aws_sns_topic", "aws_efs_file_system",
                  "aws_vpc", "aws_subnet", "aws_security_group", "aws_lb", "aws_eks_cluster",
                  "aws_ecs_cluster"}
CIDR_KEYS = ("cidr_blocks", "ipv6_cidr_blocks", "cidr_ipv4", "cidr_ipv6")
OPEN_CIDRS = {"0.0.0.0/0", "::/0"}

TOP_RE = re.compile(r"(?m)^[ \t]*(resource|data|module|provider|variable|output|locals|terraform)\b([^\n{]*)\{")
ATTR_RE = re.compile(r"[ \t]*([A-Za-z_][A-Za-z0-9_-]*)[ \t]*=[ \t]*")
STRING_RE = re.compile(r'"([^"\n]*)"')
HEREDOC_RE = re.compile(r"<<-?([A-Za-z_][A-Za-z0-9_]*)[ \t]*")
IAM_KEY_RE = re.compile(
    r'(?<![A-Za-z_])"?(Action|actions|Resource|resources|Principal|principals|identifiers)"?'
    r'\s*[:=]\s*(\[[^\]]*\]|"[^"\n]*"|\{[^}]*\})')
PUBLIC_ACL_RE = re.compile(r'\bacl\s*=\s*"(public-read|public-read-write)"')
AUTH_ACL_RE = re.compile(r'\bacl\s*=\s*"authenticated-read"')
ALL_USERS_RE = re.compile(r'"(allUsers|allAuthenticatedUsers)"')
PAB_RE = re.compile(r"\b(block_public_acls|block_public_policy|ignore_public_acls|restrict_public_buckets)\s*=\s*false\b")
ENC_RE = re.compile(r"\b(encrypted|storage_encrypted)\s*=\s*false\b")
PROVISIONER_RE = re.compile(r'provisioner\s+"(local-exec|remote-exec)"')
PREVENT_RE = re.compile(r"prevent_destroy\s*=\s*true\b")
DEFAULT_TAGS_RE = re.compile(r"\bdefault_tags\b")
VERSION_ATTR_RE = re.compile(r'\bversion\s*=\s*"([^"\n]*)"')
SUPPRESSION_RE = re.compile(r"#\s*checkov:skip=([A-Za-z0-9_]+)(?::(.*))?$")
SECRET_SHAPES = [
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "AWS access key id shape"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key block"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "GitHub token shape"),
]
GENERIC_SECRET_RE = re.compile(
    r'(?im)^[ \t]*"?([A-Za-z0-9_.-]*(?:password|passwd|secret|token|api_?key|access_?key)[A-Za-z0-9_.-]*)"?'
    r'[ \t]*[:=][ \t]*"([^"\n]+)"')
NON_SECRET_KEY_RE = re.compile(r"(?:_type|_name|_arn|_url|_path|_file|_prefix|_suffix)$", re.I)
_CHILD_PATTERNS: Dict[str, "re.Pattern[str]"] = {}


# ---------------------------------------------------------------- lexing

def _skip_string(text: str, i: int, limit: int) -> int:
    """Return the index just past the string that starts at text[i] (or the stop point)."""
    j = i + 1
    while j < limit and text[j] not in '"\n':
        j += 2 if text[j] == "\\" else 1
    if j < limit and text[j] == '"':
        return j + 1
    return min(j, limit)


def _blank(out: List[str], start: int, end: int) -> None:
    for k in range(start, end):
        if out[k] != "\n":
            out[k] = " "


def mask_comments(text: str) -> str:
    """Blank comments with spaces, keeping newlines and string contents.

    Heredoc bodies are left untouched. Positions are preserved, so offsets in the
    masked text map to the same line numbers in the original text.
    """
    out = list(text)
    n = len(text)
    i = 0
    pending: Optional[str] = None
    while i < n:
        ch = text[i]
        if ch == "\n" and pending is not None:
            i += 1
            while i < n:
                eol = text.find("\n", i)
                eol = n if eol == -1 else eol
                done = text[i:eol].strip() == pending
                i = eol + 1 if eol < n else n
                if done:
                    break
            pending = None
            continue
        if ch == '"':
            i = _skip_string(text, i, n)
            continue
        if ch == "#" or text.startswith("//", i):
            eol = text.find("\n", i)
            eol = n if eol == -1 else eol
            _blank(out, i, eol)
            i = eol
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end == -1 else end + 2
            _blank(out, i, end)
            i = end
            continue
        if ch == "<":
            match = HEREDOC_RE.match(text, i)
            if match:
                pending = match.group(1)
                i = match.end()
                continue
        i += 1
    return "".join(out)


def _match_close(text: str, open_idx: int, limit: int) -> int:
    depth = 0
    i = open_idx
    while i < limit:
        ch = text[i]
        if ch == '"':
            i = _skip_string(text, i, limit)
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return limit


def _value_end(text: str, i: int, limit: int) -> int:
    depth = 0
    while i < limit:
        ch = text[i]
        if ch == '"':
            i = _skip_string(text, i, limit)
            continue
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        elif ch == "\n" and depth <= 0:
            return i
        i += 1
    return limit


class Block(object):
    def __init__(self, kind: str, labels: List[str], head: int, body_start: int, body_end: int) -> None:
        self.kind = kind
        self.labels = labels
        self.head = head
        self.body_start = body_start
        self.body_end = body_end


def find_blocks(text: str, keyword: Optional[str] = None, start: int = 0, end: Optional[int] = None) -> List[Block]:
    """Find top-level blocks (keyword=None) or child blocks named keyword inside [start, end)."""
    if keyword is None:
        pattern = TOP_RE
    else:
        pattern = _CHILD_PATTERNS.get(keyword)
        if pattern is None:
            pattern = re.compile(r"(?m)^[ \t]*(%s)\b([^\n{]*)\{" % re.escape(keyword))
            _CHILD_PATTERNS[keyword] = pattern
    limit = len(text) if end is None else end
    blocks = []
    for match in pattern.finditer(text, start, limit):
        close = _match_close(text, match.end() - 1, limit)
        blocks.append(Block(match.group(1), STRING_RE.findall(match.group(2)), match.start(), match.end(), close))
    return blocks


def top_attrs(text: str, start: int, end: int) -> Dict[str, Tuple[str, int]]:
    """Attributes directly inside [start, end): name -> (raw value text, offset). Nested blocks are skipped."""
    attrs: Dict[str, Tuple[str, int]] = {}
    i = start
    depth = 0
    while i < end:
        ch = text[i]
        if depth == 0 and (i == start or text[i - 1] == "\n"):
            match = ATTR_RE.match(text, i, end)
            if match:
                value_start = match.end()
                value_end = _value_end(text, value_start, end)
                attrs.setdefault(match.group(1), (text[value_start:value_end].strip(), value_start))
                i = value_end
                continue
        if ch == '"':
            i = _skip_string(text, i, end)
            continue
        if ch in "{[(":
            depth += 1
        elif ch in "}])":
            depth -= 1
        i += 1
    return attrs


def val(attrs: Dict[str, Tuple[str, int]], key: str) -> Optional[str]:
    if key not in attrs:
        return None
    raw = attrs[key][0]
    if len(raw) >= 2 and raw.startswith('"') and raw.endswith('"'):
        return raw[1:-1]
    return raw


def is_stateful(rtype: str) -> bool:
    return rtype.endswith(STATEFUL_SUFFIXES)


def is_unbounded(constraint: str) -> bool:
    constraint = constraint.strip()
    return constraint.startswith(">=") and "<" not in constraint and "~>" not in constraint


# ---------------------------------------------------------------- scanning

class Scan(object):
    def __init__(self, root: str) -> None:
        self.root = root
        self.findings: List[dict] = []
        self.files_scanned = 0
        self.skipped_links = 0
        self.skipped_large = 0
        self.suppressions = 0
        self.has_backend = False
        self.resource_count = 0
        self.default_tags = False
        self.tag_candidates: List[Tuple[str, int, str]] = []
        self.provider_dirs = set()  # type: set

    def add(self, severity: str, rule: str, rel: str, line: int, title: str, detail: str) -> None:
        self.findings.append({"severity": severity, "rule": rule, "file": rel, "line": line,
                              "title": title, "detail": detail, "confidence": "Likely"})


def scan_file(scan: Scan, full: str, rel: str) -> None:
    with open(full, "rb") as handle:
        raw = handle.read().decode("utf-8", errors="replace")
    line_starts = [0] + [m.end() for m in re.finditer("\n", raw)]

    def line_of(offset: int) -> int:
        return bisect.bisect_right(line_starts, offset)

    masked = mask_comments(raw)
    if DEFAULT_TAGS_RE.search(raw):
        scan.default_tags = True

    for number, line in enumerate(raw.split("\n"), start=1):
        match = SUPPRESSION_RE.search(line)
        if match:
            scan.suppressions += 1
            if not (match.group(2) or "").strip():
                scan.add("low", "suppression-without-reason", rel, number,
                         "Checkov skip has no reason",
                         "Add a reason after the check ID, in the form checkov:skip=<id>:<reason>, and an owner and expiry.")

    # Secrets are checked on raw text on purpose: a key in a comment still leaks.
    for pattern, label in SECRET_SHAPES:
        for match in pattern.finditer(raw):
            scan.add("critical", "hardcoded-secret", rel, line_of(match.start()), "Secret-shaped string in source",
                     "Matched a %s. Value not shown. Treat it as exposed: rotate it and remove it from history." % label)
    for match in GENERIC_SECRET_RE.finditer(raw):
        key, value = match.group(1), match.group(2)
        if "${" in value or NON_SECRET_KEY_RE.search(key):
            continue
        scan.add("high", "hardcoded-secret", rel, line_of(match.start()), "Literal value assigned to a secret-named key",
                 "Key '%s' holds a quoted literal. Value not shown. Move it to a managed secret store and rotate it if it was ever live." % key)

    for match in IAM_KEY_RE.finditer(masked):
        key = match.group(1)
        values = STRING_RE.findall(match.group(2))
        line = line_of(match.start())
        if key in ("Action", "actions"):
            if "*" in values:
                scan.add("critical", "iam-wildcard-action", rel, line, "IAM action is '*'",
                         "Grants every action. Replace with the specific actions the workload needs.")
            elif any(v.endswith(":*") for v in values):
                scan.add("high", "iam-service-wildcard-action", rel, line, "IAM action is a service wildcard",
                         "A 'service:*' pattern grants every action in that service. List the actions needed.")
        elif key in ("Resource", "resources"):
            if "*" in values:
                scan.add("high", "iam-wildcard-resource", rel, line, "IAM resource is '*'",
                         "Applies to every resource. Scope to the specific ARNs or names.")
        elif "*" in values:
            scan.add("high", "principal-wildcard", rel, line, "Principal is '*' (anyone)",
                     "Check for a condition that limits who can use this. Without one, the grant is public.")

    for match in PUBLIC_ACL_RE.finditer(masked):
        scan.add("critical", "public-acl", rel, line_of(match.start()), "Public bucket or object ACL",
                 "A public-read ACL exposes stored objects to anyone. Use private ACLs and an explicit, scoped policy.")
    for match in AUTH_ACL_RE.finditer(masked):
        scan.add("high", "authenticated-read-acl", rel, line_of(match.start()), "ACL grants read to all AWS accounts",
                 "authenticated-read lets any authenticated AWS principal read the object. Use a private ACL.")
    for match in ALL_USERS_RE.finditer(masked):
        scan.add("critical", "public-principal-gcp", rel, line_of(match.start()), "Grant to allUsers or allAuthenticatedUsers",
                 "A grant to a public principal makes the resource reachable without authentication. Confirm it is intended.")
    for match in PAB_RE.finditer(masked):
        scan.add("high", "public-access-block-disabled", rel, line_of(match.start()), "Public access block turned off",
                 "Disabling a public access block removes a guard against public policies or ACLs. Confirm the bucket must be public.")
    for match in ENC_RE.finditer(masked):
        scan.add("high", "encryption-disabled", rel, line_of(match.start()), "Encryption set to false",
                 "Stored data is not encrypted at rest. Enable encryption, preferably with a managed key.")
    for match in PROVISIONER_RE.finditer(masked):
        kind = match.group(1)
        if kind == "local-exec":
            scan.add("high", "provisioner-local-exec", rel, line_of(match.start()), "local-exec provisioner",
                     "Runs a command on the machine executing Terraform, with that machine's credentials. Replace with a provider resource where possible.")
        else:
            scan.add("medium", "provisioner-remote-exec", rel, line_of(match.start()), "remote-exec provisioner",
                     "Runs commands on a remote host. Prefer image baking or configuration management with review.")

    for block in find_blocks(masked):
        if block.kind == "resource" and block.labels:
            _check_resource(scan, masked, block, rel, line_of)
        elif block.kind == "data" and block.labels and block.labels[0] == "external":
            scan.add("high", "external-data-source", rel, line_of(block.head), "external data source runs a program",
                     "A data \"external\" block runs a program during plan. Review the program and its inputs.")
        elif block.kind == "module":
            _check_module(scan, masked, block, rel, line_of)
        elif block.kind == "terraform":
            _check_terraform(scan, masked, block, rel, line_of, full)


def _check_resource(scan: Scan, masked: str, block: Block, rel: str, line_of) -> None:
    rtype = block.labels[0]
    scan.resource_count += 1
    line = line_of(block.head)
    attrs = top_attrs(masked, block.body_start, block.body_end)

    if is_stateful(rtype):
        lifecycles = find_blocks(masked, "lifecycle", block.body_start, block.body_end)
        guarded = any(PREVENT_RE.search(masked, lc.body_start, lc.body_end) for lc in lifecycles)
        if not guarded:
            scan.add("high", "stateful-no-prevent-destroy", rel, line, "Stateful resource without prevent_destroy",
                     "%s holds data that is hard to recreate. Add lifecycle { prevent_destroy = true }." % rtype)

    if rtype in TAGGABLE_TYPES and "tags" not in attrs and "tags_all" not in attrs:
        scan.tag_candidates.append((rel, line, rtype))

    if rtype == "aws_security_group_rule" and val(attrs, "type") == "ingress":
        _check_ingress(scan, masked, block.body_start, block.body_end, rel, line)
    elif "ingress" in rtype:
        _check_ingress(scan, masked, block.body_start, block.body_end, rel, line)
    if rtype == "aws_security_group":
        for child in find_blocks(masked, "ingress", block.body_start, block.body_end):
            _check_ingress(scan, masked, child.body_start, child.body_end, rel, line_of(child.head))


def _check_ingress(scan: Scan, masked: str, start: int, end: int, rel: str, line: int) -> None:
    attrs = top_attrs(masked, start, end)
    cidrs: List[str] = []
    for key in CIDR_KEYS:
        if key in attrs:
            cidrs.extend(STRING_RE.findall(attrs[key][0]))
    if not OPEN_CIDRS.intersection(cidrs):
        return
    proto = (val(attrs, "protocol") or val(attrs, "ip_protocol") or "").lower()
    if proto in ("icmp", "icmpv6"):
        return
    if proto in ("-1", "all"):
        lo, hi = 0, 65535
    else:
        try:
            lo = int(val(attrs, "from_port") or "")
            hi = int(val(attrs, "to_port") or "")
        except ValueError:
            scan.add("medium", "public-ingress-unreadable-ports", rel, line, "Open-to-internet rule with unreadable ports",
                     "Ports are not literal numbers (for example a variable). Check the resolved values in the plan with plan_summary.py.")
            return
    if lo == hi and lo in WEB_PORTS:
        return
    span = str(lo) if lo == hi else "%d-%d" % (lo, hi)
    if (lo, hi) == (0, 65535):
        scan.add("critical", "public-ingress-all-ports", rel, line, "0.0.0.0/0 or ::/0 reaches all ports",
                 "Every port and protocol is open to the internet. Restrict to the specific port and source.")
        return
    data = ["%d %s" % (p, name) for p, name in sorted(DATA_PORTS.items()) if lo <= p <= hi]
    admin = ["%d %s" % (p, name) for p, name in sorted(ADMIN_PORTS.items()) if lo <= p <= hi]
    if data:
        scan.add("critical", "public-ingress-data-port", rel, line, "Data store port open to the internet",
                 "Open to 0.0.0.0/0 or ::/0 on %s, including %s. Put the store on a private network." % (span, ", ".join(data)))
    elif admin:
        scan.add("high", "public-ingress-admin-port", rel, line, "Admin port open to the internet",
                 "Open to 0.0.0.0/0 or ::/0 on %s, including %s. Use a bastion, VPN or session manager with identity." % (span, ", ".join(admin)))
    else:
        scan.add("medium", "public-ingress-non-web-port", rel, line, "Non-web port open to the internet",
                 "Open to 0.0.0.0/0 or ::/0 on %s, which is more than web ports 80 and 443. Confirm it is intended and documented." % span)


def _check_module(scan: Scan, masked: str, block: Block, rel: str, line_of) -> None:
    attrs = top_attrs(masked, block.body_start, block.body_end)
    source = val(attrs, "source")
    if source is None or source.startswith(("./", "../")):
        return
    if "ref=" in source or "version" in attrs:
        return
    scan.add("medium", "module-unpinned", rel, line_of(block.head), "Module source is not pinned",
             "Remote module without a version argument or ref=. Pin a version or commit so upgrades are deliberate.")


def _check_terraform(scan: Scan, masked: str, block: Block, rel: str, line_of, full: str) -> None:
    for backend in find_blocks(masked, "backend", block.body_start, block.body_end):
        scan.has_backend = True
        btype = backend.labels[0] if backend.labels else ""
        battrs = top_attrs(masked, backend.body_start, backend.body_end)
        line = line_of(backend.head)
        if btype == "local":
            scan.add("medium", "backend-local", rel, line, "Local backend: state is on this machine",
                     "Local state is not shared, locked or access-controlled. Use a remote backend.")
        elif btype == "s3":
            if "dynamodb_table" not in battrs and "use_lockfile" not in battrs:
                scan.add("medium", "backend-lock-not-visible", rel, line, "No state lock attribute visible on s3 backend",
                         "No dynamodb_table or use_lockfile found. Confirm locking in the backend documentation (not verified here).")
            if val(battrs, "encrypt") != "true":
                scan.add("medium", "backend-encryption-not-visible", rel, line, "No encrypt = true on s3 backend",
                         "State holds secrets. Confirm encryption in the backend documentation (argument not verified here).")
    for rp in find_blocks(masked, "required_providers", block.body_start, block.body_end):
        scan.provider_dirs.add(os.path.dirname(os.path.abspath(full)))
        entries = top_attrs(masked, rp.body_start, rp.body_end)
        for name, (value, offset) in entries.items():
            line = line_of(offset)
            if value.startswith("{"):
                match = VERSION_ATTR_RE.search(value)
                constraint = match.group(1) if match else ""
            else:
                constraint = val({"v": (value, 0)}, "v") or ""
            if not constraint.strip():
                scan.add("medium", "provider-unpinned", rel, line, "Provider has no version constraint",
                         "Provider '%s' has no version. Add a constraint such as ~> with the major version." % name)
            elif is_unbounded(constraint):
                scan.add("low", "provider-unbounded", rel, line, "Provider constraint has no upper bound",
                         "Provider '%s' uses '>=' with no upper bound, so a major upgrade can arrive unreviewed." % name)


def iter_scan_files(target: str, scan: Scan):
    if os.path.isfile(target):
        yield target
        return
    for dirpath, dirnames, filenames in os.walk(target):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(filenames):
            if not name.endswith(SCAN_SUFFIXES):
                continue
            full = os.path.join(dirpath, name)
            if os.path.islink(full):
                scan.skipped_links += 1
                continue
            if os.path.getsize(full) > MAX_FILE_BYTES:
                scan.skipped_large += 1
                continue
            yield full


def run_scan(target: str) -> Scan:
    root = target if os.path.isdir(target) else os.path.dirname(os.path.abspath(target))
    scan = Scan(os.path.abspath(root))
    for full in iter_scan_files(target, scan):
        scan.files_scanned += 1
        scan_file(scan, full, os.path.relpath(full, scan.root))

    if scan.resource_count and not scan.has_backend:
        scan.add("medium", "no-backend-block", "(all files)", 0, "No backend block in scanned files",
                 "If this is a root module, state may be local. Confirm state is remote, encrypted and locked (CI may configure it).")
    if not scan.default_tags:
        for rel, line, rtype in scan.tag_candidates:
            scan.add("low", "missing-tags", rel, line, "Taggable resource has no tags",
                     "%s has no tags argument and no provider default_tags was found. Add tags for owner, environment and cost centre." % rtype)
    for directory in sorted(scan.provider_dirs):
        if not os.path.isfile(os.path.join(directory, LOCK_FILE)):
            rel_dir = os.path.relpath(directory, scan.root)
            scan.add("low", "no-lock-file", rel_dir, 0, "No provider lock file next to required_providers",
                     "Commit %s so provider versions and hashes are fixed for every run." % LOCK_FILE)

    seen = set()
    unique = []
    for finding in scan.findings:
        key = (finding["rule"], finding["file"], finding["line"], finding["title"])
        if key not in seen:
            seen.add(key)
            unique.append(finding)
    unique.sort(key=lambda f: (RANK[f["severity"]], f["file"], f["line"], f["rule"]))
    scan.findings = unique
    return scan


LIMITS = [
    "Static text scan of .tf and .tfvars only: no modules fetched, no variables resolved, no data sources read, no cloud state.",
    "Comments are ignored. Directories .terraform, .git and node_modules are skipped (downloaded or third-party code).",
    "Symlinks are not followed. Files over 2 MB are skipped.",
    "Pattern rules are heuristics. Attribute names for public access, encryption and s3 backend locking were not verified against provider or backend documentation.",
    "Findings are Likely (source evidence). Confirm against the plan or the live resource before a severity is final.",
]


def build_report(scan: Scan, target: str, fail_on: str) -> dict:
    counts = {s: 0 for s in SEVERITIES}
    for finding in scan.findings:
        counts[finding["severity"]] += 1
    failing = [f for f in scan.findings if RANK[f["severity"]] <= RANK[fail_on]]
    return {
        "tool": "iac-audit tf_scan",
        "version": VERSION,
        "target": target,
        "files_scanned": scan.files_scanned,
        "skipped": {"symlinks": scan.skipped_links, "oversize": scan.skipped_large},
        "suppressions_found": scan.suppressions,
        "counts": counts,
        "fail_on": fail_on,
        "result": "FAIL" if failing else "PASS",
        "findings": scan.findings,
        "limits": LIMITS,
    }


def _location(finding: dict) -> str:
    return "%s:%d" % (finding["file"], finding["line"]) if finding["line"] else finding["file"]


def render_text(report: dict) -> str:
    lines = ["tf_scan: %d file(s) scanned, %d finding(s), %d suppression(s) found"
             % (report["files_scanned"], len(report["findings"]), report["suppressions_found"])]
    lines.append("  " + "  ".join("%s %d" % (s.capitalize(), report["counts"][s]) for s in SEVERITIES))
    for finding in report["findings"]:
        lines.append("[%s] %s  %s  %s" % (finding["severity"].capitalize(), _location(finding),
                                          finding["rule"], finding["title"]))
        lines.append("    " + finding["detail"])
    if not report["findings"]:
        lines.append("No findings for the checked rules.")
    lines.append("Result: %s (fail on %s or above)" % (report["result"], report["fail_on"]))
    lines.append("Limits:")
    lines.extend("  - " + item for item in report["limits"])
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Static, read-only scan of Terraform/OpenTofu .tf and .tfvars files. Never runs terraform.",
        epilog="Exit codes: 0 no finding at or above --fail-on, 1 finding at or above it, 2 usage error.")
    parser.add_argument("path", help="a directory of .tf/.tfvars files, or one such file")
    parser.add_argument("--out", metavar="FILE", help="also write the JSON report to FILE (the only file this script writes)")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="stdout format (default: text)")
    parser.add_argument("--fail-on", choices=SEVERITIES, default="high",
                        help="exit 1 when a finding is at or above this severity (default: high)")
    args = parser.parse_args(argv)

    if not os.path.exists(args.path):
        print("error: path does not exist", file=sys.stderr)
        return 2
    if os.path.isfile(args.path) and not args.path.endswith(SCAN_SUFFIXES):
        print("error: a single file must end in .tf or .tfvars", file=sys.stderr)
        return 2
    if args.out:
        if os.path.isdir(args.out):
            print("error: --out must be a file path, not a directory", file=sys.stderr)
            return 2
        if not os.path.isdir(os.path.dirname(os.path.abspath(args.out))):
            print("error: the directory for --out does not exist", file=sys.stderr)
            return 2

    scan = run_scan(args.path)
    report = build_report(scan, args.path, args.fail_on)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2)
            handle.write("\n")
    if args.format == "json":
        print(json.dumps(report, indent=2))
    else:
        print(render_text(report))
    return 1 if report["result"] == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
