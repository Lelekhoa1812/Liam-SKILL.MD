# Verification ladder

Read this before the verify step. Each rung ends in `pass`, `fail` or `incomplete`. Missing evidence is `incomplete`, never `pass`. A failed objective check cannot be outvoted by a visual judge.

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

Run these in a real browser through a test runner or a browser tool. They need a browser, which this skill does not install: ask before installing anything.

1. **Reduced-motion collapse, with a control.** Emulate `reduce`, scroll to several offsets and record each layer's `getBoundingClientRect().top` (or its computed transform). Do the same with `no-preference`. Pass when the `reduce` run shows layers moving with the page only (no extra displacement) and the control shows distinct displacement. A collapse without a control proves nothing.
2. **Layers move at distinct rates.** In the control run, compare per-layer displacement over the same scroll distance. Far less than near, text equal to the page, and adjacent planes differing by more than about 5 percent.
3. **No-script profile.** Disable JavaScript. All copy visible, layers visible, no blank screen.
4. **Wheel probe.** Dispatch a wheel event and confirm the scroll position changes natively and the event was not cancelled (`event.defaultPrevented` is false).
5. **Keyboard.** Tab through the page; each focused element is at least partly visible (not hidden under a sticky header); Space, Page Down, End and anchor links move the page; skip link works.
6. **Overflow.** At 320 px and 390 px wide, `document.documentElement.scrollWidth` does not exceed the viewport width.
7. **Console and network.** No errors, no failed requests, no broken images.
8. **Layout shift and long frames** (Chromium): use a layout-shift observer for CLS (0.1 or less) and a long-animation-frame observer during a scripted scroll. Report "not measurable" in other engines.
9. **Frame probe** under a CPU throttle on Chromium: 95th-percentile frame 20 ms or less, and few dropped frames. Headless numbers are relative; compare before and after rather than trusting the absolute value.
10. **Motion switch.** Toggle it; layers stop; the choice persists after reload.

Run Chromium at least. Run WebKit and Firefox when available and report each separately. A probe that cannot run in an engine is `incomplete` there.

## Rung 4: visual evidence

- Take screenshots at settled scroll offsets (wait until motion stops; never mid-animation) for each scene on desktop, on a phone width and with reduced motion.
- Measure the worst-frame contrast of text over the image at those offsets.
- Optionally, show the screenshots to a judge model with the rubric below. The judge may add warnings or block, but never overrides a rung 3 failure. Use a different model family from the one that built the page where possible, repeat two or three times and report disagreement.

## Rung 5: human and device

A person reviews vestibular comfort, screen reader and magnifier use, alt-text quality, the honesty of any "essential motion" claim, brand and taste, licence and disclosure, flashing in generated video, and a real iPhone and a real Android phone (including low-power mode). Record who checked what; record what was not checked.

## Rung 6: after release

Visual regression only after a first accepted state, on the same operating system and browser build, at settled offsets, with reduced motion on for stability and video and canvas masked. Field data (web-vitals reporting, a public field dataset) shows what lab runs cannot, especially for phones.

## Setting up the browser run

A static server and Playwright (or an equivalent) in a scratch folder keep the project clean:

```bash
python3 -m http.server 8000 --directory <page-folder>
```

Emulate the media preference with `page.emulateMedia({ reducedMotion: 'reduce' })` (or `'no-preference'` for the control). Note that `mouse.wheel` does not wait for scrolling to finish, so wait for the scroll position to settle before reading it. Screenshot comparison defaults to disabling CSS animations, which is why a settled-offset screenshot is the right evidence, not a mid-motion frame.

These are recipes, not shipped scripts: if you write a probe script, say it was written for this run and whether you ran it.

## Browser probes

Minimal in-page snippets (adapt the selectors):

```js
// per-layer displacement at the current scroll offset
[...document.querySelectorAll('[data-layer]')].map(el => ({
  name: el.dataset.layer, top: el.getBoundingClientRect().top
}));

// wheel probe: was the event cancelled?
let cancelled = false;
addEventListener('wheel', e => { cancelled = e.defaultPrevented; }, { passive: true });

// layout shift
new PerformanceObserver(list => { for (const e of list.getEntries()) if (!e.hadRecentInput) shift += e.value; })
  .observe({ type: 'layout-shift', buffered: true });
```

## Judge rubric

Ask closed questions tied to named screenshots, with an explicit "cannot tell" option:

1. Is any text hard to read in this screenshot? Name the text.
2. Do layers show a visible edge, halo or hole in this screenshot?
3. Does this scene look like one coherent picture or a stack of cut-outs?
4. Compare reduced-motion and normal screenshots: is any content missing in the reduced one?

Pairwise comparisons of two versions are more reliable than scores out of ten. Visual judges disagree with people often enough that their output is advice only.

## Checking the checker

Before trusting a scan result, run each script on a deliberately broken fixture and a known-good one. The repository's tests do this for the three scripts. When you extend a rule, add a flawed and a clean fixture for it.
