#!/usr/bin/env python3
"""Classify a proposed cloud or cluster CLI command as read-only, mutating or unknown.

Run this before every audit command. Supported CLIs: aws, az, gcloud, kubectl,
terraform, vercel. The rule is default deny: a command is read-only only when it
matches a known read verb and nothing refused. Mutating verbs, unrecognised verbs,
secret-value reads, shell operators and unsupported CLIs all exit non-zero.

Standard library only (Python 3.8+). Writes nothing and makes no network calls.

Usage:
    python3 cmd_guard.py "aws ec2 describe-volumes --filters Name=status,Values=available"
    python3 cmd_guard.py --json "kubectl apply -f deploy.yaml"

Exit codes:
    0  read-only: may run under a read-only credential
    1  mutating: do not run
    3  unknown or refused: do not run (includes secret reads and compound commands)
    2  usage error

This is a filter against mistakes, not a security boundary. The read-only
credential is the boundary; this script stops an agent from issuing a write by accident.
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

READ_ONLY = "read-only"
MUTATING = "mutating"
UNKNOWN = "unknown"
EXIT_CODES = {READ_ONLY: 0, MUTATING: 1, UNKNOWN: 3}
USAGE_EXIT = 2

SUPPORTED = ("aws", "az", "gcloud", "kubectl", "terraform", "vercel")
HELP_TOKENS = {"--help", "-h", "-help", "--version", "-version"}

# Flags that consume the next token as their value. Only set where the list is known;
# for az, gcloud and vercel the verb scan below is used instead, so a value that looks
# like a verb makes the result ambiguous and therefore unknown.
VALUE_FLAGS: Dict[str, Set[str]] = {
    "aws": {
        "--profile", "--region", "--output", "--endpoint-url", "--query", "--color",
        "--ca-bundle", "--cli-connect-timeout", "--cli-read-timeout", "--cli-binary-format",
        "--page-size", "--max-items", "--starting-token", "--cli-input-json",
    },
    "kubectl": {
        "-n", "--namespace", "--context", "--kubeconfig", "-s", "--server", "--as",
        "--as-group", "--cluster", "--user", "--token", "--certificate-authority",
        "--request-timeout", "-l", "--selector", "-o", "--output", "-f", "--filename",
        "-c", "--container", "--field-selector", "-L", "--label-columns", "--sort-by",
        "-p", "--patch", "--type", "--template", "--for", "--timeout", "--image",
        "--replicas",
    },
    "az": set(),
    "gcloud": set(),
    "terraform": set(),
    "vercel": set(),
}

AWS_READ_PREFIXES = ("describe-", "get-", "list-", "lookup-", "batch-get-", "validate-")
AWS_MUTATING_PREFIXES = (
    "create-", "update-", "delete-", "put-", "attach-", "detach-", "modify-", "run-",
    "start-", "stop-", "terminate-", "reboot-", "publish-", "tag-", "untag-",
    "associate-", "disassociate-", "enable-", "disable-", "set-", "add-", "remove-",
    "register-", "deregister-", "reset-", "restore-", "revoke-", "authorize-",
    "import-", "send-", "batch-write-", "copy-", "rotate-", "cancel-", "purge-",
    "deploy-", "apply-",
)
AWS_MUTATING_EXACT = {"invoke"}  # lambda invoke runs customer code
S3_READ = {"ls"}
S3_MUTATING = {"cp", "mv", "rm", "sync", "mb", "rb"}

AZ_READ = {"list", "show", "summarize", "exists"}
AZ_MUTATING = {
    "create", "delete", "update", "set", "add", "remove", "start", "stop", "restart",
    "deploy", "purge", "assign", "reset", "import", "export", "upload", "move", "enable",
    "disable", "reboot", "resize", "scale", "invoke", "run", "cancel", "rotate",
    "regenerate", "lock", "unlock", "sync", "install", "uninstall", "login", "logout",
    "register", "unregister", "approve", "reject", "restore", "recover", "submit",
    "publish", "apply", "renew", "clear", "failover",
}

GCLOUD_READ = {"list", "describe", "get-iam-policy", "get-value"}
GCLOUD_MUTATING = {
    "create", "delete", "update", "add-iam-policy-binding", "remove-iam-policy-binding",
    "set-iam-policy", "set", "add", "remove", "enable", "disable", "start", "stop", "reset",
    "resize", "deploy", "reboot", "import", "export", "submit", "clear", "undelete",
    "restore", "move", "rename", "cp", "rsync", "mv", "rm", "sync", "login", "revoke",
    "activate-service-account",
}

KUBECTL_READ = {
    "get", "describe", "explain", "logs", "top", "version", "api-resources",
    "api-versions", "cluster-info", "wait",
}
KUBECTL_MUTATING = {
    "apply", "create", "delete", "edit", "patch", "replace", "scale", "annotate", "label",
    "expose", "run", "exec", "cp", "debug", "attach", "port-forward", "drain", "cordon",
    "uncordon", "taint", "autoscale", "certificate", "set",
}
KUBECTL_CONFIG_READ = {"view", "current-context", "get-contexts"}
KUBECTL_ROLLOUT_READ = {"status", "history"}
KUBECTL_ROLLOUT_MUTATING = {"restart", "undo", "pause", "resume"}
KUBECTL_SECRET_NAMES = {"secret", "secrets"}

TF_MUTATING_SUB = {
    "init", "apply", "destroy", "import", "refresh", "taint", "untaint", "login",
    "logout", "force-unlock", "get",
}
TF_READ_SUB = {"version", "validate", "plan", "graph"}

VERCEL_READ = {"ls", "list", "inspect", "logs", "whoami"}
VERCEL_MUTATING = {
    "deploy", "rm", "remove", "promote", "rollback", "alias", "redeploy", "add", "pull",
    "link", "unlink", "build", "login", "logout", "update", "set",
}

# Refused even though the verb looks like a read. Each rule: CLI, positional words that
# must appear in order, flags that must be present, reason. Secret values are never
# printed during an audit (see references/safety-and-evidence.md).
REFUSED_RULES: List[Tuple[str, Tuple[str, ...], Tuple[str, ...], str]] = [
    ("aws", ("secretsmanager", "get-secret-value"), (), "reads a secret value"),
    ("aws", ("ssm", "get-parameter"), ("--with-decryption",), "decrypts a parameter value"),
    ("aws", ("ssm", "get-parameters"), ("--with-decryption",), "decrypts parameter values"),
    ("aws", ("ssm", "get-parameters-by-path"), ("--with-decryption",), "decrypts parameter values"),
    ("aws", ("configure", "get"), (), "can print credential values; use --profile or --region instead"),
    ("aws", ("sts", "get-session-token"), (), "issues new credentials"),
    ("aws", ("sts", "get-federation-token"), (), "issues new credentials"),
    ("aws", ("ecr", "get-login-password"), (), "issues a registry password"),
    ("aws", ("ecr", "get-authorization-token"), (), "issues a registry token"),
    ("aws", ("eks", "get-token"), (), "issues a bearer token"),
    ("aws", ("lightsail", "get-instance-access-details"), (), "returns access credentials"),
    ("aws", ("ec2", "get-password-data"), (), "returns an instance password blob"),
    ("aws", ("s3api", "get-object"), (), "downloads an object to a local file; needs explicit approval"),
    ("az", ("get-access-token",), (), "prints an access token"),
    ("az", ("keyvault", "secret", "show"), (), "prints a secret value"),
    ("az", ("storage", "account", "keys", "list"), (), "lists storage account keys"),
    ("az", ("appsettings", "list"), (), "can list app settings that hold secret values"),
    ("gcloud", ("secrets", "versions", "access"), (), "prints a secret value"),
    ("gcloud", ("print-access-token",), (), "prints an access token"),
    ("gcloud", ("print-identity-token",), (), "prints an identity token"),
    ("terraform", ("state", "show"), (), "prints state values, which can include secrets"),
    ("terraform", ("state", "pull"), (), "prints the whole state, which can include secrets"),
]


@dataclass
class Verdict:
    verdict: str
    cli: str = ""
    verb: str = ""
    reason: str = ""
    notes: List[str] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return EXIT_CODES[self.verdict]


def shell_hazard(text: str) -> Optional[str]:
    """Return a reason when the command has unquoted operators or expansions, else None.

    Single-quoted text is literal, so a JMESPath query such as ``'[?a==`x`]'`` passes.
    Double-quoted text still expands $ and backticks, so those are refused there.
    """
    quote: Optional[str] = None
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if quote == "'":
            if c == "'":
                quote = None
        elif c == "\\":
            i += 2
            continue
        elif quote == '"':
            if c == '"':
                quote = None
            elif c in "`$":
                return "command substitution or variable expansion inside double quotes"
        else:
            if c == "#" and (i == 0 or text[i - 1] in " \t"):
                break  # the shell ignores the rest of the line, so the scan stops here too
            if c in "'\"":
                quote = c
            elif c in ";&|<>\n`(":
                return f"unquoted shell operator {c!r}"
            elif c == "$":
                return "variable expansion; write the literal value"
        i += 1
    if quote is not None:
        return "unbalanced quotes"
    return None


def split_args(tokens: Sequence[str], value_flags: Set[str]) -> Tuple[List[str], List[Tuple[str, Optional[str]]]]:
    """Separate positional words from flags. Flags are (name, value-or-None)."""
    positionals: List[str] = []
    flags: List[Tuple[str, Optional[str]]] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.startswith("-") and tok != "-":
            name, eq, value = tok.partition("=")
            if eq:
                flags.append((name, value))
            elif name in value_flags and i + 1 < len(tokens):
                i += 1
                flags.append((name, tokens[i]))
            else:
                flags.append((name, None))
        else:
            positionals.append(tok)
        i += 1
    return positionals, flags


def _has_in_order(words: Sequence[str], seq: Sequence[str]) -> bool:
    it = iter(words)
    return all(item in it for item in seq)


def _refused(cli: str, positionals: List[str], flags: List[Tuple[str, Optional[str]]]) -> Optional[str]:
    lowered = [p.lower() for p in positionals]
    flag_names = {name for name, _ in flags}
    for rule_cli, seq, required_flags, reason in REFUSED_RULES:
        if rule_cli != cli:
            continue
        if _has_in_order(lowered, seq) and all(f in flag_names for f in required_flags):
            return reason
    return None


def _scan_verbs(cli: str, positionals: List[str], read: Set[str], mutating: Set[str]) -> Verdict:
    hits: List[Tuple[str, str]] = []
    for tok in positionals:
        if tok in read:
            hits.append((tok, READ_ONLY))
        elif tok in mutating:
            hits.append((tok, MUTATING))
    if not hits:
        return Verdict(UNKNOWN, cli, reason="no recognised verb; default deny")
    kinds = {kind for _, kind in hits}
    verbs = ", ".join(sorted({tok for tok, _ in hits}))
    if len(kinds) > 1:
        return Verdict(UNKNOWN, cli, verb=verbs,
                       reason="read and mutating words both appear; refusing as ambiguous")
    if kinds == {MUTATING}:
        return Verdict(MUTATING, cli, verb=verbs, reason=f"mutating verb: {verbs}")
    return Verdict(READ_ONLY, cli, verb=verbs, reason=f"read verb: {verbs}")


def classify_aws(positionals: List[str], flags: List[Tuple[str, Optional[str]]]) -> Verdict:
    if positionals[:1] == ["help"]:
        return Verdict(READ_ONLY, "aws", "help", "help text only; no request sent")
    if len(positionals) < 2:
        return Verdict(UNKNOWN, "aws", reason="needs a service and an operation; default deny")
    service, op = positionals[0].lower(), positionals[1].lower()
    if service == "s3":
        if op in S3_READ:
            return Verdict(READ_ONLY, "aws", f"s3 {op}", "s3 listing")
        if op in S3_MUTATING:
            return Verdict(MUTATING, "aws", f"s3 {op}", f"s3 {op} writes or deletes objects or buckets")
        return Verdict(UNKNOWN, "aws", f"s3 {op}", "s3 operation not on the read allowlist; default deny")
    if op.startswith(AWS_READ_PREFIXES):
        note = []
        if service == "iam" and op == "get-credential-report":
            note.append("generates a credential report; read-only in effect")
        return Verdict(READ_ONLY, "aws", f"{service} {op}", f"read operation '{op}'", note)
    if op in AWS_MUTATING_EXACT or op.startswith(AWS_MUTATING_PREFIXES):
        return Verdict(MUTATING, "aws", f"{service} {op}", f"mutating operation '{op}'")
    return Verdict(UNKNOWN, "aws", f"{service} {op}", "operation not on the read allowlist; default deny")


def classify_az(positionals: List[str]) -> Verdict:
    verdict = _scan_verbs("az", positionals, AZ_READ, AZ_MUTATING)
    if verdict.verdict == READ_ONLY and "summarize" in verdict.verb:
        verdict.notes.append("policy state summarize is UNVERIFIED; check with --help before use")
    return verdict


def classify_gcloud(positionals: List[str]) -> Verdict:
    return _scan_verbs("gcloud", positionals, GCLOUD_READ, GCLOUD_MUTATING)


def classify_vercel(positionals: List[str]) -> Verdict:
    verdict = _scan_verbs("vercel", positionals, VERCEL_READ, VERCEL_MUTATING)
    verdict.notes.append("vercel verb set is UNVERIFIED; check with --help before use")
    if verdict.verdict == READ_ONLY and "logs" in verdict.verb:
        verdict.notes.append("logs can contain secrets; redact before quoting")
    return verdict


def _kubectl_output(tokens: Sequence[str]) -> Optional[str]:
    for i, tok in enumerate(tokens):
        if tok in ("-o", "--output") and i + 1 < len(tokens):
            return tokens[i + 1]
        if tok.startswith("--output="):
            return tok.split("=", 1)[1]
        if tok.startswith("-o") and not tok.startswith("--") and len(tok) > 2:
            return tok[2:].lstrip("=")
    return None


def classify_kubectl(positionals: List[str], raw_args: Sequence[str]) -> Verdict:
    if not positionals:
        return Verdict(UNKNOWN, "kubectl", reason="no verb; default deny")
    verb, rest = positionals[0], positionals[1:]
    if verb == "help":
        return Verdict(READ_ONLY, "kubectl", "help", "help text only; no request sent")
    if verb == "auth":
        sub = rest[0] if rest else ""
        if sub == "can-i":
            return Verdict(READ_ONLY, "kubectl", "auth can-i", "access review; reads RBAC")
        if sub == "reconcile":
            return Verdict(MUTATING, "kubectl", "auth reconcile", "changes RBAC objects")
        return Verdict(UNKNOWN, "kubectl", f"auth {sub}".strip(), "auth subcommand not on the allowlist")
    if verb == "config":
        sub = rest[0] if rest else ""
        if sub in KUBECTL_CONFIG_READ:
            return Verdict(READ_ONLY, "kubectl", f"config {sub}", "reads kubeconfig",
                           ["config view may show certificate data; redact before quoting"])
        if sub.startswith(("set", "use-context", "delete", "rename")):
            return Verdict(MUTATING, "kubectl", f"config {sub}", "changes kubeconfig")
        return Verdict(UNKNOWN, "kubectl", f"config {sub}".strip(), "config subcommand not on the allowlist")
    if verb == "rollout":
        sub = rest[0] if rest else ""
        if sub in KUBECTL_ROLLOUT_READ:
            return Verdict(READ_ONLY, "kubectl", f"rollout {sub}", "reads rollout state")
        if sub in KUBECTL_ROLLOUT_MUTATING:
            return Verdict(MUTATING, "kubectl", f"rollout {sub}", "restarts or changes a workload")
        return Verdict(UNKNOWN, "kubectl", f"rollout {sub}".strip(), "rollout subcommand not on the allowlist")
    if verb in KUBECTL_READ:
        words = {w for r in rest for w in r.lower().replace("/", ",").split(",")}
        if verb in ("get", "describe") and words & KUBECTL_SECRET_NAMES:
            if verb == "describe":
                return Verdict(UNKNOWN, "kubectl", verb, "refused: describe on secrets is not allowed")
            output = _kubectl_output(raw_args)
            if output in (None, "name"):
                return Verdict(READ_ONLY, "kubectl", verb, "read verb on secret names only",
                               ["lists secret names, types and counts; never add -o yaml or json"])
            return Verdict(UNKNOWN, "kubectl", verb, f"refused: output '{output}' would print secret values")
        notes = ["logs can contain secrets; redact before quoting"] if verb == "logs" else []
        return Verdict(READ_ONLY, "kubectl", verb, f"read verb '{verb}'", notes)
    if verb in KUBECTL_MUTATING:
        return Verdict(MUTATING, "kubectl", verb, f"mutating verb '{verb}'")
    return Verdict(UNKNOWN, "kubectl", verb, "verb not on the allowlist; default deny")


def classify_terraform(positionals: List[str], flags: List[Tuple[str, Optional[str]]]) -> Verdict:
    if not positionals:
        return Verdict(UNKNOWN, "terraform", reason="no subcommand; default deny")
    sub = positionals[0]
    flag_names = {name for name, _ in flags}
    second = positionals[1] if len(positionals) > 1 else ""
    if sub == "fmt":
        if "-check" in flag_names:
            return Verdict(READ_ONLY, "terraform", "fmt -check", "format check; writes nothing")
        return Verdict(MUTATING, "terraform", "fmt", "fmt rewrites files unless -check is given")
    if sub == "show":
        if "-json" in flag_names and len(positionals) >= 2:
            return Verdict(READ_ONLY, "terraform", "show -json", "reads a saved plan file",
                           ["the plan file contains sensitive values; keep it in an ephemeral directory"])
        return Verdict(UNKNOWN, "terraform", "show",
                       "show without -json and a file may print sensitive values; default deny")
    if sub in TF_READ_SUB:
        notes: List[str] = []
        if sub in ("validate", "plan"):
            notes.append("runs provider code; use a disposable sandbox")
        if sub == "plan" and "-out" in flag_names:
            notes.append("writes a plan file that may contain secrets; keep it in an ephemeral directory")
        return Verdict(READ_ONLY, "terraform", sub, f"read subcommand '{sub}'", notes)
    if sub == "providers":
        if second == "lock":
            return Verdict(MUTATING, "terraform", "providers lock", "writes the dependency lock file")
        return Verdict(READ_ONLY, "terraform", "providers", "lists provider requirements")
    if sub == "state":
        if second == "list":
            return Verdict(READ_ONLY, "terraform", "state list", "lists resource addresses")
        if second in ("rm", "mv", "push", "replace-provider"):
            return Verdict(MUTATING, "terraform", f"state {second}", "changes state")
        return Verdict(UNKNOWN, "terraform", f"state {second}".strip(), "state subcommand not on the allowlist")
    if sub == "workspace":
        if second in ("list", "show"):
            return Verdict(READ_ONLY, "terraform", f"workspace {second}", "reads workspace names")
        if second in ("new", "select", "delete"):
            return Verdict(MUTATING, "terraform", f"workspace {second}", "changes the active or stored workspace")
        return Verdict(UNKNOWN, "terraform", f"workspace {second}".strip(), "workspace subcommand not on the allowlist")
    if sub in TF_MUTATING_SUB:
        reason = f"mutating subcommand '{sub}'"
        if sub == "init":
            reason += "; writes .terraform and downloads providers, so run only in a sandbox"
        return Verdict(MUTATING, "terraform", sub, reason)
    return Verdict(UNKNOWN, "terraform", sub, "subcommand not on the allowlist; default deny")


def classify(command: str) -> Verdict:
    """Classify one command string. Pure function: no I/O."""
    text = command.strip()
    if not text:
        return Verdict(UNKNOWN, reason="empty command; default deny")
    hazard = shell_hazard(text)
    if hazard:
        return Verdict(UNKNOWN, reason=f"{hazard}; run each command alone with literal arguments")
    try:
        tokens = shlex.split(text, comments=True)
    except ValueError as exc:
        return Verdict(UNKNOWN, reason=f"cannot parse command: {exc}")
    if tokens and tokens[0] == "rtk":
        tokens = tokens[1:]
    if not tokens:
        return Verdict(UNKNOWN, reason="empty command after comments; default deny")
    cli, args = tokens[0], tokens[1:]
    if cli not in SUPPORTED:
        hint = ""
        if "=" in cli:
            hint = "; pass --profile or --region instead of environment prefixes"
        return Verdict(UNKNOWN, cli=cli,
                       reason=f"'{cli}' is not a supported CLI (bare names only: {', '.join(SUPPORTED)}); default deny{hint}")

    positionals, flags = split_args(args, VALUE_FLAGS[cli])
    refused = _refused(cli, positionals, flags)
    if refused:
        return Verdict(UNKNOWN, cli=cli, reason=f"refused: {refused}")
    if any(tok in HELP_TOKENS for tok in args):
        return Verdict(READ_ONLY, cli=cli, verb="help", reason="help or version requested; no request sent")

    if cli == "aws":
        return classify_aws(positionals, flags)
    if cli == "az":
        return classify_az(positionals)
    if cli == "gcloud":
        return classify_gcloud(positionals)
    if cli == "kubectl":
        return classify_kubectl(positionals, args)
    if cli == "terraform":
        return classify_terraform(positionals, flags)
    return classify_vercel(positionals)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("command", help="the whole command as one quoted string")
    parser.add_argument("--json", action="store_true", help="print the verdict as JSON")
    args = parser.parse_args(argv)
    if not args.command.strip():
        parser.error("the command must not be empty")
    verdict = classify(args.command)
    if args.json:
        payload = asdict(verdict)
        payload["exit_code"] = verdict.exit_code
        print(json.dumps(payload, indent=2))
    else:
        print(f"verdict: {verdict.verdict}")
        print(f"cli: {verdict.cli or '-'}")
        print(f"verb: {verdict.verb or '-'}")
        print(f"reason: {verdict.reason}")
        for note in verdict.notes:
            print(f"note: {note}")
    return verdict.exit_code


if __name__ == "__main__":
    sys.exit(main())
