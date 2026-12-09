#!/usr/bin/env python3
"""Build a self-contained architecture diagram (HTML with inline SVG) from a JSON spec.

The spec names groups (layers or trust zones), nodes and edges. The layout is
deterministic: nodes are placed in columns by flow order (left to right, or top to
bottom with "direction": "TB"), each group becomes a band, and every edge is routed
at right angles through the empty corridors between boxes, so no line passes through
a box or its text. Edge labels are placed where they collide with nothing; when no
such place exists the edge gets a numbered badge and the label goes in the key.

Spec (JSON):
  {
    "title": "Checkout service",            required
    "subtitle": "Production, 2026",          optional
    "direction": "LR" | "TB",                optional, default LR
    "groups": [ {"id": "edge", "label": "Public edge"} ],
    "nodes":  [ {"id": "web", "label": "Web app", "role": "browser client",
                 "group": "edge", "shape": "service|store|queue|actor|external",
                 "rank": 0 } ],                rank optional: pins the column
    "edges":  [ {"from": "web", "to": "api", "kind": "flow|async|dependency",
                 "label": "HTTPS JSON"} ]
  }

Output: one HTML file that loads nothing at view time (no fonts, scripts, images or
stylesheets from anywhere), with light and dark themes, a legend, a <title>/<desc>
and a text list of every connection.

Optional PNG: --png PATH renders PATH-light.png and PATH-dark.png with a headless
Chrome, Chromium or Edge if one is installed (or named by DIAGRAM_BROWSER). If none
is found, the HTML is still written and the PNG step is skipped with a message.

Exit codes: 0 written, 1 spec problems (nothing written), 2 usage or unreadable input.
Standard library only.

  python3 build_diagram.py spec.json -o diagram.html
  python3 build_diagram.py spec.json -o diagram.html --theme dark --png diagram.png
"""
from __future__ import annotations

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from time import monotonic

EDGE_KINDS = ("flow", "async", "dependency")
KIND_TEXT = {
    "flow": "Request or data flow",
    "async": "Async message or event",
    "dependency": "Dependency or ownership",
}
SHAPES = ("service", "store", "queue", "actor", "external")
SHAPE_TEXT = {
    "service": "Service or component",
    "store": "Data store",
    "queue": "Queue or stream",
    "actor": "Person or client",
    "external": "Outside system (not ours)",
}
SOFT_NODE_LIMIT = 12
HARD_NODE_LIMIT = 15

# Geometry (pixels). The text metrics are estimates for a system sans-serif face.
BOX_H = 60
BOX_W_MIN = 176
BOX_W_MAX = 264
CHAR_W_LABEL = 7.6
CHAR_W_ROLE = 6.4
CHAR_W_EDGE = 6.5
EDGE_LABEL_H = 16
GUTTER = {"LR": 168, "TB": 120}
ROW_GAP = {"LR": 46, "TB": 52}
LANE_GAP = 40
LANE_PAD = 20
HEADER = 28
MARGIN = 28
TRACK_STEP_GUTTER = 10
TRACK_STEP_CHANNEL = 7

THEMES = {
    "light": {
        "bg": "#ffffff", "group": "#f2f4f7", "group-line": "#8d97a5", "node": "#ffffff",
        "node-line": "#4d5764", "ink": "#161b22", "muted": "#4a5462",
        "flow": "#1d5bbf", "async": "#8a4700", "dependency": "#5a6472",
    },
    "dark": {
        "bg": "#10141a", "group": "#18202a", "group-line": "#6b7685", "node": "#1c2531",
        "node-line": "#9aa5b3", "ink": "#e9eef4", "muted": "#aeb8c4",
        "flow": "#83b5ff", "async": "#f2b661", "dependency": "#a7b1be",
    },
}


class SpecError(Exception):
    """The spec cannot be turned into a diagram."""


# ---------------------------------------------------------------- validation


