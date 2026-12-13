# Sources

Which standard or documentation backs which part of this skill. Read the current page before relying on a value, because browser support, model offerings and prices change. The research behind this skill was done on 12 December 2026; support claims were checked against primary data files that day.

## Contents

- Evidence labels
- Standards and platform documentation
- Usability research
- Performance
- Tools
- Open gaps

## Evidence labels

- S: a standard or a primary documentation page.
- P: a published practitioner or skill-author figure, not independent evidence.
- J: this skill's judgement, a starting value to tune.

## Standards and platform documentation

| Topic | Source | Label |
| --- | --- | --- |
| Scroll-driven animations and support | Browser compatibility data and the platform feature catalogue (support from Chrome and Edge 115, Safari 26, Firefox 159; baseline "newly available") | S |
| Feature gate and order of properties | The browser vendor's scroll-driven animation guidance | S |
| `animation-timeline`, `animation-range`, `view()`, `scroll()` | MDN Web Docs | S |
| Motion WCAG criteria | W3C WCAG 2.2: 2.2.2, 2.3.1, 2.3.3, 2.4.11, 1.4.3, 1.4.10, 1.4.11 | S |
| Parallax as non-essential motion | W3C Understanding page for 2.3.3 | S |
| `prefers-reduced-motion` and the trigger list | MDN and the WebKit announcement of the media query | S |
| Compositor-only properties | web.dev articles on compositor properties and animations | S |
| Layout shift and composited animations | web.dev CLS optimisation guide | S |
| Passive wheel and touch listeners | MDN `addEventListener` | S |
| Scroll-linked effects and why scroll events lag | Firefox source documentation | S |
| `will-change` budget | WebKit implementation notes | S |
| Payload audit | Lighthouse documentation | S |
| Programmatic smooth scroll under reduced motion | Firefox release notes (versions 112 and 114); nothing found for Chrome or Safari | S, partial |
| Switch pattern with fixed label and state attribute | W3C ARIA Authoring Practices, switch pattern (read through a summarising tool) | S |
| Draft WCAG 3 "no visual motion" outcome (five seconds, essential exception) and accessibility-group minutes | W3C drafts, direction of travel only, not normative | S, draft |
| Scroll-driven animation Baseline status (newly available since 27 October 2026), Safari fixes in 26.4 and 26.5, Firefox 161 and 162 fixes | Browser-compatibility data, platform feature catalogue and release notes read in December 2026 | S, perishable |
| Library snapshot, December 2026: GSAP 3.15.1 (a 4.0 beta exists, licence unread), Lenis 1.3.30, Motion 15.0.2, Locomotive Scroll 5.1.2 | npm registry and repositories | S, perishable |
| Alpha, layer output and prompt shapes of one image model | The model vendor's documentation (undated and recent; probe at run time) | S, perishable |

## Usability research

| Topic | Source | Label |
| --- | --- | --- |
| Parallax found unimpressive and sometimes harmful | Nielsen Norman Group, "What Parallax Lacks" (2019) | S |
| Scroll-jacking disorientation and conditions for use | Nielsen Norman Group, scrolljacking article (2023) | S |
| Text over images and contrast | Nielsen Norman Group, text-over-images article (reviewed 2026) | S |
| Vestibular triggers ladder | Practitioner article in a design publication (2015, updated 2020) | P |
| Scrolling and animation speed guidance | Web accessibility organisation guidance | P |

## Performance

| Topic | Source | Label |
| --- | --- | --- |
| Core Web Vitals thresholds | web.dev Core Web Vitals pages (LCP 2.5 s, INP 200 ms, CLS 0.1) | S |
| Frame budget | RAIL model and web.dev rendering guidance | S |
| Image weight context | Web Almanac media chapter | S, context only |
| Frame sequences and scrub clips | Published case studies and skill authors | P |
| Per-layer and per-scene budgets, layer counts, speed ratios, scene counts | This skill | J |

## Tools

