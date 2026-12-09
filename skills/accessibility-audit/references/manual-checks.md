# Manual checks procedure

Automation (the scan, axe-core, Lighthouse) finds markup patterns. These checks cover what it cannot: focus behaviour, what is announced, reflow, real contrast, real target sizes, motion and forms that only fail when used. Record each check as done, not done, or not applicable, with the evidence. A check that was not run goes in the report's "not checked" list.

## Contents

1. Keyboard-only pass
2. Screen-reader spot check
3. Zoom and reflow at 320 CSS px
4. Text spacing
5. Contrast
6. Target size
7. Motion and timing
8. Forms and accessible authentication
9. Media

## 1. Keyboard-only pass (2.1.1, 2.1.2, 2.4.3, 2.4.7, 2.4.11)

Use the keyboard only; do not touch the mouse or trackpad.

1. Tab through the page from the top. Confirm every interactive control is reachable (2.1.1).
2. Confirm the order matches the visual order and the meaning (2.4.3).
3. At each stop, confirm a focus indicator is visible (2.4.7). Note any indicator removed by CSS with no replacement.
4. Confirm focus is never hidden under a sticky header, footer or cookie banner. A focused item may be partly covered (2.4.11 Minimum) but not fully hidden.
5. Enter every custom widget (menu, dialog, tab list, date picker). Confirm you can leave it with the keyboard. Failing to leave is a keyboard trap (2.1.2).
6. Open each modal dialog. Confirm focus moves into it and returns to the trigger on close.
7. Check that a skip link or landmark exists for repeated navigation (2.4.1).

Reason: a mouse-only pass hides focus problems, because pointer users never see the focus order.

## 2. Screen-reader spot check (1.3.1, 4.1.2, 4.1.3)

Use one screen reader available on the machine (for example VoiceOver on macOS, NVDA on Windows) and note which one. For each main component, check the announced name, role and state:

- Buttons and links say what they do, out of context (2.4.4, 2.4.9 at AAA).
- Checkboxes, switches and tabs announce checked, selected or expanded state and change when toggled.
- Dynamic status messages (saved, 3 results found, error summary) are announced without moving focus (4.1.3).
- Headings and landmarks give a usable outline.

A screen-reader spot check samples; it does not prove every control. Say which controls were sampled.

## 3. Zoom and reflow at 320 CSS px (1.4.4, 1.4.10)

- Set the browser zoom to 400% on a 1280 px wide window, which is the equivalent of a 320 CSS px viewport (1.4.10 Reflow). Alternatively, set the viewport to 320 CSS px wide.
- Confirm content stays in one column and needs no two-dimensional scrolling, except for parts that need 2D layout (maps, data tables, diagrams). Data table cells must still reflow.
- Confirm text resizes to 200% without loss of content or function (1.4.4).
- Check the viewport meta element. The scan flags `user-scalable=no` and `maximum-scale` below 2 as a likely 1.4.4 failure. Confirm on the rendered page; the scan cannot see CSS that blocks zoom.

## 4. Text spacing (1.4.12)

Apply a user stylesheet or bookmarklet that sets line height to at least 1.5 em, paragraph spacing to at least 2 em, letter spacing to at least 0.12 em and word spacing to at least 0.16 em. Confirm no text is clipped, overlapped or hidden. Check the same for components with fixed heights, such as buttons and cards.

## 5. Contrast (1.4.3, 1.4.11)

- Normal text needs 4.5:1. Large text needs 3:1. Large text is at least 18 pt regular or 14 pt bold (about 24 px and 18.5 px).
- Non-text parts that identify components or states need 3:1 against adjacent colours. This covers focus rings, input borders when they are the only boundary, checkbox ticks and state icons.
- Measure with a colour contrast tool on the rendered colours, including hover, focus, disabled and placeholder states where they carry information. Disabled controls are exempt from 1.4.3 only when they are inactive.
- Text drawn over images or gradients needs a check at the worst point.

## 6. Target size (2.5.8)

Pointer targets must be at least 24 by 24 CSS px, or meet one of the exceptions: spacing (a 24 px circle around the target does not overlap another target), equivalent control elsewhere on the page, inline text links, browser-controlled size, or essential presentation. Measure with the browser's element inspector. Record the exception used when a small target passes.

## 7. Motion and timing (2.2.1, 2.2.2, 2.3.1, 2.5.4)

- Find auto-playing carousels, tickers and animations. Each moving element that runs more than five seconds alongside other content needs a pause, stop or hide control (2.2.2).
- Check for flashing content (2.3.1). A general flash is a pair of opposing changes in relative luminance of at least 10 % of the maximum, where the darker state is below 0.80 relative luminance; more than three in any one second fails, unless the flashing area is small enough to fall under the threshold. Do not guess from a description.
  - **With a video file and ffmpeg installed**, screen it first: `python3 <skill-folder>/scripts/flash_check.py <video> [--fps <rate>] [--json]`. Use `--fps` at or above the video's own frame rate (default 60), because sampling slower can skip flashes. If you measured per-frame luminance with another tool, pass the values instead with `--luminance <values.json> --fps <rate>`. Exit codes: 0 no second with more than three general flashes, 1 at least one such second (the output gives the start times), 2 usage error or ffmpeg missing.
  - **What the script does not cover.** It averages luminance over the whole frame, so a flashing region that covers only part of the screen can be diluted below the threshold and missed; it does not measure flash area against the WCAG area limit; and it does **not** check the red flash threshold. A pass is a screening result: record it as "automated screen, general flash only" and still watch any part that strobes, flickers or cuts rapidly, especially saturated red.
  - **Without ffmpeg (the script exits 2 and prints these steps), or for live content**, step through the suspect part frame by frame, count light-dark-light cycles in each second, and record the check as manual. Treat more than three cycles in a second as a failure unless the flashing area is clearly small or the change is slight, and treat saturated red flashing as a failure unless a tool that measures the red threshold says otherwise.
- Check timeouts. Session expiry needs a way to extend it (2.2.1).
- Check that shake or tilt actions have a button alternative (2.5.4).

## 8. Forms and accessible authentication (1.3.5, 3.3.1 to 3.3.4, 3.3.7, 3.3.8)

- Every field has a visible label. A placeholder alone is not a label (3.3.2).
- Required fields and format rules are stated in text, not only by colour or an asterisk without explanation (1.4.1, 3.3.2).
- Submit a form with errors. Each error is described in text next to the field and summarised at the top (3.3.1). Where the correction is known, a suggestion is given (3.3.3).
- For data that is legal, financial or changes stored data, check that submission can be reviewed, confirmed or undone (3.3.4).
- Personal data fields carry a purpose (for example an autocomplete value) so the browser can fill them (1.3.5).
- Information already entered in the same process is not asked for again unless essential (3.3.7).
- Login: test whether it needs a memory or puzzle test (remembering a password, solving a puzzle, typing a code from another device). It passes 3.3.8 if there is an alternative, if paste is allowed, if password managers can fill the field, or if the test is object recognition or personal content the user supplied. Do not type real credentials into any site. Use test accounts or review the code path.

## 9. Media (1.2.x, 1.4.2)

- Prerecorded video has captions for speech and an audio description or text alternative for visual-only content (1.2.2, 1.2.3, 1.2.5).
- Live video has captions where present (1.2.4).
- Audio that plays automatically is stopped, paused or volume-controlled (1.4.2).
- Confirm captions are accurate by reading them against the audio, not only that a track exists.