def validate_spec(spec, max_nodes: int = HARD_NODE_LIMIT) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for a parsed spec. Errors block the build."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(spec, dict):
        return ["the spec must be a JSON object"], []
    if not str(spec.get("title", "")).strip():
        errors.append("\"title\" is missing; the diagram needs a title for readers and screen readers")
    direction = spec.get("direction", "LR")
    if direction not in ("LR", "TB"):
        errors.append(f"\"direction\" must be \"LR\" or \"TB\", not {direction!r}")

    groups = spec.get("groups", []) or []
    group_ids: set[str] = set()
    if not isinstance(groups, list):
        errors.append("\"groups\" must be a list")
        groups = []
    for i, g in enumerate(groups):
        if not isinstance(g, dict) or not isinstance(g.get("id"), str) or not g["id"].strip():
            errors.append(f"group {i + 1} has no id")
            continue
        if g["id"] in group_ids:
            errors.append(f"group id \"{g['id']}\" is used twice")
        group_ids.add(g["id"])
        label = str(g.get("label", "")).strip()
        if not label:
            errors.append(f"group \"{g['id']}\" has no label")
        elif len(label) > 30:
            warnings.append(f"group \"{g['id']}\" label is {len(label)} characters; keep it under 30")

    nodes = spec.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        errors.append("\"nodes\" must be a non-empty list")
        nodes = []
    node_ids: list[str] = []
    for i, n in enumerate(nodes):
        if not isinstance(n, dict) or not isinstance(n.get("id"), str) or not n["id"].strip():
            errors.append(f"node {i + 1} has no id")
            continue
        nid = n["id"]
        if nid in node_ids:
            errors.append(f"node id \"{nid}\" is used twice")
        node_ids.append(nid)
        label = str(n.get("label", "")).strip()
        if not label:
            errors.append(f"node \"{nid}\" is unlabelled; every box needs a readable name")
        elif len(label) > 30:
            warnings.append(f"node \"{nid}\" label is {len(label)} characters; put detail in \"role\"")
        if n.get("group") is not None and n.get("group") not in group_ids:
            errors.append(f"node \"{nid}\" names unknown group {n.get('group')!r}")
        if n.get("shape", "service") not in SHAPES:
            errors.append(f"node \"{nid}\" has unknown shape {n.get('shape')!r}; use one of {', '.join(SHAPES)}")
        if "rank" in n and (not isinstance(n["rank"], int) or isinstance(n["rank"], bool) or n["rank"] < 0):
            errors.append(f"node \"{nid}\" rank must be a whole number from 0")

    count = len(node_ids)
    if count > max_nodes:
        errors.append(f"{count} nodes is too many for one readable view (limit {max_nodes}); split it into "
                      "an overview plus one diagram per group")
    elif count > SOFT_NODE_LIMIT:
        warnings.append(f"{count} nodes; above {SOFT_NODE_LIMIT} a view gets hard to read, consider splitting")

    edges = spec.get("edges", []) or []
    if not isinstance(edges, list):
        errors.append("\"edges\" must be a list")
        edges = []
    connected: set[str] = set()
    known = set(node_ids)
    for i, e in enumerate(edges):
        where = f"edge {i + 1}"
        if not isinstance(e, dict):
            errors.append(f"{where} is not an object")
            continue
        src, dst = e.get("from"), e.get("to")
        where = f"edge {i + 1} ({src} -> {dst})"
        if src not in known:
            errors.append(f"{where}: unknown \"from\" node {src!r}")
        if dst not in known:
            errors.append(f"{where}: unknown \"to\" node {dst!r}")
        if src == dst and src in known:
            errors.append(f"{where}: an edge from a node to itself; describe it in the node's role instead")
        if e.get("kind") not in EDGE_KINDS:
            errors.append(f"{where}: kind must be one of {', '.join(EDGE_KINDS)}, not {e.get('kind')!r}")
        label = str(e.get("label", "")).strip()
        if not label:
            errors.append(f"{where}: unlabelled; say what moves along it (for example \"orders, HTTPS\")")
        elif len(label) > 32:
            warnings.append(f"{where}: label is {len(label)} characters; keep it short")
        if src in known and dst in known and src != dst:
            connected.update((src, dst))
    for nid in node_ids:
        if nid not in connected:
            errors.append(f"node \"{nid}\" is not connected to anything; connect it or leave it out")
    used_groups = {n.get("group") for n in nodes if isinstance(n, dict)}
    for gid in sorted(group_ids - used_groups):
        warnings.append(f"group \"{gid}\" has no nodes")
    return errors, warnings


# ---------------------------------------------------------------- layout model


@dataclass
class Box:
    id: str
    label: str
    role: str
    shape: str
    group: str | None
    rank: int = 0
    lane: int = 0
    slot: int = 0
    x: float = 0
    y: float = 0
    w: float = 0
    h: float = 0


@dataclass
class Route:
    index: int
    src: str
    dst: str
    kind: str
    label: str
    points: list[tuple[float, float]] = field(default_factory=list)
    label_box: tuple[float, float, float, float] | None = None  # x, y, w, h
    badge: int | None = None


@dataclass
class Layout:
    width: float
    height: float
    direction: str
    boxes: dict[str, Box]
    routes: list[Route]
    groups: list[dict]  # {"id", "label", "x", "y", "w", "h", "label_box"}


def text_width(text: str, per_char: float) -> float:
    return len(text) * per_char


