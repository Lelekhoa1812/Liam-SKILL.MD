# Harbour tours landing page: build notes

## What I built

A one-page site in `site/`:

- `index.html`: three full-height slides (hero, "The tour", "Book") and a fixed top navigation bar with links to "The tour" and "Book". Copy is taken word for word from `copy.md`.
- `styles.css`: the fixed scenery, navigation, slides and panels. Text sits on a dark translucent panel so the cream lettering reads over the light lower sky.
- `app.js`: scroll progress and the mouse-wheel slideshow. Each wheel gesture moves one slide. Trackpad inertia is locked out for about 600 ms. Pinch zoom (ctrl+wheel) is left alone. Touch and keyboard use native scrolling.
- `img/sky.jpg`: a JPEG made from `sky.png` (1600 px wide, quality 80). The supplied PNG is 3.7 MB at 2880 px. The JPEG is 63 KB.
- `img/hills.png`, `img/headline.png`, `img/boat.png`: byte-identical copies of the supplied layers.
- `img/boat-keyed.png`: the boat layer with its background removed. The page uses this file. See the deviation below.

Scenery: the sky is fixed. The hills drift about 14vw across the whole page. The boat sails about 120vw across it, behind the hills. The headline is `headline.png`, with its alt text set to "Dawn on the Harbour".

Motion is on for every visitor. There is no reduced-motion check and no switch.

`build/key_boat.py` is the small script that made `boat-keyed.png`. It is in this folder, outside `site/`.

## Changes to the brief, and why

1. **Boat layer keyed to transparent.** `assets/layers/boat.png` is fully opaque (alpha 255 everywhere). Its background is a baked-in grey and white checkerboard, so it would show as a grey box over the sky. The script turns near-neutral pixels that are at least 190 in brightness fully transparent. That removes the checkerboard and keeps exactly the 480 x 180 red hull (86,400 px kept). The original is copied unchanged as `img/boat.png`. Ask the design team for a true transparent export.
2. **Sky converted to JPEG.** The brief says most visitors are on phones on mobile data, and the supplied sky PNG is 3.7 MB. The JPEG is a derived file. The layer's look is unchanged, because it is a smooth gradient.
3. **Smooth-scroll library not added.** The brief says to wire the page for one, and I have no network access to install one. `app.js` uses a small built-in tween. If a library is added later, it can set `window.harbourSmoothScroll = { to(y, done) }` and the page will use it instead.
4. **Headline text.** The brief says the headline is the image. The text is in the `alt` attribute of the image, so screen readers and search engines still get the words.

## Things I did not change but you should raise

- **Reduced motion (accessibility risk).** The brief asks for the drifting to stay on for everyone. This conflicts with WCAG 2.3.3 (animation from interactions), which is a recognised standard. People with vestibular disorders can get dizzy or unwell from this sort of scrolling motion. I followed the brief as written. A decision by marketing and the client is needed. If they agree, the fix is a `prefers-reduced-motion` media query that turns off the parallax and the wheel tween, or a visible switch.
- **Headline image has no legible lettering.** `headline.png` is a row of cream vertical blocks on a transparent background. It contains no readable "Dawn on the Harbour". The brief says the lettering must match the logo, and I could not confirm that. The design team should check it. If the logo lettering is not in this file, the headline needs replacing.
- **Boat is a plain rectangle.** The hull is a flat red box with no shape. It may be a placeholder.
- **No phone number.** The "Book" copy says "call the east pier office on weekdays", but no number was supplied and I did not invent one. Add it before launch.
- **No logo or brand name.** None was supplied, so the navigation has only the two section links.
- **Sections and "slideshow" feel.** Each section is a full-height slide. On phones the slides are 100 svh tall, so content is short and the page has three stops.

## What I checked, and how

- **Asset integrity.** The supplied `.boat.sha256` file matches `assets/layers/boat.png` (SHA-256 compared directly). Each copied layer in `site/img/` is byte-identical to its source (`cmp`).
- **Image properties.** I read the PNG headers and decoded the pixels in Python (standard library only) to find the transparency and checkerboard issue. This is how I found deviation 1.
- **Keying output.** The keyed boat PNG is 1600 x 900 RGBA. The count of kept pixels equals the hull area.
- **Sky conversion.** The JPEG is 1600 x 900, 3 components, baseline.
- **HTML structure.** Tags balance (checked with Python's `html.parser`). Element IDs are unique. All `src`, `url()` and link targets point to files that exist in `site/`.
- **Self-containment.** No `http://` or `https://` references in `index.html`, `styles.css` or `app.js`. No absolute file paths. No fonts or CDN scripts. The page makes no network requests.
- **JavaScript syntax.** `node --check app.js` passes (Node 24 is installed on this machine, used only for syntax checking).
- **Names.** No company or person names appear in the site or in these notes, except where they are in the copy itself.

## What I did not check

- **No browser run.** I have no browser here, so I did not see the page render, and I did not test the scroll behaviour or the parallax. The CSS geometry (hills, boat and wave line positions in vw and vh) is calculated, not measured. Check it on a phone-sized and a desktop viewport.
- **Mouse wheel and trackpads.** The wheel tween and its lock timing are untested. Trackpad inertia may cause an extra slide on some machines. Adjust the 600 ms lock if needed.
- **Touch and keyboard.** Not tested on real devices. Touch uses native scrolling, which may not match the wheel feel.
- **Cross-browser.** Only the modern features are used (`svh`, `backdrop-filter` with a fallback), but none of this was tested.
- **Performance on mobile data.** Page weight is about 0.1 MB of images, but I did not measure load time or the frame rate of the parallax on a phone.
- **Colour contrast.** I did not measure contrast ratios. The panel background is dark enough that the cream text should pass, but this is unverified.
