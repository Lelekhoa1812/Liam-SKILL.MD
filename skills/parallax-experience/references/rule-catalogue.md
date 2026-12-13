# Rule catalogue

Every finding from `parallax_check.py` (PX) and `layer_check.py` (LC) has a rule id, a severity and a basis (S standard or primary page, P practitioner figure, J this skill's judgement). Plan rules (PL) are in [scene-plan-format.md](scene-plan-format.md). Read this when a finding is unclear or when you decide whether a warning can be accepted.

## Contents

- Page scanner rules (PX)
- Layer checker rules (LC)
- Suppressing a finding
- Exit codes

## Page scanner rules (PX)

| Rule | Severity | Basis | What it reports |
| --- | --- | --- | --- |
| PX000 | error | S | A `parallax-check: ignore` comment with no reason |
| PX001 | error / warning | S | Animating layout properties (`top`, `left`, `margin`, `width`, `height`, `background-position`, `box-shadow`) in keyframes or in a scroll handler. Error when the keyframes are scroll-linked or a scroll handler writes layout; warning for `filter` and for animations not tied to scroll |
| PX002 | error / warning | S | Motion with no `prefers-reduced-motion` handling anywhere; script motion that never calls `matchMedia`; timeline rules outside `no-preference` with no `reduce` override |
| PX003 | error / warning | S | `animation-timeline` written before the `animation` shorthand; not inside `@supports`; the gate tests only one of the pair; `timeline-scope: all`; a `view()` or `scroll()` timeline inside the `animation` shorthand |
| PX004 | error / warning / info | S | Taking over the scroll: `preventDefault` in wheel or touch handlers, `passive: false`, setting scroll position from a handler, virtual-scroll libraries, `scroll-behavior: smooth` outside `no-preference`, `overflow: hidden` on the page, `touch-action: none` on the page |
| PX005 | warning | S | `background-attachment: fixed` (ignored or broken on iOS Safari) |
| PX006 | error / warning | S | `will-change` on everything, on many elements, or on a layout property |
| PX007 | error / warning | S | An `<img>` with no `alt`; more than one image asking for high fetch priority |
| PX008 | warning | S | An `<img>` with no width and height or `aspect-ratio` |
| PX009 | warning | S | The first or high-priority image is lazy-loaded. The checker cannot see the fold: if the image is below the first screen, ignore the warning |
| PX010 | warning / info | S | A scroll handler that reads layout and writes style without batching in `requestAnimationFrame`; scroll listener present |
| PX025 | warning | S | An infinite animation outside the reduced-motion removal, with no pause or stop control (WCAG 2.2.2) |
| PX026 | warning | S | A paint property (`background-color`, `color`, `border-color`, `fill`, `stroke`, `clip-path`) animated in keyframes or transitioned; it repaints every frame |
| PX027 | warning | J | A pinned (sticky) stage exists but no keyframes change `opacity`, `clip-path` or a mask, so the picture never changes between steps. Detected from CSS only; a crossfade written in script is not seen |
| PX038 | error | S | A named timeline (`animation-timeline: --name`, a `var()` that resolves to a `--name`, or a `timeline-scope` name) that no `view-timeline` or `scroll-timeline` declares in the scanned CSS, so the animation never runs. A `var()` that cannot be resolved from the scanned files is reported as a notice, not as a finding |
| PX036 | warning | J | A control fixed to the screen (outside a header, nav, banner or cookie bar) that can cover copy on a phone. Move it into the header or the page flow, or suppress with the reason once checked at 360, 768 and 1280 px |
| PX037 | warning | J | A link to `#id` that sits inside the element with that id, so a call to action goes nowhere. Point it at a real destination the owner supplies |
| PX011 | warning | S | Visual order differing from source order (`order`, `row-reverse`, `column-reverse`) and positive `tabindex` |
| PX012 | warning | J | A file name that sounds like text baked into an image (title, headline, heading) |
| PX013 | warning | S | Autoplaying video with no controls |
| PX014 | warning | S | `perspective` with `translateZ` parallax |
| PX015 | warning | S | Sticky or fixed content with no `scroll-padding` or `scroll-margin` |
| PX020 | warning | J | A referenced image over the per-image byte limit (default 400 KB, set with `--max-image-kb`; looser than the 150 to 200 KB per-layer planning figure so a heavy plate is flagged, not every layer) |
| PX021 | error / warning | S | Total referenced image weight above the Lighthouse flag (error) or the recommended level (warning) |
| PX022 | warning | J | Decoded size of an image over the memory budget |
| PX023 | warning | J | A file over 2 MB or unreadable was not scanned, so the result is incomplete for it (use `--strict` to fail on this) |

## Layer checker rules (LC)

| Rule | Severity | Basis | What it reports |
| --- | --- | --- | --- |
| LC001 | error | S | The file cannot be read as an image |
| LC002 | warning | S | A readable image the script does not analyse (interlaced PNG, colour-key transparency, unusual depth). The layer is `incomplete`, never a pass |
| LC010 | error | S | A layer that should be see-through has no alpha channel (JPEG or RGB PNG). Opaque plates and opaque sequence frames (manifest role `plate` or `frame`, or a name passed to `--opaque`) are exempt |
| LC011 | error | S | An alpha channel in which every pixel is opaque |
| LC012 | error | S | Every pixel is below the minimum alpha: the layer is empty |
| LC013 | warning | S | Trace alpha: many nearly invisible pixels outside the subject |
| LC014 | warning | J | A checkerboard pattern in the colour data under transparent pixels |
| LC015 | warning | J | Green fringe on semi-transparent edge pixels |
| LC016 | warning | J | White fringe on semi-transparent edge pixels |
| LC017 | warning | J | A foreground layer that fills nearly the whole canvas |
| LC020 | error | S | Layers in one set differ in pixel size, so they will not register |
| LC021 | warning | S | The aspect ratio differs from the requested one |
| LC030 | warning | J | Megapixels over the per-layer budget |
| LC031 | warning | J | File weight over the per-layer budget |
| LC032 | warning | J | Total file weight of the set over budget |
| LC033 | warning | J | Total decoded memory of the set over budget |
| LC041 | warning | J | A layer has no manifest entry |
| LC042 | warning | J | A manifest entry is missing required fields |
| LC043 | warning | J | The licence text looks non-commercial; a person must read the actual terms |
| LC044 | error | S | The manifest says a watermark or provenance marker was removed |
| LC045 | warning | J | A manifest entry names a file that is not in the folder |

LC014, LC015 and LC016 are heuristics with no published benchmark. They flag candidates for a person to look at; a clean result does not prove the edges are good.

## Suppressing a finding

In CSS, HTML or JavaScript, put `parallax-check: ignore <reason>` in a comment on the line above the code. The reason is required (PX000 otherwise) and should say why the rule does not apply, for example "modal lock only, see dialog script". Suppress one finding at a time; never suppress an error to make a run pass.

## Exit codes

`parallax_check.py` and `layer_check.py`: 0 when there are no errors, 1 when there are, 2 when the input cannot be read. `--strict` also fails on warnings, and for `layer_check.py` on `incomplete`. `--json` prints a machine-readable report with every finding's rule, severity, location, message and basis.
