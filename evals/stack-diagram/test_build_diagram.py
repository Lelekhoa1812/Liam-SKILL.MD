"""Unit tests for skills/stack-diagram/scripts/build_diagram.py.

Run from the repository root:
    python3 -m unittest discover -s evals/stack-diagram -t evals/stack-diagram
"""
from __future__ import annotations

import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "stack-diagram" / "scripts"
BUILD = SCRIPTS / "build_diagram.py"

spec_obj = importlib.util.spec_from_file_location("build_diagram", BUILD)
bd = importlib.util.module_from_spec(spec_obj)
sys.modules["build_diagram"] = bd
spec_obj.loader.exec_module(bd)

SHOP = {
    "title": "Online shop: checkout path",
    "subtitle": "Production, simplified",
    "groups": [
        {"id": "edge", "label": "Public edge"},
        {"id": "core", "label": "Private network"},
        {"id": "data", "label": "Data tier"},
    ],
    "nodes": [
        {"id": "shopper", "label": "Shopper", "role": "web browser", "shape": "actor"},
        {"id": "cdn", "label": "CDN", "role": "static assets", "group": "edge"},
        {"id": "gw", "label": "API gateway", "role": "auth, rate limits", "group": "edge"},
        {"id": "orders", "label": "Orders service", "role": "checkout logic", "group": "core"},
        {"id": "pay", "label": "Payments adapter", "role": "card provider client", "group": "core"},
        {"id": "worker", "label": "Fulfilment worker", "role": "background jobs", "group": "core"},
        {"id": "db", "label": "Orders database", "role": "relational", "shape": "store", "group": "data"},
        {"id": "queue", "label": "Order events", "role": "event stream", "shape": "queue", "group": "data"},
        {"id": "psp", "label": "Card provider", "role": "third party", "shape": "external"},
        {"id": "ci", "label": "CI pipeline", "role": "build and deploy"},
    ],
    "edges": [
        {"from": "shopper", "to": "cdn", "kind": "flow", "label": "HTML, JS"},
        {"from": "shopper", "to": "gw", "kind": "flow", "label": "HTTPS JSON"},
        {"from": "gw", "to": "orders", "kind": "flow", "label": "orders"},
        {"from": "orders", "to": "db", "kind": "flow", "label": "SQL writes"},
        {"from": "orders", "to": "pay", "kind": "flow", "label": "charge request"},
        {"from": "pay", "to": "psp", "kind": "flow", "label": "card token"},
        {"from": "orders", "to": "queue", "kind": "async", "label": "order placed"},
        {"from": "queue", "to": "worker", "kind": "async", "label": "events"},
        {"from": "worker", "to": "db", "kind": "flow", "label": "status updates"},
        {"from": "ci", "to": "orders", "kind": "dependency", "label": "deploys"},
        {"from": "db", "to": "orders", "kind": "async", "label": "change feed"},
    ],
}


def shop(**changes) -> dict:
    s = copy.deepcopy(SHOP)
    s.update(changes)
    return s


def inside(rect, point) -> bool:
    x, y, w, h = rect
    return x < point[0] < x + w and y < point[1] < y + h


def segment_hits_rect(p, q, rect) -> bool:
    """True if an axis-aligned segment passes through the open interior of rect."""
    x, y, w, h = rect
    if p[1] == q[1]:
        x1, x2 = sorted((p[0], q[0]))
        return y < p[1] < y + h and x1 < x + w and x < x2
    y1, y2 = sorted((p[1], q[1]))
    return x < p[0] < x + w and y1 < y + h and y < y2


