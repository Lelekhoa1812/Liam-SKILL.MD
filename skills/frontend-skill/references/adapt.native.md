# Adapt (native)

Use this to carry a native design (iOS, Android, or one app on both) into a context it was not built for: a larger device, another orientation, a folding screen, the other platform, or a website becoming an app. Web targets, including mobile web, use [adapt.md](adapt.md) instead.

Read the target platform's reference first, [ios.md](ios.md) or [android.md](android.md), because every adaptation must end inside that platform's conventions. If the user has not said which devices and contexts matter, ask before planning.

## 1. Name the move

Write down, in two or three lines, what the design assumed and what the new context changes. For example:

```text
Assumed: phone, portrait only, one hand, iOS idioms.
Target: Android tablets, both orientations, split-screen likely.
Breaks: tab bar becomes a rail; detail screens should sit beside the list; back chevron must go.
```

Then pick the matching section below. A port to the other platform onto a tablet is two moves; do both.

## 2. Moves

### Bigger screen (tablet, unfolded device, desktop-class window)

- Change the structure, do not enlarge it. A phone layout scaled to tablet width is the defining failure. Switch layouts on size classes (iOS) or window size classes (Android).
- Use the extra width: a list beside its detail, grids with more columns, and popovers or side panels where the phone needed full sheets.
- Move navigation to the form the platform uses at that width: a sidebar on iPadOS, a rail or drawer on Android.
- Treat split-screen and multi-window as ordinary sizes. A tablet can hand the app a phone-width window, and class-driven layout handles that without special cases.

### Orientation and folding

- Landscape gets its own arrangement (panes side by side, controls moved within reach), not a letterboxed or clipped portrait screen.
- Lock orientation only when the task truly needs it, such as a camera viewfinder. Never lock it to hide a layout bug.
- On foldables, respond to posture and hinge position: test folded, unfolded and half-open (tabletop), and keep content off the hinge.

### The other platform

Translate each idiom into the target's own form. Carry over the brand's palette intent, type accent and motion character through the target's theming, and rebuild everything structural.

| Concept | On iOS | On Android |
|---|---|---|
| Top-level sections | Tab bar | Navigation bar, rail or drawer by width |
| Going back | Edge swipe and back button in the bar | System Back gesture or button |
| Binary setting | Switch | Switch styled by the platform |
| Choosing one of a few | Segmented control | Chips or segmented buttons |
| Choice of actions | Action sheet or menu | Bottom sheet or menu |
| Text sizing | System text styles | Type scale roles in sp |
| Colour | Semantic system colours, one tint | Colour roles, optional dynamic colour |
| Depth | Blur materials | Tonal surface levels |
| Icons | System symbol library | Platform icon set |
| Moving between screens | Push, and sheets rising | Platform transition patterns (container transform and similar) |

### Website to app

Reshape rather than reflow. Swap web navigation for the platform's own, web form elements for native controls, hover hints for touch-friendly ones, and pixel-sized text for text that scales. Then check the result against the full platform reference; the trust test there is the pass mark.

## 3. Build and check

- Drive layout from size classes or window size classes. Never branch on device model names; new devices break those checks.
- Every new configuration must respect safe areas and window insets: cutouts, the hinge, system bars and the keyboard.
- Use simulators and emulators for breadth, then hardware for what they fake: posture, gestures and performance. On each platform you ship, cover a phone and a tablet in portrait and landscape, plus split-screen where the platform offers it. Capture with the commands in the platform reference.
- Report which device or simulator produced each result, and name anything left untested.

When every context feels native, hand over to [polish](polish.md) for the final pass.

## Never

- A stretched phone layout on a tablet.
- One platform's controls or navigation shipped on the other.
- Core features missing on smaller devices. If a feature matters, make it work at that size.
- Conclusions about gestures or performance drawn from a simulator alone.
