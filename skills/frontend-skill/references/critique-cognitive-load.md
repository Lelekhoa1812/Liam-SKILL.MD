# Cognitive load check

Supporting reference for [critique](critique.md). Use it in Pass A to judge how much thinking a screen demands beyond the task itself, and to report the specific places where that demand is avoidable.

## Contents

- [The idea in brief](#the-idea-in-brief)
- [Count the chunks](#count-the-chunks)
- [Checklist](#checklist)
- [Recurring patterns and their fixes](#recurring-patterns-and-their-fixes)
- [How to report it](#how-to-report-it)

## The idea in brief

Cognitive load theory, from educational psychology research since the late 1980s, splits mental effort into three parts. The split matters because only one part is the designer's fault.

- **Task load (intrinsic).** The difficulty of the work itself: a tax form is harder than a newsletter sign-up. Design cannot remove it, only pace it, by splitting the work into steps and putting related decisions together.
- **Interface load (extraneous).** Effort spent decoding the screen rather than doing the task: hunting for a control, translating jargon, remembering a value from another view. This is the target of the check. Every unit removed is pure gain.
- **Learning load (germane).** Effort spent building a lasting model of how the product works. Worth spending when the product will be used often; wasted on a one-off flow. Consistent patterns turn it into a one-time cost.

The working rule: keep task load paced, drive interface load towards zero, and spend learning load only where repeat use pays it back.

## Count the chunks

Short-term memory holds about four meaningful chunks at once (the estimate most often cited since 2001, lower than the older "seven" figure). Use that as a hard budget at each decision point.

1. Walk the primary task and stop at every point where the person must choose or recall.
2. At each stop, count what they must hold in mind that is not visible: values from earlier screens, rules stated elsewhere, what an unlabelled icon meant.
3. Count the options presented with equal visual weight.
4. Flag any stop where held items exceed four, or where more than four equally weighted options compete. Grouping, defaults and a clear primary choice bring the count down; hiding options behind an unlabelled menu does not, because it adds a recall item.

## Checklist

Each line passes or fails on evidence from the screen. A failure names the element.

| # | Check | Passes when |
|---|---|---|
| L1 | One primary action per view | The most important action is visually dominant and there is only one of it. |
| L2 | Decision points stay within budget | No choice offers more than four equally weighted options without grouping or a default. |
| L3 | Nothing to carry between views | Values needed later (an order number, a chosen plan, a filter) stay visible or are restated where needed. |
| L4 | Labels are the user's words | Navigation, buttons and errors use domain words, not internal names or codes. |
| L5 | Related things sit together | Fields, controls and the information they affect are grouped and near each other. |
| L6 | One pattern per job | The same kind of action (delete, edit, filter) works the same way everywhere on the surface. |
| L7 | Steps are visible | Multi-step work shows where the person is, how many steps remain and what each step covers. |
| L8 | Defaults do the common case | The most common choice is preselected where that is safe, so most people can confirm rather than decide. |
| L9 | Detail is staged | Advanced or rare options are reachable but not shown by default, behind a clearly labelled control. |
| L10 | Quiet background | Decoration, motion and colour do not compete with the content the person is acting on. |

Three or more failures on the primary path usually means a flow problem, not a styling one; route the fix to the `distill` or `shape` playbook rather than `polish`.

## Recurring patterns and their fixes

| Pattern | What it looks like | Fix |
|---|---|---|
| Flat menu of everything | Twelve sibling options with equal weight, often in a settings page or toolbar. | Group by task, surface the two or three common ones, stage the rest. |
| Cross-screen arithmetic | The person must remember a price, code or count from a previous step to finish this one. | Repeat the value where it is used, or keep a persistent summary panel. |
| Icon riddles | Navigation or toolbar icons without visible labels, explained only on hover. | Add text labels; keep icon-only buttons for universally known actions. |
| House vocabulary | Product-internal names ("workspace object", "entity", error code 4031) shown to people. | Rename in the user's terms; translate codes into what happened and what to do. |
| Ambient noise | Gradients, badges, motion and colour accents on elements that are not actionable. | Remove or mute everything that does not carry state or meaning. |
| Pattern drift | Delete is a trash icon in one table, a menu item in another, a swipe in a third. | Pick one pattern and apply it everywhere. |
| Parallel demands | The person must read instructions, fill fields and watch a timer at once. | Sequence the demands; remove timers unless the task truly has one. |
| Context jumps | Finishing a task requires leaving for another page and coming back. | Bring the needed information or action into the current view, in a panel or inline. |

## How to report it

In the critique, report cognitive load as a short block under the scorecard:

- the checklist failures, each with the element and the screen;
- every decision point over budget, with the count ("Plan picker: seven equal options, no default");
- the single change that would remove the most interface load.

Do not report a load "score". The checklist failures and over-budget counts are the finding; a number would hide which screen to fix.