def assign_ranks(node_ids: list[str], edges: list[dict], pinned: dict[str, int]) -> dict[str, int]:
    """Longest-path layering. Flow edges win over async, async over dependency, when breaking cycles."""
    order = {k: i for i, k in enumerate(EDGE_KINDS)}
    out: dict[str, list[str]] = {n: [] for n in node_ids}
    for e in sorted(edges, key=lambda e: order[e["kind"]]):
        out[e["from"]].append(e["to"])
    state: dict[str, int] = {}
    keep: dict[str, list[str]] = {n: [] for n in node_ids}

    def visit(root: str) -> None:
        stack = [(root, iter(out[root]))]
        state[root] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
                continue
            if state.get(nxt) == 1:
                continue  # back edge: ignored for ranking
            keep[node].append(nxt)
            if nxt not in state:
                state[nxt] = 1
                stack.append((nxt, iter(out[nxt])))

    for n in node_ids:
        if n not in state:
            visit(n)
    indegree = {n: 0 for n in node_ids}
    for n in node_ids:
        for m in keep[n]:
            indegree[m] += 1
    rank = {n: pinned.get(n, 0) for n in node_ids}
    queue = [n for n in node_ids if indegree[n] == 0]
    while queue:
        n = queue.pop(0)
        for m in keep[n]:
            if m not in pinned:
                rank[m] = max(rank[m], rank[n] + 1)
            indegree[m] -= 1
            if indegree[m] == 0:
                queue.append(m)
    # Close gaps so there are no empty columns.
    used = sorted(set(rank.values()))
    remap = {r: i for i, r in enumerate(used)}
    return {n: remap[r] for n, r in rank.items()}


