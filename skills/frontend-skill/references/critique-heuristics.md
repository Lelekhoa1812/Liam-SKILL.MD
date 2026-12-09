# Heuristic scorecard and severity scale

Supporting reference for [critique](critique.md). It holds the scorecard used in Pass A and the P0 to P3 scale that every critique, audit and polish finding is tagged with.

## Contents

- [Why a scorecard](#why-a-scorecard)
- [The ten heuristics](#the-ten-heuristics)
- [Grading each heuristic](#grading-each-heuristic)
- [Totals and bands](#totals-and-bands)
- [When a heuristic does not apply](#when-a-heuristic-does-not-apply)
- [Severity scale (P0 to P3)](#severity-scale-p0-to-p3)

## Why a scorecard

A critique without a fixed frame drifts towards whatever the reviewer noticed first, usually the visuals. The ten heuristics below are the long-standing, widely taught set of usability principles from inspection-method research in the 1990s. Walking all ten forces coverage of state, language, control, errors and help, which a visual read skips. The grade is a summary of evidence, never a substitute for it: every grade below the top needs a named element and a reason.

## The ten heuristics

Labels here are short on purpose. For each one, ask the probe question against the real screen, then collect the evidence listed.

| # | Heuristic | Probe question | Evidence to collect |
|---|---|---|---|
| H1 | Status is visible | After any action, can the person tell within a second what happened and what is happening now? | Loading, saving and sync indicators; selected and current states; progress through multi-step work; feedback after submit. |
| H2 | Speaks the user's language | Would someone in this field use these words and this order without translation? | Labels, error text, icon meanings, units, date formats, ordering of steps versus the real-world task. |
| H3 | Easy exits and undo | Can every action be backed out of, cancelled mid-way or reversed afterwards? | Cancel on dialogs and wizards, Escape behaviour, undo after delete, back-button behaviour, draft preservation. |
| H4 | Consistent and conventional | Does the same thing look and behave the same everywhere, and match platform habits? | Button styles for one action across screens, link styling, icon set, terminology drift, non-standard controls. |
| H5 | Mistakes are prevented | Does the design stop the error before it happens, rather than reporting it after? | Constrained inputs, sensible defaults, confirmation only for destructive steps, disabled-with-reason states, inline validation timing. |
| H6 | Visible, not remembered | Can the person act using what is on screen, without carrying facts between views? | Options shown rather than typed from memory, persistent context in multi-step flows, recent items, visible filters. |
| H7 | Fast paths for frequent users | Can a repeat user go faster than a first-time user? | Keyboard shortcuts, bulk actions, saved views, remembered preferences, sensible tab order. |
| H8 | Only what earns its place | Does every visible element serve the current task? | Competing calls to action, decoration that pulls focus, repeated information, density without hierarchy. |
| H9 | Errors explain and recover | When something fails, does the message say what, why and what to do, next to the problem? | Error placement, plain wording, preserved input after failure, retry paths, no raw codes. |
| H10 | Help where it is needed | Is guidance available at the point of confusion, and is it findable without leaving the task? | Inline hints, empty-state guidance, tooltips on unfamiliar controls, searchable help, contact route. |

## Grading each heuristic

Grade on a four-step scale. Pick the lowest step whose description fits; do not average across the surface.

| Grade | Name | Meaning |
|---|---|---|
| 3 | Strong | No finding against it after walking the primary task, and at least one deliberate design choice serves it. |
| 2 | Sound | Minor gaps only (P2 or P3); the primary task is not slowed. |
| 1 | Weak | At least one P1 finding, or several P2 findings that compound on the primary task. |
| 0 | Failing | At least one P0 finding against it, or it is absent where the task plainly needs it. |

Rules:

- **Grade from the walk, not the glance.** Run the primary task end to end, including one failure path, before grading. Most H3, H5 and H9 problems only appear on the unhappy path.
- **A 3 is earned.** If you cannot point to the choice that makes it strong, it is a 2. Inflated grades make the next critique useless as a comparison.
- **Every grade under 3 cites one element.** Put it in the scorecard's key-finding cell, for example "Save gives no confirmation on the profile form".
- **One finding, one home.** If a single problem breaks two heuristics, grade both but list the issue once in Priority issues.

## Totals and bands

Report the sum over the applicable maximum (3 times the number of heuristics graded), plus the percentage. With all ten graded the maximum is 30.

| Percentage | Band | What it tells the team |
|---|---|---|
| 85 % and above | Ready | Polish-level work remains. |
| 65 to 84 % | Solid with gaps | The base holds; fix the weak heuristics before launch. |
| 45 to 64 % | Needs work | People will struggle on common paths; plan a focused pass. |
| Below 45 % | Broken | The primary task fails for many people; rethink the flow before styling. |

Real products usually land between 50 and 80 %. A first critique that reports 95 % deserves a second look at the evidence.

## When a heuristic does not apply

Some heuristics have nothing to grade on some surfaces. H7 (fast paths) and H10 (help) often do not apply to a single-visit Persuade or Experience surface such as a landing page or portfolio. Any heuristic may be marked `n/a` when the surface genuinely has nothing it could govern.

- Write `n/a` in the grade cell with a one-line reason.
- Drop it from the maximum: eight graded heuristics give a maximum of 24.
- Read the band from the percentage, never from the raw sum.
- State in the report which heuristics were `n/a`. Never mark a heuristic `n/a` because it scored badly.

## Severity scale (P0 to P3)

Every finding in a critique, audit or polish report carries one of these tags. Severity describes impact on people, not effort to fix.

| Tag | Name | Test | Expected response |
|---|---|---|---|
| P0 | Blocking | Someone cannot finish the primary task, loses data or money, or is locked out (including by an accessibility barrier). | Fix before anything else ships. |
| P1 | Serious | The task can be finished, but many people will stall, make errors or need help. | Fix before release. |
| P2 | Friction | Slower or more annoying than it should be; a workaround is obvious. | Schedule in the next pass. |
| P3 | Finish | Visual or wording refinement with no measurable effect on success. | Fix when touching the area anyway. |

Tie-breakers:

- **Between two tags, ask who pays.** If the cost lands on the person (lost input, wrong purchase, missed deadline), take the higher tag. If it lands only on perceived quality, take the lower one.
- **Frequency raises severity.** A P2 on the screen people see every day can outrank a P1 on a settings page visited once a year; say so in the finding rather than silently re-tagging.
- **Accessibility barriers are judged for the people who meet them.** A control that a keyboard user cannot reach is P0 for that person, even if most visitors never notice.
