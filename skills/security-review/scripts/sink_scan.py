#!/usr/bin/env python3
"""List candidate locations of dangerous sinks and secret-shaped strings for a security review.

Standard library only (Python 3.8+). Makes no network calls. Reads files under the
target directory. Writes a file only when --out is given, and then only that file.

The output is a list of LEADS, not findings. The reviewer must trace each lead from
its source (untrusted input) to its sink before reporting anything (see
references/method.md). Many leads are safe in context; many real issues are not
matched by any rule.

Secret values are never printed or written. A secret lead shows the file, the line
number and the rule only.

Exit codes: 0 no leads, 1 one or more leads, 2 usage error (bad target or --out).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

MAX_FILE_BYTES = 1_000_000
SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "vendor", "dist", "build",
    "target", "__pycache__", ".next", ".vercel", ".tox",
}
LANG_BY_EXT = {
    ".py": "python", ".js": "javascript", ".jsx": "javascript", ".mjs": "javascript",
    ".cjs": "javascript", ".ts": "javascript", ".tsx": "javascript", ".java": "java",
    ".go": "go", ".php": "php", ".rb": "ruby",
}
COMMENT_PREFIXES = {
    "python": ("#",), "ruby": ("#",), "php": ("#", "//"),
    "javascript": ("//", "/*", "*"), "java": ("//", "/*", "*"), "go": ("//", "/*"),
}
# A secret assignment whose matched text contains one of these is treated as a placeholder.
PLACEHOLDER_MARKERS = (
    "example", "placeholder", "changeme", "your", "xxxx", "dummy", "<", "${",
    "process.env", "os.environ",
)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    lang: str            # "any" for every text file, otherwise a key of COMMENT_PREFIXES
    pattern: "re.Pattern[str]"
    category: str
    strength: str        # high | medium | low: how dangerous the sink is on its own
    reason: str


@dataclass(frozen=True)
class Lead:
    path: str
    line: int
    rule: str
    category: str
    strength: str
    reason: str

    def as_dict(self) -> Dict[str, object]:
        return {
            "path": self.path, "line": self.line, "rule": self.rule,
            "category": self.category, "sink_strength": self.strength,
            "reason": self.reason,
        }


def _r(rule_id: str, lang: str, pattern: str, category: str, strength: str, reason: str) -> Rule:
    return Rule(rule_id, lang, re.compile(pattern), category, strength, reason)


SECRET_RULES: List[Rule] = [
    _r("SECRET-PRIVATE-KEY", "any",
       r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY",
       "hardcoded secret", "high", "private key block in a text file"),
    _r("SECRET-AWS-KEY-ID", "any", r"\bAKIA[0-9A-Z]{16}\b",
       "hardcoded secret", "high", "AWS access key ID shape"),
    _r("SECRET-GITHUB-TOKEN", "any", r"\bgh[pousr]_[A-Za-z0-9]{36}\b",
       "hardcoded secret", "high", "GitHub-style token shape"),
    _r("SECRET-ASSIGNMENT", "any",
       r"(?i)[\w-]*(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret)\w*\s*[:=]\s*['\"][^'\"\s]{8,}['\"]",
       "hardcoded secret", "medium", "credential-like name assigned a literal value"),
]

SINK_RULES: List[Rule] = [
    # Python
    _r("PY-CMD-SHELL-TRUE", "python", r"subprocess\.\w+\(.*shell\s*=\s*True",
       "OS command injection", "medium", "subprocess with shell=True: check whether request or stored data reaches the command string"),
    _r("PY-CMD-OS-SYSTEM", "python", r"\bos\.(system|popen)\(",
       "OS command injection", "medium", "shell execution: check whether input reaches the command string"),
    _r("PY-SQL-STRING-BUILD", "python", r"(?i)\.(execute|executemany|raw|text)\(\s*(f['\"]|['\"][^'\"]*['\"]\s*(%|\+)|.*\.format\()",
       "SQL injection", "medium", "SQL built from a string: check for parameter binding"),
    _r("PY-SQL-FSTRING-KEYWORD", "python", r"(?i)f['\"][^'\"]*\b(select|insert|update|delete|where)\b[^'\"]*\{",
       "SQL injection", "medium", "f-string with SQL keywords and an interpolation"),
    _r("PY-EVAL-EXEC", "python", r"(?<![\w.])(eval|exec)\(",
       "code execution", "medium", "dynamic code execution: check whether the argument can be influenced from outside"),
    _r("PY-DESER-NATIVE", "python", r"\bpickle\.(loads?|Unpickler)\(|\bmarshal\.loads?\(|\bshelve\.open\(",
       "unsafe deserialisation", "high", "native deserialisation: unsafe on data that can come from outside"),
    _r("PY-DESER-YAML-LOAD", "python", r"\byaml\.load\((?![^)]*SafeLoader)",
       "unsafe deserialisation", "medium", "yaml.load without a safe loader on the same line"),
    _r("PY-SSRF-OUTBOUND", "python", r"\b(requests|httpx)\.(get|post|put|patch|delete|head|request)\(|\burllib\.request\.urlopen\(",
       "SSRF", "low", "outbound request: check whether the URL or host can be influenced from outside"),
    _r("PY-PATH-FROM-INPUT", "python", r"\bopen\(.*\b(request|params|args|form|query|filename|path)\b",
       "path traversal", "low", "file open with a name that may come from input: check normalisation and a base directory"),
    _r("PY-XSS-MARK-SAFE", "python", r"\bmark_safe\(|\bMarkup\(|\|\s*safe\b",
       "XSS and output encoding", "medium", "output marked as trusted HTML: check where the content comes from"),
    _r("PY-TEMPLATE-FROM-STRING", "python", r"\brender_template_string\(|\bjinja2\.Template\(",
       "template injection", "medium", "template built from a string: check whether input becomes template source"),
    _r("PY-CRYPTO-WEAK-HASH", "python", r"\bhashlib\.(md5|sha1)\(",
       "crypto misuse", "low", "MD5 or SHA-1: acceptable for checksums, not for passwords or signatures"),
    _r("PY-CRYPTO-NON-CSPRNG", "python", r"\brandom\.(random|randint|choice|randrange|getrandbits)\(",
       "crypto misuse", "low", "non-cryptographic random: check whether it makes a token, key, nonce or reset code"),
    _r("PY-TLS-VERIFY-OFF", "python", r"\bverify\s*=\s*False",
       "transport security", "medium", "certificate verification disabled"),
    _r("PY-LOG-SENSITIVE", "python", r"(?i)\b(log|logger|logging|print)\w*\(.*\b(password|passwd|token|secret|authorization|cookie|session)\b",
       "sensitive data in logs", "medium", "log call names a sensitive value: check what is logged"),
    # JavaScript and TypeScript
    _r("JS-XSS-HTML-SINK", "javascript", r"\.(innerHTML|outerHTML)\s*=(?!=)|dangerouslySetInnerHTML|\bdocument\.write(ln)?\(|insertAdjacentHTML\(",
       "XSS and output encoding", "medium", "HTML sink: check whether the value can contain attacker-controlled markup"),
    _r("JS-EVAL", "javascript", r"(?<![\w.])eval\(|\bnew Function\(|\b(setTimeout|setInterval)\(\s*['\"`]",
       "code execution", "high", "string evaluated as code"),
    _r("JS-CMD-EXEC", "javascript", r"\bchild_process\b|(?<![\w.])exec(Sync)?\(",
       "OS command injection", "medium", "process execution: check whether input reaches the command string"),
    _r("JS-SQL-BUILD", "javascript", r"\.(query|raw)\(\s*`[^`]*\$\{|\.(query|raw)\(\s*['\"][^'\"]*['\"]\s*\+",
       "SQL injection", "medium", "SQL built from a template or concatenation: check for parameter binding"),
    _r("JS-SSRF-OUTBOUND", "javascript", r"(?<![\w.])fetch\(\s*[^'\"`\s)]|\baxios\.(get|post|put|patch|delete|request)\(\s*[^'\"`\s)]|\bhttps?\.request\(",
       "SSRF", "low", "outbound request with a non-literal URL: check whether input chooses the host"),
    _r("JS-DESER-UNSAFE", "javascript", r"\bunserialize\(|\bnode-serialize\b",
       "unsafe deserialisation", "high", "deserialisation of a serialised object graph"),
    _r("JS-JWT-DECODE", "javascript", r"\bjwt\.decode\(",
       "authentication", "medium", "token decoded without verification: confirm a verify call follows before any trust decision"),
    _r("JS-CRYPTO-WEAK", "javascript", r"createHash\(\s*['\"](md5|sha1)['\"]\s*\)|\bMath\.random\(",
       "crypto misuse", "low", "weak hash, or non-cryptographic random: check the use"),
    _r("JS-TLS-VERIFY-OFF", "javascript", r"rejectUnauthorized\s*:\s*false",
       "transport security", "medium", "certificate verification disabled"),
    _r("JS-LOG-SENSITIVE", "javascript", r"(?i)console\.(log|info|debug|warn|error)\(.*\b(password|passwd|token|secret|authorization|cookie)\b",
       "sensitive data in logs", "medium", "console call names a sensitive value"),
    # Java
    _r("JAVA-SQL-CONCAT", "java", r"\b(executeQuery|executeUpdate|execute|createQuery|createNativeQuery|prepareStatement)\(\s*\"[^\"]*\"\s*\+",
       "SQL injection", "medium", "SQL built by concatenation: check for bound parameters"),
    _r("JAVA-CMD-EXEC", "java", r"Runtime\.getRuntime\(\)\.exec\(|new ProcessBuilder\(",
       "OS command injection", "medium", "process execution: check whether input reaches the arguments"),
    _r("JAVA-DESER-OBJECT-STREAM", "java", r"new ObjectInputStream\(|\.readObject\(\)",
       "unsafe deserialisation", "high", "Java native deserialisation"),
    _r("JAVA-PATH-FROM-PARAM", "java", r"new File\(.*(getParameter|getHeader)\(",
       "path traversal", "medium", "file path built from a request value"),
    _r("JAVA-CRYPTO-WEAK", "java", r"MessageDigest\.getInstance\(\s*\"(MD5|SHA-?1)\"|Cipher\.getInstance\(\s*\"(DES|AES)\"\s*\)|new Random\(",
       "crypto misuse", "low", "weak algorithm, default cipher mode, or non-cryptographic random"),
    _r("JAVA-SSRF-OUTBOUND", "java", r"new URL\(|openConnection\(",
       "SSRF", "low", "outbound connection: check whether input chooses the URL"),
    # Go
    _r("GO-SQL-BUILD", "go", r"\.(Query|QueryRow|Exec|QueryContext|ExecContext)\(.*(fmt\.Sprintf\(|\+)",
       "SQL injection", "medium", "SQL built with Sprintf or concatenation: check for placeholders"),
    _r("GO-CMD-SHELL", "go", r"exec\.Command\(\s*\"(sh|bash|cmd|powershell)\"|exec\.Command\(.*\+",
       "OS command injection", "medium", "shell or concatenated command: check whether input reaches it"),
    _r("GO-SSRF-OUTBOUND", "go", r"\bhttp\.(Get|Post|Head)\(|\bhttp\.NewRequest(WithContext)?\(",
       "SSRF", "low", "outbound request: check whether input chooses the URL"),
    _r("GO-PATH-FROM-REQUEST", "go", r"\bos\.(Open|OpenFile|ReadFile)\(.*(FormValue|URL\.Query\(|Form\.Get)",
       "path traversal", "medium", "file opened with a request value: check cleaning and a base directory"),
    _r("GO-CRYPTO-WEAK", "go", r"\"math/rand\"|\b(md5|sha1)\.New\(",
       "crypto misuse", "low", "non-cryptographic random or weak hash: check the use"),
    _r("GO-TLS-VERIFY-OFF", "go", r"InsecureSkipVerify:\s*true",
       "transport security", "high", "certificate verification disabled"),
    _r("GO-LOG-SENSITIVE", "go", r"(?i)\blog\.(Print|Printf|Println|Fatal)\w*\(.*\b(password|token|secret|authorization)\b",
       "sensitive data in logs", "medium", "log call names a sensitive value"),
    # PHP
    _r("PHP-EXEC-CALL", "php", r"\b(eval|system|exec|shell_exec|passthru|popen|proc_open)\s*\(",
       "code or OS command execution", "medium", "execution function: check whether input reaches it"),
    _r("PHP-SQL-INTERPOLATION", "php", r"\b(mysqli_query|pg_query)\s*\(\s*[\"'][^\"']*\$|->(query|exec)\s*\(\s*[\"'][^\"']*\$",
       "SQL injection", "medium", "SQL string interpolates a variable"),
    _r("PHP-XSS-ECHO-REQUEST", "php", r"\becho\s+.*\$_(GET|POST|REQUEST|COOKIE)\b",
       "XSS and output encoding", "medium", "request value echoed without encoding"),
    _r("PHP-DESER-UNSERIALIZE", "php", r"\bunserialize\s*\(",
       "unsafe deserialisation", "high", "PHP unserialize: unsafe on untrusted data"),
    _r("PHP-PATH-INCLUDE-REQUEST", "php", r"\b(include|require)(_once)?\s*\(?\s*\$_(GET|POST|REQUEST)\b",
       "path traversal and code inclusion", "high", "include or require from a request value"),
    # Ruby
    _r("RUBY-CMD-INTERPOLATION", "ruby", r"\b(system|exec|spawn)\s*\(?.*#\{|%x\(|`[^`]*#\{",
       "OS command injection", "medium", "shell execution with interpolation"),
    _r("RUBY-EVAL", "ruby", r"(?<![\w.])(eval|instance_eval|class_eval)\(",
       "code execution", "medium", "dynamic code evaluation"),
    _r("RUBY-DESER", "ruby", r"\bMarshal\.load\(|\bYAML\.(load|unsafe_load)\(",
       "unsafe deserialisation", "medium", "Ruby deserialisation: check the loader and its safety setting for the version in use"),
    _r("RUBY-SQL-INTERPOLATION", "ruby", r"(where|find_by_sql|execute|select_all)\(\s*\"[^\"]*#\{",
       "SQL injection", "medium", "SQL string with interpolation"),
    _r("RUBY-XSS-HTML-SAFE", "ruby", r"\.html_safe\b|\braw\(",
       "XSS and output encoding", "medium", "output marked as trusted HTML"),
    _r("RUBY-SSRF-OUTBOUND", "ruby", r"\bNet::HTTP\.(get|post|start)\b|\bURI\.open\(",
       "SSRF", "low", "outbound request: check whether input chooses the URL"),
]


def is_placeholder(matched: str) -> bool:
    lowered = matched.lower()
    return any(marker in lowered for marker in PLACEHOLDER_MARKERS)


def scan_text(rel: str, text: str, lang: Optional[str]) -> List[Lead]:
    """Return leads for one file. Secret rules run on every text file, sink rules on code only."""
    leads: List[Lead] = []
    prefixes: Tuple[str, ...] = COMMENT_PREFIXES.get(lang, ()) if lang else ()
    for number, line in enumerate(text.splitlines(), start=1):
        for rule in SECRET_RULES:
            match = rule.pattern.search(line)
            if not match:
                continue
            if rule.rule_id == "SECRET-ASSIGNMENT" and is_placeholder(match.group(0)):
                continue
            leads.append(Lead(rel, number, rule.rule_id, rule.category, rule.strength, rule.reason))
        if lang is None or line.strip().startswith(prefixes):
            continue
        for rule in SINK_RULES:
            if rule.lang == lang and rule.pattern.search(line):
                leads.append(Lead(rel, number, rule.rule_id, rule.category, rule.strength, rule.reason))
    return leads


def collect_files(target: Path) -> Tuple[List[Path], List[str]]:
    """Return files to consider and the relative paths of skipped directories."""
    files: List[Path] = []
    skipped: List[str] = []
    for dirpath, dirnames, filenames in os.walk(target, followlinks=False):
        kept = []
        for name in sorted(dirnames):
            if name in SKIP_DIRS:
                skipped.append(Path(dirpath, name).relative_to(target).as_posix())
            else:
                kept.append(name)
        dirnames[:] = kept
        for name in sorted(filenames):
            files.append(Path(dirpath, name))
    return files, skipped


def scan_target(target: Path) -> Tuple[List[Lead], int, List[str]]:
    files, skipped = collect_files(target)
    leads: List[Lead] = []
    scanned = 0
    for path in files:
        if path.is_symlink() or not path.is_file():
            continue
        if path.stat().st_size > MAX_FILE_BYTES:
            continue
        data = path.read_bytes()
        if b"\x00" in data[:8000]:
            continue  # binary file
        text = data.decode("utf-8", errors="replace")
        rel = path.relative_to(target).as_posix()
        leads.extend(scan_text(rel, text, LANG_BY_EXT.get(path.suffix.lower())))
        scanned += 1
    leads.sort(key=lambda lead: (lead.path, lead.line, lead.rule))
    return leads, scanned, sorted(skipped)


def build_report(target: str, leads: List[Lead], scanned: int, skipped: List[str]) -> Dict[str, object]:
    return {
        "scanner": "sink_scan.py",
        "target": target,
        "files_scanned": scanned,
        "skipped_directories": skipped,
        "note": "Leads are candidates to trace, not findings. Secret values are never included.",
        "leads": [lead.as_dict() for lead in leads],
    }


def render_text(leads: List[Lead], scanned: int, skipped: List[str]) -> str:
    lines = [
        f"{lead.path}:{lead.line}  [{lead.category}] {lead.rule} "
        f"(sink strength: {lead.strength}) {lead.reason}"
        for lead in leads
    ]
    files_with_leads = len({lead.path for lead in leads})
    lines.append("")
    lines.append(
        f"{len(leads)} lead(s) in {files_with_leads} file(s); {scanned} file(s) scanned."
    )
    if skipped:
        lines.append("Skipped directories (not scanned): " + ", ".join(skipped))
    lines.append("Leads are not findings: trace each one from source to sink before reporting. "
                 "Secret values are never shown; open the file and line to check.")
    return "\n".join(lines) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "List candidate locations of dangerous sinks and secret-shaped strings "
            "in a directory, for a security review. Read-only; no network."
        ),
        epilog=(
            "Exit codes: 0 no leads, 1 leads found, 2 usage error. "
            "Skipped directories: " + ", ".join(sorted(SKIP_DIRS)) + "."
        ),
    )
    parser.add_argument("target", help="directory to scan (the repository or module under review)")
    parser.add_argument(
        "--out", metavar="FILE",
        help="also write the leads as JSON to FILE. This is the only file the script writes.",
    )
    args = parser.parse_args(argv)

    target = Path(args.target)
    if not target.is_dir():
        print(f"error: not a directory: {args.target}", file=sys.stderr)
        return 2
    if args.out and Path(args.out).is_dir():
        print(f"error: --out is a directory: {args.out}", file=sys.stderr)
        return 2

    leads, scanned, skipped = scan_target(target)
    if args.out:
        report = build_report(args.target, leads, scanned, skipped)
        try:
            Path(args.out).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write --out file: {exc}", file=sys.stderr)
            return 2
    sys.stdout.write(render_text(leads, scanned, skipped))
    return 1 if leads else 0


if __name__ == "__main__":
    sys.exit(main())
