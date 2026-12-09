# Read surfaces: directions and comps

Applies to documentation, articles, tutorials, help centres, release notes and changelogs. People arrive with a question and judge the page by how fast they get a trustworthy answer. Build a first-rate document of its type, then let the visual world dress the edges. The process for generating directions and comps is in [new-work](new-work.md).

## Two zones

| | Edge zone | Text zone |
|---|---|---|
| Contains | Header, side navigation, page background, page titles, section breaks, and the styling of code samples, tables and admonitions | The paragraphs people actually read |
| World's role | Full commitment: its colours, letterforms and signature move, enough that the site could not be mistaken for anyone else's | None beyond typeface choice: high contrast, a comfortable line length, a still background |
| Why | Identity lives here at almost no cost to comprehension | Any distraction here is paid for on every line by every reader |

The world must never dictate reading order or swap familiar navigation for something novel. A tutorial should still look like a tutorial, an API reference like an API reference, release notes like release notes.

## Where to borrow from

Print traditions travel well because they solved finding things long ago: dictionaries with thumb indexes, atlases, recipe cards, museum labels, patent drawings, field notebooks, encyclopaedias with numbered paragraphs, exam papers with marginal marks.

Equipment and on-screen interfaces from the audience's world travel badly; on a reading page they become fancy dress. Keep their letterforms, colours, density and one signature idea only. If the inspiration is another interface language, borrow its look and keep standard navigation and controls.

## Writing a direction

Describe the first screen as a document before describing its style:

1. **Orientation:** the navigation and the "you are here" signal.
2. **Answer first:** the title and an opening that addresses the reader's question directly.
3. **Body:** the text zone.
4. **Next steps:** table of contents, headings to jump to, previous and next links.

Then say where the edge zone carries the world and where the signature idea appears. Options include a thumb-index strip down the page edge, a folio line with section and page, coloured section tabs, a marginal-notes column, paragraph numbering for citation, or a distinctive treatment of code samples. When comparing directions, rank them by how quickly a reader lands on the answer and grasps it.

## Comps

- **Line length and size:** for the web, roughly 65 to 75 characters per line and body text around 16 px; in a native app, the system body style at the platform's readable width.
- **Typefaces:** a face designed for long reading, set with strong contrast. Reserve monospace for code, parameter names and small metadata, not paragraphs or headings.
- **Familiar components:** code blocks, tables, tip and warning boxes and figures follow the conventions readers expect, styled in the world's colours and type.
- **The signature idea appears where it helps,** as one coherent system, not as a border wrapped around every block.
- **Real content:** the true page title, a real first paragraph, real section headings, and the hardest specimen the site contains, such as a forty-line code sample or a wide parameter table. Placeholder text conceals every readability problem.
- **Variants change the reading architecture, not the text zone:** the navigation pattern (collapsible tree, tabs across the top, in-page contents), the grid of column and margins, how tightly reference material is packed, and where the signature idea shows up. Each variant must differ visibly as a thumbnail. Moving world material into the text zone is always a step backwards.

## Check each render

- Does a reader know where they are and where to go, and is the body comfortable to read for ten minutes?
- Hide the logo. If it could be any product's help site, the edge zone needs more of the world: push the header, navigation, background and section breaks further.
- If it reads first as an object (a poster, a cover, a photographed book) and only second as a document, the world has leaked into the text zone; pull it back to the edges.
