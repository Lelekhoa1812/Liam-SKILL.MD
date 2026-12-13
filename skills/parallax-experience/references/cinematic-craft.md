# Cinematic craft

Read this when the page must feel designed rather than merely layered: choosing what each scene shows, how the picture changes between steps, how layers are lit and graded, and how a business story stays honest. The evidence behind each point is in [sources.md](sources.md) (round 3). Every number here is a working default to test, not a fact; say which you tried.

## Contents

- What makes a page feel cinematic
- Scene change in a pinned story
- Lighting and grade recipe for layers
- Choreography defaults
- A story page for a business product
- Judging taste

## What makes a page feel cinematic

The sources agree on relationships, not magnitudes.

1. **One focal subject per scene.** Name it in the plan (`focal`). Everything else supports it: lower contrast, lower chroma, less detail.
2. **The picture changes when the idea changes.** A pinned story with several steps shows a different scene, or a clearly different state of the scene, for each step. Copy on one wallpaper reads as a slideshow of text (PX027, PL016).
3. **One light, one grade.** One key light direction and one horizon or haze colour taken from that light, applied to every layer, including any model-made plate.
4. **Depth by contrast, not by blur alone.** Layers farther back have lower value range, lower chroma and softer edges than layers in front.
5. **Pace the scroll so copy can be read.** Let a headline sit for a beat. Changes arrive on beats, not continuously.
6. **Restraint.** Fewer layers, each earning its place. The checkers cannot see taste; the judge in rung 4 does.

## Scene change in a pinned story

A sticky stage holds the scene layers. Each step is a sibling that scrolls past. A scene change is a crossfade, a wipe or a reveal on `opacity`, `clip-path` or a mask, tied to the step's own timeline.

```css
.story { view-timeline: --beat block; }              /* hoist with timeline-scope if the stage is not a descendant */
@media (prefers-reduced-motion: no-preference) {
  @supports ((animation-timeline: view()) and (animation-range: 0% 100%)) {
    html.motion-ok .scene--b { animation: reveal linear 1ms both; animation-timeline: --beat; animation-range: entry 20% cover 45%; }
    @keyframes reveal { from { opacity: 0; } to { opacity: 1; } }
  }
}
```

Rules that follow from the sources:

- Write `animation-timeline` after the shorthand; use `1ms` so Firefox runs it (PX003).
- Use `timeline-scope` on a shared ancestor when the stage and the steps are siblings.
- A crossfade between two scenes that carry readable text or UI must never show both above about 0.3 opacity at once: a scene that only fades in over an opaque scene is a double exposure, with two frames and two captions overprinted. Fade the outgoing scene out on its own `exit` range, or use a `clip-path` wipe, or hide captions during the overlap. Probe it with the crossfade sampler in [verification-ladder.md](verification-ladder.md).
- Each step needs its own composition, not only its own tint: change the frame's scale or crop, the focal subject's position, or the camera distance between beats, and give the closing beat a different shape (a held pause or a pulled-back view). Five tinted copies of one plate read as one template.
- Below the pin breakpoint the phone gets a decision, not an accident: either a designed per-step stage on a `100svh` sticky scene, or a plain list that you say is a list. Score the phone separately in the rubric.
- Hold the active step's picture still for a beat before the next crossfade starts; overlap two `entry` ranges rather than chaining delays.
- A clip-path or mask wipe is allowed on one boundary; test it first because sources disagree on whether it runs off the main thread in Safari.
- Do not use view transitions as a scroll scrubber.
- Stage and steps need `overflow` of `visible` or `clip` on every sticky ancestor, or the pin fails.
- A step rail built of real anchor links is fine; `aria-current` needs script, or leave it out and say so. `:target-current` is Chromium only and is an enhancement.
- Unproven outside Chromium: a sticky stage with per-step timelines in Safari 26.x and Firefox 159. Test both and report what you saw.

## Lighting and grade recipe for layers

Defaults to test, in this order. None is evidence.

1. Choose one key light direction and one haze colour from that light: warm at dawn or dusk, cooler under overcast. Haze is not blue by default.
2. Build back to front. Blend each layer toward the haze colour: far about 40 to 60 percent, mid 15 to 30, near 0 to 10.
3. Bake blur into pixels only: a few pixels more on far than mid; keep the hero sharp. Never animate blur.
4. Light solid objects with three face values (top, lit side, shaded side), an edge highlight on the lit side and a soft contact shadow.
5. Grade: a cool tint in shadows and a warm tint in highlights, small, identical on every layer; one accent colour reserved for the hero.
6. Glow only on real light sources.
7. Vignette: faint and large, baked into the last plate or one overlay.
8. Grain: one tiled monochrome layer at low amplitude, lighter in shadows, no coloured grain.
9. Verify: no full-screen repaint in paint flashing while scrolling; layer count and memory acceptable on a mid-range phone; copy holds contrast on the busiest frame; value range and chroma do not rise going back.

Bake all of it. `backdrop-filter` is optional, small and static; a live `feTurbulence` runs once into a tile, not under scrolling layers.

## Choreography defaults

Working values; record what you used.

- Depth speed ratios: far about 0.1 to 0.3, mid about 0.5, near 1.0 (the only anchor is a game-engine set, so treat as a start).
- A native timeline stays `linear`; ease the keyframes or choose the range, not the timeline. A scripted scrub catches up within about 1 s.
- Copy (any element that contains a heading or a paragraph, including a card or a quote) never animates in position or scale; it may fade in once, on `opacity` only. Move images and decoration, not words. Stagger in steps of about 20 ms with a total under 500 ms for entrances of small items (UI guidance, not scroll guidance).
- Large-field motion is the vestibular risk: scale or zoom, spin, many layers at different speeds, 2.5D plane shifts and peripheral motion. Keep travel small, offer the switch and leave the reduced layout calm.

## A story page for a business product

This is an inference template from structure observed in product pages, not a measured pattern.

1. Hero: the promise in one line, one primary call to action, a still that already looks like the story.
2. A numbered spine of five to seven steps, one scene per step, with a step rail made of real links.
3. Named proof only from sources the owner supplied; screens shown are real or labelled sample data; no invented logos, metrics, ratings or testimonials.
4. A section that states limits plainly (what it does not do yet).
5. How the work gets done, in steps.
6. One closing call to action with the same label and a real destination (PX037).

## Judging taste

Rung 4 adds a fixed taste rubric. Score each axis pass, weak or fail with one sentence of evidence from a screenshot at a settled offset; a judge that cannot tell says so.

| Axis | Pass means |
| --- | --- |
| Scene change | A different picture or state for each step; screenshots at consecutive steps differ |
| Focal hierarchy | One subject reads first in each scene |
| Depth cues | Value range and chroma fall going back; one light direction |
| Grade | One palette across layers; one accent |
| Choreography | Motion on beats with holds; copy still |
| Pacing | Not an even run of text; a reveal or pause somewhere |
| Control placement | Nothing fixed covers copy at 360 px |
| Call to action | Same label, real destination |

A page can pass every checker and fail this table. Report both.
