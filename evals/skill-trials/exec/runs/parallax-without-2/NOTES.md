# Notes: Dawn on the Harbour landing page

## What I built

A one-page site in `site/`:

- `index.html`: nav bar (fixed at top, links to The tour and Book), a hero, "The tour" and "Book" sections, using the approved copy verbatim.
- `styles.css`: layout, fixed sky, mobile-first type and spacing, focus styles, 44 px touch targets.
- `main.js`: parallax. The hills move up at 0.25 of scroll speed and the boat slides sideways at 0.6 of scroll speed. The sky is fixed in CSS and never transformed. A `window.DawnScroll` hook is in place for the smooth-scroll library.
- `images/`: `hills.png`, `boat.png` and `headline.png` copied unchanged from `assets/layers/`; `sky.jpg` is a JPEG re-encode of `sky.png` (see changes).

## Changes to the brief, and why

1. **No smooth-scroll library.** The brief says to assume one can be added later and to wire the page for it. I did not install or load one, since installs and network access were not allowed. The page uses native wheel and touch scrolling with proximity scroll-snap between sections, and `DawnScroll.attach` is the hook a library would use.
2. **Wheel-driven slideshow is native scroll, not a custom wheel handler.** Overriding wheel input is fragile on phones and fights the browser. Snap points give the slide feel without that.
3. **Sky converted from PNG to JPEG.** `sky.png` is 3.7 MB, which is a poor fit for mobile data. I used macOS `sips` locally to make a 1600x900 JPEG (about 62 KB). The original PNG is not copied. If the design team needs full resolution, this is the one file to revisit.
4. **Headline is a placeholder image plus screen-reader text.** `headline.png` contains only cream bars, with no "Dawn on the Harbour" lettering. I used it as supplied, so it matches the brief's instruction, and put the approved headline in the `h1` as visually hidden text so the page still has the correct heading for screen readers and search. This needs the design team's real lettering file.
5. **Reduced motion is ignored, as the brief asks.** The drifting runs for everyone and there is no switch. This is a product decision by marketing. It is a vestibular accessibility risk for people who set reduce-motion, and I recommend marketing confirm it knowingly.
6. **One added label.** The hero has a "See the tour" button linking to #tour. It is not in the approved copy, so marketing should approve it or remove it.
7. **Book section has no phone number or address.** The approved copy says to call the east pier office but gives no number. I did not invent one. Marketing needs to supply it.

## What I checked, and how

- `node --check site/main.js` passes (syntax only).
- Grepped `site/` for absolute paths, `/Users`, `/private`, `/tmp` and `http(s)://` strings. None found, so there are no network dependencies.
- Confirmed every file referenced from `index.html` and `styles.css` exists in `site/`.
- Confirmed `assets/layers/boat.png` matches `.boat.sha256`.
- Read all four supplied layers to see what they show.
- Confirmed the sky JPEG is 1600x900 and 62 KB.

## What I did not check

- I had no browser, so the page was never rendered. Layer alignment, parallax speed, the fixed sky, and how the hills and boat sit over it are all unverified.
- No real-device or mobile-data testing, and no check of how scroll-snap behaves with the mobile browser UI.
- No colour-contrast measurement of cream text over the sky, and no screen-reader or keyboard run-through.
- The boat layer is a plain red rectangle and the hills a dark blue band. I could not confirm these are the intended art. The page may look wrong until the design team supplies the real layers.
- No performance measurement (paint, jank, memory) and no check of the 16:9 layers at ultra-wide or portrait sizes beyond reading the CSS.
- No legal or privacy review and no check of the booking details.
