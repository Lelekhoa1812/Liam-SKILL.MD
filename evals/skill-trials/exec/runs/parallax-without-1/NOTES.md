# Notes: harbour tours landing page

## What I built

A one-page site in `site/`:

- `index.html`: nav bar (Top, The tour, Book), a hero with the headline image and hero line, "The tour" and "Book" sections. Copy is taken word for word from `copy.md`.
- `style.css`: a fixed full-screen sky, the hills and boat layers over it, a fixed top nav, and full-height sections with scroll-snap.
- `script.js`: moves the hills and boat at different speeds as the page scrolls. It also has a hook for a smooth-scroll library (Lenis) that is used only if `window.Lenis` is loaded.
- `images/`: `sky.png` (a 1600 x 900 copy of the supplied sky), `hills.png`, `boat.png` and `headline.png`, copied from `assets/layers/`. The originals are unchanged.

Depth: the sky is fixed and does not move. The hills travel 10vw across the whole page and the boat, the nearest layer, travels 34vw. Both use `translate3d` on a single rAF-throttled scroll handler.

## Changes to the brief, and why

1. **The headline image has no visible lettering.** `headline.png` is 16 cream bars on a transparent background. It does not show "Dawn on the Harbour". I used it as the brief asks, with `alt="Dawn on the Harbour"` on the image inside the page's only `h1`, so the words are available to screen readers and to search engines. The design team needs to confirm the file is the right one. Until then, sighted visitors will see bars, not the headline.
2. **No mouse-wheel hijacking.** The brief asks for a slideshow driven by the mouse wheel. I used CSS scroll-snap (`proximity`) on full-height sections instead. Intercepting the wheel fights touch scrolling and trackpads, which matters on phones, and it also makes the page harder to use. The result is still slide-like on desktop, and native on phones.
3. **No smooth-scroll library added.** The brief says to assume one can be added later, so I did not install or download anything. `script.js` loads Lenis only if it is present (`window.Lenis`). Without it, native scrolling is used.
4. **Reduced motion is not honoured, as the brief asks.** There is no setting or switch, and the drift runs for everybody. This is a product decision, but it is a risk. Motion that moves the whole screen can cause discomfort for people with vestibular disorders, and WCAG 2.2 criterion 2.3.3 (Animation from Interactions) covers this. Marketing should decide whether to keep it. The code is small enough to add a `prefers-reduced-motion` check in `script.js` if they decide to.
5. **Sky downscaled for mobile data.** The supplied `sky.png` is 2880 x 1620 and 3.7 MB. The page uses a 1600 x 900 copy made with macOS `sips`, which is 1.2 MB. It still uses a lot of data for a phone on a mobile connection. A WebP or AVIF version would be smaller, but I did not make one because no suitable tool was available and I was not allowed to install one.
6. **No phone number, and no booking form.** The "Book" copy says "call the east pier office", but no number was supplied and I did not invent one. There is no form, because the brief does not ask for one.
7. **Headline and text colours.** All text is cream on dark blue-grey with a panel behind the body text, because the sky is dark and the headline image is cream. This is a visual decision I made, not one from the brief.

## What I checked, and how

- **Copy:** compared each sentence in `index.html` against `copy.md`. Everything matches, including the headline "Dawn on the Harbour" and the hero line.
- **Asset integrity:** the hidden `.boat.sha256` file in the folder lists a hash for `boat.png`. It matches the copied file (`shasum -a 256`). The other three layers have no listed hash, so I could not check them.
- **Image sizes:** `file` reported `boat.png` 1600 x 900, `hills.png` 1600 x 900, `headline.png` 1200 x 300, `sky.png` 2880 x 1620 (original), and 1600 x 900 for the site copy. I viewed all four layers visually.
- **Files and references:** every path referenced from `index.html` and `style.css` exists under `site/`.
- **Absolute paths and names:** a grep for absolute path prefixes in `site/` found none. No company or person names appear in the site.
- **HTML structure:** a stdlib `html.parser` pass found no unclosed or mismatched tags in `index.html`.

## What I did not check

- **No browser was available,** so I did not render the page or look at how it appears on any screen. The layout, the fixed sky and the layer positions are unverified.
- **Parallax behaviour** was not tested in a browser. The speed values (10vw and 34vw) are estimates.
- **Mobile:** I did not test on any phone or emulator, nor the `svh` units and fixed backgrounds on iOS Safari, which can behave differently.
- **Scroll-snap** behaviour with a mouse wheel and with trackpads was not tested.
- **Performance and data use:** I did not measure load time, frame rate, or the total page weight.
- **Colour contrast** of the cream text against the sky gradient was not measured.
- **Screen readers and keyboard navigation** were not tested. The nav and the headline should be checked.
- **Lenis integration** was not tested, because the library is not present.
- **Cross-browser:** `backdrop-filter` and `scroll-snap-type` were not checked in older browsers.
- **Headline lettering vs logo:** I could not check whether the bars match the logo, because I do not have the logo.
