# Spec and layout

Read this when writing a spec for `build_diagram.py`, when the layout comes out cramped or tangled, or when splitting a large system into several views.

## Contents

- The spec
- How the layout works
- Steering the layout
- Splitting a large system
- What the output contains

## The spec

```json
{
  "title": "Online shop: checkout path",
  "subtitle": "Production, simplified",
  "direction": "LR",
  "groups": [
    { "id": "edge", "label": "Public edge" },
    { "id": "core", "label": "Private network" },
    { "id": "data", "label": "Data tier" }
  ],
  "nodes": [
    { "id": "shopper", "label": "Shopper", "role": "web browser", "shape": "actor" },
    { "id": "gw", "label": "API gateway", "role": "auth, rate limits", "group": "edge" },
    { "id": "orders", "label": "Orders service", "role": "checkout logic", "group": "core" },
    { "id": "db", "label": "Orders database", "role": "relational", "shape": "store", "group": "data" },
    { "id": "queue", "label": "Order events", "role": "event stream", "shape": "queue", "group": "data" },
    { "id": "ci", "label": "CI pipeline", "role": "build and deploy" }
  ],
  "edges": [
    { "from": "shopper", "to": "gw", "kind": "flow", "label": "HTTPS JSON" },
    { "from": "gw", "to": "orders", "kind": "flow", "label": "orders" },
    { "from": "orders", "to": "db", "kind": "flow", "label": "SQL writes" },
    { "from": "orders", "to": "queue", "kind": "async", "label": "order placed" },
    { "from": "ci", "to": "orders", "kind": "dependency", "label": "deploys" }
  ]
}
```

| Field | Required | Notes |
|---|---|---|
| `title` | yes | Also the SVG `<title>` and the page title. |
| `subtitle` | no | Scope and date, such as "Production, March". |
| `direction` | no | `LR` (default) or `TB`. |
| `lang` | no | Language of the labels, default `en`. |
| `groups[].id`, `.label` | yes for each group | Keep labels under 30 characters. |
| `nodes[].id`, `.label` | yes | Label under 30 characters; put detail in `role`. |
| `nodes[].role` | no | One short lowercase phrase under the name. |
| `nodes[].group` | no | A group id. Ungrouped nodes (people, outside parties) sit in an unframed band first. |
| `nodes[].shape` | no | `service` (default), `store`, `queue`, `actor`, `external`. Shapes are generic outlines; the legend explains any used. |
| `nodes[].rank` | no | Pins the node to a column (0 is first). Use sparingly. |
| `edges[].from`, `.to` | yes | Node ids; no self-loops. |
| `edges[].kind` | yes | `flow`, `async` or `dependency`. |
| `edges[].label` | yes | What moves, under 32 characters. |

Validation errors stop the build and are all listed at once: missing title, unknown ids, duplicate ids, unlabelled nodes or edges, unconnected nodes, unknown kinds or shapes, and more nodes than the limit. Warnings (long labels, more than 12 nodes, empty groups) print but do not stop it.

## How the layout works

1. **Columns from flow.** Each node's column is the length of the longest chain of edges leading to it. Cycles are broken by ignoring the edge that closes them, preferring to keep `flow` edges over `async`, and `async` over `dependency`. Empty columns are removed.
2. **Bands from groups.** Each group becomes a full-width band (a row of the page in `LR`, a column in `TB`), in the order groups are listed; ungrouped nodes form an unframed band before them. Inside a band, nodes that share a column stack in spec order.
3. **Corridors.** The space between columns (gutters) and between rows (channels) is kept free of boxes. Every edge leaves its source on the side facing the flow, runs only through gutters and channels, and enters its target on a box side. Each edge gets its own track in a corridor and its own point on each box side, so lines do not overlap or share end points.
4. **Labels.** Each edge label is tried at several points along its own line, preferring long horizontal runs, and placed at the first spot that touches no box, no group title, no frame border, no other label and no other line. If no spot is clear, the edge gets a small numbered badge and its label goes into a numbered key under the drawing.

The result is the same for the same spec, so a diagram in version control changes only when its spec does.

## Steering the layout

- **Order matters.** Nodes that share a column stack in the order they appear in `nodes`. List them so related nodes sit next to each other.
- **Order groups by flow.** List groups from the user's side inwards (public edge, application, data), so the bands read in the same direction as the requests.
- **Too wide.** Many columns usually mean a long chain; consider whether every hop is worth showing, or switch to `TB`.
- **Too tall.** Many nodes in one column of one group; split the group or move some nodes into a detail view.
- **Badges appear.** Labels could not find a clear spot. Shorten labels, reduce crossings by reordering nodes, or split the view.
- **A back edge looks odd.** An edge pointing against the flow is routed around; if it is the main path, the direction of that edge or the grouping is probably wrong.
- **Pinning.** `rank` forces a column, for example to line up all data stores. It can create long detours; rebuild and look.

## Splitting a large system

When a system has more than about 15 nodes:

1. Draw an overview with one node per group or subsystem, and edges between them labelled with the main thing that moves.
2. Draw one detail view per subsystem. Show neighbouring subsystems as single `external` nodes at the edge of the view so the connections still make sense.
3. Use the same names for the same things in every view, and the same group labels.
4. Give every view a title that says which part it shows, and link the views from the overview's description or the surrounding document.

## What the output contains

- `<!DOCTYPE html>` page with a heading, the inline SVG, a legend for the edge kinds and any non-default shapes, a numbered key if badges were needed, and a collapsible "Connections as text" list.
- The SVG has `role="img"`, a `<title>` and a `<desc>` that lists every connection in words.
- Colours come from CSS custom properties: the light palette by default, the dark one when the viewer's system prefers dark, or forced with `--theme light` or `--theme dark` (sets `data-theme` on `<html>`).
- No scripts at all, no external fonts (a system font stack), no images.
- With `--png`, the builder runs a headless browser in a throwaway profile and writes `<name>-light.png` and `<name>-dark.png`. It never installs anything. Set `DIAGRAM_BROWSER` to a browser binary if it is not found automatically.
