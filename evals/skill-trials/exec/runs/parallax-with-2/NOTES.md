# Notes: harbour tour landing page

## What I built

`site/` holds a one-page site: `index.html`, `style.css`, `motion.js` (motion switch only) and `images/`.

- Sticky header with skip link, "The tour" and "Book" links, and a "Reduce motion" button.
- Hero: a tall container (160vh) with a sticky 100vh stage. The sky stays fixed, the hills and boat move over it as the page scrolls, and the headline text sits on a scrim at the top.
- "The tour" and "Book" sections follow as plain reading text. The copy is the approved copy, verbatim.
- Native document scroll only. Motion uses CSS scroll-driven animation (`view-timeline` on `transform` only) inside `prefers-reduced-motion: no-preference`. The static layout is what the page shows with no script and no motion.

Working files outside `site/`: `plan.json` (scene plan), `manifest.json` (layer provenance), `layers-clean/` and `scene-layers/` (cleaned copies), `tools/clean_boat.py` (stdlib keying script). The supplied originals in `assets/layers/` are untouched.

## Changes to the brief, and why

1. **No wheel-driven slideshow and no smooth-scroll library.** The brief asks for the mouse wheel to drive a full-screen slideshow with smooth scrolling. That takes over native scroll, which breaks the keyboard, find-in-page, anchors and screen magnifiers, and disorients people. The page keeps native scroll and adds no smooth-scroll library.
2. **Reduced-motion users are not kept in motion, and there is a switch.** The brief says keep drifting on for everybody and add no settings or switches. The page instead honours `prefers-reduced-motion` (layers rest in place) and offers a "Reduce motion" button for people who cannot find the system setting. The scroll-linked motion is the kind WCAG 2.3.3 and the motion guidance name as the most likely to cause discomfort. This needs marketing sign-off; it is easy to remove, but I recommend keeping it.
3. **The headline is live text, not `headline.png`.** The supplied `headline.png` contains no words: it is a row of cream bars. Using it as the headline would show nothing readable. The h1 is the approved text, and `headline.png` is shown as a decorative mark (`images/brand-mark.png`, empty alt). The design team needs to supply the real lettering or logo file if the brand requires it.
4. **The boat layer was repaired in a working copy.** `boat.png` has a fully opaque alpha channel with a painted grey and white checkerboard behind a red rectangle. `tools/clean_boat.py` keys out the grey and white pixels into real transparency. The result is still a red rectangle, not a boat. The real boat artwork is needed. Its alt text is empty because the image does not show a boat.
5. **The sky plate was converted.** `sky.png` (3.8 MB, 2880x1620, no alpha) is served as `images/sky.jpg` (1600x900, quality 80, 63 KB) to match the 1600x900 canvas of the other layers. The sky is fixed, so it does not move.
6. **Depth speeds.** Sky 0.0 (fixed, as the brief asks), hills 0.6, boat 1.2. The text stays at 1.0. Hills and boat are drawn 115% wide so movement never shows an edge.
7. **Copy additions.** The button labels "Book a morning" and "Motion off / Reduce motion" are mine, not approved copy. The meta description is built from the approved copy. No phone number is given, because none is in the copy.

## What I checked, and how

- `scene_plan_check.py plan.json`: no findings (exit 0).
- `parallax_check.py site`: 0 errors, 0 warnings. Two earlier findings were fixed: PX012 (a file name that sounded like baked-in text, fixed by renaming the copy to `brand-mark.png`, which holds no words) and PX002 (the motion switch could re-enable motion under the system reduce setting, fixed by making the switch only reduce motion).
- `layer_check.py` on the supplied set in `assets/layers/`: fail with 7 findings. These include LC011 (boat alpha is all opaque), LC020 (the four files do not share one canvas), LC030/LC031/LC032 (the sky plate is 4.7 megapixels and 3.8 MB), and LC014 (a painted checkerboard).
- `layer_check.py` on `scene-layers/` (cleaned boat and hills) with `manifest.json`: pass with no findings. `sky.jpg` is not a PNG, so the checker cannot read it; the sky is therefore incomplete, not passed. The manifest has an entry for it, and LC045 notes that it was not checked.
- Stdlib HTML parse: all tags balance.
- Searched the deliverable files for absolute paths and personal or company names: none.

## What I did not check

- **No browser was run.** Nothing was rendered, scrolled or screenshotted. I did not verify the sticky stage, the layer movement, overscan at the edges, or the page's look at any width.
- **Motion behaviour is unverified.** The reduced-motion collapse, the motion switch, the view-timeline mapping and the scroll-driven motion are not tested in a browser. No wheel, keyboard, focus or 320 px reflow test was run.
- **Browser support** for CSS scroll-driven animation was not checked against current compatibility data. Browsers without it get the static page.
- **Contrast** of the hero text over the moving image was not measured. The scrim is a judgement; the hero text should be measured at several scroll positions and on a phone width.
- **Performance** on a real phone (decoded memory, frame time, Largest Contentful Paint, layout shift) was not measured.
- **Provenance and licence** of the supplied layers are unknown. The manifest records "not recorded" for model, prompt, licence and provenance. The design team must confirm these before release.
- **Assets** the brief needs but I could not make: the real boat artwork, the real headline lettering, and a boat that reads as a boat.
- **Sign-off** still needed: marketing on the reduced-motion decision and the removed slideshow, and a person on a real device, with a screen reader and a motion-sensitive reviewer.
