# Verification ladder

Read this before the verify step. A page with no scene plan has rung 0 and rung 1 incomplete, not pass: a page assembled without one cannot show its layer counts, budgets or speed ratios. Each rung ends in `pass`, `fail` or `incomplete`. Missing evidence is `incomplete`, never `pass`. A failed objective check cannot be outvoted by a visual judge.

## Contents

- Reporting format
- Rung 1: static scan
- Rung 2: asset checks
- Rung 3: behaviour in a browser
- Rung 4: visual evidence
- Rung 5: human and device
- Rung 6: after release
- Setting up the browser run
- Browser probes
- Judge rubric
- Checking the checker

## Reporting format

```
Rung 1 static scan     pass       scene_plan_check 0 errors; parallax_check 0 errors, 2 warnings (listed)
Rung 2 asset checks    fail       layer_check: boat.png LC014 checkerboard under alpha
Rung 3 browser         incomplete Chromium ran; WebKit and Firefox not available; layout shift and long frames are Chromium-only
Rung 4 visual          incomplete not run
Rung 5 person/device   needs a person: vestibular review, screen reader, real phone
```

State the tools and versions used, the viewport sizes, and the date. List each warning you accepted and why.

## Rung 1: static scan

```bash
python3 <skill-folder>/scripts/scene_plan_check.py plan.json
python3 <skill-folder>/scripts/parallax_check.py <page-folder>
```

Any error blocks the next rung. A warning needs a decision. To silence one finding on purpose, add a comment `parallax-check: ignore <reason>` next to it; a suppression without a reason is itself an error (PX000).

## Rung 2: asset checks

```bash
python3 <skill-folder>/scripts/layer_check.py <layers-folder> --manifest <manifest.json>
```

Errors send the layer back to regeneration or cleanup. Layers the script could not analyse make the status `incomplete`; use `--strict` to fail on that.

## Rung 3: behaviour in a browser

Run these in a real browser through a test runner or a browser tool. They need a browser, which this skill does not install: ask before installing anything. Recipes and caveats are in the "Browser probes" section below. None of the recipes ships as a script, and none has been run on every engine, so say which you ran.

1. **Reduced-motion collapse, with a control.** Run once with `reduce` and once with `no-preference` in the same script. Record the running animation count, each layer's position and its computed `transform`, `translate`, `scale` and `rotate` at several scroll offsets. Pass when the `reduce` run shows layers moving with the page only and the control shows distinct displacement. A collapse without a control proves nothing.
2. **Layers move at distinct rates.** In the control run, compute each layer's rate as the change in its position over the change in scroll offset across at least three offsets. Far less than near, text equal to the page, adjacent planes differing by more than about 5 percent. Compare each measured rate with the plan's declared speed ratio as well as the gap: a page whose CSS does not match its plan fails, even when the plan is internally consistent (the static checkers cannot see this). Do not depend on `Animation.progress`; it was absent in the Chromium build checked.
3. **No-script profile.** Disable JavaScript for the context. All copy visible, layers visible, no blank screen.
4. **Wheel probe.** Install a passive observer before the page loads, then wheel at three or more points with three different deltas. Assert the scroll position follows the direction, `html` and `body` are not `overflow: hidden`, and `scrollTo` still moves the page. A wheel handler on `window`, `document` or `body` is passive by default, so a `preventDefault` call there is an ineffective attempt (a code smell, reported as a warning); a real takeover needs `{ passive: false }` or a listener on an element.
5. **Keyboard.** Press real `Tab` keys (not `focus()`) forward and backward. For each focused element, compare its rectangle with every fixed and sticky rectangle by geometry: fail when it is fully covered or off screen, warn above about half covered. Check that Page Down and Space increase the scroll position, anchor links move the page, the skip link works. Find-in-page cannot be automated: instead assert every headline exists as real DOM text (not canvas, image or `display: none`), and leave find-in-page on the person's list.
6. **Overflow.** At 320 px and 390 px wide, the page does not scroll sideways. Check again at 400 percent zoom for pinned stages.
7. **Console and network.** No errors, no failed requests, no broken images.
8. **Layout shift** (Chromium only): observe layout shifts with a `PerformanceObserver` installed before navigation, and compute the score in session windows (or with a web-vitals helper), not by adding every value. Report shifts during the scripted wheel separately. A browser without the observer reports "not measurable".
9. **Frame probe** (Chromium only): throttle the processor with the DevTools protocol (`Emulation.setCPUThrottlingRate`, try 4 to 6), record `requestAnimationFrame` deltas and long animation frames (50 ms threshold) during a scripted scroll. Aim for a 95th-percentile frame of 20 ms or less and no long frame over 100 ms; both are judgement values. Report the result as "on this machine at rate N". A scroll-only page produces no interaction-to-next-paint figure.
10. **Motion switch.** Toggle it; layers stop; the choice persists after reload; the control has a fixed label and the state is in `aria-pressed` or `aria-checked`.

