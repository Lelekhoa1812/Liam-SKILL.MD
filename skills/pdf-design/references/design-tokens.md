# Design tokens and the placeholder theme

Read when you are setting a palette or font for a document, or changing a token's role.

Tokens live in `templates/components.css`, in one `:root` block. Components read tokens only, so restyling a document means editing that block and nothing else. The shipped values are placeholders in a neutral blue family. Replace every one with your own palette before a document leaves draft.

## Contents

- [1. Colour tokens](#1-colour-tokens)
- [2. Type tokens](#2-type-tokens)
- [3. Page geometry](#3-page-geometry)
- [4. Evidence tags](#4-evidence-tags)
- [5. Changing the palette, font or theme](#5-changing-the-palette-font-or-theme)
- [6. Interactive companion tokens](#6-interactive-companion-tokens)

## 1. Colour tokens

Names describe the role, not the hue, so the same component works whatever colours you choose.

| Token | Role | Placeholder |
|---|---|---|
| `--brand-dark` | Cover, headings, table head, callout, VERIFIED tag | `#1F3A5F` |
| `--accent` | Section label, KPI label, note rule, diagram strokes | `#2D6A8E` |
| `--accent-bright` | Highlight on dark, gradient start, large numerals | `#7FB8D6` |
| `--accent-mid` | Step between accent and bright (ladders) | `#4C8FB5` |
| `--accent-soft` | Light accent block | `#D5E7F1` |
| `--primary` | Kicker, primary button in mocks | `#2D6A8E` |
| `--tint` | Note fill, highlighted row, pill "deep" | `#EAF2F7` |
| `--mist` | Neutral panel (KPI tile, filled card) | `#F3F6F8` |
| `--ink` | Body text | `#1E2530` |
| `--muted` | Lede, captions, header, footer | `#5B6573` |
| `--rule` | Hairlines and card outlines | `#D5DBE4` |
| `--line` | Diagram box outlines | `#C2CAD6` |
| `--subtle` | Faint text, VENDOR CLAIM border | `#98A2B0` |
| `--block` | Neutral solid block in diagrams | `#DDE3EB` |
| `--track` | Score bar and confidence track | `#E6E9ED` |
| `--neutral-tint` / `--neutral-ink` | "Claimed" pill, secondary button | `#EEF1F5` / `#4A5566` |
| `--gap` / `--gap-ink` / `--gap-tint` | Gaps and risks only: marker, text, fill | `#E0871A` / `#9A5200` / `#FFF4E5` |
| `--on-dark` / `--on-dark-soft` / `--on-dark-muted` | Text on brand-dark | `#FFFFFF` / `#CFDCE8` / `#9FB3C6` |
| `--on-accent-soft` | Secondary text on accent fills | `#EAF2F7` |
| `--paper` | Page and box background | `#FFFFFF` |
| `--grad` | Bright-to-accent gradient: KPI top, footer bar, score fill | derived |

`*-rgb` triplets (`--brand-dark-rgb`, `--accent-rgb`, `--accent-bright-rgb`, `--on-dark-rgb`) feed the radial glows, for example `rgba(var(--accent-bright-rgb), .55)`. When you change a hex value, change its triplet too.

The gap colour is the same everywhere on purpose: it means "gap or risk". Use `--gap-ink` for gap-coloured text, because `--gap` itself fails contrast as text. Do not add red or green as status colours; state the status in words.

## 2. Type tokens

| Token | Value (Arial, shipped) | Use |
|---|---|---|
| `--font` | Arial, Helvetica, sans-serif | Everything, SVG text included |
| `--fs-body` | 9.4 pt, line height 1.5 | Body |
| `--fs-lede` | 11 pt, weight 500, muted | Lede under the title |
| `--fs-h1` | 21 pt, weight 800, line height 1.16 | Answer-first page title |
| `--fs-h2` | 12 pt, 700 | Section heading |
| `--fs-h3` | 10 pt, 700 | Card and note heading |
| `--fs-cover` | 38 pt, 800, line height 1.04 | Cover title |
| `--fs-kpi` | 28 pt, 800 | KPI value |

Fixed sizes: kicker, labels, tags, table text, sources, header and footer are 8 pt. Nothing is smaller. The scale is sized for Arial, which sets narrower and smaller than most faces at the same point size. A wider face needs a smaller scale, so re-check the render after changing `--font`.

Arial is a system font and embeds as ArialMT and Arial-BoldMT. Any other face must be declared with `@font-face` (section 5), and the render check confirms it is embedded.

## 3. Page geometry

| Item | Value | Why |
|---|---|---|
| Page | 210 x 297 mm section, `@page { size: A4; margin: 0 }`, `overflow: hidden` | Every page is a fixed, controlled canvas; covers can bleed |
| Content padding | 25 mm top, 18 mm sides, 20 mm bottom | Room for the in-page header and footer |
| Content width | 174 mm = 493 pt | SVG viewBox width for full-width diagrams |
| Half column (`.two`) | 84 mm = 238 pt | SVG viewBox width inside one column |
| Running header | Top 10 mm, hairline below | |
| Footer | Bottom 9 mm; gradient bar 3 mm above | The render check treats the bottom 14 mm as the footer zone |
| Radii | 2.4 mm tiles and cards, 1.6 mm table head corners, 1 mm tags, 3 mm pills | Soft but not bubbly |
| Rules | 0.6 pt hairlines, 0.8 pt tag borders | |

## 4. Evidence tags

| Tag | Class | Style | Meaning |
|---|---|---|---|
| VERIFIED | `.tag.v` | Solid brand-dark outline | Read in an authorised source or the code, with a date |
| VENDOR CLAIM | `.tag.c` | Solid grey outline | Stated by a supplier; not tested by you |
| ASSUMPTION | `.tag.a` | Dashed gap-coloured outline | Judgement or planning value; owner and date to confirm |

Status pills (`.pill.p-claim`, `.p-none`, `.p-part`, `.p-deep`) classify cells in a comparison grid. They are not evidence tags.

## 5. Changing the palette, font or theme

1. **Palette.** Edit the hex values and their `-rgb` triplets in the `:root` block of `components.css`. Keep the role names. Check that `--on-dark` text is legible on `--brand-dark`, and that `--gap-ink` passes contrast on `--gap-tint`.
2. **Font.** Put the font files in a `fonts/` folder you create beside the HTML, only if your licence allows embedding. No font files ship with this skill. Declare them with `@font-face` in `components.css`, set `--font` to the family name, and re-check the type scale. Then render with `--fonts "Your Font"`. The check fails if the face is not embedded or a fallback face is used.
3. **Logo.** Use a text wordmark (`<span class="wordmark">Your Organisation</span>`) or add an image in the same slot. Keep the logo file out of the skill folder unless you own it.
4. **A second theme.** Add a block such as `[data-theme="dark-print"] { ... }` that redefines the same token names, and set the attribute on `<html>`. Every component then restyles.

Never write a hex value in a page or an SVG. Use `var(--token)`. Chrome honours `var()` in SVG `fill`, `stroke` and `stop-color`.

## 6. Interactive companion tokens

The HTML companion uses the same role names but adds screen tokens (`--bg`, `--surface`) and a dark-mode block. See `output-boundary.md`, section 3.
