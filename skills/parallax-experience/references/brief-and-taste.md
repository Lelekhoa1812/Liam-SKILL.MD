# Brief and taste

Read this before choosing a mechanism. It decides whether parallax belongs on the page and what good looks like when it does.

## Contents

- Should this page use parallax at all
- The brief
- Expanding a one-line prompt
- Pacing and structure
- Depth that reads as depth
- Text over moving images
- Anti-patterns
- Taste: a short aesthetic paragraph

## Should this page use parallax at all

Parallax earns its place when the visitor is browsing for pleasure and the page tells a story: a brand narrative, a place, a product reveal, a long-form feature. It costs more than it gives when the visitor has a task: booking, checking out, comparing prices, finding support, reading documentation.

Usability testing of parallax pages found that people were often unimpressed, fast scanners outran text that was tied to scrolling, some saw blank screens while assets loaded, and movement can cause nausea. People who struggled still praised the effect afterwards, so a happy comment after a test is weak evidence that the page worked.

Decision rule, written into the brief:

- Leisure or narrative audience: depth on imagery is welcome. Keep it peripheral to the text, and let each reveal settle in its final place and stay there when the visitor scrolls back up.
- Task-led audience: no scroll-linked motion on or near forms, prices, tables or instructions. Use depth only in a hero or section break, or skip it.
- Unknown audience: ask. If you cannot ask, treat it as task-led and say so.

Also decide the fallback now. The fallback is the static page: all copy as live HTML in reading order, every image layer visible, nothing waiting for script. If the static page is not good on its own, the design is leaning on motion to hide a weak layout.

## The brief

Use `assets/brief-template.md`. It fits on one screen and holds:

1. Audience: who browses, on what device, in what mood, and what they came to do.
2. Message: the one sentence the page must leave them with, and one sentence per scene.
3. Motion budget: which scenes move, how far, what is allowed to move (imagery only by default), and what is never allowed (text, forms, controls).
4. Fallback and reduced-motion plan: what the page looks like with no script and no motion, and what changes when a person asks for less motion.
5. Content source: where the copy, facts, names and numbers come from. Invented claims, credits, metrics, testimonials and logos are not allowed.
6. Asset plan: how many layers, at what size, from which model or source, who approved the cost, and the licence state.
7. Aesthetic paragraph: see the last section.

## Expanding a one-line prompt

A short prompt such as "a beautiful parallax site about a harbour tour company" is a seed, not a brief.

- State the assumptions you made (audience, tone, number of scenes, motion level) in the first reply, then build the plan on them.
- Ask about only what changes the design: who the audience is if that is unclear, whether real photos exist, whether there is a budget for image generation. Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); without one, ask a single consolidated question in chat.
- Use placeholder copy that is plainly marked as placeholder when real facts are missing. Do not invent prices, opening hours, awards or testimonials.
- A good first result comes from a short plan, not from a longer prompt to the image model. Plan the scenes, then generate layers for each scene.

## Pacing and structure

These are starting values (judgement), tuned to the content:

- Five to eight scenes. More than eight usually means decoration rather than ideas.
- About 0.8 to 1.5 viewport heights per idea. A pinned scene may run longer, but leave at least about one screen of free reading after it.
- On a phone, keep the whole page under about 15 viewport heights by default. A deliberate narrative page may run roughly 15 to 35 with a written reason; beyond that is showcase territory. A small sample of award-winning pages (seven that scroll the document, mixed viewports) ran 15 to 63 viewport heights on desktop and shortened on mobile by roughly a fifth to a third; that shows what exists, not what is safe. Mobile versions kept the same scenes with shorter pins, fewer simultaneous layers and smooth-scroll libraries off.
- One idea per scene. If you cannot state the idea in a sentence, the scene is atmosphere and can be shorter.
- Name a motion personality in the brief (for example calm and editorial, or snappy and product-led) with a duration band: about 0.3 to 0.5 s for press-style interface motion and 0.8 to 1.2 s for gallery-style motion are one author's published bands, not standards. Add two or three references from outside web UI, one dominant colour plus an accent, and a rejected-defaults list that names the model's own habits (the same fade-up of about 40 px over 0.8 s on every block, purple gradients, glass cards).
- Build one scene fully before rolling the style out, then remove the effects that do not earn their place; turn each bug you find into a rule or a checker fix.
- Award status is not evidence of safety or accessibility. In one small sample of ten recent winners, the jury's Usability score was below Design on all ten and the developer Accessibility sub-score was the lowest or tied-lowest on nine (mean 6.94 against 8.64 for Animations); the scoring method is not documented there.
- Vary the rhythm: a depth scene, then a calm text scene, then a reveal. Constant motion tires people and hides the moments that matter.
- Give the visitor orientation on a long page: visible progress, section anchors or a simple in-page navigation, and links that work with the keyboard.

## Depth that reads as depth

- Far layers move least, near layers move most. The farthest plane might move at about 0.2 to 0.4 of scroll speed, the middle at 0.5 to 0.7, and a foreground at about 1.15 to 1.4. Text and the reading plane stay at 1.0.
- Adjacent planes should differ enough to see: at least about 0.15 apart (the plan checker tests this).
- A far layer that moves faster than a near one reads as backwards depth and feels wrong even to people who cannot say why.
- Use few layers. Three well-made planes (far, middle, near) usually beat seven mediocre ones, and they weigh much less.
- Overscan: draw each layer larger than the frame so movement never reveals an edge. The amount is the maximum travel plus a margin.
- Keep the entry offset the same for every layer in a scene and vary only the exit, so layers meet in one composition when the scene arrives.
- Match light direction, grain and colour temperature across layers, or the stack looks like cut-outs rather than a scene.

## Text over moving images

- Text is live HTML on the reading plane. It is never inside an image.
- Test contrast against the worst frame the text can sit over, not the typical frame: the lightest and busiest part of the image at the scroll positions where the text is visible. Aim for 4.5:1 for body text and 3:1 only for large text.
- Put a scrim, a gradient or a blurred backing behind text rather than hoping the image stays dark.
- Keep line length and size comfortable on a phone; the 320 px width must not scroll sideways.

## Anti-patterns

- Taking over the scroll: wheel listeners, virtual scrollers, snap-hijack, "scroll to advance" sections.
- Text that moves at a different speed from the page.
- Every element drifting at once, with no hierarchy of what matters.
- Full-bleed 4K layers on a phone.
- A hero that is blank until a heavy image arrives.
- A motion effect that is the only way to reach content.
- Faking transparency: a "transparent" layer that has a painted checkerboard or a solid backdrop.
- Generated text, signs and logos that are almost legible. People read them as errors.
- Unlabelled stock-looking atmosphere that has nothing to do with the message.

## Taste: a short aesthetic paragraph

Write one paragraph in the brief that names the mood, the palette, the light, the typeface feel and what you are rejecting. Naming the rejected defaults matters most: "not neon gradients, not glassy cards, not a generic fantasy landscape". An agent given this paragraph makes choices that agree with each other; an agent given only a topic reaches for the most common style for that topic.

Award sites reward visual strength; they do not by themselves prove performance or accessibility. Use them for inspiration about composition and pacing, and use this skill's checks for everything that must work for everyone.