def overlap(a, b) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def luminance(hex_colour: str) -> float:
    rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class Validation(unittest.TestCase):
    def test_good_spec_has_no_errors(self) -> None:
        errors, _ = bd.validate_spec(SHOP)
        self.assertEqual(errors, [])

    def test_unlabelled_node(self) -> None:
        s = shop()
        s["nodes"][1]["label"] = "  "
        errors, _ = bd.validate_spec(s)
        self.assertTrue(any("unlabelled" in e for e in errors), errors)

    def test_unconnected_node(self) -> None:
        s = shop()
        s["nodes"].append({"id": "lonely", "label": "Lonely"})
        errors, _ = bd.validate_spec(s)
        self.assertTrue(any("lonely" in e and "not connected" in e for e in errors), errors)

    def test_unlabelled_edge_and_bad_kind(self) -> None:
        s = shop()
        s["edges"][0]["label"] = ""
        s["edges"][1]["kind"] = "calls"
        errors, _ = bd.validate_spec(s)
        self.assertTrue(any("unlabelled" in e for e in errors))
        self.assertTrue(any("kind must be" in e for e in errors))

    def test_unknown_references_and_self_loop(self) -> None:
        s = shop()
        s["edges"].append({"from": "gw", "to": "ghost", "kind": "flow", "label": "x"})
        s["edges"].append({"from": "gw", "to": "gw", "kind": "flow", "label": "x"})
        s["nodes"][1]["group"] = "nowhere"
        errors, _ = bd.validate_spec(s)
        joined = "\n".join(errors)
        self.assertIn("ghost", joined)
        self.assertIn("itself", joined)
        self.assertIn("nowhere", joined)

    def test_duplicate_ids_and_missing_title(self) -> None:
        s = shop(title="")
        s["nodes"].append(dict(s["nodes"][0]))
        errors, _ = bd.validate_spec(s)
        self.assertTrue(any("title" in e for e in errors))
        self.assertTrue(any("used twice" in e for e in errors))

    def test_node_limit(self) -> None:
        nodes = [{"id": f"n{i}", "label": f"Node {i}"} for i in range(16)]
        edges = [{"from": f"n{i}", "to": f"n{i + 1}", "kind": "flow", "label": "data"} for i in range(15)]
        errors, _ = bd.validate_spec({"title": "Big", "nodes": nodes, "edges": edges})
        self.assertTrue(any("too many" in e for e in errors), errors)
        errors, warnings = bd.validate_spec({"title": "Big", "nodes": nodes[:14], "edges": edges[:13]})
        self.assertEqual(errors, [])
        self.assertTrue(any("consider splitting" in w for w in warnings))

    def test_not_an_object(self) -> None:
        errors, _ = bd.validate_spec([])
        self.assertTrue(errors)


