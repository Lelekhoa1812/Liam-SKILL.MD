# Answer-ready content and comparison pages

Search snippets and AI answers quote a passage, not a page. A passage gets quoted when it makes sense on its own: it names its subject, states the answer and carries the fact that backs it. None of this guarantees a citation; describe what changed on the page, and claim a citation only after someone has actually observed it.

## Structure a page to be quoted

- **Answer first.** The first sentence under a heading answers the heading. Background, history and caveats follow.
- **Headings as real questions.** Use the words people type: "How long does a domain transfer take?" rather than "Transfer timelines". Keep heading levels in order.
- **Self-contained sections.** Repeat the subject's name in each section instead of "it" or "this tool", so a quoted paragraph still says what it is about.
- **Facts as text.** Prices, limits, dates and version numbers written out as HTML text, and identical to the values in any structured data. A number shown only in an image or chart cannot be quoted.
- **One source per number.** A price or count that appears in a heading, an FAQ, structured data and an optional `llms.txt` comes from one constant, so they never disagree.
- **Specific beats generic.** A measured result, a dated test or a worked example gives an engine something to cite. A paragraph that could sit unchanged on any other site gives it nothing.
- **Say what the thing is.** Name the product, the organisation and the category in the plain words people search with. After a rename, mention the former name once.
- **FAQ blocks** only where real users ask those questions. The same answer repeated across hundreds of pages is boilerplate and may be treated as thin.
- **`llms.txt` is optional and unproven.** If the owner wants one, build it from the source that also feeds the pages. It does not replace crawlable HTML.

For the prose itself (cutting filler, leading with the answer, keeping every number), use plain-technical-writing.

## Comparison and alternative pages

"X vs Y", "alternatives to X" and "best X for Y" pages attract readers who are about to choose. They also carry legal and trust risk. Write every line as if the other company's lawyer will read it.

### Before drafting

1. Keep a claims file in the repository: one row per claim, with the claim, the source URL and the date checked.
2. Check the competitor's live pricing and docs while drafting, not from memory or an old note. Plans change.
3. Treat a weakness as real only when the other product's own documentation shows it, or when many independent, recent users report it. One complaint is an anecdote.
4. Write down where the other product is better. A comparison that admits trade-offs is more credible to readers and more quotable.

### On the page

- Each statement about another product is a checkable fact with its source and date: "Their Starter tier caps exports at 1,000 rows a month (pricing page, viewed <date>)".
- No invented benchmarks, customer counts, ratings or quotes. If you did not measure it, do not state it. If a price cannot be confirmed, link to their pricing page instead of quoting a number.
- "They do not support X" needs their documentation checked that day, and is worded as "their documentation does not list X as of <date>".
- Every product gets the same fields (who it suits, strengths, limits, price), so a quoted entry cannot mix up two products.
- Describe their product in your own words and show only your own interface. Borrowed logos and screenshots raise trademark and copyright questions and go stale.
- Title and description name the comparison plainly ("X vs Y: <what differs>").
- Set a recheck date with the owner. A stale claim costs more trust than an omitted one.

### Refuse

- Pages targeting a competitor's brand with claims you cannot source.
- Fake "independent" review sites or rankings that hide who wrote them.
- Doorway pages: many near-identical "X alternative in <city>" pages made to catch searches.
