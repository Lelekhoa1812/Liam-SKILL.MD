#!/usr/bin/env python3
"""Lint a Manifest V3 browser extension before it is loaded, shipped or reviewed.

Give it the extension folder (the one that holds manifest.json) or the manifest file
itself. When it can see the folder it also reads the files the manifest points at, so it
can tell whether a declared permission is used, whether a side panel can be opened and
whether any page pulls code from the network.

Findings have three levels:
  error   the extension will not load, will misbehave, or breaks a store rule outright
  warn    needs a change or a written justification before release
  note    worth knowing; never changes the exit code

Exit codes:
  0  no errors and no warnings (notes are allowed)
  1  at least one error or warning that was not accepted with --accept
  2  usage problem: path missing, manifest unreadable or not valid JSON

Examples:
  python3 manifest_check.py ./extension
  python3 manifest_check.py ./dist/manifest.json --json
  python3 manifest_check.py ./extension --accept broad-host   # justification recorded elsewhere

Point it at the built output (the folder you would zip), not at sources that a bundler
rewrites, or the permission-use check reads the wrong files. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

LEVELS = ("error", "warn", "note")

# Patterns that grant every site, or every site on a scheme.
BROAD_HOSTS = {"<all_urls>", "*://*/*", "http://*/*", "https://*/*", "*://*/", "http://*/", "https://*/"}

# Permission -> API namespaces that show it is used. Permissions missing from this map
# are not checked for use (activeTab, unlimitedStorage, clipboard and the like have no
# namespace of their own).
PERMISSION_NAMESPACES: dict[str, tuple[str, ...]] = {
    "alarms": ("alarms",),
    "bookmarks": ("bookmarks",),
    "browsingData": ("browsingData",),
    "contentSettings": ("contentSettings",),
    "contextMenus": ("contextMenus",),
    "cookies": ("cookies",),
    "debugger": ("debugger",),
    "declarativeNetRequest": ("declarativeNetRequest",),
    "declarativeNetRequestWithHostAccess": ("declarativeNetRequest",),
    "desktopCapture": ("desktopCapture",),
    "downloads": ("downloads",),
    "history": ("history",),
    "identity": ("identity",),
    "idle": ("idle",),
    "management": ("management",),
    "nativeMessaging": ("runtime.connectNative", "runtime.sendNativeMessage"),
    "notifications": ("notifications",),
    "offscreen": ("offscreen",),
    "pageCapture": ("pageCapture",),
    "power": ("power",),
    "privacy": ("privacy",),
    "proxy": ("proxy",),
    "scripting": ("scripting",),
    "search": ("search",),
    "sessions": ("sessions",),
    "sidePanel": ("sidePanel",),
    "storage": ("storage",),
    "tabCapture": ("tabCapture",),
    "tabGroups": ("tabGroups",),
    "tabs": ("tabs",),
    "topSites": ("topSites",),
    "tts": ("tts",),
    "webNavigation": ("webNavigation",),
    "webRequest": ("webRequest",),
}

# Manifest V2 keys with their Manifest V3 replacement.
MV2_KEYS = {
    "browser_action": "use \"action\"",
    "page_action": "use \"action\"",
}

ICON_SIZES = ("16", "48", "128")
REMOTE_URL = re.compile(r"^\s*(https?:)?//", re.I)
SCRIPT_SRC = re.compile(r"<script\b[^>]*\bsrc\s*=\s*[\"']?([^\"'\s>]+)", re.I)
SCRIPT_TAG = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
INLINE_HANDLER = re.compile(r"<[a-z][^>]*\son[a-z]+\s*=", re.I)
JS_REMOTE_IMPORT = re.compile(
    r"""(?:\bimport\s*(?:[\w*{}\s,]+\s*from\s*)?|\bimport\s*\(\s*|\bimportScripts\s*\(\s*)["'](https?:)?//""",
    re.I,
)
JS_LOCAL_IMPORT = re.compile(
    r"""(?:\bimport\s*(?:[\w*{}\s,]+\s*from\s*)?|\bimport\s*\(\s*|\bimportScripts\s*\(\s*|\bexport\s*[\w*{}\s,]+\s*from\s*)["'](?!https?:|//)([^"']+\.m?js)["']"""
)
JS_EVAL = re.compile(r"\beval\s*\(|\bnew\s+Function\s*\(")
CSP_ALLOWED_SCRIPT = {"'self'", "'wasm-unsafe-eval'", "'none'"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__"}


@dataclass
class Finding:
    level: str
    check: str
    message: str


class Report:
    def __init__(self, accepted: set[str]) -> None:
        self.findings: list[Finding] = []
        self.accepted = accepted

    def add(self, level: str, check: str, message: str) -> None:
        self.findings.append(Finding(level, check, message))

    def failing(self) -> list[Finding]:
        return [f for f in self.findings if f.level in ("error", "warn") and f.check not in self.accepted]


# ---------------------------------------------------------------- helpers


def as_list(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def is_broad(pattern: str) -> bool:
    if pattern in BROAD_HOSTS:
        return True
    # "*://*.com/*" style patterns still cover a whole top-level domain.
    match = re.match(r"^(\*|https?|wss?)://\*(\.[a-z]+)?/", pattern)
    return bool(match)


def is_host_pattern(value: str) -> bool:
    return value == "<all_urls>" or "://" in value


def referenced_files(manifest: dict) -> dict[str, list[str]]:
    """Files the manifest names, grouped by what kind of file they should be."""
    out: dict[str, list[str]] = {"js": [], "css": [], "html": [], "icon": []}
    background = manifest.get("background") or {}
    if isinstance(background, dict):
        out["js"] += [s for s in as_list(background.get("service_worker")) if isinstance(s, str)]
        out["js"] += [s for s in as_list(background.get("scripts")) if isinstance(s, str)]
        if isinstance(background.get("page"), str):
            out["html"].append(background["page"])
    for entry in as_list(manifest.get("content_scripts")):
        if isinstance(entry, dict):
            out["js"] += [s for s in as_list(entry.get("js")) if isinstance(s, str)]
            out["css"] += [s for s in as_list(entry.get("css")) if isinstance(s, str)]
    action = manifest.get("action") or {}
    if isinstance(action, dict):
        if isinstance(action.get("default_popup"), str):
            out["html"].append(action["default_popup"])
        icon = action.get("default_icon")
        if isinstance(icon, str):
            out["icon"].append(icon)
        elif isinstance(icon, dict):
            out["icon"] += [v for v in icon.values() if isinstance(v, str)]
    for key in ("options_page", "devtools_page"):
        if isinstance(manifest.get(key), str):
            out["html"].append(manifest[key])
    options_ui = manifest.get("options_ui") or {}
    if isinstance(options_ui, dict) and isinstance(options_ui.get("page"), str):
        out["html"].append(options_ui["page"])
    side_panel = manifest.get("side_panel") or {}
    if isinstance(side_panel, dict) and isinstance(side_panel.get("default_path"), str):
        out["html"].append(side_panel["default_path"])
    overrides = manifest.get("chrome_url_overrides") or {}
    if isinstance(overrides, dict):
        out["html"] += [v for v in overrides.values() if isinstance(v, str)]
    icons = manifest.get("icons") or {}
    if isinstance(icons, dict):
        out["icon"] += [v for v in icons.values() if isinstance(v, str)]
    return out


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def page_scripts(root: Path, page: str) -> list[str]:
    """Local script paths an HTML page loads, relative to the extension root."""
    html_path = root / page
    scripts = []
    for src in SCRIPT_SRC.findall(read_text(html_path)):
        if REMOTE_URL.match(src) or src.startswith("data:"):
            continue
        src = src.split("?", 1)[0].split("#", 1)[0]
        target = (html_path.parent / src) if not src.startswith("/") else (root / src.lstrip("/"))
        try:
            scripts.append(target.resolve().relative_to(root.resolve()).as_posix())
        except ValueError:
            continue
    return scripts


def all_files(root: Path, suffixes: set[str]) -> list[Path]:
    files = []
    for path in sorted(root.rglob("*")):
        if path.is_file() and path.suffix.lower() in suffixes and not (SKIP_DIRS & set(path.relative_to(root).parts)):
            files.append(path)
    return files


def follow_imports(root: Path, start: list[str]) -> dict[str, str]:
    """Read the listed scripts plus the local modules they import, transitively."""
    seen: dict[str, str] = {}
    queue = list(start)
    resolved_root = root.resolve()
    while queue:
        rel = queue.pop(0)
        if rel in seen or not (root / rel).is_file():
            continue
        code = read_text(root / rel)
        seen[rel] = code
        for target in JS_LOCAL_IMPORT.findall(code):
            base = root if target.startswith("/") else (root / rel).parent
            try:
                queue.append((base / target.lstrip("/")).resolve().relative_to(resolved_root).as_posix())
            except ValueError:
                continue
    return seen


def uses_namespace(code: str, namespace: str) -> bool:
    pattern = r"\b(?:chrome|browser)\s*\.\s*" + r"\s*\.\s*".join(re.escape(p) for p in namespace.split("."))
    return re.search(pattern + r"\b", code) is not None


# ---------------------------------------------------------------- checks


def check_basics(m: dict, r: Report) -> None:
    version = m.get("manifest_version")
    if version is None:
        r.add("error", "mv3-version", "manifest_version is missing; set it to 3")
    elif version != 3:
        r.add("error", "mv3-version", f"manifest_version is {version!r}; this tool and current Chrome expect 3")
    for key in ("name", "version"):
        if not isinstance(m.get(key), str) or not m.get(key, "").strip():
            r.add("error", "required-field", f"\"{key}\" is missing or empty")
    name = m.get("name")
    if isinstance(name, str) and len(name) > 75 and not name.startswith("__MSG_"):
        r.add("error", "required-field", f"\"name\" is {len(name)} characters; the limit is 75")
    version_str = m.get("version")
    if isinstance(version_str, str) and version_str:
        parts = version_str.split(".")
        ok = 1 <= len(parts) <= 4 and all(p.isdigit() and int(p) <= 65535 and (p == "0" or not p.startswith("0")) for p in parts)
        if not ok:
            r.add("error", "required-field", f"\"version\" {version_str!r} must be 1 to 4 dot-separated integers (0-65535, no leading zeros)")
    description = m.get("description")
    if not description:
        r.add("warn", "store-field", "\"description\" is missing; the Web Store requires it (132 characters at most)")
    elif isinstance(description, str) and len(description) > 132 and not description.startswith("__MSG_"):
        r.add("warn", "store-field", f"\"description\" is {len(description)} characters; the Web Store limit is 132")
    for key, advice in MV2_KEYS.items():
        if key in m:
            r.add("error", "mv2-key", f"\"{key}\" is a Manifest V2 key; {advice}")
    war = m.get("web_accessible_resources")
    if isinstance(war, list) and any(isinstance(item, str) for item in war):
        r.add("error", "mv2-key", "web_accessible_resources must be a list of objects with \"resources\" and \"matches\" in Manifest V3")
    if isinstance(m.get("content_security_policy"), str):
        r.add("error", "mv2-key", "content_security_policy must be an object with \"extension_pages\" (and optionally \"sandbox\") in Manifest V3")


def check_background(m: dict, r: Report) -> None:
    background = m.get("background")
    if background is None:
        return
    if not isinstance(background, dict):
        r.add("error", "background", "\"background\" must be an object with \"service_worker\"")
        return
    if "persistent" in background:
        r.add("error", "background-persistent",
              "background.persistent is a Manifest V2 key; extension service workers always stop when idle. "
              "Remove it and keep state in chrome.storage")
    if "page" in background:
        r.add("error", "background", "background.page is not supported in Manifest V3; use background.service_worker")
    if "scripts" in background and "service_worker" not in background:
        r.add("error", "background", "background.scripts without background.service_worker will not run in Chrome; "
                                     "add service_worker (keep scripts only if you also target a browser that needs it)")
    elif "scripts" in background:
        r.add("note", "background", "background has both scripts and service_worker; Chrome uses the service worker")


def check_permissions(m: dict, r: Report) -> None:
    for key in ("permissions", "optional_permissions"):
        for perm in as_list(m.get(key)):
            if isinstance(perm, str) and is_host_pattern(perm):
                r.add("error", "host-in-permissions",
                      f"\"{perm}\" is a host pattern inside \"{key}\"; Manifest V3 puts it in "
                      f"\"{'host_permissions' if key == 'permissions' else 'optional_host_permissions'}\"")
    for perm in as_list(m.get("host_permissions")):
        if isinstance(perm, str) and is_broad(perm):
            r.add("warn", "broad-host",
                  f"host_permissions has \"{perm}\", which grants every matching site and shows the strongest install "
                  "warning; narrow it, use activeTab, or move it to optional_host_permissions, and write the justification")
    for perm in as_list(m.get("optional_host_permissions")):
        if isinstance(perm, str) and is_broad(perm):
            r.add("note", "broad-host", f"optional_host_permissions has \"{perm}\"; request the narrowest origin at run time")
    for entry in as_list(m.get("content_scripts")):
        if isinstance(entry, dict):
            for pattern in as_list(entry.get("matches")):
                if isinstance(pattern, str) and is_broad(pattern):
                    r.add("warn", "broad-host",
                          f"a content script matches \"{pattern}\", so it runs on every site; narrow the matches or "
                          "inject on demand with activeTab and scripting.executeScript")
    perms = {p for p in as_list(m.get("permissions")) if isinstance(p, str)}
    if "tabs" in perms and "activeTab" in perms:
        r.add("note", "permissions", "both tabs and activeTab are declared; check that tabs (URL and title of every tab) is really needed")


def check_icons(m: dict, root: Path | None, r: Report) -> None:
    icons = m.get("icons")
    if not isinstance(icons, dict) or not icons:
        r.add("warn", "icon-sizes", "\"icons\" is missing; the Web Store needs at least a 128x128 icon, and 16 and 48 are used in the browser UI")
    else:
        missing = [size for size in ICON_SIZES if size not in icons]
        if missing:
            r.add("warn", "icon-sizes", f"\"icons\" has no {', '.join(missing)} px entry; provide 16, 48 and 128")
        files = [v for v in icons.values() if isinstance(v, str)]
        if len(files) > 1 and len(set(files)) == 1:
            r.add("warn", "icon-sizes", "every icon size points at the same file; export one file per size")


def check_files_exist(m: dict, root: Path, r: Report) -> None:
    refs = referenced_files(m)
    for kind, paths in refs.items():
        for rel in paths:
            if REMOTE_URL.match(rel):
                r.add("error", "remote-code", f"the manifest points a {kind} entry at a remote URL ({rel}); package it instead")
                continue
            if not (root / rel.lstrip("/")).is_file():
                level = "error"
                r.add(level, "missing-file", f"{kind} file \"{rel}\" named in the manifest does not exist")


def check_csp(m: dict, r: Report) -> None:
    csp = m.get("content_security_policy")
    if not isinstance(csp, dict):
        return
    policy = csp.get("extension_pages")
    if not isinstance(policy, str):
        return
    for directive in policy.split(";"):
        parts = directive.split()
        if not parts:
            continue
        name, values = parts[0].lower(), parts[1:]
        if name in ("script-src", "script-src-elem", "object-src", "worker-src", "default-src"):
            bad = [v for v in values if v.lower() not in CSP_ALLOWED_SCRIPT]
            if name == "default-src":
                bad = [v for v in bad if REMOTE_URL.match(v) or v.lower() in ("'unsafe-eval'", "'unsafe-inline'", "*")]
            for value in bad:
                kind = "remote-code" if REMOTE_URL.match(value) or value == "*" else "csp-relaxed"
                r.add("error", kind,
                      f"extension_pages CSP {name} allows {value}; Manifest V3 permits only 'self' and 'wasm-unsafe-eval' "
                      "for scripts, so bundle the code instead")


def check_pages(m: dict, root: Path, r: Report) -> list[str]:
    """Scan HTML for remote and inline scripts. Returns local script paths the pages load."""
    sandbox_pages = set()
    sandbox = m.get("sandbox") or {}
    if isinstance(sandbox, dict):
        sandbox_pages = {p.lstrip("/") for p in as_list(sandbox.get("pages")) if isinstance(p, str)}
    loaded: list[str] = []
    for html_path in all_files(root, {".html", ".htm"}):
        rel = html_path.relative_to(root).as_posix()
        text = read_text(html_path)
        for src in SCRIPT_SRC.findall(text):
            if REMOTE_URL.match(src):
                r.add("error", "remote-code", f"{rel} loads a script from {src}; Manifest V3 extensions must ship all code in the package")
        if rel in sandbox_pages:
            continue
        for attrs, body in SCRIPT_TAG.findall(text):
            if "src" not in attrs.lower() and body.strip() and "application/json" not in attrs.lower() and "application/ld+json" not in attrs.lower():
                r.add("warn", "inline-script", f"{rel} has an inline <script>; the extension CSP blocks it, so move it to a .js file")
                break
        if INLINE_HANDLER.search(text):
            r.add("warn", "inline-script", f"{rel} uses an inline event handler (onclick= and similar); the CSP blocks it, use addEventListener")
        loaded += page_scripts(root, rel)
    return loaded


def check_code(m: dict, root: Path, page_js: list[str], r: Report) -> None:
    refs = referenced_files(m)
    listed = sorted({p.lstrip("/") for p in refs["js"] + page_js})
    texts = follow_imports(root, listed)
    every_js = {p.relative_to(root).as_posix(): read_text(p) for p in all_files(root, {".js", ".mjs"})}

    for rel, code in every_js.items():
        if JS_REMOTE_IMPORT.search(code):
            r.add("error", "remote-code", f"{rel} imports code from a URL; bundle it into the package")
        if JS_EVAL.search(code):
            sandbox = m.get("sandbox") or {}
            r.add("warn", "eval", f"{rel} calls eval() or new Function(); the extension CSP blocks both outside a sandboxed page"
                  + (" (ignore if this file only runs in a declared sandbox page)" if sandbox else ""))

    code_all = "\n".join(texts.values())
    perms = [p for p in as_list(m.get("permissions")) if isinstance(p, str)]

    # Side panel: needs its permission and a way to open.
    if isinstance(m.get("side_panel"), dict):
        if "sidePanel" not in perms:
            r.add("error", "side-panel", "side_panel is declared but the \"sidePanel\" permission is missing")
        search = "\n".join(every_js.values())
        if "openPanelOnActionIconClick" in search:
            r.add("error", "side-panel", "setPanelBehavior uses openPanelOnActionIconClick; the option is openPanelOnActionClick")
        opens = re.search(r"openPanelOnActionClick\s*:\s*true", search) or re.search(r"sidePanel\s*\.\s*open\s*\(", search)
        if not opens:
            r.add("error", "side-panel-no-opener",
                  "side_panel is declared but no script calls sidePanel.setPanelBehavior({ openPanelOnActionClick: true }) "
                  "or sidePanel.open(); the user has no reliable way to open it")
        elif re.search(r"openPanelOnActionClick\s*:\s*true", search):
            action = m.get("action")
            if isinstance(action, dict) and action.get("default_popup"):
                r.add("warn", "side-panel",
                      "openPanelOnActionClick is set but action.default_popup is also declared; the popup takes the "
                      "toolbar click, so open the panel from a button in the popup instead")

    if not texts:
        if perms:
            r.add("note", "unused-permission", "no listed script files could be read, so permission use was not checked")
        return

    if "action" not in m and uses_namespace(code_all, "action"):
        r.add("error", "action-key", "scripts call chrome.action but the manifest has no \"action\" key; add \"action\": {}")

    for perm in perms:
        namespaces = PERMISSION_NAMESPACES.get(perm)
        if not namespaces:
            continue
        if perm.startswith("declarativeNetRequest") and "declarative_net_request" in m:
            continue
        if not any(uses_namespace(code_all, ns) for ns in namespaces):
            r.add("warn", "unused-permission",
                  f"\"{perm}\" is declared but no listed script uses chrome.{namespaces[0]}; remove it or say where it is used "
                  "(reviewers reject unused permissions)")


# ---------------------------------------------------------------- driver


def lint(path: Path, accepted: set[str] | None = None) -> Report:
    """Lint a manifest file or an extension folder. Raises ValueError for unreadable input."""
    manifest_path = path / "manifest.json" if path.is_dir() else path
    if not manifest_path.is_file():
        raise ValueError(f"no manifest.json at {manifest_path}")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read {manifest_path}: {exc}") from exc
    if not isinstance(manifest, dict):
        raise ValueError(f"{manifest_path} is not a JSON object")
    root = manifest_path.parent
    report = Report(accepted or set())
    check_basics(manifest, report)
    check_background(manifest, report)
    check_permissions(manifest, report)
    check_icons(manifest, root, report)
    check_csp(manifest, report)
    check_files_exist(manifest, root, report)
    page_js = check_pages(manifest, root, report)
    check_code(manifest, root, page_js, report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint a Manifest V3 extension: required fields, permissions, remote code, CSP, icons, side panel and background.",
        epilog="Exit 0: clean (notes only). Exit 1: errors or warnings. Exit 2: usage or unreadable manifest.",
    )
    parser.add_argument("path", type=Path, help="extension folder or its manifest.json")
    parser.add_argument("--json", action="store_true", help="print findings as JSON")
    parser.add_argument("--accept", action="append", default=[], metavar="CHECK",
                        help="treat findings of this check id as acknowledged (repeatable); use only when the justification is written down")
    args = parser.parse_args(argv)
    try:
        report = lint(args.path, set(args.accept))
    except ValueError as exc:
        print(f"manifest_check: {exc}", file=sys.stderr)
        return 2
    failing = report.failing()
    if args.json:
        print(json.dumps({"findings": [asdict(f) for f in report.findings], "failing": len(failing)}, indent=2))
    else:
        order = {level: i for i, level in enumerate(LEVELS)}
        for f in sorted(report.findings, key=lambda f: order[f.level]):
            tag = "accepted" if f.check in report.accepted and f.level != "note" else f.level
            print(f"{tag.upper():8} {f.check:22} {f.message}")
        counts = {level: sum(1 for f in report.findings if f.level == level) for level in LEVELS}
        print(f"\n{counts['error']} error(s), {counts['warn']} warning(s), {counts['note']} note(s); "
              f"{'FAIL' if failing else 'PASS'}")
    return 1 if failing else 0


if __name__ == "__main__":
    sys.exit(main())
