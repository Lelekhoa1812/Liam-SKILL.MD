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
- Image-model documentation was days old when read and undated; edge quality, prompts and prices must be probed.
- The halo, checkerboard and disocclusion detectors in `layer_check.py` have no published benchmark. They are heuristics.
- Most layer-count, byte and memory budgets are judgement values.
- The social video that prompted this skill could not be read, so nothing here is claimed to describe it.
