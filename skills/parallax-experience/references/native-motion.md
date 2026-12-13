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

   A `view()` effect uses the matching form, which is the one the browser vendor's current guidance recommends: `@supports ((animation-timeline: view()) and (animation-range: entry))`. `parallax_check.py` accepts either pair and warns on a gate that tests only one property. A gate tests parsing only; it does not mean the engine is free of bugs (see the Safari floor in rule 7).
2. Put the gate inside `@media (prefers-reduced-motion: no-preference)`, so a browser that does not understand the media query still gets the calm page.
3. Write `animation-timeline` after the `animation` shorthand. The shorthand resets it to `auto`, and a timeline inside the shorthand is not supported by browsers, so never put `view()` or `scroll()` there. Give the shorthand a duration of `1ms` (for example `animation: drift linear 1ms both`) so Firefox treats the animation as running; a zero or `auto` duration has caused trouble there. Test in Firefox.
4. For purely decorative motion, no fallback is needed: the layers sit still. For motion that carries meaning, the static layout must carry the same meaning.
5. Do not use a scroll-timeline polyfill in a production page; the maintained package was last published in May 2024, is described as not feature complete, and the browser vendor's guidance advises against it. If an old browser matters, the static page is the fallback.
6. Do not use `timeline-scope: all`; scope timelines to the names you use. Chrome supports `all` only behind a flag in the data read in December 2026, and Firefox and Safari do not ship it unflagged.
7. Know the practical floor. Browser-compatibility data lists Safari 26 as the first version, but threaded scroll-driven animations arrived in Safari 26.4 and fixes for progress, pause, `scroll` ranges and the back-forward cache arrived in 26.5, so test on iOS 26.5 or later and 27.x. The floor is an inference from release notes, not a vendor statement. Firefox fixed a main-thread slowdown when many elements share one named timeline in versions 161 and 162.

## The basic pattern

```css
.layer { will-change: auto; }

@media (prefers-reduced-motion: no-preference) {
  @supports ((animation-timeline: view()) and (animation-range: entry)) {
    .layer--far  { animation: drift-far  linear 1ms both; animation-timeline: view(); animation-range: cover; }
    .layer--near { animation: drift-near linear 1ms both; animation-timeline: view(); animation-range: cover; }
    @keyframes drift-far  { from { transform: translateY(-4%); } to { transform: translateY(4%); } }
    @keyframes drift-near { from { transform: translateY(-12%); } to { transform: translateY(12%); } }
  }
}
```

Notes:

- Animate `transform` (translate, scale) and `opacity` only. `top`, `left`, `margin`, `width`, `height`, `background-position` and `box-shadow` force layout or paint every frame. `filter` and `backdrop-filter` are warnings: they are costly and rarely worth it.
- `animation-range: cover` runs the animation for the whole time the element crosses the viewport. Use named ranges (`entry`, `exit`, `contain`) to shape a reveal. Reveal images and decoration with transform; a block that holds copy may fade in on opacity only and must not translate or scale (see `cinematic-craft.md`).
- Use `animation-fill-mode: both` (the `both` in the shorthand) so a layer holds its first and last frame.
- Give every layer in a scene the same starting offset and vary the end offset, so the scene assembles at one moment.
- Use the layer speed gap from the plan: express speed as the size of the `translateY` range. A near layer moves in the same direction as the others, only more. A layer labelled near that moves sideways, or against the page, is a plan defect even when the CSS runs.
- Draw layers larger than the frame (overscan) so travel never exposes an edge.
- `will-change` stays out of the stylesheet for static elements; add it only on elements that are about to move, and keep it to a handful. Neither the browser vendor's nor MDN's scroll-driven guidance mentions it, so treat this as general advice, not guidance for timelines.
- Avoid one named timeline on many elements; use anonymous `view()` and `scroll()`, or one name per section.
- Keep view-timeline subjects out of sticky elements and animate a child of the sticky stage: sticky plus a view timeline has the most open bugs across engines. A pseudo-element as a timeline source has been reported inactive in Safari. Use `overflow: clip`, not `hidden`, around subjects.
- Optional stagger can use `sibling-index()` and `sibling-count()` behind `@supports` (Baseline newly available since August 2026). Scroll-state container queries, scroll-triggered animations, scroll snap events and `interpolate-size` are Chromium-only: enhance behind `@supports`, never depend on them.

## Pinned scenes with sticky

A pinned scene is a tall container with a `position: sticky; top: 0` child that is one viewport high. The page scrolls natively; the sticky child holds still while a timeline on the container drives the layers inside.

- Keep the container's height honest: long enough that the scene's motion is readable, short enough that it does not drag. The range is a design choice, so write it in the plan (one tutorial's demo used 150 to 400 vh; that is not a norm). Leave at least about one screen of free reading after it.
- Add `scroll-padding-top` (in `rem`) equal to any sticky header so keyboard focus and in-page anchors are not hidden under it, and test Tab in both directions.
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
- Moving, fading or scaling the copy on scroll. Reveal a text block once on entry, then leave it at full opacity and in place (the 1.0 text plane).
- JavaScript scroll-position parallax on iOS 27: one reporter measured `scrollY` updates arriving only about every 100 ms while Safari's toolbar animates, with native timelines unaffected (unconfirmed by the vendor). Prefer CSS timelines and test any library on a real iPhone.
- Wheel or touch listeners that call `preventDefault`, virtual scrollers, scroll snapping that fights the user.

## When a library is justified

Choose a JavaScript animation library only when native CSS cannot do the job, and write the reason in the plan (`mechanism_reason`). A hand-written scroll-position parallax (a scroll listener that sets transforms) is the same kind of decision: it needs the same written reason and is not a substitute for CSS timelines. Valid reasons: a pinned multi-step timeline with scrubbing across sections, an SVG path or text-split effect, a frame sequence on a canvas, support for a browser that the audience actually uses and that lacks timelines (checked against analytics, not assumed).

If you use one:

- Pin the version and record its licence and the date you read it. Some widely used libraries changed licence terms over time.
- Respect the same rules: no scroll takeover, reduced motion, transform and opacity only.
- A smooth-scroll library that replaces native scrolling is the riskiest choice. It must keep keyboard scrolling, find-in-page, anchors, the scrollbar and screen magnifiers working, and the page must still pass the wheel probe. If you cannot show that, do not ship it.
- Weigh the bundle: a few kilobytes is cheap; a full animation barrel is not.

## Run-time checks

Run `python3 <skill-folder>/scripts/parallax_check.py <page-folder>` after every change to the stylesheet or scripts. The rules in this reference map to PX001 (layout properties), PX002 (reduced motion), PX003 (gate, order, scope), PX004 (scroll takeover), PX005 (fixed backgrounds), PX006 (will-change), PX010 (scroll handlers) and PX014 (perspective). Behaviour checks are in [verification-ladder.md](verification-ladder.md).