| Topic | Source | Label |
| --- | --- | --- |
| Media emulation and wheel events | Playwright documentation | S |
| Flash analysis | W3C techniques G15 and G19 and tools that implement them | S |
| Visual judges disagree with people | Published evaluations of multimodal judges for web pages | P |
| Licences of matting and depth models | Each model's repository or model card, read at the time of use | S, perishable |

## Open gaps

- No numeric threshold for safe motion exists. Do not claim one.
- No conversion or comprehension study of parallax pages was found.
- No source gives a speed ratio, travel distance, screen area or frequency threshold for safe web motion. A 2015 usability study (86 participants) reported motion sickness in two on a parallax site; it was read through summaries only.
- The browser probe recipes in the verification ladder are designs from documented API names; they were not run end to end in Playwright, and nothing was run in Firefox or WebKit. One Chromium 156 build was probed by hand: `Animation.progress` was absent and a scroll timeline's current time read `null` until two frames after a jump.
- Decoded-memory limits for iOS and Android are bug reports and forum threads, not documentation.
- Licence facts for matting and depth models changed since the first report and are perishable: one segmentation model has a custom licence with no express commercial grant, one depth model family splits between permissive and non-commercial checkpoints, one background-removal model is non-commercial and a newer one is unconfirmed. A person reads the actual terms.
- Image-model documentation was days old when read and undated; edge quality, prompts and prices must be probed.
- The halo, checkerboard and disocclusion detectors in `layer_check.py` have no published benchmark. They are heuristics.
- Most layer-count, byte and memory budgets are judgement values.
- The social video that prompted this skill could not be read, so nothing here is claimed to describe it.

## Gaps found by the round-2 example judging

- The checkers read declared speeds, not the travel the CSS produces. Realised travel is judged in the browser (rung 3) only, and a page can pass the static checks with no depth.
- Animated copy is not detected by any checker (no selector analysis); it is judged in rung 3 and 4.
- PX009 checks only the first image in the DOM and cannot see the fold; a lazy poster further down is not checked.
- Phone memory and weight for a moving layer set cannot be measured statically; the phone-set rule is judgement.
- The LCP image's `fetchpriority` is not checked; PX007 only flags more than one.
- A plate stored as RGBA with full alpha is not flagged for format; the JPEG preference is judgement.
- Opaque sequence frames have no decoded-size check beyond the per-layer budget.

## Round 3: cinematic craft and taste (December 2026)

Report: `reports/Cinematic scroll craft and taste.md`. What it supports and what it does not:

- **Sourced:** only `transform` and `opacity` skip layout and paint (web.dev); distance lowers contrast and chroma and haze takes the colour of the scene's light (cinematography and game-engine documentation, direction only); native scroll timelines now run in Chrome and Edge 115, Safari 26 and Firefox 159 (MDN release notes, 27 October 2026; verify before claiming); scrolljacking disorients most people (NN/g, 6 August 2023); WCAG 2.3.3 names parallax as often non-essential.
- **Not sourced, so only working defaults to test:** parallax ratios, total travel, hold lengths, scroll length per beat, blur radius, grain, vignette and haze strength. No award-site publisher gives them. The only anchors found were a game-engine ratio set, a 0.5 to 1 s scrub convention and single-site figures from making-of articles.
- **Unproven:** a sticky stage with per-step timelines and a crossfade in Safari 26.x and Firefox 159; Apple product-page behaviour (markup not inspected); B2B page motion (copy and structure were read as text, scroll was not seen); cold-chain imagery guidance.
- **Open gaps (round 4, site judging):** no static check sees a double-exposure crossfade, two backdrops that differ only in tint, or a plan speed that disagrees with the page; these are browser probes in the ladder, untested in any engine. A `var()` timeline that cannot be resolved from the scanned CSS is reported as a notice only.
- **Open gaps:** PX027 sees only CSS keyframes, not script crossfades; PX036 and PX037 are heuristics; no check measures per-layer contrast, chroma or value range, so depth order is judged by eye and by the recipe in `cinematic-craft.md`.
