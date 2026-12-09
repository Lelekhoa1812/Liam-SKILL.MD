# Optimise: find and fix what makes the interface slow

Speed work without measurement is guessing. This playbook measures first, names the one or two bottlenecks that dominate, fixes those, and proves the change with the same measurement. For slowness that starts on the server or in the database, hand over to `performance-investigation`; this playbook covers what the browser and the front end control.

## Contents

- [Targets](#targets)
- [Measure before touching code](#measure-before-touching-code)
- [Slow first view (loading)](#slow-first-view-loading)
- [Slow response to input (interaction)](#slow-response-to-input-interaction)
- [Content that jumps (layout shift)](#content-that-jumps-layout-shift)
- [Janky motion and scrolling](#janky-motion-and-scrolling)
- [Long-lived pages](#long-lived-pages)
- [Prove it](#prove-it)

## Targets

Use the page-experience thresholds, judged at the 75th percentile of real visits, split by mobile and desktop:

| Metric | What it measures | Good | Poor |
|---|---|---|---|
| Largest Contentful Paint (LCP) | when the main content is visible | ≤ 2.5 s | > 4.0 s |
| Interaction to Next Paint (INP) | delay from a tap, click or key press to the next frame | ≤ 200 ms | > 500 ms |
| Cumulative Layout Shift (CLS) | how much visible content moves unexpectedly | ≤ 0.1 | > 0.25 |

A task that blocks the main thread for more than 50 ms is a long task; long tasks are the usual cause of poor INP. Smooth motion needs each frame inside about 16 ms at 60 Hz, less on faster displays.

## Measure before touching code

1. **Start from field data** if the product collects it (real-user monitoring, analytics timing events). Lab numbers on a fast laptop routinely hide problems real visitors have.
2. **Reproduce in the lab under realistic limits:** a mid-range phone profile with CPU slowdown (4× is a common setting) and a slow 4G network profile, cache disabled for first-visit tests. Record three runs and use the median; single runs vary too much.
3. **Find the dominant cost** with the browser's performance panel: what the LCP element is and what delayed it, which long tasks overlap the slow interaction, which element shifted and why.
4. **Write down the baseline numbers and conditions** before changing anything. Without them there is no "after".

Fix the largest cost first. Shaving 5 kB from a bundle does nothing when the LCP image waits behind a render-blocking font.

## Slow first view (loading)

**The LCP element**
- Know which element it is on each key template. If it is an image, it must be in the initial HTML (not injected by script), not lazy-loaded, and marked `fetchpriority="high"`.
- Preload it only if the browser cannot discover it early (a CSS background, for example).

**Images**
- Serve modern formats (AVIF or WebP with a fallback) at the size they display: `srcset` with width descriptors plus an accurate `sizes`.
- `loading="lazy"` and `decoding="async"` for images below the first viewport; never on the LCP image.
- Width and height (or `aspect-ratio`) on every image, which also protects CLS.

**Fonts**
- Self-host and subset to the scripts the product uses; each family and weight is a separate download.
- Preload only the one or two files the first viewport needs.
- `font-display: swap` for body text, `optional` where a late swap would cause a visible jump; tune the fallback with `size-adjust` and the ascent and descent overrides so the swap barely moves text.

**Scripts and styles**
- Split JavaScript by route and load below-the-fold widgets on demand. Each kilobyte of script costs parse and execution time, which hits slow phones hardest.
- `defer` or `async` every script that does not have to block rendering. Third-party tags (chat, analytics, A/B testing) load after the main content, behind consent where required.
- Inline the small amount of CSS the first viewport needs; load the rest normally. Remove CSS for components that no longer exist.
- Check the bundle with a size analyser and remove duplicates and whole-library imports of a single helper.

**Network**
- Long-lived cache headers on hashed static assets; short or revalidated caching on HTML.
- Compression (Brotli or gzip) on text responses. `preconnect` to the one or two third-party origins the first view truly needs.
- Fewer, larger API calls for the first view, or render the first view on the server, rather than a waterfall of dependent requests.

## Slow response to input (interaction)

- **Show feedback in the same frame as the input** (pressed state, optimistic update, spinner) and do the heavy work after. People judge speed by the first visible reaction.
- **Break up long tasks.** Yield to the browser between chunks of work (`scheduler.yield()` where supported, otherwise a `setTimeout(0)` or `requestAnimationFrame` boundary) so input can be handled in between.
- **Move heavy computation off the main thread** into a web worker: parsing large files, search indexing, image processing.
- **Debounce typing-driven work** (search, validation against the server) by about 150 to 300 ms, and cancel stale requests (see the race rules in [harden](harden.md)).
- **Re-render less.** In component frameworks, find the components that re-render on every keystroke with the framework's profiler, then fix the state placement or memoise. Memoise only what the profiler shows; blanket memoisation adds cost and bugs.
- **Virtualise long lists and tables** past a few hundred rows, so the DOM holds only what is on screen.

## Content that jumps (layout shift)

- Reserve space for anything that arrives late: images and embeds (dimensions or `aspect-ratio`), ads and banners (a fixed slot), async content (a skeleton of the same height).
- Insert new content below the viewport or in response to a user action, never above what the person is reading.
- Font swaps shift text; tune fallback metrics as above.
- Animate with `transform`, not `top`, `left`, `width` or `height`, which also shift layout for everything around them.

## Janky motion and scrolling

- Animate only `transform` and `opacity` where possible; they can run on the compositor without layout or paint.
- Use `will-change` on an element just before it animates and remove it afterwards. Left everywhere, it consumes memory and can make things slower.
- Avoid layout thrashing: read all the measurements you need first, then write all the style changes, rather than alternating reads and writes in a loop.
- `content-visibility: auto` with `contain-intrinsic-size` lets the browser skip rendering long off-screen sections.
- Pause animations and canvas loops that are off screen (an `IntersectionObserver`) or in a hidden tab.
- Scroll and touch listeners are `passive` unless they must call `preventDefault()`.

## Long-lived pages

Dashboards and editors stay open for hours, so small leaks add up:

- Remove event listeners, timers, observers and subscriptions when a view unmounts.
- Cap in-memory caches and logs; trim history buffers.
- Take two heap snapshots some minutes of normal use apart; steady growth in detached DOM nodes or listeners points at the leak.

## Prove it

- Re-run the same measurement, on the same profile and conditions, and report before and after numbers side by side, with the median of three runs.
- Check that nothing regressed: the feature still works, other templates did not get slower, and accessibility is intact (lazy-loading a heading's image, for example, must not remove its alternative text).
- Run [`scripts/ui_lint.py`](../scripts/ui_lint.py) on the changed files; its missing image dimension and `transition: all` findings are performance defects too.
- If field data exists, say when the change will show in it (usually after the next 28-day window), rather than claiming a field improvement from a lab run.
- Never claim "fast" without numbers. Say what was measured, where, and under which conditions.
