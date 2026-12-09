# WCAG 2.2 criteria used by this audit

Source: W3C Recommendation of 12 December 2024 (see [sources.md](sources.md)). Target level is AA, so Level A and AA criteria are in scope; AAA criteria are listed only where the scan or a manual check touches them, and are not required for AA conformance.

Levels marked "(check before use)" were not confirmed in a fetched source. Confirm them against the specification before you cite them in a report.

## Criteria added in 2.2 (in scope at AA unless noted)

| SC | Name | Level |
| --- | --- | --- |
| 2.4.11 | Focus Not Obscured (Minimum) | AA |
| 2.4.12 | Focus Not Obscured (Enhanced) | AAA |
| 2.4.13 | Focus Appearance | AAA |
| 2.5.7 | Dragging Movements | AA |
| 2.5.8 | Target Size (Minimum) | AA |
| 3.2.6 | Consistent Help | A |
| 3.3.7 | Redundant Entry | A |
| 3.3.8 | Accessible Authentication (Minimum) | AA |
| 3.3.9 | Accessible Authentication (Enhanced) | AAA |

4.1.1 Parsing was removed in 2.2. Report duplicate ids under the criteria they break (1.3.1, 4.1.2), not under 4.1.1.

## Level A and AA criteria

| SC | Name | Level | Typical finding |
| --- | --- | --- | --- |
| 1.1.1 | Non-text Content | A | img without alt, icon-only control without name |
| 1.2.1 to 1.2.3 | Prerecorded and live audio/video alternatives | A | media with no transcript, captions or description |
| 1.2.4 | Captions (Live) | AA | live video without captions |
| 1.2.5 | Audio Description (Prerecorded) | AA | video with visual-only content and no description |
| 1.3.1 | Info and Relationships | A | heading skip, table without headers, label not associated |
| 1.3.2 | Meaningful Sequence | A | visual order differs from DOM order |
| 1.3.3 | Sensory Characteristics | A | "click the green button" as the only instruction |
| 1.3.4 | Orientation | AA | content locked to portrait or landscape |
| 1.3.5 | Identify Input Purpose | AA | personal data field without autocomplete purpose |
| 1.4.1 | Use of Color | A | required field or error shown by colour alone |
| 1.4.2 | Audio Control | A | audio that plays automatically with no pause, stop or volume control |
| 1.4.3 | Contrast (Minimum) | AA | text below 4.5:1 (normal) or 3:1 (large) |
| 1.4.4 | Resize Text | AA | text cannot be resized to 200% without loss; zoom disabled |
| 1.4.5 | Images of Text | AA | text drawn as an image where real text would do |
| 1.4.10 | Reflow | AA | horizontal scrolling at 320 CSS px width |
| 1.4.11 | Non-text Contrast | AA | focus ring, control border or state icon below 3:1 |
| 1.4.12 | Text Spacing | AA | content clipped when spacing is overridden |
| 1.4.13 | Content on Hover or Focus | AA | tooltip cannot be dismissed, hovered or kept |
| 2.1.1 | Keyboard | A | control reachable only by mouse |
| 2.1.2 | No Keyboard Trap | A | focus enters a widget and cannot leave |
| 2.1.4 | Character Key Shortcuts | A | single-key shortcut with no way to turn off or remap |
| 2.2.1 | Timing Adjustable | A | session expires with no extension |
| 2.2.2 | Pause, Stop, Hide | A | auto-moving content over 5 seconds with no control |
| 2.3.1 | Three Flashes or Below Threshold | A | flashing content above the threshold |
| 2.4.1 | Bypass Blocks | A | no skip link or landmarks on a repeated navigation |
| 2.4.2 | Page Titled | A | missing or generic title |
| 2.4.3 | Focus Order | A | positive tabindex or DOM order that confuses focus |
| 2.4.4 | Link Purpose (In Context) | A | "click here" with no context |
| 2.4.5 | Multiple Ways | AA | page cannot be reached another way (search, map, index) where expected |
| 2.4.6 | Headings and Labels | AA | heading or label that does not describe its topic |
| 2.4.7 | Focus Visible | AA | focus indicator removed with no replacement |
| 2.5.1 | Pointer Gestures | A | multipoint or path gesture with no single-pointer alternative |
| 2.5.2 | Pointer Cancellation | A | action fires on pointer down |
| 2.5.3 | Label in Name | A | visible label text not contained in accessible name |
| 2.5.4 | Motion Actuation | A | shake or tilt needed with no button alternative |
| 3.1.1 | Language of Page | A | html element has no lang |
| 3.1.2 | Language of Parts | AA | passage in another language without lang |
| 3.2.1 | On Focus | A | focus alone submits a form or opens a new window |
| 3.2.2 | On Input | A | changing a field submits or moves focus without warning |
| 3.2.3 | Consistent Navigation | AA | navigation order changes between pages |
| 3.2.4 | Consistent Identification | AA | same function labelled differently across pages (check before use) |
| 3.3.1 | Error Identification | A | error not described in text |
| 3.3.2 | Labels or Instructions | A | field with no label or required format |
| 3.3.3 | Error Suggestion | AA | error given without a correction hint where one is known |
| 3.3.4 | Error Prevention (Legal, Financial, Data) | AA | irreversible submit with no review, confirm or undo |
| 3.3.8 | Accessible Authentication (Minimum) | AA | login needs a memory or puzzle test with no alternative |
| 4.1.2 | Name, Role, Value | A | custom control with no role, name or state |
| 4.1.3 | Status Messages | AA | status update not announced to assistive technology |

## Not in scope for this audit at AA

AAA criteria such as 1.4.6 Contrast (Enhanced), 2.1.3 Keyboard (No Exception), 2.2.3 No Timing and 3.3.9 Accessible Authentication (Enhanced) are out of scope for an AA conformance claim. Mention them only as optional improvements.

## Contents

- Added in 2.2: table above.
- Level A and AA: table above.
- Out of scope: short list above.
