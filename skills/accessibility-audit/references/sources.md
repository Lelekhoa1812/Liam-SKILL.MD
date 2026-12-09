# Sources

Every factual claim in the skill traces to one of these pages. All were read on the date of the audit build. Re-check before relying on them for a formal claim.

| URL | What it supported |
| --- | --- |
| https://www.w3.org/TR/WCAG22/ | WCAG 2.2 is a W3C Recommendation dated 12 December 2024. The success-criteria list and levels for 1.1.1 to 2.5.4 and 3.1.x to 4.1.x (names; levels for 2.4.5, 2.4.6, 1.3.4, 1.3.5, 1.4.5, 1.4.11 to 1.4.13, 2.5.7, 2.5.8 and the Level A/AA criteria in the skill's table). The excerpt read did not show the levels of 2.5.6, 3.2.4, 3.3.5 or 3.3.6, which the skill does not rely on or marks "check before use". |
| https://www.w3.org/WAI/standards-guidelines/wcag/new-in-22/ | The nine criteria added in 2.2 (2.4.11 to 3.3.9) and their levels; 4.1.1 Parsing is obsolete and removed in 2.2. |
| https://www.w3.org/WAI/WCAG22/quickref/ | Confirmed 1.4.4 Resize Text and 1.4.10 Reflow are Level AA. |
| https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html | 2.5.8 is Level AA; 24 by 24 CSS px minimum for pointer targets; the spacing, equivalent, inline, user agent and essential exceptions. |
| https://www.w3.org/WAI/WCAG22/Understanding/reflow.html | 1.4.10 requires 320 CSS px width for vertical scrolling and 256 CSS px height for horizontal scrolling; corresponds to 400% zoom; the two-dimensional content exception. |
| https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html | 2.4.11 is Level AA; a focused component may be partly hidden but not entirely hidden. |
| https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html | 3.3.8 is Level AA; cognitive function test rule; alternatives and exceptions in one sentence. |
| https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html | 1.4.4 requires text resizable to 200% without loss of content or function; the page does not explicitly mention the viewport meta element user-scalable or maximum-scale attributes; it refers to a test rule titled "Meta viewport allows for zoom". The scan's viewport rule is therefore a heuristic tied to 1.4.4. |
| https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html | 1.4.3 contrast ratios: 4.5:1 normal text, 3:1 large text; large text is 18 pt regular or 14 pt bold. |
| https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html | 1.4.11 is Level AA; 3:1 against adjacent colours for visual information identifying components and states, including focus indicators; text is covered by 1.4.3. |
| https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html | 1.4.12 is Level AA; line height 1.5 em, paragraph spacing 2 em, letter spacing 0.12 em, word spacing 0.16 em. |
| https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html | 2.3.1 Three Flashes or Below Threshold is Level A; a general flash is a pair of opposing changes in relative luminance of 10 % or more of the maximum (1.0) where the darker image is below 0.80; no more than three general or red flashes in any one-second period, or a combined flashing area of no more than 0.006 steradians (about a 341 by 256 px rectangle at typical viewing distance). Backs `scripts/flash_check.py`, which checks the general flash count on whole-frame averages only and does not check area or red flashes. The relative-luminance definition uses 0.04045 (0.03928 before May 2021; no practical effect). Read 2026-12-09. |
| https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html | 2.2.2 is Level A; auto-moving content running past five seconds needs a pause, stop or hide control unless essential. |
| https://www.w3.org/WAI/WCAG22/Understanding/labels-or-instructions.html | 3.3.2 is Level A. |
| https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html | 3.3.1 is Level A. |
| https://www.w3.org/WAI/WCAG22/Understanding/error-suggestion.html | 3.3.3 is Level AA. |
| https://www.w3.org/WAI/WCAG22/Understanding/error-prevention-legal-financial-data.html | 3.3.4 is Level AA. |
| https://www.w3.org/WAI/WCAG22/Understanding/language-of-page.html | 3.1.1 is Level A; 3.1.2 Language of Parts is described as Level AA. |
| https://www.w3.org/WAI/WCAG22/Understanding/name-role-value.html | 4.1.2 is Level A. |
| https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html | 4.1.3 is Level AA. |
| https://www.w3.org/WAI/WCAG22/Understanding/on-focus.html | 3.2.1 is Level A. |
| https://www.w3.org/WAI/WCAG22/Understanding/consistent-navigation.html | 3.2.3 is Level AA. |
| https://www.w3.org/WAI/WCAG22/Understanding/change-on-input.html | Returned 404 at audit time; 3.2.2 level was not confirmed and the skill does not state it. |
| https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html | 2.5.5 Target Size (Enhanced) is Level AAA. |

## Not confirmed in a fetched source

- The level of 3.2.4 Consistent Identification: the page fetched did not state it. The criteria table marks it "check before use".
- The levels of 2.5.6, 3.3.5 and 3.3.6: not fetched. The skill does not rely on them.
- The level of 3.2.2 On Input: not confirmed.
- The axe-core and Lighthouse rule sets: named only as examples; the skill does not cite their rule ids.

## Contents

- Specification and standard pages: WCAG 2.2 spec, what's new.
- Quick reference and Understanding pages for each criterion the skill cites.
