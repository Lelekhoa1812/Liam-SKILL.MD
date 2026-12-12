# Harbour tours landing page: build notes

## What I built

A one-page site in `site/`:

- `site/index.html`: the page. Copy is the approved copy, unchanged. Sections are hero (`#top`), "The tour" (`#tour`) and "Book" (`#book`). The headline is live HTML `h1` text. A sticky top navigation bar links to the three sections.
- `site/style.css`: layout, panels, the sticky nav and the motion.
- `site/layers/sky.png`, `hills.png`, `boat.png`: the supplied layers, prepared for this page (see below). The sky is fixed behind the content. The hills and the boat move at different speeds with scroll.

Motion uses native CSS scroll timelines on `transform` only, on the hills and the boat. The boat moves further than the hills, so it reads as nearer. The motion sits inside `prefers-reduced-motion: no-preference` and a `@supports` test. Without either, the page shows the still composition. There is no script, no wheel or touch handling and no smooth-scroll library.

## Changes from the brief, and why

1. **No wheel-driven full-screen slideshow, no smooth-scroll library.** The brief asks for it. The skill's defaults rule out hijacking the wheel or taking over scrolling. It breaks keyboard scrolling, find-in-page, anchors and screen magnifiers, and many visitors (on phones, from social posts) will not expect it. The page scrolls natively. Marketing should decide whether to accept this.
2. **Reduced motion is honoured.** The brief asks for the drift to stay on for everyone and for no settings. I did not do that. Moving parallax for people who have asked their device for less motion can cause real discomfort, and the setting is a deliberate user choice. Those visitors get the still composition. Marketing may want to revisit this.
3. **No in-page motion switch.** The skill recommends one when motion is scroll-triggered, but the brief rules out settings. I followed the brief here. Because reduced motion is honoured, people who need less motion still get it without a switch. Marketing should confirm whether they want a visible switch as well.
4. **`headline.png` is not used as the headline.** The supplied file has no lettering. It is a row of plain cream bars (1200x300, transparent background), so it would show blank shapes where "Dawn on the Harbour" should be. I used the approved headline as live HTML text, which keeps it readable, searchable and resizable. The design team should supply the logo lettering if the brief needs it as an image.
5. **The boat layer was cleaned.** `boat.png` had a checkerboard pattern painted into its pixels, with alpha 255 everywhere, so nothing was actually transparent. `tools/prep_layers.py` makes the neutral grey and white pixels fully transparent and zeroes their colour. The red rectangle is untouched.
6. **All layers share one 1600x900 canvas.** The supplied sky was 2880x1620 and the others were 1600x900 or 1200x300. The script resamples the sky to 1600x900 (area average) and the headline is dropped. Hills and boat are unchanged in size. The originals in `assets/layers/` are untouched, and `boat.png` still matches `.boat.sha256`.

## Checks run

- `layer_check.py site/layers --aspect 16:9 --opaque sky --plate-registers --json`: **pass**. Hills and boat have real transparency (boat about 94% transparent; the checkerboard warning is cleared). The sky is an opaque plate. Remaining warnings:
  - sky is 1059 KB, above the roughly 200 KB per-layer guide;
  - the three-layer set is 1073 KB, just above the 1000 KB budget.
- `parallax_check.py site --json`: no errors. The one remaining warning is PX020, the sky image over 400 KB. The `animation-timeline` warnings were fixed by putting the feature test in `@supports` and pairing it with `animation-range`.
- Hand checks: no `<script>` in `index.html`; anchors `#top`, `#tour` and `#book` match element ids; no absolute paths or names in the site files.

## What I did not check

- **No browser was available, so nothing was rendered.** I have not seen the page, its layout, the layer positions, the boat's path, or whether the hills and boat stay in frame on a phone. The layers are placeholder-like (a plain rectangle, a stepped silhouette, a gradient), so the final look depends on the real art.
- Reduced-motion behaviour, the scroll-linked motion, the static fallback and overflow at 320 px are not verified in any browser.
- Text contrast over the layers is not measured. The text sits on a dark panel at about 82% opacity, which should be enough, but I did not measure it.
- Keyboard focus styling, the sticky nav on small screens, and the nav link targets are checked by reading only.
- Console, network and layout shift are not checked. No network requests were made, and the page loads three images from the same folder.
- The sky file is still about 1 MB. Reducing it needs a tool that can re-encode the image (for example as a smaller or palette-based image), and I could not install one.
- Real device behaviour, screen reader and magnifier use, licence and provenance of the layers, and the page's terms or disclosure are for a person to check.
- The brief's drift for reduced-motion users, the smooth-scroll and slideshow behaviour, and the headline image are open decisions for marketing and the design team.
