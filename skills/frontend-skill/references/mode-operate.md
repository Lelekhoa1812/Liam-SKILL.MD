# Operate surfaces: directions and comps

Applies to app screens, dashboards, editors, admin consoles and settings: anywhere a person arrives with a job to finish. Judge every idea here by one question first: would a regular user of tools like this find their way instantly? Identity comes second and lives in the details. The surrounding process for generating directions and comps is in [new-work](new-work.md); deeper guidance on working screens is in [operate](operate.md).

## The four allowances

A visual world gets four levers on a working screen, and nothing else:

| Lever | Use it for | Check |
|---|---|---|
| Typefaces and scale | Personality in headings, numerals and labels | Tables and dense lists stay legible at the smallest size used |
| Colour | Shell (rail, top bar, tinted canvas), status, series, selection, the signature move | Each hue has one meaning across the product |
| Density | Packing chosen for the real scene: an all-day operations console is tight, a quarterly settings page is roomy | Spacing still comes from one scale |
| A signature move | One concrete idea nobody else in the category has | It can be named in a sentence and found in the build |

Layout, navigation and controls are not levers. They come from what the category and platform have already taught people: standard web components on the web, native controls in an app. Each unfamiliar control is a small tax on every visit, and daily users pay it hundreds of times.

Good signature moves are specific: queue depth shown as a water level in each lane; an on-call rota laid out like a tide table; overdue invoices fading along a weathering ramp as they age. "Uses the brand blue" is not a move.

A screen that is grey with one accent is not minimalism. It is the generic default, usually without the polish the best products in the category have.

## Directions

Write each direction in this order, so the product comes before the styling:

1. **Shell:** how navigation is organised and how the user knows where they are.
2. **Work areas:** what regions the screen has and the job of each.
3. **Lead data:** what is read first, with its normal, warning and empty forms.
4. **Expression:** which lever does what, and where the signature move sits.

Watch for borrowed machinery. When the inspiration is equipment the audience uses (a command line, lab instruments, an aircraft panel, a broadcast desk) or a screen from film, the direction drifts toward a replica of that equipment. Keep its letterforms, colours, density and one move; drop its buttons, bezels and prompts. If the inspiration is another interface language, the same holds: borrow the look, keep the platform's own navigation and controls.

## Comps

Render the real product screen in the direction's palette:

- Navigation that is unmistakably navigation, and visibly separate regions for separate jobs.
- Only standard controls: buttons, tabs, text fields, dropdowns, filter bars sitting above the data they narrow, tables with sortable column headers.
- Believable content: the product's actual name, realistic figures with units, true labels, and one interesting state such as a failing service, a breached threshold or a search with zero results. Grey placeholder tiles say nothing.
- Status colours only where they mean something, on top of the direction's palette.
- Any key number that changes over time carries a small history (a sparkline or delta) with the point of change marked.

Hold the comp to the category's best finish: a real grid, even spacing, a deliberate type scale, obvious hierarchy. The signature move is added to that finish; it cannot replace it. Test: could a front-end engineer build this from the platform's stock components? If not, it is an illustration of a tool rather than a tool.

For the second and third comps, vary structure, not decoration. Change the navigation model (left rail, top bar, command palette first), how the regions split the screen, which data leads, density, and the location of the signature move. The three must be told apart at thumbnail size. Adding texture or more of the world to a variant makes it worse, because extra world on a working screen reads as fancy dress.

## Check each render

- Hide the logo. Is it still obviously a product of its category?
- Could someone complete the main task using only this screen?
- Is it at least as tidy as the category leader, and more memorable than the default?

If the answer to the first is no, regenerate with every region named explicitly and the world limited to the four levers.