def layout(spec: dict) -> Layout:
    errors, _ = validate_spec(spec, max_nodes=10_000)
    if errors:
        raise SpecError("; ".join(errors))
    direction = spec.get("direction", "LR")
    lr = direction == "LR"
    groups = list(spec.get("groups") or [])
    nodes = spec["nodes"]
    edges = spec.get("edges") or []

    box_w = max(BOX_W_MIN, *(text_width(str(n["label"]), CHAR_W_LABEL) + 24 for n in nodes),
                *(text_width(str(n.get("role", "")), CHAR_W_ROLE) + 24 for n in nodes))
    box_w = min(box_w, BOX_W_MAX)
    b_major, b_minor = (box_w, BOX_H) if lr else (BOX_H, box_w)
    gutter, row_gap = GUTTER[direction], ROW_GAP[direction]

    ranks = assign_ranks([n["id"] for n in nodes], edges,
                         {n["id"]: n["rank"] for n in nodes if "rank" in n})
    n_cols = max(ranks.values()) + 1

    # Lanes: ungrouped nodes first (no frame), then groups in spec order.
    lane_keys: list[str | None] = []
    if any(n.get("group") is None for n in nodes):
        lane_keys.append(None)
    lane_keys += [g["id"] for g in groups if any(n.get("group") == g["id"] for n in nodes)]
    group_label = {g["id"]: str(g["label"]) for g in groups}

    boxes: dict[str, Box] = {}
    slots: dict[tuple[int, int], int] = {}
    for n in nodes:
        lane = lane_keys.index(n.get("group"))
        key = (lane, ranks[n["id"]])
        slot = slots.get(key, 0)
        slots[key] = slot + 1
        boxes[n["id"]] = Box(n["id"], str(n["label"]).strip(), str(n.get("role", "")).strip(),
                             n.get("shape", "service"), n.get("group"), ranks[n["id"]], lane, slot)

    label_w = {k: text_width(group_label[k], CHAR_W_LABEL) + 24 if k else 0 for k in lane_keys}
    has_header = any(k is not None for k in lane_keys)
    # Room on the major axis before column 0: lane padding, plus the header in TB,
    # plus extra so a long group label in LR ends before the first gutter.
    extra_lr = max([0.0] + [label_w[k] - (LANE_PAD + b_major) for k in lane_keys if k]) if lr else 0.0
    m0 = MARGIN + LANE_PAD + extra_lr + (HEADER if (not lr and has_header) else 0)

    def col_start(c: int) -> float:
        return m0 + c * (b_major + gutter)

    # Minor axis: lanes stacked with gaps; rows inside lanes.
    n_cursor = MARGIN + LANE_GAP
    lane_span: list[tuple[float, float]] = []
    row_starts: list[tuple[int, int, float]] = []  # lane, row, minor start
    for li, key in enumerate(lane_keys):
        rows = max(v for (lane, _), v in slots.items() if lane == li)
        start = n_cursor
        inner = start + (HEADER if (lr and key) else 0) + LANE_PAD
        for r in range(rows):
            row_starts.append((li, r, inner + r * (b_minor + row_gap)))
        end = inner + rows * b_minor + (rows - 1) * row_gap + LANE_PAD
        if not lr and key:
            end = max(end, start + label_w[key])
        lane_span.append((start, end))
        n_cursor = end + LANE_GAP
    row_n = {(li, r): n for li, r, n in row_starts}

    for b in boxes.values():
        major, minor = col_start(b.rank), row_n[(b.lane, b.slot)]
        b.x, b.y = (major, minor) if lr else (minor, major)
        b.w, b.h = box_w, BOX_H

    def to_real(m: float, n: float) -> tuple[float, float]:
        return (m, n) if lr else (n, m)

    def major_of(b: Box) -> float:
        return b.x if lr else b.y

    def minor_of(b: Box) -> float:
        return b.y if lr else b.x

    # Channels: horizontal (LR) or vertical (TB) corridors between rows, ordered on the minor axis.
    ordered_rows = sorted(row_starts, key=lambda t: t[2])
    channels: list[float] = []
    channel_cap: list[float] = []
    for i, (li, r, n) in enumerate(ordered_rows):
        if i == 0:
            channels.append(lane_span[li][0] - LANE_GAP / 2)
            channel_cap.append(LANE_GAP / 2 - 4)
            continue
        pli, pr, pn = ordered_rows[i - 1]
        if pli == li:
            channels.append(pn + b_minor + row_gap / 2)
            channel_cap.append(row_gap / 2 - 6)
        else:
            channels.append(lane_span[pli][1] + LANE_GAP / 2)
            channel_cap.append(LANE_GAP / 2 - 4)
    last_li = ordered_rows[-1][0]
    channels.append(lane_span[last_li][1] + LANE_GAP / 2)
    channel_cap.append(LANE_GAP / 2 - 4)
    row_index = {(li, r): i for i, (li, r, _) in enumerate(ordered_rows)}

    # Ports: spread the edge ends along each box side so lines never share an end point.
    ends: dict[tuple[str, str], list[tuple[float, int, str]]] = {}
    plans = []
    for i, e in enumerate(edges):
        s, t = boxes[e["from"]], boxes[e["to"]]
        target_side = "lo" if t.rank > s.rank else "hi"
        plans.append((i, e, s, t, target_side))
        ends.setdefault((s.id, "hi"), []).append((minor_of(t) + b_minor / 2, i, "src"))
        ends.setdefault((t.id, target_side), []).append((minor_of(s) + b_minor / 2, i, "dst"))
    port: dict[tuple[int, str], float] = {}
    for (nid, _side), items in ends.items():
        items.sort()
        b = boxes[nid]
        for k, (_, i, role) in enumerate(items):
            port[(i, role)] = minor_of(b) + b_minor * (k + 1) / (len(items) + 1)

    gutter_use: dict[int, int] = {}
    channel_use: dict[int, int] = {}

    def gutter_track(c: int) -> float:
        k = gutter_use.get(c, 0)
        gutter_use[c] = k + 1
        offset = ((k + 1) // 2) * TRACK_STEP_GUTTER * (1 if k % 2 else -1)
        cap = gutter / 2 - 24
        offset = max(-cap, min(cap, offset))
        return col_start(c) + b_major + gutter / 2 + offset

    def channel_track(ch: int) -> float:
        k = channel_use.get(ch, 0)
        channel_use[ch] = k + 1
        offset = ((k + 1) // 2) * TRACK_STEP_CHANNEL * (1 if k % 2 else -1)
        offset = max(-channel_cap[ch], min(channel_cap[ch], offset))
        return channels[ch] + offset

    routes: list[Route] = []
    for i, e, s, t, target_side in plans:
        ps, pt = port[(i, "src")], port[(i, "dst")]
        s_hi = major_of(s) + b_major
        t_lo, t_hi = major_of(t), major_of(t) + b_major
        pts: list[tuple[float, float]] = [(s_hi, ps)]
        if t.rank == s.rank + 1 or t.rank == s.rank:
            g = gutter_track(s.rank)
            end = t_lo if target_side == "lo" else t_hi
            pts += [(g, ps), (g, pt), (end, pt)]
        else:
            ti = row_index[(t.lane, t.slot)]
            above, below = ti, ti + 1  # channel indexes bracketing the target row
            ch = above if abs(channels[above] - ps) <= abs(channels[below] - ps) else below
            g1 = gutter_track(s.rank)
            cy = channel_track(ch)
            if target_side == "lo":
                g2, end = gutter_track(t.rank - 1), t_lo
            else:
                g2, end = gutter_track(t.rank), t_hi
            pts += [(g1, ps), (g1, cy), (g2, cy), (g2, pt), (end, pt)]
        real = [to_real(m, n) for m, n in pts]
        cleaned: list[tuple[float, float]] = []
        for p in real:
            p = (round(p[0], 1), round(p[1], 1))
            if cleaned and p == cleaned[-1]:
                continue
            if len(cleaned) >= 2 and (cleaned[-2][0] == cleaned[-1][0] == p[0] or cleaned[-2][1] == cleaned[-1][1] == p[1]):
                cleaned[-1] = p
                continue
            cleaned.append(p)
        routes.append(Route(i, e["from"], e["to"], e["kind"], str(e["label"]).strip(), cleaned))

    # Group frames.
    frames = []
    last_major = col_start(n_cols - 1) + b_major + LANE_PAD
    first_major = col_start(0) - LANE_PAD - extra_lr - (HEADER if not lr else 0)
    for li, key in enumerate(lane_keys):
        if key is None:
            continue
        n_start, n_end = lane_span[li]
        x, y = to_real(first_major, n_start)
        x2, y2 = to_real(last_major, n_end)
        lw = label_w[key] - 12
        frames.append({"id": key, "label": group_label[key], "x": x, "y": y, "w": x2 - x, "h": y2 - y,
                       "label_box": (x + 12, y + 6, lw, 18)})

    xs = [p[0] for r in routes for p in r.points] + [b.x + b.w for b in boxes.values()] + [f["x"] + f["w"] for f in frames]
    ys = [p[1] for r in routes for p in r.points] + [b.y + b.h for b in boxes.values()] + [f["y"] + f["h"] for f in frames]
    width = max(xs) + MARGIN
    height = max(ys) + MARGIN
    result = Layout(width, height, direction, boxes, routes, frames)
    place_labels(result)
    xs = [lb[0] + lb[2] for r in result.routes if (lb := r.label_box)]
    ys = [lb[1] + lb[3] for r in result.routes if (lb := r.label_box)]
    result.width = max([result.width] + [x + 8 for x in xs])
    result.height = max([result.height] + [y + 8 for y in ys])
    return result


# ---------------------------------------------------------------- label placement


def overlaps(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def segment_rect(p: tuple[float, float], q: tuple[float, float], pad: float = 1.5) -> tuple[float, float, float, float]:
    x1, x2 = sorted((p[0], q[0]))
    y1, y2 = sorted((p[1], q[1]))
    return (x1 - pad, y1 - pad, x2 - x1 + 2 * pad, y2 - y1 + 2 * pad)


def place_labels(lay: Layout) -> None:
    obstacles = [(b.x - 4, b.y - 4, b.w + 8, b.h + 8) for b in lay.boxes.values()]
    obstacles += [f["label_box"] for f in lay.groups]
    for f in lay.groups:  # keep labels off the frame lines so no border runs through text
        x, y, w, h = f["x"], f["y"], f["w"], f["h"]
        obstacles += [(x - 2, y - 2, w + 4, 4), (x - 2, y + h - 2, w + 4, 4),
                      (x - 2, y - 2, 4, h + 4), (x + w - 2, y - 2, 4, h + 4)]
    placed: list[tuple[float, float, float, float]] = []
    seg_by_route = {r.index: [segment_rect(p, q) for p, q in zip(r.points, r.points[1:])] for r in lay.routes}
    badge = 0
    for r in lay.routes:
        others = [s for idx, segs in seg_by_route.items() if idx != r.index for s in segs]
        chosen = None
        for size in ((text_width(r.label, CHAR_W_EDGE) + 10, EDGE_LABEL_H), (20, EDGE_LABEL_H)):
            for cand in label_candidates(r.points, *size):
                if cand[0] < 2 or cand[1] < 2:
                    continue
                own = [segment_rect(p, q) for p, q in zip(r.points, r.points[1:])]
                blockers = obstacles + placed + others + own
                if not any(overlaps(cand, o) for o in blockers):
                    chosen = cand
                    break
            if chosen:
                if size[0] == 20:
                    badge += 1
                    r.badge = badge
                break
        if chosen is None:  # nothing clear anywhere: badge at the first segment's midpoint
            badge += 1
            r.badge = badge
            (x1, y1), (x2, y2) = r.points[0], r.points[1]
            chosen = ((x1 + x2) / 2 - 10, (y1 + y2) / 2 - EDGE_LABEL_H - 3, 20, EDGE_LABEL_H)
        r.label_box = chosen
        placed.append((chosen[0] - 2, chosen[1] - 2, chosen[2] + 4, chosen[3] + 4))


def label_candidates(points: list[tuple[float, float]], w: float, h: float):
    segs = list(zip(points, points[1:]))
    # Prefer long segments; horizontal before vertical at equal length.
    order = sorted(range(len(segs)), key=lambda i: (-(abs(segs[i][0][0] - segs[i][1][0]) + abs(segs[i][0][1] - segs[i][1][1])),
                                                     segs[i][0][1] != segs[i][1][1], i))
    for i in order:
        (x1, y1), (x2, y2) = segs[i]
        for t in (0.5, 0.35, 0.65, 0.2, 0.8):
            x, y = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
            if y1 == y2:  # horizontal: above, then below
                yield (x - w / 2, y - h - 3, w, h)
                yield (x - w / 2, y + 3, w, h)
            else:  # vertical: right, then left
                yield (x + 5, y - h / 2, w, h)
                yield (x - 5 - w, y - h / 2, w, h)


# ---------------------------------------------------------------- rendering


def esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def css() -> str:
    def block(theme: dict) -> str:
        return "".join(f"--{k}:{v};" for k, v in theme.items())

    light, dark = block(THEMES["light"]), block(THEMES["dark"])
    return f"""
:root{{{light}color-scheme:light dark}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark}}}}}
:root[data-theme=dark]{{{dark}}}
:root[data-theme=light]{{{light}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}}
main{{padding:24px 28px 32px;max-width:100%}}
h1{{font-size:22px;margin:0 0 4px}}
.sub{{color:var(--muted);margin:0 0 16px}}
figure{{margin:0}}
svg.diagram{{display:block;max-width:100%;height:auto}}
.grp rect{{fill:var(--group);stroke:var(--group-line);stroke-width:1}}
.grp text{{fill:var(--muted);font-size:12px;font-weight:600;letter-spacing:.04em;text-transform:uppercase}}
.node .body{{fill:var(--node);stroke:var(--node-line);stroke-width:1.4}}
.node .deco{{fill:none;stroke:var(--node-line);stroke-width:1.2}}
.node.external .body{{stroke-dasharray:5 4}}
.node .name{{fill:var(--ink);font-size:13px;font-weight:600}}
.node .role{{fill:var(--muted);font-size:11px}}
.edge{{fill:none;stroke-linejoin:round}}
.edge.flow{{stroke:var(--flow);stroke-width:2}}
.edge.async{{stroke:var(--async);stroke-width:1.8;stroke-dasharray:7 5}}
.edge.dependency{{stroke:var(--dependency);stroke-width:1.5;stroke-dasharray:2 4}}
.mk-flow{{fill:var(--flow)}} .mk-async{{fill:none;stroke:var(--async);stroke-width:1.6}}
.mk-dependency{{fill:var(--bg);stroke:var(--dependency);stroke-width:1.4}}
.elabel rect{{fill:var(--bg);stroke:none}}
.elabel text{{fill:var(--ink);font-size:11px}}
.badge rect{{fill:var(--bg);stroke:var(--ink);stroke-width:1}}
.legend{{display:flex;flex-wrap:wrap;gap:8px 24px;margin:14px 0 0;padding:0;list-style:none;color:var(--ink);font-size:13px}}
.legend li{{display:flex;align-items:center;gap:8px}}
.legend svg{{flex:none}}
.key{{margin:10px 0 0;padding-left:20px;font-size:13px}}
details{{margin-top:16px;font-size:13px}}
summary{{cursor:pointer;color:var(--muted)}}
"""


def markers() -> str:
    return (
        '<defs>'
        '<marker id="m-flow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
        '<path class="mk-flow" d="M0,0 L10,5 L0,10 z"/></marker>'
        '<marker id="m-async" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="9" markerHeight="9" orient="auto-start-reverse">'
        '<path class="mk-async" d="M1,1 L9,5 L1,9"/></marker>'
        '<marker id="m-dependency" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="9" markerHeight="9" orient="auto-start-reverse">'
        '<path class="mk-dependency" d="M1,6 L6,1 L11,6 L6,11 z"/></marker>'
        '</defs>'
    )


def node_svg(b: Box) -> str:
    x, y, w, h = b.x, b.y, b.w, b.h
    rx = h / 2 if b.shape == "actor" else 6
    parts = [f'<g class="node {b.shape}" id="node-{esc(b.id)}">',
             f'<rect class="body" x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx:.1f}"/>']
    if b.shape == "store":
        parts.append(f'<path class="deco" d="M{x:.1f},{y + 9:.1f} Q{x + w / 2:.1f},{y + 17:.1f} {x + w:.1f},{y + 9:.1f}"/>')
    elif b.shape == "queue":
        for dx in (10, 16):
            parts.append(f'<path class="deco" d="M{x + w - dx:.1f},{y + 10:.1f} V{y + h - 10:.1f}"/>')
    cx = x + w / 2
    if b.role:
        parts.append(f'<text class="name" x="{cx:.1f}" y="{y + 26:.1f}" text-anchor="middle">{esc(b.label)}</text>')
        parts.append(f'<text class="role" x="{cx:.1f}" y="{y + 43:.1f}" text-anchor="middle">{esc(b.role)}</text>')
    else:
        parts.append(f'<text class="name" x="{cx:.1f}" y="{y + h / 2 + 5:.1f}" text-anchor="middle">{esc(b.label)}</text>')
    parts.append("</g>")
    return "".join(parts)


def edge_path(r: Route) -> str:
    pts = list(r.points)
    # Stop 1 px short so the marker tip touches the box edge rather than overlapping it.
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    if x1 == x2:
        pts[-1] = (x2, y2 - 1 if y2 > y1 else y2 + 1)
    else:
        pts[-1] = (x2 - 1 if x2 > x1 else x2 + 1, y2)
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return f'<path class="edge {r.kind}" d="{d}" marker-end="url(#m-{r.kind})"/>'


def label_svg(r: Route) -> str:
    x, y, w, h = r.label_box
    if r.badge:
        return (f'<g class="badge"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8"/>'
                f'<text class="elabel" x="{x + w / 2:.1f}" y="{y + h - 4:.1f}" text-anchor="middle" '
                f'style="fill:var(--ink);font-size:11px">{r.badge}</text></g>')
    return (f'<g class="elabel"><rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="3"/>'
            f'<text x="{x + w / 2:.1f}" y="{y + h - 4:.1f}" text-anchor="middle">{esc(r.label)}</text></g>')


def describe(spec: dict, lay: Layout) -> list[str]:
    names = {b.id: b.label for b in lay.boxes.values()}
    lines = []
    for r in lay.routes:
        lines.append(f"{names[r.src]} to {names[r.dst]}: {r.label} ({KIND_TEXT[r.kind].lower()})")
    return lines


def legend_item(kind: str) -> str:
    return (f'<li><svg width="46" height="14" aria-hidden="true"><path class="edge {kind}" d="M2,7 L38,7" marker-end="url(#m-{kind})"/></svg>{esc(KIND_TEXT[kind])}</li>')


def shape_item(shape: str) -> str:
    rx = 7 if shape == "actor" else 3
    deco = {"store": '<path class="deco" d="M1,4 Q15,8 29,4"/>',
            "queue": '<path class="deco" d="M21,3 V13 M25,3 V13"/>'}.get(shape, "")
    return (f'<li><svg width="30" height="16" aria-hidden="true"><g class="node {shape}">'
            f'<rect class="body" x="1" y="1" width="28" height="14" rx="{rx}"/>{deco}</g></svg>{esc(SHAPE_TEXT[shape])}</li>')


def render_html(spec: dict, lay: Layout, theme: str = "auto") -> str:
    title = str(spec["title"]).strip()
    subtitle = str(spec.get("subtitle", "")).strip()
    lines = describe(spec, lay)
    groups_text = ", ".join(f["label"] for f in lay.groups)
    desc = (f"{len(lay.boxes)} components" + (f" in groups: {groups_text}" if groups_text else "") + ". "
            + "; ".join(lines) + ".")
    svg = [f'<svg class="diagram" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lay.width:.0f} {lay.height:.0f}" '
           f'width="{lay.width:.0f}" height="{lay.height:.0f}" role="img" aria-labelledby="dg-title dg-desc">',
           f'<title id="dg-title">{esc(title)}</title><desc id="dg-desc">{esc(desc)}</desc>', markers()]
    for f in lay.groups:
        lx, ly = f["label_box"][0], f["label_box"][1] + 14
        svg.append(f'<g class="grp"><rect x="{f["x"]:.1f}" y="{f["y"]:.1f}" width="{f["w"]:.1f}" height="{f["h"]:.1f}" rx="10"/>'
                   f'<text x="{lx:.1f}" y="{ly:.1f}">{esc(f["label"])}</text></g>')
    svg += [edge_path(r) for r in lay.routes]
    svg += [node_svg(b) for b in lay.boxes.values()]
    svg += [label_svg(r) for r in lay.routes]
    svg.append("</svg>")

    kinds = [k for k in EDGE_KINDS if any(r.kind == k for r in lay.routes)]
    shapes = [s for s in SHAPES if s != "service" and any(b.shape == s for b in lay.boxes.values())]
    legend = '<ul class="legend" aria-label="Legend">' + "".join(legend_item(k) for k in kinds)
    legend += "".join(shape_item(s) for s in shapes) + "</ul>"
    names = {b.id: b.label for b in lay.boxes.values()}
    badges = [r for r in lay.routes if r.badge]
    key = ""
    if badges:
        key = '<ol class="key">' + "".join(
            f'<li value="{r.badge}">{esc(names[r.src])} to {esc(names[r.dst])}: {esc(r.label)}</li>' for r in badges) + "</ol>"
    text_alt = ("<details><summary>Connections as text</summary><ul>"
                + "".join(f"<li>{esc(line)}</li>" for line in lines) + "</ul></details>")
    theme_attr = "" if theme == "auto" else f' data-theme="{theme}"'
    return (
        f'<!DOCTYPE html>\n<html lang="{esc(spec.get("lang", "en"))}"{theme_attr}>\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>{esc(title)}</title>\n'
        f'<style>{css()}</style>\n</head>\n<body>\n<main>\n<h1>{esc(title)}</h1>\n'
        + (f'<p class="sub">{esc(subtitle)}</p>\n' if subtitle else "")
        + f'<figure>\n{"".join(svg)}\n<figcaption>{legend}{key}</figcaption>\n</figure>\n{text_alt}\n</main>\n</body>\n</html>\n'
    )


# ---------------------------------------------------------------- PNG (optional)

BROWSER_NAMES = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "chrome",
                 "microsoft-edge", "msedge")
# Usual install locations on macOS (application bundle names) and Windows.
MAC_BUNDLES = ("Chromium", "Google Chrome", "Microsoft Edge")
WINDOWS_EXES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)
BROWSER_PATHS = tuple(f"/Applications/{b}.app/Contents/MacOS/{b}" for b in MAC_BUNDLES) + WINDOWS_EXES


def find_browser() -> str | None:
    named = os.environ.get("DIAGRAM_BROWSER")
    if named:
        return named if Path(named).is_file() else None
    for name in BROWSER_NAMES:
        found = shutil.which(name)
        if found:
            return found
    for path in BROWSER_PATHS:
        if Path(path).is_file():
            return path
    return None


def render_png(html_text: str, png_path: Path, width: float, height: float) -> tuple[bool, str]:
    """Screenshot the page with a headless browser in a throwaway profile. Never raises."""
    browser = find_browser()
    if not browser:
        return False, "no headless Chrome, Chromium or Edge found (set DIAGRAM_BROWSER to one); PNG skipped"
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "diagram.html"
        page.write_text(html_text, encoding="utf-8")
        cmd = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
               "--no-default-browser-check", f"--user-data-dir={Path(tmp) / 'profile'}",
               "--force-device-scale-factor=2", f"--window-size={int(width) + 64},{int(height) + 260}",
               f"--screenshot={png_path.resolve()}", page.resolve().as_uri()]
        if png_path.exists():
            png_path.unlink()
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            return False, f"browser failed to start ({exc}); PNG skipped"
        # Some headless builds write the screenshot and then linger; stop the browser
        # once the file exists and has stopped growing, or after the time limit.
        deadline = monotonic() + 90
        last_size = -1
        try:
            while monotonic() < deadline:
                try:
                    proc.wait(timeout=1)
                    break
                except subprocess.TimeoutExpired:
                    size = png_path.stat().st_size if png_path.exists() else -1
                    if size > 0 and size == last_size:
                        break
                    last_size = size
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
    if png_path.is_file() and png_path.stat().st_size > 0:
        return True, f"wrote {png_path}"
    return False, "browser ran but wrote no PNG; open the HTML and capture it by hand"


