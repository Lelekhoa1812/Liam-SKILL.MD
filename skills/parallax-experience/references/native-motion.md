# Native motion

Read this when you write the motion. The default is native CSS scroll timelines on `transform` and `opacity`, with the static page underneath.

## Contents

- Support and the feature gate
- The basic pattern
- Pinned scenes with sticky
- Pointer tilt
- What to avoid
- When a library is justified
- Run-time checks

## Support and the feature gate

CSS scroll-driven animations (`animation-timeline` with `scroll()` and `view()`, and `animation-range`) are listed by browser-compatibility data at Chrome and Edge 115, Safari 26 and Firefox 159, with the platform baseline status "newly available". It is not yet "widely available", so a real share of visitors still has an older browser. Check the current compatibility data before you claim support, and record the date you checked.

Rules that follow:

1. Gate the whole effect with a feature test that includes the range property, which filters out partial implementations:

   ```css
   @supports ((animation-timeline: scroll()) and (animation-range: 0% 100%)) { ... }
   ```

   A `view()` effect can test `(animation-timeline: view()) and (animation-range: entry)` instead. `parallax_check.py` accepts either pair and warns on a gate that tests only one property.
2. Put the gate inside `@media (prefers-reduced-motion: no-preference)`, so a browser that does not understand the media query still gets the calm page.
3. Write `animation-timeline` after the `animation` shorthand. The shorthand resets it to `auto`.
4. For purely decorative motion, no fallback is needed: the layers sit still. For motion that carries meaning, the static layout must carry the same meaning.
5. Do not use a scroll-timeline polyfill in a production page; the maintained one is described as not feature complete. If an old browser matters, the static page is the fallback.
6. Do not use `timeline-scope: all`; scope timelines to the names you use.

## The basic pattern

```css
.layer { will-change: auto; }

@media (prefers-reduced-motion: no-preference) {
  @supports ((animation-timeline: view()) and (animation-range: entry)) {
    .layer--far  { animation: drift-far  linear both; animation-timeline: view(); animation-range: cover; }
    .layer--near { animation: drift-near linear both; animation-timeline: view(); animation-range: cover; }
    @keyframes drift-far  { from { transform: translateY(-4%); } to { transform: translateY(4%); } }
    @keyframes drift-near { from { transform: translateY(-12%); } to { transform: translateY(12%); } }
  }
}
```

Notes:

- Animate `transform` (translate, scale) and `opacity` only. `top`, `left`, `margin`, `width`, `height`, `background-position` and `box-shadow` force layout or paint every frame. `filter` and `backdrop-filter` are warnings: they are costly and rarely worth it.
- `animation-range: cover` runs the animation for the whole time the element crosses the viewport. Use named ranges (`entry`, `exit`, `contain`) to shape a reveal.
- Use `animation-fill-mode: both` (the `both` in the shorthand) so a layer holds its first and last frame.
- Give every layer in a scene the same starting offset and vary the end offset, so the scene assembles at one moment.
- Use the layer speed gap from the plan: express speed as the size of the `translateY` range.
- Draw layers larger than the frame (overscan) so travel never exposes an edge.
- `will-change` stays out of the stylesheet for static elements; add it only on elements that are about to move, and keep it to a handful.

## Pinned scenes with sticky

A pinned scene is a tall container with a `position: sticky; top: 0` child that is one viewport high. The page scrolls natively; the sticky child holds still while a timeline on the container drives the layers inside.

- Keep the container's height honest (150 to 400 vh is a typical range) and leave at least about one screen of free reading after it.
- Add `scroll-padding-top` equal to any sticky header so keyboard focus and in-page anchors are not hidden under it.
- Do not set `overflow: hidden` on `html` or `body` to hold the scene. Clip inside the scene with `overflow: clip` instead.
- Test sticky on a real iPhone; sticky inside overflow containers has long-standing browser differences.

## Pointer tilt

A small tilt that follows the pointer on a fine pointer is an acceptable extra for hero art. Use `(hover: hover) and (pointer: fine)`, switch it off under reduced motion and when the page has the motion switch off, throttle with `requestAnimationFrame`, and update only `transform`. On touch screens, do not tie the layers to the gyroscope unless the person opts in.

## What to avoid

- Scroll listeners that write layout properties (the scanner reports these as errors).
- Reading layout (`getBoundingClientRect`, `offsetTop`) and writing style in the same scroll handler. Use `IntersectionObserver` for visibility, and batch any remaining work in one `requestAnimationFrame`.
- `background-attachment: fixed` for parallax. It is ignored or broken on iOS Safari. Use a sticky or transform-based layer.
- Perspective with `translateZ` for depth. It works without script but is fragile on iOS Safari and Firefox and interacts badly with sticky. Prefer transform layers on a timeline unless you have tested it on real devices.
- `scroll-behavior: smooth` outside a `no-preference` block.
- Wheel or touch listeners that call `preventDefault`, virtual scrollers, scroll snapping that fights the user.

## When a library is justified

Choose a JavaScript animation library only when native CSS cannot do the job, and write the reason in the plan (`mechanism_reason`). Valid reasons: a pinned multi-step timeline with scrubbing across sections, an SVG path or text-split effect, a frame sequence on a canvas, support for a browser that the audience actually uses and that lacks timelines (checked against analytics, not assumed).

If you use one:

- Pin the version and record its licence and the date you read it. Some widely used libraries changed licence terms over time.
- Respect the same rules: no scroll takeover, reduced motion, transform and opacity only.
- A smooth-scroll library that replaces native scrolling is the riskiest choice. It must keep keyboard scrolling, find-in-page, anchors, the scrollbar and screen magnifiers working, and the page must still pass the wheel probe. If you cannot show that, do not ship it.
- Weigh the bundle: a few kilobytes is cheap; a full animation barrel is not.

## Run-time checks

Run `python3 <skill-folder>/scripts/parallax_check.py <page-folder>` after every change to the stylesheet or scripts. The rules in this reference map to PX001 (layout properties), PX002 (reduced motion), PX003 (gate, order, scope), PX004 (scroll takeover), PX005 (fixed backgrounds), PX006 (will-change), PX010 (scroll handlers) and PX014 (perspective). Behaviour checks are in [verification-ladder.md](verification-ladder.md).
