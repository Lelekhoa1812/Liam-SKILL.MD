# Audit (web)

An audit measures the implementation: what can be checked in code, in the rendered page and with tools. It produces a scored, prioritised report and changes nothing; fixes belong to other playbooks. For judgement about whether the design works for people, run `critique` instead. Native targets (`ios`, `android`, `adaptive`) use [audit.native.md](audit.native.md).

## Contents

- [Method](#method)
- [Dimensions](#dimensions)
- [Scoring](#scoring)
- [Severity](#severity)
- [Report format](#report-format)

## Method

1. Fix the scope: the routes, components or files under audit. Report at that scope only.
2. Read the code for each dimension below. Where tools exist (an accessibility linter or engine, a performance profiler, a contrast checker), run them and keep their raw output.
3. Confirm every tool finding in context before reporting it. Automated checkers flag false positives, such as contrast on text that sits over an image they cannot see. Mark which findings were confirmed by reading code and which come only from a tool.
4. Score each dimension, assign severities, then write the report.

## Dimensions

### 1. Accessibility

Look for:
- text below 4.5:1 contrast (3:1 for large text and for the boundaries of controls and focus indicators);
- controls built from `div` or `span` without a role, name, keyboard handling and state;
- missing or vague accessible names: icon buttons with no label, inputs with no associated `<label>`, images with no `alt` or with `alt` that repeats nearby text;
- keyboard problems: no visible focus, focus order that jumps around the page, focus trapped in a widget, focus lost when content changes;
- heading levels that skip or are chosen for size, and pages with no landmarks;
- forms whose errors are shown only in colour, not tied to the field with `aria-describedby`, or not announced;
- motion: content that flashes more than three times a second; animation that blocks reading or input; a `prefers-reduced-motion` branch that is missing, or that kills every transition globally (for example `0.01ms` on everything) and so removes feedback users rely on. A good reduced branch keeps state changes visible through fades or instant changes.

#### Limits of a visual review

A screenshot cannot show that a page conforms to WCAG or any other accessibility standard. Findings from screenshots alone are "likely issue" or "needs verification", never "fails" or "passes". List the code checks still owed: keyboard path and focus order, accessible names and roles, reflow at 320 CSS px and at 200 % text zoom, and screen-reader announcements for results that arrive asynchronously.

### 2. Performance

Look for:
- reading layout values (such as `offsetHeight`) and writing styles in the same loop, which forces repeated layout;
- animating `width`, `height`, `top` or `left` where a `transform` would do, and large blur, filter or shadow effects animated without bound;
- `will-change` applied widely or left on permanently; it is a hint for a known, short animation, not a default;
- images with no dimensions (layout shift), no lazy loading below the fold, or served far larger than displayed;
- heavy or unused dependencies, and whole libraries imported for one function;
- framework re-renders on every keystroke or scroll event.

### 3. Theming

Look for colours, spacing and radii written as raw values instead of tokens; tokens used for the wrong job; a dark mode that is missing, partial or low-contrast; and values that fail to update when the theme switches.

### 4. Responsive behaviour

Look for:
- fixed widths that overflow narrow screens, and horizontal scrolling of the page body at 320 px;
- touch targets below 44 by 44 CSS px, or crowded together;
- layouts that break when text size is increased;
- custom drag controls, sliders and scrolling strips that fail under touch: mouse-only handlers, no `touch-action` rule on a pointer-driven surface, drag state not cleared on `pointercancel`, lost capture or blur, or a control that steals the page scroll. If a browser tool can synthesise touch, exercise the gesture; a resized viewport proves layout, not the gesture. State what produced the evidence and what stayed untested. The [adapt](adapt.md) reference has the full gesture check.

### 5. Implementation integrity

Look for repeated shortcuts and drift: components that bypass the design system, near-duplicate components, placeholder or invented content shipped as real (fake testimonials, lorem ipsum, made-up figures), decoration that misrepresents the product, and structure so generic it could belong to any product. Run any available pattern checker, then confirm each hit by reading the code. Keep deterministic findings apart from visual judgement, and say which hits were false positives.

## Scoring

Score each dimension from 0 to 4 against these anchors, then add them up for a total out of 20.

| Score | Meaning |
|---|---|
| 0 | Broken: the dimension blocks users or is absent (for accessibility, fails WCAG level A) |
| 1 | Serious gaps across most of the scope |
| 2 | Effort is visible but significant gaps remain |
| 3 | Sound, with a few isolated issues (for accessibility, WCAG AA largely met) |
| 4 | Complete and consistent (for accessibility, AA met throughout) |

| Total | Reading |
|---|---|
| 17-20 | Ship after small fixes |
| 12-16 | Fix the weakest dimension first |
| 7-11 | Substantial work before release |
| 0-6 | Foundations need rebuilding |

## Severity

| Level | Use for | Timing |
|---|---|---|
| P0 | Stops a user completing a task, or exposes data | Before anything else |
| P1 | Major difficulty, or a WCAG AA failure | Before release |
| P2 | Annoying, with a workaround | Next iteration |
| P3 | Cosmetic | When convenient |

Keep P3 items few; a long tail of trivia hides what matters.

## Report format

```markdown
## Audit: <scope>

| Dimension | Score | Main finding |
|---|---|---|
| Accessibility | 2 | Icon buttons in the toolbar have no accessible names |
| Performance | 3 | Hero image served at 3x its display size |
| Theming | 2 | 40+ raw hex values outside the token file |
| Responsive | 3 | Filter chips overflow at 320 px |
| Implementation integrity | 3 | Two near-identical card components |
| **Total** | **13/20** | Fix the weakest dimension first |

**Integrity verdict:** pass or fail, with the confirmed evidence and any checker output.

**Summary:** issue counts by severity; the three to five issues that matter most; next steps.

### Findings
- **[P1] Unlabelled icon buttons** (`src/components/Toolbar.tsx:42`)
  Category: accessibility. Impact: screen-reader users hear "button" with no purpose.
  Standard: WCAG 2.2 SC 4.1.2. Fix: add `aria-label` naming each action.
  Playbook: `harden`. Evidence: confirmed in code.

### Patterns
Problems that repeat across the scope, such as raw colours in most components.

### Working well
Practices to keep.

### Recommended order
1. [P0/P1 first] `<playbook>`: what it should fix, from the findings above.
...
Finish with `polish` when any fixes are recommended.
```

Every finding needs a location, the user impact, the standard it breaks where one applies, a concrete fix, and one playbook from the table in SKILL.md. Never report a finding you have not confirmed, never give generic advice, and include what works as well as what does not. Close by offering to run the recommended playbooks in whatever order the user prefers, and to re-run the audit afterwards to measure the change.
