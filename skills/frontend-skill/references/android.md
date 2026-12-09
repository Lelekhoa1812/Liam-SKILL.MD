# Android

Read this whenever the target runs on Android, whatever the toolkit: Compose, the classic view system, React Native, Expo or Flutter.

## How brand and platform split the work

The platform's current design system governs structure, navigation and interaction. The brand enters through that system's theming: colour roles, the type scale, shape and motion tokens. A cross-platform app that also ships to iOS still owes each platform its own guarantees on its own hardware.

The test for every screen: would a regular Android user trust it, or trip over a component that is almost right? The common failure is an iOS design dressed in Android colours: a back chevron that ignores the system Back action, iOS-style toggles and alerts, a phone tab bar stretched across a tablet. Use the platform components and theme the brand through them.

## Rules

| Area | Rule | Reason |
|---|---|---|
| Navigation by width | Compact width: a bottom navigation bar with three to five destinations. Medium and expanded widths: a navigation rail or a navigation drawer. | A bottom bar on a wide screen puts destinations far from the content and wastes the width. |
| Back | The system Back gesture and button always work and always do the expected thing. Never trap the user or intercept the gesture for something else. | Back is global on Android; an app that breaks it feels broken. |
| Edge to edge | Draw behind the system bars and apply window insets for system bars, cutouts and the on-screen keyboard. | Current Android versions draw apps edge to edge; without insets, content hides behind system UI or the keyboard. |
| Screen header | A top app bar gives the screen's context. A floating action button appears only when the screen has one primary action, and never more than one. | One clear primary action; several floating buttons compete. |
| Touch targets | At least 48 by 48 dp, with 8 dp between targets. | The platform's accessibility guidance sets this size; smaller causes mis-taps. |
| Type | Map text to the type scale roles (display, headline, title, body, label, each in large, medium and small) instead of choosing sizes per screen. Size text in sp. | Roles keep hierarchy consistent; sp follows the user's font-size setting. |
| Typeface | The system sans carries body, labels and controls. A brand face enters through the type scale, mainly in display and headline roles. | Legibility at small sizes and with large font scales. |
| Colour | Reference colour roles such as primary, on-primary, surface, outline and error instead of raw hex. | Roles resolve to the right values in light, dark and high-contrast schemes. |
| Dynamic colour | Where it suits the brand, derive the scheme from the user's wallpaper (Android 12 and later) and keep a static brand scheme as the fallback. | Users expect personalisation on recent versions; older devices need a defined scheme. |
| Dark theme | A designed scheme, tested on its own. | An inverted light theme gets contrast and elevation wrong. |
| Elevation | Show elevation with the standard tonal surface levels, adding shadow only where the system does. | Arbitrary shadows conflict with the tonal model and look off in dark theme. |
| Components | Use the platform buttons (filled, tonal, outlined, text), chips, switches, bottom sheets, dialogs and snackbars. | Rebuilt components lose platform behaviour and accessibility semantics. |
| Feedback | Transient confirmations go in a snackbar, with an action such as Undo when useful. Dialogs only for decisions that must interrupt. | A dialog for routine feedback blocks the user for nothing. |
| Motion | Use the platform transition patterns (container transform, shared axis, fade through, fade) with standard easing and durations. When the system "Remove animations" setting is on, cross-fade or cut instead. | Familiar transitions explain where the user went; some users need motion off. |

## Checking the build

Screenshots come from an emulator or a connected device, never from a web browser rendering of the code.

```sh
adb devices                                            # list serials
adb -s <serial> exec-out screencap -p > review/screenshots/phone.png
adb -s <serial> shell cmd uimode night yes             # dark theme; "no" to restore
adb -s <serial> shell settings put system font_scale 1.3   # large text; restore with 1.0
```

- Cover every device class in the release: a phone always, and a tablet whenever tablets are supported. Repeat in dark theme and at the larger font scale, where clipped labels appear.
- Restore the device settings after the pass so the next run starts clean.
- Emulators are good for breadth. Gestures, high refresh rates and real performance need hardware. Say in the report which one produced each piece of evidence.
