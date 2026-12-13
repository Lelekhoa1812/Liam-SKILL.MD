# Performance budgets

Read this when you plan image sizes, and when a performance finding appears. Parallax pages fail on weight and memory more often than on animation cost, and AI-generated layers make that worse because models return large images.

## Contents

- What is sourced and what is judgement
- Load and responsiveness targets
- Images: decoded size is the real cost
- Budgets to plan with
- Delivery rules
- Animation cost
- What the scripts measure

## What is sourced and what is judgement

- Sourced (basis S): only `transform` and `opacity` are documented as compositor-only; composited transform motion does not count toward layout shift; the Core Web Vitals targets; the Lighthouse total payload audit; WebKit's published `will-change` budget.
- Practitioner figures (basis P): chapter image weights and layer-count limits from published skills.
- Judgement (basis J): most layer counts, per-layer and per-scene byte budgets, decoded-memory limits and speed ratios. They are starting values to tune from measurement on a real phone. A judgement number is a prompt to measure, never proof.

## Load and responsiveness targets

At the 75th percentile of real visits, aim for Largest Contentful Paint 2.5 s or less, Interaction to Next Paint 200 ms or less and Cumulative Layout Shift 0.1 or less. In lab runs, CLS is a good proxy; Total Blocking Time is a rough stand-in for responsiveness. A headless run on a fast desktop does not prove any of these on a phone, so label lab numbers as lab numbers.

The Lighthouse total byte weight audit flags pages above about 5,000 KiB and recommends staying under about 1,600 KiB. A parallax page that is mostly images should aim for the lower end.

## Images: decoded size is the real cost

A browser decodes an image to pixels, about width x height x 4 bytes, no matter how small the file is. A 2560 x 1440 layer decodes to about 14 MiB; eight of them to about 113 MiB before any GPU copies. Phones run out of memory long before the file sizes look worrying. Plan with decoded size:

| Quantity | Starting budget | Basis |
| --- | --- | --- |
| Megapixels per full-bleed layer | 4 or fewer | J |
| Decoded memory for all visible layers | 64 to 96 MiB at most | J |
| File weight per layer (phone) | about 150 to 200 KB | J |
| File weight per scene (phone) | about 1 MB | J |
| Layers per scene | 5 or fewer (7 is the hard stop) | J / P |
| Natural width | no more than 2x the rendered width at a device pixel ratio capped at 2 | J |
| Chapter weight | about 500 KB desktop, 200 KB phone | P |

Adjust a budget only with a written reason in the brief. Add an absolute ceiling of about 4096 px on the long side of any layer, and allow two to three times the decoded size for layers the browser promotes (the backing store is a second copy); both are judgement values.

No Apple or Chromium page gives a decoded-image or per-tab memory limit for 2026. What exists is bug-report evidence: WebKit tracker entries show a tab killed when about twenty 4000 x 4000 images were decoded in parallel with `decode()` on iOS 26, and memory kills on iPhones from large backing stores behind `will-change` layers, where `content-visibility: auto` did not help. One forum thread puts the kill threshold near 2 GB on a recent iPhone; do not cite that figure as a limit. So: decode large layers one after another, do not rely on lazy loading, `display: none` or `content-visibility` to bound memory on iOS, and serve three or four moving layers plus the plate on phones (the number is judgement). A phone set is required, not optional, when the desktop set exceeds the layer count or total weight budget; a set with no phone version is incomplete on the phone check. Before shipping, look at each 16:9 layer on a 375 px portrait screen: `object-fit: cover` can crop away the foreground subject, so art-direct the crop or stop moving the layer.

## Budgets to plan with

- Generate at the size you will serve. Do not generate at the largest size and rely on the browser to shrink it. Ask the model for the aspect ratio you need and downscale deliberately.
- Make a phone set when the desktop set is heavy: fewer layers, smaller dimensions, a more compressed format. Choose with `<picture>` and `srcset`/`sizes`, or serve a different set by media query.
- AVIF and WebP are both widely supported and can carry alpha. Keep a PNG as the lossless master and the fallback, use JPEG only for the opaque plate, and do not ship JPEG XL as a primary format (it is not in the cross-browser baseline). Choose the format per layer by measurement: encode both, composite over black, mid-grey and white, and keep the smaller file whose edge ring stays clean. No alpha-layer size or phone decode benchmark was found.
- Encode from straight (not premultiplied) alpha. Starting points, all judgement: AVIF at 4:4:4 chroma with alpha quality 90 to 100 and no premultiply option; WebP with alpha quality 100 and sharp YUV conversion, or lossless for hair and glass. Bleed edge colour into fully transparent pixels before lossy encoding, because some encoders discard the colour under zero alpha.
- Responsive sets: art-direct portrait crops with `<picture>`, keep one manifest per breakpoint with identical registration across its layers, use three or four width steps about 1.5 times apart built from a byte budget, cap the device pixel ratio at 2 (3 for the foreground only), and avoid Client Hints (Chromium-only) and `image-set()` for layers. The step count and cap are judgement.
- Treat the plate (the opaque background) as the heaviest layer and compress it hardest; it carries the least detail per pixel at the speeds it moves.

## Delivery rules

- Exactly one image asks for `fetchpriority="high"`: the largest contentful one above the fold. Never lazy-load it.
- Every layer below the fold is `loading="lazy" decoding="async"`.
- Every `<img>` has `width` and `height` (or CSS `aspect-ratio`) so nothing shifts as it loads.
- Compress and strip metadata that is not provenance. Keep the originals in a separate folder that is not deployed; keep the manifest.
- Do not inline large images as data URLs.

## Animation cost

- Only `transform` and `opacity` run on the compositor. Anything else risks layout or paint on each frame.
- Each promoted layer costs memory. Promote only what moves, and promote late: `will-change` in the stylesheet for many elements is an error in the scanner. WebKit documents a budget of about eight times the viewport area of will-change content before it backs off.
- A moving layer larger than the viewport costs more than a small one. Overscan by the travel distance, not more.
- Do not animate blur, shadows or large filters on scroll.
- A target for scripted scroll tests on a throttled Chromium profile is a 95th-percentile frame of 20 ms or less and no long animation frame over 100 ms. Headless numbers are relative; use them to compare before and after.

## What the scripts measure

- `scene_plan_check.py` compares planned sizes with the budgets (PL030, PL031) before any image exists.
- `layer_check.py` measures real dimensions, bytes and decoded size per layer and per set (LC030 to LC033).
- `parallax_check.py` reads image sizes referenced by the page (PX020 to PX022) and flags missing dimensions, priorities and lazy loading (PX007 to PX009).
- Layout shift, long frames and frame times need a browser: see [verification-ladder.md](verification-ladder.md). Chromium-only metrics are reported as "not measurable" in other engines, not as passes.
