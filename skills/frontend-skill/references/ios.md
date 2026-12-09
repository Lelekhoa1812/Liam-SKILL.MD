# iOS and iPadOS

Read this whenever the target runs on iOS or iPadOS, whatever the toolkit: SwiftUI, UIKit, React Native, Expo or Flutter.

## How brand and platform split the work

On a native target the operating system owns structure: navigation, gestures, modality and the behaviour of standard controls. The brand speaks through what the platform leaves open: the tint colour, a display typeface, imagery, motion character and the content itself. A cross-platform app that shares one design system still owes iOS its guarantees on iOS hardware: safe areas, the back swipe and Reduce Motion.

The test for every screen: would someone who uses iOS all day trust it, or hesitate at a control that behaves slightly wrong? The usual cause is a web page in an app shell: home-made navigation bars, a custom back gesture, buttons styled like links, affordances that only show on hover. Use the system component unless departing from it clearly helps the user.

## Rules

| Area | Rule | Reason |
|---|---|---|
| Safe area | Keep every control inside the safe-area insets: clear of the sensor housing, the status bar, the home indicator and the rounded corners. Backgrounds may bleed to the edge. | Controls under hardware or system UI cannot be tapped reliably. |
| Top-level navigation | A tab bar holds two to five sections, never actions. Hierarchy uses a navigation stack. A self-contained task opens in a sheet. Do not invent a global menu. | Users already know these three models; a fourth costs learning on every screen. |
| Back | The left-edge swipe always goes back. Never disable it or cover it with a horizontal gesture of your own. | It is muscle memory; breaking it feels like the app froze. |
| Titles | Top-level screens use a large title that collapses into the bar on scroll; deeper screens use the inline title. | The title size tells users how deep they are. |
| Touch targets | At least 44 by 44 points, with space between neighbours. | Smaller targets cause mis-taps, worst for users with motor impairments. |
| Text | Use the system text styles (from Large Title to Caption) so text follows the user's text-size setting. Body is 17 pt and nothing drops below 11 pt. No fixed point sizes. | Many users raise their text size; fixed sizes ignore them and fail accessibility review. |
| Typeface | Body, labels and controls use the system face. A brand face can take over for large display text such as a hero title. | The system face is tuned for the platform's sizes and scaling. |
| Colour | Use semantic colours (label, secondary label, system background, separator) and one tint colour for interactive elements. No raw hex in views. | Semantic colours switch correctly for dark appearance and increased contrast; hex does not. |
| Appearance | Design and test light and dark as equals. | Dark is a daily setting for many users, not an afterthought. |
| Materials | Use the system blur materials behind bars and sheets rather than hand-made translucency. | System materials adapt to content, appearance and the Reduce Transparency setting. |
| Controls | Use the platform switch, segmented control, stepper, pickers, menus, action sheets, alerts and swipe actions. | Re-styled copies miss behaviours users rely on, such as haptics and accessibility traits. |
| Icons | Use the system symbol library, which aligns to text and scales with it. Do not mix in a web icon set. | Mixed sets clash in weight and baseline. |
| Modality | A sheet for a short task the user can swipe away; a full-screen cover only for immersive work. Give clear Cancel and Done. Allow swipe-to-dismiss unless unsaved data needs a confirmation. | Users must always know how to leave. |
| Settings-like content | Grouped or inset lists, not custom card stacks. | The list pattern carries the expected spacing, separators and accessibility. |
| Motion | Keep the system transitions: a push slides in, a sheet rises, and dismissal reverses the entrance. With Reduce Motion on, replace slides and parallax with a cross-fade. | Custom transitions that contradict the navigation model disorient users; large motion can make some users ill. |

## Checking the build

Screenshots come from the simulator or a device, never from a web browser rendering of the code.

```sh
xcrun simctl list devices booted                  # note the UDID of each running simulator
xcrun simctl io <udid> screenshot review/screenshots/phone.png
xcrun simctl ui <udid> appearance dark            # repeat the capture in dark
```

- Use the UDID rather than `booted` when more than one simulator is running; display names can repeat, UDIDs cannot.
- Cover every device class in the release: a phone always, and a tablet whenever iPadOS is supported.
- Check a large text size as well. Recent toolchains can set it with `xcrun simctl ui <udid> content_size <size>`; otherwise change it in the simulator's Settings app. Truncation and overlap show up here first.
- Simulators are good for breadth. Gestures, haptics, scrolling feel and performance need a physical device. Say in the report which one produced each piece of evidence.
