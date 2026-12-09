# Audit (native)

The native audit measures an iOS, Android or `adaptive` app from its source (SwiftUI, UIKit, Compose, the view system, React Native or Flutter) and, where possible, from simulator or device captures. It scores, prioritises and reports; it fixes nothing. Browser tooling and web pattern checkers do not apply here.

Score against the [iOS reference](ios.md), the [Android reference](android.md), or both for an `adaptive` app, and read whichever applies before scoring. The method, scoring anchors, severity levels and report format are the same as in [audit.md](audit.md); only the five dimensions differ. Keep the two files consistent when either changes.

## Dimensions

### 1. Accessibility (VoiceOver and TalkBack)

- Controls with no accessibility label, wrong trait or role, or no announced state (selected, expanded, on).
- Reading and focus order that jumps, skips controls, or loses focus after navigation or a sheet closing.
- Fixed point sizes on iOS, or px instead of sp on Android, and layouts that clip or overlap at the largest text sizes.
- Touch targets below 44 pt on iOS or 48 dp on Android, or packed with no gap.
- Reduce Motion (iOS) or Remove animations (Android) ignored: parallax and large slides with no cross-fade alternative.
- Text that fails contrast in light or dark appearance.

A screenshot cannot prove accessibility on native either. Findings from captures alone are "likely" or "needs verification" until the code or a screen-reader pass confirms them.

### 2. Performance

- Heavy work at launch before the first frame.
- Long lists without recycling or lazy containers.
- Synchronous work in scroll, gesture or animation paths that drops frames at 60 or 120 Hz.
- Wasted rendering: needless re-renders in React Native, needless recomposition in Compose, unstable keys or missing memoisation.
- Full-size images decoded for thumbnails, no image cache.
- A bloated bundle or binary, or unused dependencies.

### 3. Appearance and theming

- Raw hex values instead of semantic colours (iOS), colour roles (Android) or the project's tokens.
- A dark appearance that is missing, low-contrast or a plain inversion.
- On Android 12 and later: dynamic colour used with no static fallback scheme, or ignored where the brand would suit it.
- Home-made blur and translucency where the platform's materials or tonal surfaces belong.

### 4. Platform conformance

This dimension decides whether the app reads as native, so check it against each platform reference's trust test.

- System back broken: the iOS edge swipe disabled or covered, the Android Back gesture intercepted.
- Content under cutouts, the home indicator, system bars or the keyboard.
- Navigation that is not the platform's: a custom global menu, an overloaded tab bar, one platform's patterns on the other.
- Controls shaped like a web page: link-styled buttons, custom toggles, hover-only affordances.
- Icons drawn from more than one set, or not from the platform's set.
- Repeated decorative shortcuts that clash with the platform or the product's own design system.

### 5. Adaptivity

- A phone layout stretched onto a tablet instead of a layout chosen by size class or window size class.
- Landscape clipped, ignored, or locked with no task reason.
- Inputs hidden by the keyboard because insets are not applied.
- Split-screen or multi-window sizes that break the layout.
- On Android foldables, layouts unaware of the hinge or posture change.

## Scoring anchors for native

Use the 0 to 4 scale and total bands from [audit.md](audit.md). For platform conformance, read the anchors this way: 0 is a web page in an app shell; 1 has violations of three or more kinds; 2 has one or two noticeable kinds; 3 has only subtle issues; 4 is an app a daily user of that platform would trust on every screen.

## Report differences

Follow the report format in [audit.md](audit.md) with these changes:

- Replace the integrity verdict with a **conformance verdict**, written first: would a daily user of the platform take this for a native app, or for a website in a wrapper? List each violation plainly, without softening.
- Locations name the screen as well as the file and line.
- The "Standard" field cites the platform guideline or WCAG criterion that applies.
- Example patterns: "raw hex in most screens instead of semantic colours"; "list rows and tab items below 44 pt throughout".
- Say whether each finding came from code, a simulator or emulator, or a physical device.
