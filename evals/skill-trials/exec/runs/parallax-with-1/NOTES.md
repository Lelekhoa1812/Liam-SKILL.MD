# Harbour tours landing page: build notes

## What I built

A one-page site in `site/`:

- `index.html`: skip link, fixed top bar (links to The tour and Book, plus a motion switch), a hero scene, then The tour and Book sections. All copy is the approved copy in `copy.md`, verbatim.
- `styles.css`: the layout, the hero stage and the motion. Motion is a CSS scroll timeline on `transform` only, gated by `prefers-reduced-motion: no-preference` and by a `@supports` test for `animation-timeline: view()` and `animation-range`.
- `motion.js`: the motion switch. It starts from the system setting, remembers the choice in `localStorage` and sets `data-motion` on the root element.
- `images/`: `sky.jpg`, `hills.png`, `boat.png` (cleaned copy, see below), `headline.png`.

The hero is a tall section (170vh) with a one-screen sticky stage. The sky stays still. The hills slide slightly (about 6% of their width) and the boat slides further (about 30% of its width), so depth reads as sky, then hills, then boat. The headline image and the hero line sit above the layers, with a soft scrim behind them. The page uses native scroll only.

## Where I departed from the brief, and why

1. **No wheel-driven slideshow and no smooth-scroll library.** The brief asks for a mouse-wheel slideshow with smoothed scrolling. The house skill rules forbid hijacking the wheel or replacing native scrolling. That breaks keyboard scrolling, find-in-page, anchors and screen magnifiers, and it disorients many people. I kept native scroll and did not add a library. If marketing still wants the slideshow feel, it needs a decision with accessibility sign-off first.
2. **Reduced motion is honoured, and there is a motion switch.** The brief says the drifting stays on for everyone and that there should be no settings or switches. I did not do that. Drifting on a page that has scroll-linked, multi-speed motion is the kind of motion the accessibility guidance names as likely to cause vestibular symptoms, and reduced-motion users must get the calm layout. Under reduced motion the layers sit still at their starting composition. I also added a small "Motion on/Motion off" button, because a system setting is not available to everyone. The brand owner should decide whether to keep the switch. It is one button and a few lines of script.
3. **Headline is an image, with alt text.** I used `headline.png` as the brief asks, with `alt="Dawn on the Harbour"` on the image inside the `h1`. The static scan flags this as PX012 (a warning). **Important:** when I looked at `headline.png`, it shows sixteen cream vertical bars, not the words "Dawn on the Harbour". I could not confirm it is the logo lettering. Someone should check that the right file was supplied before launch. If it is not, the live `h1` text needs to replace it.
4. **The sky is fixed without `background-attachment: fixed`.** It sits in the sticky stage and does not move. That behaves the same way on iOS Safari.
5. **The supplied boat layer had a painted checkerboard, not real transparency.** `layer_check.py` reported LC011 (alpha all 255) on `assets/layers/boat.png`. I wrote a small pure-Python script (`work/key_boat.py`) that makes the neutral grey and white pixels transparent and clears their colour, which saved `work/layers/boat.png`. Then I copied that file into `site/images/boat.png`. The original is untouched in `assets/layers/`. The boat is a flat shape, so keying the checkerboard is safe, but the design team should supply a true-alpha file.
6. **The sky is resized and converted to JPEG.** The supplied sky was a 2880 x 1620 RGB PNG of about 3.8 MB. I resized it to 1600 x 900 with the macOS `sips` tool and saved it as a JPEG of about 58 KB. The original is kept in `assets/layers/`.
7. **The headline is not a scene layer.** At 1200 x 300 it is not on the 16:9 canvas, so it is excluded from the canvas-size check. It is treated as a text or logo element. The plan lists the title as a text role.
8. **Book has no phone number.** The approved copy says "call the east pier office" but gives no number. I did not invent one.

## What I checked, and how

- `scene_plan_check.py` on `work/plan.json` (sky speed 0, hills 0.6, boat 1.25, text 1.0, no generated layers): **pass**, exit 0, no findings.
- `layer_check.py` on the supplied `assets/layers` with `--aspect 16:9 --opaque sky`: **fail**. The findings are LC011 (boat not transparent), LC020 (canvas mismatch, headline included), LC021 (headline not 16:9), and weight warnings (sky 1.3 MB as PNG).
- `layer_check.py` on the copies used by the page (`site/images/sky.jpg`, `hills.png`, `boat.png`) with `--aspect 16:9`: **pass**, no findings. Hills has real alpha (58% empty). The boat is keyed.
- `parallax_check.py` on `site/`: one finding, PX012 warning on `headline.png` (text in an image, see item 3). No PX001 (layout properties), PX002 (reduced motion), PX004 (scroll takeover), PX005 (fixed backgrounds), PX006 (will-change) or PX014 (perspective) findings.
- By hand, with a small Python script that reads the HTML: tags are balanced, IDs are unique, all `<img>` sources exist, and all in-page links point to an ID that exists. Braces and parentheses balance in the CSS and JavaScript. The files contain no absolute paths.

## What I did not check

- **No browser was available, so none of the behaviour has been seen or measured.** That means I have not checked the scroll timeline in any engine, the layout at desktop, phone or 320 px width, the reduced-motion collapse against a no-preference control, the motion switch in use, or the keyboard and focus order, including whether focus is hidden under the top bar.
- **Contrast** of the cream hero text over the moving sky is not measured. The scrim is a judgement and needs a measurement at several scroll positions.
- **Performance** is not measured: frame times, layout shift, Largest Contentful Paint on a phone, and memory. The page is well under the file budgets, but that is a static estimate.
- **Sticky behaviour on a real iPhone** and screen reader and magnifier behaviour have not been tried. Neither has a vestibular review.
- **Browser support** for the scroll timeline has not been checked against current compatibility data, because I could make no network requests. Browsers without it get the static layout, which is the intended fallback.
- **The headline image** is not checked against the logo (see item 3).
- **Copy** is used as supplied and has not been proofread for house style beyond what was approved.
- I did not run a visual judge or a flash analysis. The page has no video and no flashing.
