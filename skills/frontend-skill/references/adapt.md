# Adapt (web)

Use this to make an existing web interface work in a context it was not designed for: a narrower or wider screen, touch instead of a mouse, a printed page, an email. Mobile web counts as web. Native iOS and Android work uses [adapt.native.md](adapt.native.md).

Resizing is not adapting. A context change alters how people hold the device, how they point, how long they stay and what they came to do, so the layout, the controls and sometimes the content order must change with it. If the user has not said which devices and situations matter, ask before planning.

## Contents

- [1. State the gap](#1-state-the-gap)
- [2. Rules for any target](#2-rules-for-any-target)
- [3. Target notes](#3-target-notes)
- [4. Techniques](#4-techniques)
- [5. Check the result](#5-check-the-result)

## 1. State the gap

Before editing, write a short comparison of what the current design assumes and what the target needs. It keeps the work on the real problem rather than on shrinking boxes.

```text
Assumes: 1280 px wide, mouse with hover, long desk sessions, fast network.
Target:  phones at 360-430 px, touch only, one-handed, two-minute visits on mobile data.
Breaks:  hover menus, 6-column table, 32 px icon buttons, 2 MB hero image.
```

## 2. Rules for any target

1. **Same information architecture everywhere.** Pages and their names stay the same across sizes; only arrangement and disclosure change. Users switch devices and expect to find things where they left them.
2. **No feature lost to the small screen.** If something matters, make it work at that size, perhaps behind a disclosure. Hiding it strands the users who only have a phone.
3. **Detect capability, not devices.** Use media features and container sizes, never user-agent sniffing. A laptop can have a touch screen and a tablet can have a keyboard.
4. **Nothing depends on hover.** Hover can add a hint; it must never be the only way to reach a control or information. Touch screens cannot hover.
5. **Break where the content breaks.** Widen the window slowly and add a breakpoint where the layout actually fails, not at a list of device widths. Content-driven breakpoints survive new devices.
6. **Build up from narrow.** Base styles target the smallest layout and `min-width` queries add complexity. The small screen then downloads and evaluates the least CSS.
7. **Mind landscape and the extremes.** Check 320 px, phone landscape (short height) and very wide screens, where a max-width keeps line lengths readable.

## 3. Target notes

| Target | Layout | Interaction | Content |
|---|---|---|---|
| Phone | One column; full-width components; primary actions within thumb reach near the bottom | Touch targets at least 44 by 44 CSS px with space between; bottom sheets instead of small dropdowns; swipe only as a shortcut for a visible control | Most important first; secondary detail in disclosures or tabs; body text at least 16 px so mobile browsers do not zoom inputs |
| Tablet | Two panes (list and detail) or a side panel; arrangement changes with orientation | Expect touch and pointer, sometimes both in one session | Closer to desktop than to phone |
| Desktop | Several columns and persistent navigation; capped width on very large screens | Keyboard shortcuts, context menus, multi-select, drag and drop as enhancements with keyboard equivalents | More shown at once; wide data tables are fine |
| Print | Navigation, footers and interactive widgets removed; page breaks avoided inside figures and table rows | None | Link targets written out, collapsed sections expanded, page title and date included, charts legible in greyscale |
| Email | Single column about 600 px wide; table-based layout and inline styles, because many mail clients drop stylesheets | Large buttons, never hover; complex tasks deep-link to the web app | Short; the call to action is visible without scrolling |

## 4. Techniques

- **Layout:** grid and flex for reflow; container queries when a component must respond to its own slot rather than the viewport; `clamp()` for type and spacing that scale between two limits without extra breakpoints.
- **Hiding content:** `display: none` still downloads the content and its images. For heavy media, load conditionally or lazily.
- **Navigation:** full labelled navigation where there is room, a compact horizontal bar in the middle, and a drawer or bottom bar on phones. Keep the current location visible at every size.
- **Tables:** on narrow screens, either let the table scroll horizontally inside its own container with the first column pinned, or turn each row into a stacked block that labels its values. Pick by whether users compare across rows (scroll) or read one record at a time (stack).
- **Collapsible detail:** `<details>` and `<summary>` give keyboard and screen-reader support for free.

Input-aware styles, with safe-area padding for phones with cutouts:

```css
.toolbar button { min-block-size: 2.25rem; }

@media (pointer: coarse) {
  .toolbar button { min-block-size: 2.75rem; min-inline-size: 2.75rem; }
}

@media (hover: hover) {
  .row:hover .row-actions { opacity: 1; }   /* hint only; actions stay reachable by focus */
}

.app-footer {
  padding-block-end: max(1rem, env(safe-area-inset-bottom));
}
```

The `env()` insets only report non-zero values when the page's viewport meta tag includes `viewport-fit=cover`.

Images sized to the slot they fill:

```html
<img src="/img/team-960.jpg"
     srcset="/img/team-480.jpg 480w, /img/team-960.jpg 960w, /img/team-1600.jpg 1600w"
     sizes="(min-width: 64rem) 40rem, 100vw"
     width="960" height="640" alt="The support team at the Brisbane office">
```

`srcset` lists real file widths, `sizes` tells the browser how wide the image will render, and the browser chooses using both and the screen's pixel density. The `width` and `height` attributes reserve space and prevent layout shift. When a narrow screen needs a different crop, not just a smaller file, use `<picture>` with `<source media=...>`.

## 5. Check the result

- Look at the narrowest supported width (320 px), a common phone, a tablet in both orientations, a laptop and a very wide screen, in one batched round.
- Use keyboard only for one full task, then touch (real or emulated) for the same task.
- Test on a throttled network to see what the phone user waits for.
- Run in more than one browser engine; one engine's pass does not prove another's.
- Emulated viewports prove layout. They do not prove real touch behaviour, performance on a cheap phone, font rendering, or how the on-screen keyboard covers inputs. Use real devices where you can and report what you could not reach.

### Custom gesture controls

Sliders, before-and-after handles, drag-to-reorder lists and horizontally scrolling chip rows can pass every layout check and still fail under a finger. For each one in scope:

1. Tap it, then drag it with touch. The drag must finish where the finger lifts, not stop after a few pixels.
2. Swipe across it in the page's scroll direction. The page should scroll and the control should not change. Then drag along the control's own axis: the control should move and the page should stay still. Neither failure throws an error, so try both.
3. Interrupt a drag (lift outside the control, switch apps, rotate). The control must not stay stuck mid-drag.

Code signs of trouble: mouse-only event handlers, a pointer-event drag surface with no `touch-action` rule, no `pointercancel` or `lostpointercapture` handler, and drag state that nothing resets on blur.

Record what produced the evidence: an emulated viewport, touch synthesised by a browser tool (and which engine), or a physical device. A screenshot never proves a gesture. Name what stayed untested and continue; a device you cannot reach is a reported gap, not a blocker.

When every target context feels designed for rather than squeezed into, hand over to [polish](polish.md).