Run Chromium at least. Run WebKit and Firefox when available and report each separately. A probe that cannot run in an engine is `incomplete` there, and a null scroll timeline in an engine is a probe result to record, not an error to hide. Playwright's WebKit is not Safari. Report the tool version, each engine build and whether you used the headless shell or the full browser, because they can differ.

## Rung 4: visual evidence

- Take screenshots at settled scroll offsets (wait until motion stops; never mid-animation) for each scene on desktop, on a phone width and with reduced motion.
- Measure the worst-frame contrast of text over the image at those offsets.
- Optionally, show the screenshots to a judge model with the rubric below. The judge may add warnings or block, but never overrides a rung 3 failure. Use a different model family from the one that built the page where possible, repeat two or three times and report disagreement.

## Rung 5: human and device

A person reviews vestibular comfort, screen reader and magnifier use, alt-text quality, the honesty of any "essential motion" claim, brand and taste, licence and disclosure, flashing in generated video, and a real iPhone and a real Android phone (including low-power mode). Record who checked what; record what was not checked.

## Rung 6: after release

Visual regression only after a first accepted state, on the same operating system and browser build, at settled offsets, with reduced motion on for stability and video and canvas masked. Field data (web-vitals reporting, a public field dataset) shows what lab runs cannot, especially for phones.

## Setting up the browser run

A static server and a test runner in a scratch folder keep the project clean:

```bash
python3 -m http.server 8000 --directory <page-folder>
```

Playwright is the usual runner. Its `page.emulateMedia({ reducedMotion: 'reduce' })` has existed since version 1.12 and takes `'no-preference'` for the control. The same option exists on the browser context, which is safer: set `reducedMotion` as a context option before the first navigation, and reload after any live toggle if the page read the media query once. Disable JavaScript with `javaScriptEnabled: false` on the context.

**Settling.** Scroll with `window.scrollTo({ top, behavior: 'instant' })`: a page with `scroll-behavior: smooth` makes a plain `scrollTo` slow. Then wait until the scroll position has been the same for three animation frames and for two frames after that before reading any layer; a scroll-driven animation's current time was `null` right after the jump in the Chromium build checked and became a value only after two frames. Apply the same loop after every `mouse.wheel`, which does not wait for scrolling to finish. Use the `scrollend` event as a fallback only.

**Screenshots.** `page.screenshot` allows animations by default, so a settled frame is captured as it stands. `toHaveScreenshot` defaults to `animations: "disabled"`, which fast-forwards finite animations; a scroll-driven animation is finite and the effect on it is untested, so use `page.screenshot` or pass `animations: 'allow'` for scroll frames. Capture the viewport, not the full page, after confirming the timeline position is the one you wanted. Keep baselines per engine and per operating system.

**Without Playwright.** Headless Chrome from the command line can take a screenshot (`--screenshot`) or print the page after scripts have run (`--dump-dom`) and can force the reduced-motion preference with a switch; it cannot scroll. For dynamic probes, either embed a small self-test script in a throwaway copy of the page that writes its JSON result into the DOM, or ask before installing a test runner. Record every probe you could not run as "not run".

## Browser probes

These are designs built from documented API names. Adapt the selectors and say whether you ran them.

```js
// per-layer rate at the current offset
const read = () => [...document.querySelectorAll('[data-layer]')].map(el => {
  const cs = getComputedStyle(el);
  return { name: el.dataset.layer, top: el.getBoundingClientRect().top,
           transform: cs.transform, translate: cs.translate, scale: cs.scale, rotate: cs.rotate };
});
// rate = change in top / change in scrollY across three or more offsets (a layer that scrolls natively has rate -1, a fixed one 0)

// cross-check the timeline against the scroll position (feature-detect; do not assume progress exists)
document.getAnimations().filter(a => a.timeline instanceof ScrollTimeline || a.timeline instanceof ViewTimeline)
  .map(a => ({ name: a.animationName, current: a.timeline.currentTime && String(a.timeline.currentTime) }));
```

