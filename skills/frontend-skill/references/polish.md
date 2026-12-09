# Polish: finish what exists, to one consistent standard

Polish takes a working surface to shippable quality without changing what it is. The visual world, the copy, the behaviour and everything outside the named scope stay. If the concept itself is the problem, stop and say so: recommend a redesign through `new-work`, or `bolder` for a timid design, rather than rebuilding it quietly under the name of polish.

Before starting, ask for the two facts that set the bar if they are not already clear: how finished it must be (internal tool, beta, public launch) and how much time there is.

## 1. Learn the system before judging drift

Read DESIGN.md if it exists, then a few representative tokens, shared components and a neighbouring flow that already feels finished. Without a written system, the most consistent existing screens are the standard.

For every inconsistency found, decide which kind it is, because each has a different fix:

| Kind | Sign | Fix at |
|---|---|---|
| Missing token | The same raw value appears in several places with no named token | The token layer: add the token, then use it |
| Bypassed component | A hand-built control where a shared one exists | The call site: swap in the shared component |
| Pattern mismatch | The flow, naming or hierarchy differs from comparable areas | The flow: align with the neighbours, or ask if the difference is deliberate |
| Local defect | Simply unfinished or wrong in this one place | That place |

Fix at the narrowest level that removes the cause. Do not invent a system-wide token for a single exception, and do not patch one screen when the token itself is wrong. When the rule cannot be inferred from the code, ask.

[`scripts/ui_lint.py`](../scripts/ui_lint.py) helps here: run it with `--save-baseline` on the finished areas, then with `--baseline` on the surface being polished, and every new font family, radius or motion time it reports is a drift candidate.

## 2. Use it like a customer

Walk the real path end to end at the representative sizes: desktop and mobile on the web, or the shipped device classes on a native platform (see the platform reference for how to capture them). Use mouse, keyboard and touch. Note:

- whether the path is functionally complete, or polish is being asked of something unfinished;
- every state you can reach and every one you cannot (and how a real user would reach it);
- content at realistic lengths, roles with different permissions, and slow or failing requests.

To reach the states demo data never shows, use the seeded stress fixtures from [harden](harden.md#stress-fixtures): long names, empty lists, huge numbers, right-to-left text and missing images, loaded through the real data path. When one breaks the layout, shrink it to the fields that cause the break before fixing.

If a critique ran earlier in this conversation, take its P0 and P1 items as input and still do your own pass; a critique is one view, not the whole list.

## 3. Order the work

Fix in this order and finish each band across the whole path before moving to the next, so no corner is perfect while another is broken:

1. Broken or blocked tasks, lost data, misleading status, inaccessible steps.
2. Missing states: loading, empty, error, success, disabled, permission-limited.
3. Flow, hierarchy, responsive layout and system drift.
4. Visual and motion inconsistency.
5. Code and asset clean-up.

## 4. What to check at each layer

**Flow and hierarchy**
- The primary action and the current state are obvious within a glance, and secondary items are visibly secondary.
- Names, save behaviour (explicit or automatic), confirmation style and navigation match neighbouring features.
- Arrival, empty, error and recovery screens connect to each other; none is a dead end.

**Spacing and type**
- Every gap comes from the spacing scale; related items sit closer than unrelated ones.
- Alignment is checked by eye as well as by numbers: icons, round shapes and punctuation often need an optical nudge.
- Text in the same role uses the same style everywhere. Line length, wrapping, translated strings, 200 % zoom and the moment the web font loads all leave the layout intact.

**Colour, images and icons**
- Colours come from semantic tokens and keep the same meaning in every theme.
- Text, controls and focus indicators meet contrast in every state, including disabled-but-readable and hover.
- Icons share one family, stroke weight and size grid, and sit on the text baseline.
- Images have dimensions or an aspect ratio, responsive sources and alternative text that says what matters.

**Interaction**
- Each control has default, hover, focus-visible, active, disabled and loading states, and they look like one family.
- Focus is visible and moves in reading order; touch targets meet the platform minimum.
- Motion is consistent in duration and easing, interruptible, and absent under reduced motion. Do not add animation just to make the polish noticeable.

**Content and code**
- Capitalisation, punctuation, terminology and number formats are consistent. Ask before changing any factual claim.
- Debug output, dead code, unused imports and styles, and duplicate one-off values are gone.

## 5. Verify and hand over

- Walk the whole path again with each input method, at every supported size, through the states listed above, with zoom, contrast, focus order and screen-reader names checked.
- Watch the console, layout shift and interaction delay; on native, runtime warnings and dropped frames.
- Run [`scripts/ui_lint.py`](../scripts/ui_lint.py) on the changed files and any project checks. Fix real findings; record a narrow exception with a suppression comment and a reason only where the finding is wrong for this case. A clean lint run is a floor, not a verdict on quality.
- Read the final diff: remove accidental churn, leftovers and temporary files.
- In the report, list what changed by band. If a prior critique's priority items are all resolved, name them as closed; if any remain, say which, and do not claim the surface is finished.
