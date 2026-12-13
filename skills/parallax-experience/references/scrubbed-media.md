# Scroll-scrubbed media

Read this when the design ties an image sequence or a video to scroll position (a product turning, a camera move through a scene). It is the most expensive kind of parallax in bytes and in risk, so use it sparingly and only after the static page works.

## Contents

- When to scrub and when not to
- Two routes
- Encoding a video for scrubbing
- Frame sequences
- Guards and fallbacks
- Video generation
- Checks

## When to scrub and when not to

Scrub when the motion is the content: an object that has to be seen from several sides, a process that unfolds. Do not scrub to decorate. A short clip (about 3 to 8 seconds of material) with one idea is enough; a long clip makes a very long page.

Always start from the static page: a poster image and the copy as live HTML. The scrubbed element is an enhancement for fine pointers on capable devices with no saved-data request and no reduced-motion setting.

## Two routes

| Route | How | Good | Risk |
| --- | --- | --- | --- |
| Frame sequence | Pre-extracted WebP or JPEG frames drawn to a canvas, chosen by scroll position | Exact frame control, no seek delay | Many requests and many megabytes |
| Video seek | A `<video>` whose `currentTime` follows scroll | Smaller files | Seek latency and stutter unless keyframes are dense |

Practitioners who tried video first often moved to frame sequences because of stutter, autoplay limits and compression loss. Published figures are anecdotes from a few builds, so measure on your own content and a real phone.

## Encoding a video for scrubbing

- Re-encode with a keyframe at least every 0.5 s, ideally every few frames (an all-intra or very short GOP), so seeking lands near any position. Check keyframe spacing with `ffprobe`.
- Use `yuv420p` pixel format for compatibility. Offer WebM and MP4.
- Strip audio. Mute. Set `playsinline` and `preload="auto"` only after the page is interactive.
- Make a separate smaller asset for phones. A desktop clip on a phone burns data and battery.
- Guard on `loadedmetadata` before setting `currentTime`.

## Frame sequences

Starting values (judgement, from a few author-reported builds): about 100 to 150 frames, 1080p-class, WebP at quality 80 to 85, about 5 to 10 MB on desktop, with a smaller set for phones. Load the first frames immediately and queue the next few ahead of the scroll position. Keep a cap on decoded frames in memory.

## Guards and fallbacks

- Enable only when `(hover: hover) and (pointer: fine)`, `prefers-reduced-motion: no-preference`, no `navigator.connection.saveData`, and the motion switch is on. Otherwise show the poster and the text.
- Never block reading: the scrubbed stage is sticky inside a tall container, and the copy sits in normal flow beside or after it.
- Provide the key content as text. A video scrubbed by scroll cannot be the only place a fact appears.
- Do not set `overflow: hidden` on the page to hold the stage; use sticky.

## Video generation

If the clip is generated, treat it like any generated asset: probe the model at run time, show the cost first (video is priced per second), record model, prompt, date and terms in the manifest, and ask for a single unbroken shot with a fixed camera. A generated clip can flash, drift in style or contain unintended text; review it for flashing and read it frame by frame at the cut points. Loop or cut seams show as a jump when scrubbed.

## Checks

- `parallax_check.py` flags autoplay video without controls (PX013) and image weights.
- Bytes: total sequence weight against the budget in [performance-budgets.md](performance-budgets.md).
- Browser: scrub at several offsets, confirm frames change smoothly, confirm the poster shows with reduced motion and with the motion switch off.
- Device: a real phone for decode speed and memory. Headless runs do not prove it.

## Opaque frames and the reduced state (added in round 2)

- Opaque frames blended by opacity dip toward the background at the midpoint of each crossfade, because both frames are partly transparent over the dark view. Either make adjacent frames share most of their pixels, or check the midpoint on screen (rung 4) and adjust the crossfade. This is judgement until measured.
- Opaque sequence frames are declared with manifest role `frame`. `layer_check.py` does not require alpha for them; the frames must still be the same size.
- The reduced-motion state shows one frame and the copy must match it. Copy that says "keep scrolling" or "six views" is wrong when scrolling changes nothing; write copy that works in the reduced state too.