```js
// wheel probe: install before navigation (addInitScript), read after a timeout
window.__wheel = [];
addEventListener('wheel', e => setTimeout(() => window.__wheel.push(e.defaultPrevented), 0), { passive: true, capture: true });
```

```js
// layout shift in session windows (1 s gap, 5 s cap, as web-vitals does); install before navigation
let sessions = [], current = null;
new PerformanceObserver(list => {
  for (const e of list.getEntries()) {
    if (e.hadRecentInput) continue;
    if (current && e.startTime - current.last < 1000 && e.startTime - current.first < 5000) {
      current.value += e.value; current.last = e.startTime;
    } else { current = { value: e.value, first: e.startTime, last: e.startTime }; sessions.push(current); }
  }
}).observe({ type: 'layout-shift', buffered: true });
```

The gap and window figures come from the web-vitals definition, not from a page the researchers re-read. Whether `hadRecentInput` is set for a scripted wheel is unverified.

**Worst-frame contrast.** An automated checker cannot judge text over a moving image: axe-core files text over images and gradients as "incomplete". Instead screenshot the page with the text made transparent (through the screenshot `style` option), sample the pixels under each text line's client rectangles at many scroll offsets, composite the text colour over each sample, and gate on the 5th-percentile ratio; report the minimum as advisory. Treat any axe contrast result in `incomplete` as covered by this probe, never as a pass. Failure technique F83 describes the quick check (the darkest or lightest area the text crosses); the percentile gate is this skill's judgement.

**Lighthouse** scores page load only (it throttles the processor for the load, not for scrolling). Use it for payload, largest contentful paint and shift during load, and never as evidence that scrolling is smooth.

## Judge rubric

Ask closed questions tied to named screenshots, with an explicit "cannot tell" option:

1. Is any text hard to read in this screenshot? Name the text.
2. Do layers show a visible edge, halo or hole in this screenshot?
3. Does this scene look like one coherent picture or a stack of cut-outs?
4. Compare reduced-motion and normal screenshots: is any content missing in the reduced one?

Pairwise comparisons of two versions are more reliable than scores out of ten. Visual judges disagree with people often enough that their output is advice only.

## Checking the checker

Before trusting a scan result, run each script on a deliberately broken fixture and a known-good one. The repository's tests do this for the three scripts. When you extend a rule, add a flawed and a clean fixture for it.

## Scene-change and taste probes (round 3)

Untested in any engine; treat the thresholds as placeholders and record what you saw.

- **Does the picture change?** Scroll to the centre of each step, wait for the page to settle, and take a screenshot of the stage only. Compare consecutive screenshots; a story whose stage differs by under about 2 percent of pixels between steps is flat (the threshold is a placeholder). Also read `getComputedStyle(layer).opacity` and the transform for each stage layer at each step centre.
- **Is the stage pinned?** Read the stage's `getBoundingClientRect().top` at two offsets inside the story; it should stay near 0.
- **Does anything fixed cover copy?** At 360, 768 and 1280 px, scroll to five offsets and test whether any fixed element's rectangle intersects a heading or paragraph rectangle.
- **Crossfade sampler.** At ten offsets across each step boundary, read the computed `opacity` of every scene that carries text. Flag any offset where two such scenes are both above 0.3, and screenshot the worst frame. A story that fails this is a double exposure even though every checker passes. Untested in any engine.
- **Landing after a rail jump.** Click each rail link, wait two animation frames (a real `requestAnimationFrame` wait, since a timer can fire before a frame is produced), then assert the target scene's opacity is 1 and no other scene is above 0.05 except the one directly below it. Run it headed if the headless frame timing looks wrong.
- **Measured depth.** Compute each layer's speed (px moved per scroll px, relative to the stage in a pinned story) from `getBoundingClientRect` at three offsets and compare with the plan's `speed`, tolerance about 0.1. A plan whose speeds were never measured is a guess. Also compare the mean luminance of the far, mid and near layer crops: the far layer should be the lowest in value and chroma.
- **Does the call to action go somewhere?** Resolve each call-to-action link; a link to an id that contains the link (PX037) or to a missing id fails.
- **Judge the taste table** in [cinematic-craft.md](cinematic-craft.md) from the screenshots. A page can pass every checker and fail taste; report both.