class LayoutGeometry(unittest.TestCase):
    def check_layout(self, spec: dict) -> None:
        lay = bd.layout(spec)
        boxes = {b.id: (b.x, b.y, b.w, b.h) for b in lay.boxes.values()}
        # No two boxes overlap.
        ids = list(boxes)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                self.assertFalse(overlap(boxes[a], boxes[b]), f"{a} overlaps {b}")
        for r in lay.routes:
            # Orthogonal segments only.
            for p, q in zip(r.points, r.points[1:]):
                self.assertTrue(p[0] == q[0] or p[1] == q[1], f"edge {r.index} has a diagonal segment")
            # No segment passes through any box (including its own ends' interiors).
            for p, q in zip(r.points, r.points[1:]):
                for nid, rect in boxes.items():
                    self.assertFalse(segment_hits_rect(p, q, rect), f"edge {r.src}->{r.dst} crosses {nid}")
            # Ends sit on the boundary of their own boxes.
            for point, nid in ((r.points[0], r.src), (r.points[-1], r.dst)):
                x, y, w, h = boxes[nid]
                on_vertical_side = point[0] in (round(x, 1), round(x + w, 1)) and y <= point[1] <= y + h
                on_horizontal_side = point[1] in (round(y, 1), round(y + h, 1)) and x <= point[0] <= x + w
                self.assertTrue(on_vertical_side or on_horizontal_side, f"edge {r.index} end not on {nid}")
            # Labels touch no box and no other label.
            self.assertIsNotNone(r.label_box)
            for nid, rect in boxes.items():
                self.assertFalse(overlap(r.label_box, rect), f"label of edge {r.index} covers {nid}")
        labels = [r.label_box for r in lay.routes]
        for i, a in enumerate(labels):
            for b in labels[i + 1:]:
                self.assertFalse(overlap(a, b), "two edge labels overlap")
        # Labels clear of group titles, and every line clear of group titles.
        for g in lay.groups:
            for r in lay.routes:
                self.assertFalse(overlap(r.label_box, g["label_box"]))
                for p, q in zip(r.points, r.points[1:]):
                    self.assertFalse(segment_hits_rect(p, q, g["label_box"]), f"edge crosses title {g['label']}")
        # Everything fits on the canvas.
        for rect in list(boxes.values()) + labels:
            self.assertLessEqual(rect[0] + rect[2], lay.width)
            self.assertLessEqual(rect[1] + rect[3], lay.height)

    def test_left_to_right(self) -> None:
        self.check_layout(SHOP)

    def test_top_to_bottom(self) -> None:
        self.check_layout(shop(direction="TB"))

    def test_long_group_label(self) -> None:
        s = shop()
        s["groups"][0]["label"] = "Public edge and partner ingress"
        self.check_layout(s)

    def test_chain_and_fan_out(self) -> None:
        nodes = [{"id": f"n{i}", "label": f"Node {i}", "group": "g" if i % 2 else None} for i in range(12)]
        for n in nodes:
            if n["group"] is None:
                del n["group"]
        edges = [{"from": "n0", "to": f"n{i}", "kind": "flow", "label": f"item {i}"} for i in range(1, 6)]
        edges += [{"from": f"n{i}", "to": f"n{i + 5}", "kind": "async", "label": "event"} for i in range(1, 7)]
        edges += [{"from": "n11", "to": "n0", "kind": "dependency", "label": "owns"}]
        self.check_layout({"title": "Fan", "groups": [{"id": "g", "label": "Group"}], "nodes": nodes, "edges": edges})

    def test_flow_runs_one_way(self) -> None:
        lay = bd.layout(SHOP)
        b = lay.boxes
        self.assertLess(b["shopper"].x, b["gw"].x)
        self.assertLess(b["gw"].x, b["orders"].x)
        self.assertLess(b["orders"].x, b["db"].x)
        lay_tb = bd.layout(shop(direction="TB"))
        self.assertLess(lay_tb.boxes["gw"].y, lay_tb.boxes["orders"].y)

    def test_cycle_is_broken_deterministically(self) -> None:
        first = bd.layout(SHOP)
        second = bd.layout(copy.deepcopy(SHOP))
        self.assertEqual([r.points for r in first.routes], [r.points for r in second.routes])
        self.assertLess(first.boxes["orders"].x, first.boxes["db"].x)

    def test_pinned_rank(self) -> None:
        s = shop()
        s["nodes"][9]["rank"] = 2  # CI pipeline
        lay = bd.layout(s)
        self.assertEqual(lay.boxes["ci"].rank, 2)
        self.assertEqual(lay.boxes["orders"].rank, 3)  # pushed one column past the pinned node


