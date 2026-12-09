# Animate

Ask first, if the code does not answer it: which devices must stay smooth, and is there a performance budget? Motion that stutters on the slowest supported phone does more harm than no motion.

## The rule that decides everything

An animation stays only if removing it would lose information or a deliberate piece of character. Run that test on every proposed effect before writing it. Motion that fails the test costs frame time, delays the user and dates the design.

Motion earns its place by doing one of these jobs:

| Job | Typical case | What is lost without it |
|---|---|---|
| Confirm | button press, toggle, saved field | certainty that the input registered |
| Explain change | item added, row removed, filter applied | where things went and why the layout moved |
| Keep place | route change, panel opening, sort | the sense of where the user is |
| Point | new message, validation error appearing | attention at the moment it matters |
| Express | one hero sequence, a brand moment | the authored voice of the surface |

A surface gets at most one "Express" moment. Everything else is in the first four rows.

## Mode and platform

- **Persuade and Experience** surfaces may carry voice in motion. Spend it on one rehearsed sequence rather than a reveal on every section; repeated scroll reveals read as a template.
- **Operate and Read** surfaces use motion for feedback and continuity only. Nobody should wait for choreography before they can use the page.
- **Native iOS or Android** targets follow the motion guidance in [ios.md](ios.md) or [android.md](android.md) and the platform's own reduce-motion setting. The web techniques below do not apply there.

## Write the motion brief first

Four lines, written before code, kept in the report:

1. The single expressive moment, if the surface has one, and why it belongs to this product.
2. The state changes that need explaining.
3. The controls that need feedback.
4. Which effects are expensive (blur, shadow, large areas, canvas) and how often they will run.

If line 1 could be pasted into any other product's brief (a fade-up on scroll, a lift on hover), it is not a moment yet. Leave it out.

## Timing

Duration follows distance and consequence. These bands are starting points; adjust after watching it on the target device.

| Band | Use |
|---|---|
| under 100 ms | feels instant; colour or opacity feedback on press |
| 120 to 200 ms | hover, focus, small toggles |
| 200 to 300 ms | menus, tooltips, inline expand and collapse |
| 300 to 450 ms | drawers, dialogs, route and layout changes |
| 500 to 900 ms | the one expressive sequence only |

- Leaving is quicker than arriving: make an exit roughly two thirds of its entrance. The user has already decided to move on.
- Curves: decelerate things that enter, accelerate things that leave, ease both ends for things that move across the screen. A strong ease-out such as `cubic-bezier(0.16, 1, 0.3, 1)` suits arrivals.
- Bounce and elastic curves only when the brand world calls for physical play. As a reflex they make an interface feel slow and toylike.
- A stagger is for content that is genuinely a list. Keep the whole cascade under about 300 ms, or the last item arrives after the user has started reading.
- Feedback slower than 200 ms starts to feel like lag, not polish.

## Choosing what to animate

- `transform` and `opacity` are composited and cheap on most engines. Use them by default.
- Do not transition `width`, `height`, `top`, `left` or margins on anything large or frequent: each frame forces layout. Measure the before and after states and animate a transform between them instead (the "first, last, invert, play" technique), or animate grid track sizes where the browser supports it.
- Blur, filters, backdrop effects and big shadows are expensive. Keep them to small, isolated regions and check the frame rate.
- Clip paths and masks make good reveals because they change what is visible without moving layout.
- Use one technique well. Stacking blur, scale, colour and parallax on the same element reads as spectacle.

## Implementation

- CSS transitions and keyframes for declared state changes and short sequences.
- The Web Animations API, or the motion library the project already ships, when an animation must be interrupted, reversed, chained or driven by runtime values.
- View transitions for continuity between states or routes, behind a feature check so unsupported engines still swap instantly.
- Scroll-driven timelines only when the scroll position itself carries meaning, wrapped in `@supports` with a static fallback.
- Do not add a dependency for something the current stack can do in a few lines.

Robustness rules:

- The resting, fully visible state is the default in markup and CSS. A script that fails or loads late must not leave content at `opacity: 0`.
- Every animation must survive being interrupted mid-way: a second click, a fast scroll, a route change. Test by triggering it twice quickly.
- Set `will-change` just before a known animation and remove it afterwards; left on permanently it wastes memory.

## Preferences and accessibility

- Provide a `prefers-reduced-motion: reduce` branch for every web animation. In it, replace movement, scaling, parallax and zoom with a short crossfade or an instant change. Keep colour and opacity changes that confirm state, because removing all feedback is not the goal.
- Anything that moves on its own for more than five seconds needs a visible pause or stop control (WCAG 2.2.2).
- Nothing may flash more than three times in any one second (WCAG 2.3.1).
- Pause loops when they leave the viewport or the tab is hidden, using an intersection observer and the `visibilitychange` event.
- No sound without a user action, and always honour mute.

## Checks before handing off

- [ ] Each animation maps to a row in the jobs table, and the expressive one (if any) is specific to this product.
- [ ] Double-triggering, interrupting and repeating each animation leaves the UI in a correct state.
- [ ] Keyboard and touch paths work during and after every transition.
- [ ] The reduced-motion branch was switched on and checked, and state feedback still reads.
- [ ] Expensive effects hold a steady frame rate on the slowest target device or a throttled profile.
- [ ] Content is visible with scripts disabled or delayed.

Then run [polish](polish.md) for the final pass.
