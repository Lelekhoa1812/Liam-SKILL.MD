# Scene plan format

The scene plan is a small JSON file written during the brief and checked before any image is generated or any page is built. Run:

```bash
python3 <skill-folder>/scripts/scene_plan_check.py plan.json
python3 <skill-folder>/scripts/scene_plan_check.py plan.json --strict   # warnings fail too
python3 <skill-folder>/scripts/scene_plan_check.py plan.json --json     # machine-readable
```

Exit 0 means no errors, 1 means findings, 2 means the file cannot be read or is not a plan. `assets/scene-plan.example.json` is a plan that passes.

## Contents

- Page fields
- Scene fields
- Layer fields
- Optional budgets
- Rule table
- Reading a finding

## Page fields

Under the top-level `page` object:

| Field | Meaning |
| --- | --- |
| `audience`, `message` | The brief in one line each. Both are required. |
| `task_led` | `true` when visitors come to do a task; motion near the task is then discouraged (PL007). |
| `mechanism` | One of `css-scroll-timeline`, `css-sticky`, `pointer-tilt`, `js-library`, `canvas-sequence`, `video-scrub`, `none`. |
| `mechanism_reason` | Required for `js-library`, `canvas-sequence` and `video-scrub`: why CSS cannot do it. |
| `native_scroll` | Must not be `false`. Native document scroll is the default and the only supported choice. |
| `static_fallback` | What the page is with no script and no motion. Required. |
| `reduced_motion` | What changes when the person asks for less motion. Required; "none" and "n/a" are errors. |
| `motion_switch` | `true` when the page has an in-page motion switch; expected when scroll-linked motion exists. |
| `has_generated_layers`, `asset_manifest` | Generated layers need a manifest path. |

## Scene fields

Under `scenes`, an array:

| Field | Meaning |
| --- | --- |
| `id` | A short name used in findings. |
| `idea` | The one thing this scene says. Required. |
| `viewport_heights` | How long the scene is, in viewport heights. About 0.8 to 1.5 unless `pinned`. |
| `pinned` | `true` for a sticky pinned scene, which may run longer. |
| `focal` | The one object or moment the eye should land on. Recommended; PL015 warns when it is missing. |
| `steps`, `backdrops` | For a pinned story: how many copy steps, and how many distinct backdrops the stage shows. Three or more steps on one backdrop is PL016 unless `single_backdrop_reason` says why. A backdrop counts only if its composition differs (framing, scale, subject position); the same plate with a different tint is one backdrop, and `scene_change` should name the change that is not tint. |
| `layers` | Array of layers (below). |

## Layer fields

| Field | Meaning |
| --- | --- |
| `name` | Short name. |
| `plane` | `far`, `mid`, `near` or `text`. |
| `speed` | Scroll-speed multiplier. 1.0 is the page itself. Required for every layer. |
| `role` | `decorative`, `informative` or `text`. |
| `alt` | `""` for decorative layers; a real description for informative ones. |
| `contains_text` | `true` if words are baked into the image. This is an error; set text as live HTML. |
| `width`, `height`, `bytes` | Planned or measured size, used for the megapixel and weight budgets. |

## Optional budgets

A `budgets` object can raise or lower the defaults when the brief justifies it: `max_scenes` (8), `max_layers_warn` (5), `max_layers_error` (7), `min_speed_gap` (0.15), `max_layer_megapixels` (4), `max_layer_bytes` (200000), `max_scene_bytes` (1000000), `max_scene_decoded_mib` (96) and `max_total_viewport_heights` (15). The defaults are judgement values, so changing one needs a sentence of reason in the brief.

## Rule table

| Rule | Severity | Basis | What it catches |
| --- | --- | --- | --- |
| PL000 | error | J | The file is not a plan object |
| PL001 | error | J | No audience or message |
| PL002 | error | S | No static fallback |
| PL003 | error | S | No reduced-motion behaviour |
| PL004 | error | S | Unknown mechanism, scroll hijack, or `native_scroll: false` |
| PL005 | warning | J | A library, canvas or video scrub with no reason |
| PL006 | warning | S | Scroll-linked motion with no motion switch |
| PL007 | warning | S | Task-led audience with motion planned |
| PL010 | error | J | No scenes |
| PL011 | warning | J | More than the scene budget |
| PL012 | error | J | A scene without an idea |
| PL013 | warning | J | Pace per idea outside the range |
| PL014 | warning | J | Page longer than the viewport-height budget |
| PL015 | warning | J | A scene has no `focal` subject |
| PL016 | warning | J | Three or more `steps` share one backdrop (`backdrops` below 2) with no `single_backdrop_reason` |
| PL020 | error | S | Text off the 1.0 plane, bad role, or no speed |
| PL021 | error | S | Text baked into an image |
| PL022 | error | S | Informative layer without alt text |
| PL023 | warning | S | Decorative layer with a non-empty alt |
| PL024 | warning / error | J | Too many layers in a scene |
| PL025 | warning | J | Speeds too close to read as depth |
| PL026 | error | J | Far layer moves faster than a near one |
| PL030 | warning | J | Decoded size over budget (layer or scene) |
| PL031 | warning | J | File weight over budget (layer or scene) |
| PL040 | warning | J | Generated layers without a manifest |

Basis: S is backed by a standard or primary page, P by a published practitioner figure, J is this skill's judgement and a starting value, never proof.

## Reading a finding

Each finding gives the rule, severity, where (page, scene or layer), a message and the basis. Fix errors first. A warning with basis J is a prompt to decide on purpose: either change the plan or write the reason into the brief and raise the budget.
