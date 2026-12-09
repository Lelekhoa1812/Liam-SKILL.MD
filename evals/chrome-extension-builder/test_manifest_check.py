"""Unit tests for skills/chrome-extension-builder/scripts/manifest_check.py.

Run from the repository root:
    python3 -m unittest discover -s evals/chrome-extension-builder -t evals/chrome-extension-builder
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "chrome-extension-builder" / "scripts" / "manifest_check.py"

spec = importlib.util.spec_from_file_location("manifest_check", SCRIPT)
mc = importlib.util.module_from_spec(spec)
sys.modules["manifest_check"] = mc
spec.loader.exec_module(mc)

GOOD_MANIFEST = {
    "manifest_version": 3,
    "name": "Reading Ruler",
    "version": "1.2.0",
    "description": "Draws a movable guide line over the page you are reading.",
    "icons": {"16": "icons/16.png", "48": "icons/48.png", "128": "icons/128.png"},
    "action": {"default_title": "Toggle"},
    "background": {"service_worker": "worker.js", "type": "module"},
    "permissions": ["activeTab", "scripting", "storage"],
}
GOOD_WORKER = (
    'import { save } from "./lib/store.js";\n'
    "chrome.action.onClicked.addListener(async (tab) => {\n"
    '  await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["ruler.js"] });\n'
    "  await save();\n"
    "});\n"
)
GOOD_STORE = "export async function save() { await chrome.storage.local.set({ on: true }); }\n"


class ExtensionCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write(self, rel: str, content: str = "") -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def build(self, manifest: dict | None = None, files: dict[str, str] | None = None) -> None:
        self.write("manifest.json", json.dumps(manifest if manifest is not None else GOOD_MANIFEST))
        defaults = {
            "icons/16.png": "x", "icons/48.png": "x", "icons/128.png": "x",
            "worker.js": GOOD_WORKER, "lib/store.js": GOOD_STORE, "ruler.js": "document.body.dataset.r = 1;",
        }
        defaults.update(files or {})
        for rel, content in defaults.items():
            self.write(rel, content)

    def checks(self, accepted: set[str] | None = None) -> dict[str, list[str]]:
        report = mc.lint(self.root, accepted)
        out: dict[str, list[str]] = {}
        for f in report.findings:
            out.setdefault(f.check, []).append(f.level)
        return out

    def run_cli(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, timeout=60)


class CleanExtension(ExtensionCase):
    def test_good_extension_has_no_failing_findings(self) -> None:
        self.build()
        report = mc.lint(self.root)
        self.assertEqual(report.failing(), [], report.findings)

    def test_cli_exit_zero_and_pass(self) -> None:
        self.build()
        result = self.run_cli(str(self.root))
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS", result.stdout)

    def test_manifest_file_path_also_accepted(self) -> None:
        self.build()
        self.assertEqual(self.run_cli(str(self.root / "manifest.json")).returncode, 0)


class RequiredFields(ExtensionCase):
    def test_missing_manifest_version(self) -> None:
        m = dict(GOOD_MANIFEST)
        del m["manifest_version"]
        self.build(m)
        self.assertIn("error", self.checks()["mv3-version"])

    def test_manifest_version_two(self) -> None:
        self.build({**GOOD_MANIFEST, "manifest_version": 2})
        self.assertIn("mv3-version", self.checks())

    def test_missing_name_and_bad_version(self) -> None:
        m = dict(GOOD_MANIFEST)
        del m["name"]
        m["version"] = "1.02.x"
        self.build(m)
        self.assertEqual(self.checks()["required-field"].count("error"), 2)

    def test_missing_description_is_store_warning(self) -> None:
        m = dict(GOOD_MANIFEST)
        del m["description"]
        self.build(m)
        self.assertEqual(self.checks()["store-field"], ["warn"])

    def test_mv2_keys(self) -> None:
        self.build({**GOOD_MANIFEST, "browser_action": {}, "content_security_policy": "script-src 'self'",
                    "web_accessible_resources": ["a.png"]})
        self.assertEqual(len(self.checks()["mv2-key"]), 3)


class Background(ExtensionCase):
    def test_persistent_flagged(self) -> None:
        self.build({**GOOD_MANIFEST, "background": {"service_worker": "worker.js", "persistent": False}})
        self.assertEqual(self.checks()["background-persistent"], ["error"])

    def test_scripts_without_worker(self) -> None:
        self.build({**GOOD_MANIFEST, "background": {"scripts": ["worker.js"]}})
        self.assertIn("error", self.checks()["background"])


class Permissions(ExtensionCase):
    def test_all_urls_host_permission_needs_justification(self) -> None:
        self.build({**GOOD_MANIFEST, "host_permissions": ["<all_urls>"]})
        self.assertEqual(self.checks()["broad-host"], ["warn"])

    def test_wildcard_scheme_and_content_script_matches(self) -> None:
        m = {**GOOD_MANIFEST, "host_permissions": ["https://*/*"],
             "content_scripts": [{"matches": ["*://*/*"], "js": ["ruler.js"]}]}
        self.build(m)
        self.assertEqual(len(self.checks()["broad-host"]), 2)

    def test_specific_host_is_fine(self) -> None:
        self.build({**GOOD_MANIFEST, "host_permissions": ["https://*.example.com/*"]})
        self.assertNotIn("broad-host", self.checks())

    def test_optional_broad_host_is_only_a_note(self) -> None:
        self.build({**GOOD_MANIFEST, "optional_host_permissions": ["<all_urls>"]})
        self.assertEqual(self.checks()["broad-host"], ["note"])

    def test_accept_suppresses_exit_code_but_keeps_finding(self) -> None:
        self.build({**GOOD_MANIFEST, "host_permissions": ["<all_urls>"]})
        self.assertEqual(self.run_cli(str(self.root)).returncode, 1)
        result = self.run_cli(str(self.root), "--accept", "broad-host")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("ACCEPTED", result.stdout)

    def test_host_pattern_in_permissions(self) -> None:
        self.build({**GOOD_MANIFEST, "permissions": ["storage", "https://example.com/*"]})
        self.assertIn("host-in-permissions", self.checks())

    def test_unused_permission_detected(self) -> None:
        self.build({**GOOD_MANIFEST, "permissions": ["activeTab", "scripting", "storage", "history", "alarms"]})
        self.assertEqual(self.checks()["unused-permission"], ["warn", "warn"])

    def test_permission_used_through_imported_module_is_not_flagged(self) -> None:
        # storage is only used in lib/store.js, which worker.js imports.
        self.build()
        self.assertNotIn("unused-permission", self.checks())

    def test_permission_used_by_popup_script_is_not_flagged(self) -> None:
        m = {**GOOD_MANIFEST, "action": {"default_popup": "popup/popup.html"},
             "permissions": ["activeTab", "scripting", "storage", "tabs"]}
        self.build(m, {"popup/popup.html": '<script src="popup.js"></script>',
                       "popup/popup.js": "chrome.tabs.query({});"})
        self.assertNotIn("unused-permission", self.checks())

    def test_no_readable_scripts_gives_note_not_warning(self) -> None:
        self.write("manifest.json", json.dumps({"manifest_version": 3, "name": "x", "version": "1",
                                                "permissions": ["storage"]}))
        self.assertEqual(self.checks()["unused-permission"], ["note"])


class RemoteCode(ExtensionCase):
    def test_remote_script_in_html(self) -> None:
        m = {**GOOD_MANIFEST, "options_page": "options.html"}
        self.build(m, {"options.html": '<script src="https://cdn.example.com/lib.js"></script>'})
        self.assertIn("error", self.checks()["remote-code"])

    def test_protocol_relative_script(self) -> None:
        m = {**GOOD_MANIFEST, "options_page": "options.html"}
        self.build(m, {"options.html": "<script src='//cdn.example.com/lib.js'></script>"})
        self.assertIn("remote-code", self.checks())

    def test_remote_import_in_js(self) -> None:
        self.build(files={"worker.js": 'import x from "https://cdn.example.com/x.js";\n' + GOOD_WORKER})
        self.assertIn("remote-code", self.checks())

    def test_remote_source_in_csp(self) -> None:
        m = {**GOOD_MANIFEST, "content_security_policy": {"extension_pages": "script-src 'self' https://cdn.example.com; object-src 'self'"}}
        self.build(m)
        self.assertIn("remote-code", self.checks())

    def test_unsafe_eval_in_csp(self) -> None:
        m = {**GOOD_MANIFEST, "content_security_policy": {"extension_pages": "script-src 'self' 'unsafe-eval'; object-src 'self'"}}
        self.build(m)
        self.assertIn("csp-relaxed", self.checks())

    def test_wasm_unsafe_eval_allowed(self) -> None:
        m = {**GOOD_MANIFEST, "content_security_policy": {"extension_pages": "script-src 'self' 'wasm-unsafe-eval'; object-src 'self'"}}
        self.build(m)
        found = self.checks()
        self.assertNotIn("csp-relaxed", found)
        self.assertNotIn("remote-code", found)

    def test_inline_script_and_handler(self) -> None:
        m = {**GOOD_MANIFEST, "options_page": "options.html"}
        self.build(m, {"options.html": "<script>go()</script><button onclick=\"go()\">Go</button>"})
        self.assertEqual(self.checks()["inline-script"], ["warn", "warn"])

    def test_inline_script_allowed_in_sandbox_page(self) -> None:
        m = {**GOOD_MANIFEST, "sandbox": {"pages": ["sandbox.html"]}}
        self.build(m, {"sandbox.html": "<script>run()</script>"})
        self.assertNotIn("inline-script", self.checks())


class IconsAndFiles(ExtensionCase):
    def test_missing_icons_key(self) -> None:
        m = dict(GOOD_MANIFEST)
        del m["icons"]
        self.build(m)
        self.assertEqual(self.checks()["icon-sizes"], ["warn"])

    def test_missing_icon_size(self) -> None:
        self.build({**GOOD_MANIFEST, "icons": {"128": "icons/128.png"}})
        self.assertIn("icon-sizes", self.checks())

    def test_one_file_for_every_size(self) -> None:
        self.build({**GOOD_MANIFEST, "icons": {"16": "icons/128.png", "48": "icons/128.png", "128": "icons/128.png"}})
        self.assertIn("icon-sizes", self.checks())

    def test_missing_referenced_file(self) -> None:
        self.build({**GOOD_MANIFEST, "options_page": "nowhere.html"})
        self.assertIn("missing-file", self.checks())


class SidePanel(ExtensionCase):
    PANEL = {**GOOD_MANIFEST, "side_panel": {"default_path": "panel.html"},
             "permissions": ["activeTab", "scripting", "storage", "sidePanel"]}

    def test_side_panel_without_opener(self) -> None:
        self.build(self.PANEL, {"panel.html": "<p>x</p>"})
        self.assertIn("side-panel-no-opener", self.checks())

    def test_side_panel_with_behaviour_is_fine(self) -> None:
        worker = GOOD_WORKER + "chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });\n"
        self.build(self.PANEL, {"panel.html": "<p>x</p>", "worker.js": worker})
        found = self.checks()
        self.assertNotIn("side-panel-no-opener", found)
        self.assertNotIn("side-panel", found)

    def test_side_panel_open_call_counts(self) -> None:
        worker = GOOD_WORKER + "chrome.commands.onCommand.addListener((c, tab) => chrome.sidePanel.open({ tabId: tab.id }));\n"
        self.build(self.PANEL, {"panel.html": "<p>x</p>", "worker.js": worker})
        self.assertNotIn("side-panel-no-opener", self.checks())

    def test_mistyped_option(self) -> None:
        worker = GOOD_WORKER + "chrome.sidePanel.setPanelBehavior({ openPanelOnActionIconClick: true });\n"
        self.build(self.PANEL, {"panel.html": "<p>x</p>", "worker.js": worker})
        found = self.checks()
        self.assertIn("side-panel", found)
        self.assertIn("side-panel-no-opener", found)

    def test_missing_side_panel_permission(self) -> None:
        worker = GOOD_WORKER + "chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });\n"
        self.build({**self.PANEL, "permissions": ["activeTab", "scripting", "storage"]},
                   {"panel.html": "<p>x</p>", "worker.js": worker})
        self.assertIn("error", self.checks()["side-panel"])

    def test_popup_takes_the_click(self) -> None:
        worker = GOOD_WORKER + "chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: true });\n"
        m = {**self.PANEL, "action": {"default_popup": "popup.html"}}
        self.build(m, {"panel.html": "<p>x</p>", "popup.html": "<p>p</p>", "worker.js": worker})
        self.assertEqual(self.checks()["side-panel"], ["warn"])


class ActionKey(ExtensionCase):
    def test_action_api_without_action_key(self) -> None:
        m = dict(GOOD_MANIFEST)
        del m["action"]
        self.build(m)
        self.assertIn("action-key", self.checks())


class CommandLine(ExtensionCase):
    def test_missing_path_exit_two(self) -> None:
        result = self.run_cli(str(self.root / "absent"))
        self.assertEqual(result.returncode, 2)

    def test_invalid_json_exit_two(self) -> None:
        self.write("manifest.json", "{not json")
        self.assertEqual(self.run_cli(str(self.root)).returncode, 2)

    def test_json_output(self) -> None:
        self.build({**GOOD_MANIFEST, "host_permissions": ["<all_urls>"]})
        result = self.run_cli(str(self.root), "--json")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertEqual(data["failing"], 1)
        self.assertEqual(data["findings"][0]["check"], "broad-host")


if __name__ == "__main__":
    unittest.main()
