# New work

Use this playbook to build a surface that does not exist yet, or to replace a product's visual world. Three documents divide the knowledge:

- `PRODUCT.md` holds product truth. If it is missing, run [init](init.md) first.
- `DESIGN.md` holds durable visual decisions. A missing DESIGN.md does not send you back to init; this playbook decides what to do about it.
- A **surface brief** is a short development note for one route or artifact (for example `docs/briefs/<route>.md`). It holds that surface's strategy and its direction contract and is never shipped.

## Contents

1. [Find the visual authority](#1-find-the-visual-authority)
2. [Confirm the surface](#2-confirm-the-surface)
3. [Decide how much to invent](#3-decide-how-much-to-invent)
4. [The world workshop](#4-the-world-workshop)
5. [Colour and type](#5-colour-and-type)
6. [The direction contract](#6-the-direction-contract)
7. [Build](#7-build)
8. [Inspect](#8-inspect)
9. [Independent review](#9-independent-review)
10. [Document and finish](#10-document-and-finish)

## 1. Find the visual authority

Read DESIGN.md if present, then representative code, tokens, components and assets.

| What you find | What you do |
|---|---|
| The user asked for a redesign | Keep product truth, content, function, constraints and brand commitments. Treat the current look as evidence about the subject, not as a rule. Replace it rather than polishing it. |
| A coherent look in the code, with or without DESIGN.md | Inherit it. Record it with [document](document.md) if needed; do not invent a replacement. |
| Some confirmed brand assets but no full system | Keep the assets and recognisable traits, then grow the system together with the user as this surface needs. |
| No visual authority at all | Create a world with the user, through the workshop below. |

Anything added inside an existing surface, whether a section, a component, a state or a feature, takes on that surface's look. A local addition is never a reason to rethink identity.

## 2. Confirm the surface

Before building, ask two or three related questions with your agent's structured question tool, or in one chat message if it has none. A precise request needs only a short confirmation. DESIGN.md settles the look, not this surface's purpose, so confirm purpose even when the look is fixed.

| Mode | Ask about |
|---|---|
| Persuade | Who must act, what they need to believe, and which real proof or assets support that belief |
| Operate | The task, its information and states, how often it is done, and its constraints |
| Read | The reader's question, the source material, and how they find their way |
| Experience | What leads, how exploring unfolds, and which interaction or transition matters most |

Whatever the mode, also find out how the user will judge success, which parts are off limits, and what would feel wrong even if executed well. Leave CSS values out of the questions, and do not offer a menu of preset styles.

## 3. Decide how much to invent

- **Extending a surface:** inherit its world and composition. Solve only the new content, hierarchy, states and interaction, and how it joins what surrounds it. No options round. Change DESIGN.md only if the user approves a lasting system change.
- **A whole new surface inside an existing world:** the look is fixed; the composition is open. Sketch five to seven structurally different arrangements from the content, task and user behaviour, rank them by fit, and show the best two or three with one line each for the user to choose. Skip this for a narrow, precisely specified request.
- **A new or replacement world:** run the workshop in section 4.

## 4. The world workshop

The workshop exists because generated design converges on a handful of category looks. Its job is to find a world that belongs to this audience and to stop the first idea from winning by default.

**Step 1: mechanism, scene, rut.** Write one sentence on what the product uniquely does, one on the audience's real setting and culture, and one on what this first surface must prove. Then name the rut, which is excluded: the page every product in this category already has, plus the obvious reaction against it. When the brief already suggests an image, for instance through the product's name or a central metaphor, the literal version of that image is part of the rut as well and gets one candidate slot at most.

**Step 2: seven candidates.** List seven concrete things the audience knows by heart: visual systems, publications, notations, places, rituals, artifacts, interfaces they read daily, or named graphic traditions such as a poster school or a signage standard. Give each two lines: why this audience would recognise it and how it could express the mechanism; and its appearance (ground and main colours, type voices, one recognisable signature). Rank by resonance. Rules for the list:

- On Operate and Read surfaces, take candidates from the audience's wider culture, never from the tools and instruments they operate. A dashboard dressed as an oscilloscope is a costume.
- On Persuade and Experience surfaces, the audience's tools count as part of the rut: at most one slot.
- Two prompts help: imagine the product as something you could hold, and picture its world before screens existed.
- Count close variants as one candidate. If more than three candidates share one material family (all paper, all signage), you stopped at the obvious; keep digging until at least three families are present.

**Step 3: directions.** Turn each viable candidate into a direction: a reusable visual world joined to a concrete idea for this first surface.

**Step 4: lead and challengers.** A direction pinned by the user or the brief is the lead, full stop. Otherwise choose the lead at random from the top three (roll a die or use a random pick) so runs do not drift toward the same answer. Take the next one or two as challengers. Fuse each challenger with the product first (the challenger gives form and grammar, the product gives every fact, clarity wins conflicts), then compare it with the lead on two axes only: does the audience see itself in it, and is the product clear in it?

| Verdict | Condition | Result |
|---|---|---|
| wins | Better on both axes | Becomes the lead |
| competitive | Better on one axis | Stays as a full alternate |
| declined | Worse on both | Donates one discipline, then drops to a one-line mention |

A declined challenger still improves the lead: name one discipline its system has that the lead lacks (a palette's total commitment, a grid's density, a form's structural honesty) and raise the lead to match. Discipline transfers; clothing (a button treatment, a display face, a motif) does not. Write each raise as its own line naming its donor, so the user can see it.

**Step 5: present.** Give every option the same parts: thesis, palette, materials, first viewport, honest risk, one-line case. Show the lead first, already raised, with its world, first viewport, visitor path, signature interaction, how far it reaches across surfaces, and its risk. Then up to three full alternates (winning or competitive challengers), then declined challengers in one line each with what the lead took from them, then the standing exit. Verdicts inform the user; they never decide for them. Dropping a challenger entirely needs a named product-truth failure, disclosed to the user.

**Steering.** If the user wants other options, build a new set that excludes everything already shown. After two new sets in a row, ask what quality is missing. Offer a fresh set on your own initiative only if the lead fails the product's facts or its task; disliking how it looks does not qualify. When the user says one of these words during a direction round, it means a register here, not a playbook:

- "different": a fresh set with the same spread;
- "safer": your remaining conventional candidates plus the category standard, set against named competitors;
- "bolder": unfamiliar forms only, fully committed.

**The standing exit.** Every round ends with one quiet option: the category standard, done straight. It is the user's choice to make, never your recommendation, and it is never used to soften the others. If the user takes it, convention becomes the commitment: ask for two or three products it should sit beside, treat their craft as the bar, build it at full quality with no irony, and note the choice under brand commitments in PRODUCT.md.

**Collisions.** Resolve conflicts field by field. Constraints pinned by the user, the brief or PRODUCT.md always hold. Where the brief is silent, the lead still governs layout, controls, states and rituals. If only the lead's materials clash with a pinned constraint, translate them and state the translation in the presentation.

**Truth.** Every option shown must be buildable now at full scale with the assets, tools and performance budget available, with a real palette, a component family and one product-specific experience. Any relationship or claim it shows must be true; a failing candidate is replaced, not dressed up. Demonstration material is different from claims: in greenfield work, author illustrative content at full quality, label it as sample content wherever a visitor could take it for real, and list what to replace. Prices, customers, benchmarks, integrations and capabilities stay uninventable. Rejecting a bold direction only because its sample data does not exist yet is timidity, not honesty.

A world borrowed from outside the product is a working system, not a mood: carry over its palette, materials, type, composition, layout logic, controls, states and responsive rules as far as the mode allows. A reference image from the user sets the finish and commitment to reach, never the composition.

Each mode sets its own limits on the opening and on how far the world may spread, so read its file before choosing: [mode-persuade](mode-persuade.md) (which also covers Experience), [mode-operate](mode-operate.md) or [mode-read](mode-read.md). Where a mode file disagrees with this one, the mode file wins.

## 5. Colour and type

**Colour strategy first, colours second.** Choose one:

| Strategy | Shape | Typical fit |
|---|---|---|
| Restrained | Neutrals tinted from the world, one accent | Operate and Read, where colour still marks state and meaning |
| Committed | One saturated colour across 30 to 60 % of the surface | Persuade with a strong single identity |
| Full palette | Three or four named colour roles | Rich content, editorial, playful products |
| Drenched | The surface is the colour | Campaigns, Experience |

Commit colour at the scale of whole regions, not as accents sprinkled on grey. Decide light or dark by writing one sentence about the physical scene (who, where, under what light) and letting it answer.

**Type.** Choose faces the way you would choose objects from the subject's world. For Operate and Read work, a system font stack or a dependable interface face is usually right. Persuade and Experience work needs lettering with character. If the first face that comes to mind is one generated pages use constantly, keep looking, and use it only for a reason no other face meets. A subject association (a serif for books, a mono for developers) is not such a reason.

**Calibration.** Generated interfaces cluster around a few looks whatever the subject: cream ground with a high-contrast serif and a rust or red accent; a near-black page lit by a single neon colour and glowing borders; newspaper hairlines with italic serif display and small spaced-out mono labels; flat bright ink with black outlines and hard offset shadows. Each is fine when the brief asks for it. When the brief leaves the look open and you land on one, rework it until nobody could guess the look from the category, or from the category's obvious opposite. Negative constraints such as "no hype" rule out devices, not energy, and gentle or literary subjects do not excuse the softest rendering: book cloth and print ephemera cover the whole saturated range. A pinned world pins the world, not its blandest version.

## 6. The direction contract

Before writing code, add a `## Direction contract` section to the surface brief, creating the brief if needed, about 150 words in six labelled blocks. Later agents reload it across sessions, and the review audits the build against it.

```markdown
## Direction contract

THESIS: A tide table you can plan a week by. Refuses the photo-hero-plus-feature-grid page.
OWN-WORLD: Chart-room paper, navy and signal orange, condensed numerals in a ruled grid;
  recognisable with all text removed by the ruled tide bands.
STORY: A boater sees this week's safe windows, trusts the source, and saves a location.
FIRST VIEWPORT: Full-width seven-day tide band at real scale; today's window highlighted;
  location search top left; "Save this spot" beside the band.
FORM: Candidate 2 of 7 (harbour tide tables). Challenger "marine chart" declined; donated
  its density discipline to the grid.
FINISH: Not done until the independent review has returned, its verdict is reported,
  DESIGN.md is written, and every shipped raster has recorded provenance.
```

If a block reads like a mood ("calm, premium"), the direction is not decided yet. A page that looks finished while its FINISH line is still open is not finished.

The contract is a development note. Never put it, or fragments of it, into anything delivered: source comments, hidden elements, `data-*` attributes, metadata, serialised state, bundles, accessibility text or files served beside the artifact. Do not count on a minifier to strip it.

Keep the brief small: scope and mode; audience, task, proof and constraints; the chosen direction and its memorable moment; open decisions. Do not copy PRODUCT.md or DESIGN.md tokens into it. Re-read the brief after writing and confirm all six blocks are there before building.

When the world is new or replaced, write DESIGN.md last, describing the built result rather than predicting it; a rulebook written first gets defended against reality. A new world without DESIGN.md is unfinished. Extending a surface leaves DESIGN.md as it is.

When this playbook runs inside `shape`, return the chosen direction to [shape](shape.md) here and stop before saving or building.

## 7. Build

Build the chosen direction, not a cautious version of it. Structure, reading order, component habits and motion come from the chosen form; facts come only from the product. Rebuild every element in the world's vocabulary, including navigation, buttons, inputs and links; a stock component inside a committed world is a lapse. Later passes clarify the committed thing and never dilute it. In unattended work, the safe rendering is the known failure. Read [craft-floor](craft-floor.md) before the first edit.

- **The first viewport states the thesis.** Show the mechanism at once, at the scale it has in life, not boxed inside a standard hero. Test: what would someone who left after one screen describe an hour later? If the answer is a mood, it has not committed.
- **Show the product working.** Demonstrate rather than claim: real behaviour, specifics a competitor could not paste in. Sample data is design material; label it.
- **Make the content.** Names, entries, covers, thumbnails, textures and copy are the surface. In greenfield work, author every open blank at production quality. Gradients, glass, generic icon tiles and complex `clip-path` shapes where an authored asset belongs are a gap, not a design.
- **Build the technique the world names.** If the direction calls for canvas, WebGL, view transitions or generative motion, build that, not a still imitation.
- **Pace the scroll.** Vary density, scale, imagery and quiet within one grammar and one spacing rhythm; close on a real ending.
- **Use real imagery when the brief implies it.** Look for photographs of the actual things the subject involves rather than generic category shots. One strong image beats five weak ones. Confirm every external image URL loads.
- **Motion as material.** On Persuade and Experience surfaces, one orchestrated moment in the form's own motion; on Operate and Read, restraint. Keep content visible by default and bound expensive effects.

None of this may cost the page its semantic markup, accessibility, speed, responsive behaviour, the project's conventions or anything that already worked.

## 8. Inspect

Capture all target sizes in one batched round: desktop and mobile on the web; on a native platform, every shipped device class per operating system, captured as the platform reference ([ios](ios.md), [android](android.md)) describes. If the user's actual viewport is known, add that width. Without a browser tool, ask the user for screenshots.

A capture is evidence only if it is valid:

- settle or disable entrance animation first, so nothing reads as missing;
- take full-page shots from the top of the document;
- take any reference comparison at the reference image's own pixel size, side by side, never from a thumbnail;
- look at each file before using it: the content must match the filename, with nothing blank and nothing still loading.

Save them in `review/screenshots/`: `desktop.png`, `mobile.png`, and `user-<width>.png` when added; on native, one file per device class (`phone.png`, `tablet.png`), with an OS suffix on `adaptive`.

Compare the render with the request and the contract, fix what matters in one batch, and confirm with one more round. Two rounds is the limit. On a Persuade surface, check that a newcomer grasps, in a few seconds, what the thing is, why they should care and where to click. After the second round, stop hunting for defects yourself; the review does that better.

## 9. Independent review

If your agent can start a sub-agent with no inherited conversation, use one. Give it exactly: the user's original request, what the user confirmed, where the artifact lives, the screenshots (each listed as a required viewport), the direction contract, any reference image, [craft-floor](craft-floor.md), the platform reference for each native OS in play, and a line saying no automated design checker ran. Nothing else: a reviewer that reads your transcript inherits your optimism. It has no browser, so a screenshot you omit is a check it cannot make. If its reply is empty, garbled, or misses a viewport, run it once more with the same inputs.

Without sub-agents, review it yourself after stepping out of the build: re-read the request, contract and screenshots as a stranger would. Label the result as a self-review; never present it as independent.

The reviewer returns one of four words. Act on it:

| Disposition | Meaning | Next step |
|---|---|---|
| recapture | The evidence was bad, not the build | Recapture what it names, then run a full review again. Nothing from the bad round counts. |
| rebuild | The build missed wholesale | Re-derive the named regions and assets, tell the user what is happening, and send for a fresh full review. Ask the user only on a second rebuild or if approved content would be lost. |
| fix | Specific material problems | Fix them in one batch, rebuild, recapture the same files, and ask the same reviewer to score each fix resolved, partial or unresolved. Two rounds unattended; in an attended session, show the table and let the user choose to ship or fund another round. Stop as soon as a round resolves nothing. Work only from the reviewer's list. |
| ship | Nothing owed | State the verdict and what it covered, then go on to documentation. |

Every raster a round creates or replaces keeps its provenance (the generation prompt, or the source of a stock or existing image) before results go back for review. Delete rasters the round abandoned in the same batch.

Report the verdict in the reviewer's word and at its real scope: "all three fixes scored resolved" is supported by a fix pass; "no issues remain" is not. Never present a table with open material findings as a pass. If the user rejects a ship with evidence (their own screenshot, a named mismatch), that evidence outranks your captures: add it to the packet and get a new full review rather than patching and approving it yourself.

## 10. Document and finish

After the last correction, run [document](document.md) with the project root, the artifact path, the direction contract, PRODUCT.md and the write boundary that playbook defines; a sub-agent may do it with the same inputs. A new world or approved system change needs DESIGN.md and its token file together. An extension compares the build with the existing system, leaves its files alone, and reports the evidence; report earlier drift without fixing it unasked.

The run is finished only when review and documentation are both done. Any edit after the last capture voids that capture: recapture and re-review before stopping, and report any phase still open.
