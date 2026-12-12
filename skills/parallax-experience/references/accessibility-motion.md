# Accessibility of motion

Read this when you handle reduced motion, the motion switch, keyboard use, contrast over moving images and alternative text. It covers the motion-specific accessibility of a parallax page. A formal conformance report belongs to the `accessibility-audit` skill.

## Contents

- Standards that apply
- Reduced motion
- The in-page motion switch
- Keyboard, focus and order
- Contrast over moving images
- Text alternatives for layers
- Flashing and video
- Reflow and zoom
- The scroll-takeover exception
- What a person must still check

## Standards that apply

WCAG 2.2 (W3C Recommendation, December 2024):

- 2.3.3 Animation from Interactions (AAA): motion triggered by interaction can be disabled unless essential. The understanding page names parallax as usually non-essential motion.
- 2.2.2 Pause, Stop, Hide (A): moving content that starts automatically, lasts more than five seconds and sits beside other content needs a way to pause, stop or hide it.
- 2.3.1 Three Flashes or Below Threshold (A).
- 2.4.11 Focus Not Obscured, Minimum (AA): a focused control is not fully hidden by sticky or fixed content.
- 1.4.10 Reflow (AA): no sideways scrolling at a 320 CSS pixel width.
- 1.4.3 Contrast, Minimum (AA): 4.5:1 for normal text, 3:1 for large text. 1.4.11 Non-text Contrast (AA): 3:1 for interface parts.
- 2.1.1 Keyboard and 2.4.3 Focus Order: everything works by keyboard and focus follows the meaningful order.

No standard gives a numeric threshold for safe motion. Treat the risk ladder as guidance: large-area movement, multi-speed or multi-direction motion such as parallax, zoom, spin and motion beside text are the most likely to trigger vestibular symptoms; opacity, colour and small blurs are the least likely.

## Reduced motion

When the person asks the system for less motion (`prefers-reduced-motion: reduce`):

- Remove parallax, scroll-linked zoom and scale, spin, tilt, autoplay video, scroll-scrubbed media and smooth scrolling.
- Keep opacity and colour feedback if it helps understanding. Keep content reachable and in order.
- Put motion inside `@media (prefers-reduced-motion: no-preference)` rather than adding an override later. A browser that does not understand the query then gets the calm page.
- JavaScript that moves things checks `window.matchMedia('(prefers-reduced-motion: reduce)')` and listens for its `change` event, so the page reacts if the person changes the setting while it is open.
- Replace, do not just freeze: under `reduce`, layers should sit at a sensible composition (for example their midpoint), not at an arbitrary scroll-0 state that looks broken.

The scanner reports missing handling (PX002). The proof is in the browser: run the page with reduced motion emulated and compare the layer displacement against a `no-preference` control. Both must run; a collapse with no control proves nothing.

## The in-page motion switch

The system setting is not available to everyone: some people cannot find it, and some browsers and kiosks hide it. Add a switch when motion is scroll-triggered or lasts more than five seconds.

- A real `<button>` with `aria-pressed`, labelled with the current state ("Motion on" or "Motion off"), early in the tab order, visible focus.
- Persist the choice (for example in `localStorage`) and apply it through one root attribute, such as `data-motion="reduced"`, that both CSS and JavaScript read. CSS can then branch on the attribute as well as on the media query.
- The default follows the system setting. The switch can only reduce motion beyond that, or restore it if the person chooses.

## Keyboard, focus and order

- Tab order matches the DOM order, and the DOM order matches the reading order. Avoid `order`, `row-reverse` and positive `tabindex` values (PX011).
- Space, Page Down, Page Up, Home, End, arrow keys, anchor links and find-in-page all work. Any smooth-scroll or scroll-takeover script must be tested against each.
- With sticky headers or pinned scenes, set `scroll-padding-top` (or `scroll-margin`) so focus and anchors are not hidden (PX015). Test by tabbing through the whole page and checking that the focused element is at least partly visible each time.
- Long pages need orientation: visible progress or section navigation that works by keyboard.
- Include a "skip to content" link.

## Contrast over moving images

Contrast cannot be judged from one screenshot. Text over a moving image meets 4.5:1 (3:1 for large text) against the worst frame it can sit over. Use a scrim, a gradient or a blurred backing. Measure at several scroll positions on desktop and on a phone width, and again with reduced motion on. The script `parallax_check.py` cannot see rendered colour; the browser and visual rungs do.

## Text alternatives for layers

- Decorative layers: `alt=""`, or set as CSS background of an `aria-hidden` wrapper. Say so in the plan.
- Informative layers (the image carries meaning the text does not): a short alternative that states the meaning, not "image of ...". Better still, carry the meaning in live text beside it.
- Never put words, headlines or calls to action inside generated images. They cannot be resized, searched, translated or read aloud, and generated text is often misspelled.
- Group the stack: a wrapper with `aria-hidden="true"` for purely decorative stacks keeps a screen reader from reading ten empty images.

## Flashing and video

No flash more than three times in any second, or below the general and red flash thresholds. Generated video and shader effects can flash without anyone intending it. Use a flash analyser on any generated clip and have a person review it. Autoplay video with no controls fails 2.2.2 when it lasts over five seconds, and must not play under reduced motion (PX013).

## Reflow and zoom

No horizontal scroll at a 320 CSS pixel width, and the page still works at 200 percent zoom. Layers are clipped inside their scene (`overflow: clip` on the scene), not allowed to widen the page.

## The scroll-takeover exception

Hijacking the scroll is not allowed by default. Testing of scroll-jacking found most participants at least mildly disoriented, worst when text and altered speed combined. If a rare exception is argued, all of these must hold, and each must be written in the plan: the sequence is short; it is below the fold; no key text depends on it; the direction never reverses; the rate is tuned and tested; it is off on touch devices and under reduced motion; the keyboard, find-in-page, anchors and the scrollbar still work. If any one fails, use native scroll.

## What a person must still check

Vestibular review by someone who is sensitive to motion, a screen reader pass, a magnifier pass, a real phone, whether an "essential" claim is honest, whether alt text says something useful. The skill reports these as "needs a person", never as passed.