class Rendering(unittest.TestCase):
    def setUp(self) -> None:
        self.page, self.lay, _ = bd.build(SHOP)

    def test_self_contained(self) -> None:
        lowered = self.page.lower()
        for needle in ("<script", "<link", "<img", "@import", "https://", "url(http"):
            self.assertNotIn(needle, lowered)
        self.assertNotIn("http://", lowered.replace('xmlns="http://www.w3.org/2000/svg"', ""))

    def test_accessible_structure(self) -> None:
        self.assertIn('role="img"', self.page)
        self.assertIn('<title id="dg-title">Online shop: checkout path</title>', self.page)
        self.assertIn('<desc id="dg-desc">', self.page)
        self.assertIn("Connections as text", self.page)
        self.assertIn('<html lang="en">', self.page)

    def test_every_label_is_text(self) -> None:
        for n in SHOP["nodes"]:
            self.assertIn(f">{n['label']}</text>", self.page.replace("&#x27;", "'"))
        for e in SHOP["edges"]:
            self.assertIn(e["label"], self.page)

    def test_legend_lists_kinds_and_shapes(self) -> None:
        for text in ("Request or data flow", "Async message or event", "Dependency or ownership",
                     "Data store", "Queue or stream", "Person or client", "Outside system"):
            self.assertIn(text, self.page)

    def test_themes(self) -> None:
        self.assertIn("prefers-color-scheme:dark", self.page)
        dark, _, _ = bd.build(SHOP, theme="dark")
        self.assertIn('data-theme="dark"', dark)

    def test_escapes_markup_in_labels(self) -> None:
        s = shop()
        s["nodes"][1]["label"] = "<CDN & cache>"
        page, _, _ = bd.build(s)
        self.assertIn("&lt;CDN &amp; cache&gt;", page)
        self.assertNotIn("<CDN", page)

    def test_contrast_in_both_themes(self) -> None:
        for name, t in bd.THEMES.items():
            for text in ("ink", "muted"):
                for surface in ("bg", "group", "node"):
                    self.assertGreaterEqual(contrast(t[text], t[surface]), 4.5, f"{name} {text} on {surface}")
            for line in ("flow", "async", "dependency", "node-line"):
                for surface in ("bg", "group"):
                    self.assertGreaterEqual(contrast(t[line], t[surface]), 3.0, f"{name} {line} on {surface}")

    def test_badge_fallback_goes_into_key(self) -> None:
        lay = bd.layout(SHOP)
        lay.routes[0].badge = 1
        page = bd.render_html(SHOP, lay)
        self.assertIn('<ol class="key">', page)
        self.assertIn("Shopper to CDN: HTML, JS", page)


class CommandLine(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_build(self, spec, *extra: str, env: dict | None = None) -> subprocess.CompletedProcess:
        path = self.dir / "spec.json"
        path.write_text(spec if isinstance(spec, str) else json.dumps(spec), encoding="utf-8")
        return subprocess.run([sys.executable, str(BUILD), str(path), "-o", str(self.dir / "out.html"), *extra],
                              capture_output=True, text=True, timeout=120, env=env)

    def test_writes_html(self) -> None:
        result = self.run_build(SHOP)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.dir / "out.html").read_text(encoding="utf-8").startswith("<!DOCTYPE html>"))

    def test_spec_errors_exit_one_and_write_nothing(self) -> None:
        bad = shop()
        bad["edges"][0]["label"] = ""
        result = self.run_build(bad)
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.dir / "out.html").exists())
        self.assertIn("unlabelled", result.stderr)

    def test_unreadable_spec_exit_two(self) -> None:
        self.assertEqual(self.run_build("{nope").returncode, 2)

    def test_png_degrades_without_browser(self) -> None:
        env = dict(os.environ, DIAGRAM_BROWSER=str(self.dir / "no-such-browser"))
        result = self.run_build(SHOP, "--png", str(self.dir / "out.png"), env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PNG skipped", result.stdout)
        self.assertTrue((self.dir / "out.html").exists())

    def test_find_browser_honours_env(self) -> None:
        with mock.patch.dict(os.environ, {"DIAGRAM_BROWSER": str(self.dir / "missing")}):
            self.assertIsNone(bd.find_browser())
        fake = self.dir / "browser"
        fake.write_text("", encoding="utf-8")
        with mock.patch.dict(os.environ, {"DIAGRAM_BROWSER": str(fake)}):
            self.assertEqual(bd.find_browser(), str(fake))

    def test_render_png_never_raises_when_browser_breaks(self) -> None:
        with mock.patch.object(bd, "find_browser", return_value=str(self.dir / "not-executable")):
            ok, message = bd.render_png("<html></html>", self.dir / "x.png", 100, 100)
        self.assertFalse(ok)
        self.assertIn("PNG skipped", message)


if __name__ == "__main__":
    unittest.main()