# ---------------------------------------------------------------- command line


def build(spec: dict, theme: str = "auto", max_nodes: int = HARD_NODE_LIMIT) -> tuple[str, Layout, list[str]]:
    errors, warnings = validate_spec(spec, max_nodes)
    if errors:
        raise SpecError("\n".join(errors))
    lay = layout(spec)
    return render_html(spec, lay, theme), lay, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a self-contained HTML/SVG architecture diagram from a JSON spec.",
        epilog="Exit 0: written. Exit 1: spec problems, nothing written. Exit 2: usage or unreadable input.",
    )
    parser.add_argument("spec", type=Path, help="JSON spec file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="HTML file to write")
    parser.add_argument("--theme", choices=("auto", "light", "dark"), default="auto",
                        help="auto follows the viewer's system setting (default)")
    parser.add_argument("--png", type=Path, metavar="PATH",
                        help="also render PATH with -light and -dark suffixes, if a headless browser exists")
    parser.add_argument("--max-nodes", type=int, default=HARD_NODE_LIMIT,
                        help=f"refuse specs with more nodes than this (default {HARD_NODE_LIMIT})")
    args = parser.parse_args(argv)
    try:
        spec = json.loads(args.spec.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"build_diagram: cannot read {args.spec}: {exc}", file=sys.stderr)
        return 2
    try:
        page, lay, warnings = build(spec, args.theme, args.max_nodes)
    except SpecError as exc:
        print(f"build_diagram: the spec has problems; nothing written:\n{exc}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(page, encoding="utf-8")
    badges = sum(1 for r in lay.routes if r.badge)
    print(f"wrote {args.output} ({len(lay.boxes)} nodes, {len(lay.routes)} edges"
          + (f", {badges} label(s) moved to the numbered key" if badges else "") + ")")
    if args.png:
        stem, suffix = args.png.with_suffix(""), args.png.suffix or ".png"
        for theme in ("light", "dark"):
            target = Path(f"{stem}-{theme}{suffix}")
            ok, message = render_png(render_html(spec, lay, theme), target, lay.width, lay.height)
            print(message if ok else f"note: {message}")
            if not ok:
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
