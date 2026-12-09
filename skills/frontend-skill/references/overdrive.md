# Overdrive: one ambitious move, built to degrade well

This playbook is for the moment a surface should do something people do not expect from a web interface. Ambition is relative to the surface: a shader-lit hero suits a studio's portfolio and would be absurd on a billing page, while a billing page that saves instantly and animates each state change honestly is just as remarkable for its context. The job is one well-chosen move, built so it never costs the visitor their task, their battery or their access.

## Contents

- [Decide what remarkable means here](#decide-what-remarkable-means-here)
- [Propose directions before building](#propose-directions-before-building)
- [Choosing a technique](#choosing-a-technique)
- [Build rules](#build-rules)
- [Check it earned its place](#check-it-earned-its-place)

## Decide what remarkable means here

Start from the surface's mode (see SKILL.md) and the product's personality, then pick the kind of ambition that fits:

| Surface | Remarkable looks like | Wrong turn |
|---|---|---|
| Persuade or Experience (marketing, portfolio, launch) | A focal moment that demonstrates the product or the work: a scroll-told sequence, a rendered object, a transition that carries the eye | Effects layered on a generic page; motion that delays the offer |
| Operate (app, dashboard, editor) | Instant feedback, optimistic saves, state transitions that explain what changed, direct manipulation that feels physical | Decoration on working screens; anything that slows a repeated task |
| Data-heavy views | Tens of thousands of rows that scroll smoothly; charts that morph between states so the change itself is readable | Animated charts that hide values or replay on every filter |
| Read (docs, articles) | Interactive examples readers can manipulate; diagrams that build step by step | Motion in the reading column |

This playbook changes how existing features feel. New capabilities (real-time collaboration, offline mode, new data) are product decisions; raise them, do not slip them in.

## Propose directions before building

1. Sketch two or three directions that differ in technique and in level of ambition, for example a CSS-only version, a canvas or WebGL version, and a motion-led version.
2. For each, write in one or two sentences what the visitor would see and feel, plus its costs: support (which browsers get the full effect and which get the fallback), performance on a mid-range phone, build effort, and maintenance.
3. Ask the user to choose with your agent's structured question tool, and put each direction's description and costs inside its option, because a question dialog can hide the text around it. With no such tool, ask one consolidated question in chat. Do not write code until a direction is chosen.
4. Prototype the chosen direction in a browser early, because ambitious effects rarely behave on the first try, and check it on a real or throttled mid-range device before polishing.

## Choosing a technique

Pick the least powerful tool that produces the effect; each step up costs download size, battery and fallback work. Support moves quickly, so check current support for anything marked "check" before relying on it.

| Effect | First reach for | Step up to | Support stance |
|---|---|---|---|
| Elements entering and leaving | CSS transitions with `@starting-style` and `transition-behavior: allow-discrete` | Web Animations API for sequencing | Widely supported; the element still appears without them |
| One state morphing into another (list item to detail, button to dialog) | View transitions (`document.startViewTransition`, or cross-document) | Measured FLIP animations | Check; without support the change is instant, which is acceptable |
| Motion tied to scroll | CSS scroll-driven animations (`animation-timeline: scroll()` or `view()`) | `IntersectionObserver` with script | Check; the static layout must read fully without it |
| Natural, physical motion | A spring curve sampled into a multi-point CSS easing function | A small spring solver in script for gestures | Widely supported |
| Animating gradients and custom values | Registered custom properties (`@property`) | Script-driven values | Widely supported |
| Organic distortion, grain, liquid | SVG filters (turbulence, displacement) | Fragment shaders | SVG filters are costly on large areas; keep them small |
| 3D objects, particles, shader light | WebGL2 through a small wrapper or direct calls | WebGPU, treated as opt-in | WebGPU: check, always with a WebGL2 or static fallback |
| Heavy drawing that blocks input | Canvas 2D | `OffscreenCanvas` in a web worker | Widely supported |
| Huge lists and tables | Windowed rendering (only visible rows in the DOM) | Canvas-rendered grids | Native to any framework |
| Heavy computation (image processing, physics, search) | Web worker | WebAssembly in a worker | Widely supported |
| Sound | Web Audio, started only by a user gesture | Spatial audio | Browsers block audio without a gesture; always offer mute |

Device sensors (orientation, light, location) need a permission prompt and a clear benefit; use them rarely.

## Build rules

- **Progressive enhancement is mandatory.** Build the plain version first and make it complete. Add the effect behind feature detection (`@supports`, `CSS.supports()`, `'startViewTransition' in document`, a WebGL context check). If detection fails, the plain version is what ships to that visitor.
- **Respect reduced motion.** Under `prefers-reduced-motion: reduce`, replace movement with a fade or an instant change, stop autoplaying motion, and keep any information the motion carried. Parallax, zooms and large movement are the usual triggers for vestibular discomfort.
- **Budget the frame.** Keep each frame inside about 16 ms on a mid-range phone. Animate `transform` and `opacity`; cap the canvas pixel ratio at 2; pause render loops when off screen or in a hidden tab.
- **Budget the download.** Load heavy libraries, models and shaders after the main content and only on the surfaces that use them. The effect must not delay the largest content paint.
- **Clean up.** Dispose GPU contexts, workers, observers and audio nodes when the view unmounts; browsers cap live WebGL contexts and drop the oldest.
- **Keep it operable.** Interactive effects need keyboard equivalents and accessible names; a canvas carries a text alternative for any information it shows.
- **Finish the edges.** Loading state before assets arrive, a poster frame while shaders compile, sensible behaviour on resize and orientation change, no flash of the fallback before the effect takes over.

## Check it earned its place

- **Removal test:** turn the effect off. If the surface feels the same, the effect was not doing work; cut it or make it matter.
- **Context test:** does it fit this product, this audience and this mode? A move that would suit any brand suits none.
- **Device test:** run it on a mid-range phone, a tablet and a low-cost laptop, or under CPU throttling. It stays smooth or degrades to the plain version, never to a stutter.
- **Access test:** with reduced motion on, keyboard only, and a screen reader, the surface remains complete.
- **Fallback test:** force the detection to fail and confirm the plain version is complete, not broken.
- Run [`scripts/ui_lint.py`](../scripts/ui_lint.py) on the changed files; a stylesheet with motion and no reduced-motion query is a finding here.
