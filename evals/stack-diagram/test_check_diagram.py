"""Unit tests for skills/stack-diagram/scripts/check_diagram.py.

Run from the repository root:
    python3 -m unittest discover -s evals/stack-diagram -t evals/stack-diagram
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "stack-diagram" / "scripts"
CHECK = SCRIPTS / "check_diagram.py"
sys.path.insert(0, str(SCRIPTS))
import build_diagram as bd  # noqa: E402
import check_diagram as cd  # noqa: E402

SPEC = {
    "title": "Small stack",
    "groups": [{"id": "app", "label": "Application"}],
    "nodes": [
        {"id": "user", "label": "User", "shape": "actor"},
        {"id": "api", "label": "API", "group": "app"},
        {"id": "db", "label": "Database", "shape": "store", "group": "app"},
    ],
    "edges": [
        {"from": "user", "to": "api", "kind": "flow", "label": "HTTPS"},
        {"from": "api", "to": "db", "kind": "flow", "label": "queries"},
    ],
}


def page_with(snippet: str, where: str = "</head>") -> str:
    page, _, _ = bd.build(SPEC)
    return page.replace(where, snippet + where, 1)


class ExternalResources(unittest.TestCase):
    def findings(self, page: str) -> list[str]:
        return cd.check_html(page)[0]

    def test_built_page_is_clean(self) -> None:
        page, _, _ = bd.build(SPEC)
        self.assertEqual(self.findings(page), [])

    def test_remote_stylesheet_link(self) -> None:
        self.assertTrue(self.findings(page_with('<link rel="stylesheet" href="https://fonts.example.com/a.css">')))

    def test_local_stylesheet_link_also_fails(self) -> None:
        self.assertTrue(self.findings(page_with('<link rel="stylesheet" href="site.css">')))

    def test_remote_script(self) -> None:
        self.assertTrue(self.findings(page_with('<script src="https://cdn.example.com/x.js"></script>')))

    def test_protocol_relative_image(self) -> None:
        self.assertTrue(self.findings(page_with('<img src="//cdn.example.com/logo.png" alt="">', "</main>")))

    def test_local_image_file(self) -> None:
        self.assertTrue(self.findings(page_with('<img src="logo.png" alt="">', "</main>")))

    def test_data_url_image_is_fine(self) -> None:
        self.assertEqual(self.findings(page_with('<img src="data:image/png;base64,AAAA" alt="">', "</main>")), [])

    def test_svg_image_href(self) -> None:
        self.assertTrue(self.findings(page_with('<image href="https://img.example.com/x.svg"/>', "</svg>")))

    def test_css_import_and_url(self) -> None:
        found = self.findings(page_with("<style>@import 'x.css'; .a{background:url(https://x.example.com/b.png)}</style>"))
        self.assertEqual(len(found), 2)

    def test_fragment_and_data_urls_in_css_are_fine(self) -> None:
        self.assertEqual(self.findings(page_with("<style>.a{marker-end:url(#m);background:url('data:image/png;base64,AA')}</style>")), [])

    def test_style_attribute_url(self) -> None:
        self.assertTrue(self.findings(page_with('<div style="background:url(bg.png)"></div>', "</main>")))

    def test_iframe(self) -> None:
        self.assertTrue(self.findings(page_with('<iframe srcdoc="x"></iframe>', "</main>")))

    def test_meta_refresh(self) -> None:
        self.assertTrue(self.findings(page_with('<meta http-equiv="refresh" content="0;url=https://x.example.com">')))

    def test_anchor_to_remote_url_is_flagged(self) -> None:
        self.assertTrue(self.findings(page_with('<a href="https://x.example.com">more</a>', "</main>")))


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_check(self, page: str, spec: dict | str | None = None, *extra: str) -> subprocess.CompletedProcess:
        html_path = self.dir / "d.html"
        html_path.write_text(page, encoding="utf-8")
        args = [sys.executable, str(CHECK), str(html_path), *extra]
        if spec is not None:
            spec_path = self.dir / "s.json"
            spec_path.write_text(spec if isinstance(spec, str) else json.dumps(spec), encoding="utf-8")
            args += ["--spec", str(spec_path)]
        return subprocess.run(args, capture_output=True, text=True, timeout=60)

    def test_pass(self) -> None:
        page, _, _ = bd.build(SPEC)
        result = self.run_check(page, SPEC)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("PASS", result.stdout)

    def test_external_resource_exit_one(self) -> None:
        result = self.run_check(page_with('<link rel="stylesheet" href="https://fonts.example.com/a.css">'))
        self.assertEqual(result.returncode, 1)

    def test_unconnected_node_in_spec(self) -> None:
        page, _, _ = bd.build(SPEC)
        spec = copy.deepcopy(SPEC)
        spec["nodes"].append({"id": "cache", "label": "Cache"})
        result = self.run_check(page, spec)
        self.assertEqual(result.returncode, 1)
        self.assertIn("not connected", result.stdout)

    def test_unlabelled_node_in_spec(self) -> None:
        page, _, _ = bd.build(SPEC)
        spec = copy.deepcopy(SPEC)
        spec["nodes"][1]["label"] = ""
        result = self.run_check(page, spec, "--json")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertFalse(data["pass"])
        self.assertTrue(any("unlabelled" in f for f in data["findings"]))

    def test_stale_html(self) -> None:
        page, _, _ = bd.build(SPEC)
        spec = copy.deepcopy(SPEC)
        spec["edges"][1]["label"] = "reads and writes"
        result = self.run_check(page, spec)
        self.assertEqual(result.returncode, 1)
        self.assertIn("rebuild", result.stdout)

    def test_too_many_nodes(self) -> None:
        nodes = [{"id": f"n{i}", "label": f"Node {i}"} for i in range(17)]
        edges = [{"from": f"n{i}", "to": f"n{i + 1}", "kind": "flow", "label": "data"} for i in range(16)]
        big = {"title": "Big", "nodes": nodes, "edges": edges}
        page, _, _ = bd.build(big, max_nodes=20)
        self.assertEqual(self.run_check(page, big).returncode, 1)
        self.assertEqual(self.run_check(page, big, "--max-nodes", "20").returncode, 0)

    def test_missing_file_exit_two(self) -> None:
        result = subprocess.run([sys.executable, str(CHECK), str(self.dir / "absent.html")],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 2)

    def test_bad_spec_json_exit_two(self) -> None:
        page, _, _ = bd.build(SPEC)
        self.assertEqual(self.run_check(page, "{nope").returncode, 2)


if __name__ == "__main__":
    unittest.main()
