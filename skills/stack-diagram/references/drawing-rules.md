# Drawing rules

Read this when drawing or editing an architecture SVG by hand, choosing how to group nodes, or reviewing someone else's diagram. The builder applies these rules automatically; by hand you have to apply them yourself.

## Contents

- Choosing groups
- Boxes and text
- Edges
- Colour, themes and contrast
- Self-contained output
- Review checklist

## Choosing groups

Pick one grouping question per view and stick to it:

- **Where does it run?** Networks, accounts, clusters, regions. Good for operations and incident readers.
- **Whom does it trust?** Public internet, authenticated zone, internal only, third parties. Good for security conversations; every line crossing a frame is a boundary to defend.
- **Which layer is it?** Presentation, application, data. Good for onboarding.
- **Who owns it?** Teams. Good for planning; pair with `dependency` edges.

Mixing questions in one view (a team frame inside a network frame inside a layer) produces nested boxes that no reader can decode. Nest at most one level, and only when both levels answer the same question (a subnet inside a network).

## Boxes and text

- One box per deployable unit or outside party. A library inside a service is part of that service's role, not its own box.
- Name in the label, role underneath in smaller muted text. Keep names under about 30 characters.
- Leave at least 40 px between boxes in a row and a full corridor (120 px or more) between columns where lines and labels must fit.
- Use the same box size throughout a view; size differences read as importance.
- Shapes are generic: rounded rectangle for a service, a curved top line for a data store, parallel bars for a queue, a pill for a person or client, a dashed outline for systems you do not run. Explain any shape you use in the legend.

## Edges

- **Three kinds, always in the legend:**
  - request or data flow: solid, strongest colour, filled arrowhead
  - async message or event: dashed, second colour, open arrowhead
  - dependency or ownership (build, deploy, configuration, "owned by"): dotted, neutral colour, hollow diamond
- **Anchor on box edges.** A line starts and ends on the outline of a box, on the side that faces its direction of travel, and stops 1 px short so the arrowhead touches the outline. Never start a line inside a box or from the middle of its text.
- **Route through corridors.** Lines run horizontally and vertically through the empty space between boxes. A line may cross another line; it must never cross a box, a box's text, a group title or an edge label.
- **Separate parallel lines.** Two lines in the same corridor get different tracks (about 8 to 10 px apart), and two lines on the same box side get different end points.
- **Label every edge** with what moves (payload and, where it matters, protocol): "orders, HTTPS", "card token", "nightly export". Put the label beside its own line, on a background chip, clear of frame borders. If a label cannot sit cleanly, use a small number on the line and a numbered key.
- **One direction.** The main path reads left to right or top to bottom. Responses are implied by a request arrow; do not draw a return arrow for every call.

## Colour, themes and contrast

- Define colours once as CSS custom properties and switch them with `prefers-color-scheme` (and a `data-theme` override). Do not maintain two drawings.
- Text needs a contrast ratio of at least 4.5:1 against what it sits on; lines and arrowheads at least 3:1 against the background. Check both themes.
- Never use colour as the only difference between edge kinds; the dash pattern and arrowhead carry the meaning too.
- Keep fills quiet (light tints in light mode, slightly raised greys in dark mode) so the lines carry the attention.

## Self-contained output

- Inline the SVG in the HTML; inline the CSS in a `<style>` block.
- Use a system font stack (`system-ui, sans-serif` and fallbacks). No web fonts.
- No `<script>` (the diagram needs none), no `<link rel="stylesheet">`, no `<img>` pointing at files or URLs, no `@import`, no `url()` except `#fragment` references such as markers.
- If an image is truly needed, embed it as a `data:` URL, and prefer drawing it as SVG shapes.
- Keep a `<title>` and `<desc>` on the SVG and a text list of connections, so the diagram survives a screen reader, a search and a translation tool.

## Review checklist

Run `check_diagram.py`, then look:

- [ ] At most about 12 to 15 nodes; otherwise split.
- [ ] Every node is labelled and connected; nothing invented.
- [ ] Every edge has a kind and a label saying what moves.
- [ ] No line crosses a box, a box's text, a group title or an edge label.
- [ ] Each edge label sits next to its own line, not next to a neighbour's.
- [ ] The main path reads in one direction.
- [ ] Groups answer one question, and their titles say which.
- [ ] Legend present and matches the kinds and shapes used.
- [ ] Readable in light and dark; contrast checked.
- [ ] No logos, no remote fonts, scripts or images.
