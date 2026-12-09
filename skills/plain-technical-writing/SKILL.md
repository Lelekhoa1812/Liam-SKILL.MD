---
name: plain-technical-writing
description: "Edits agent prose, chat replies, status updates, pull request and issue text, commit bodies and documentation into short, clear, factual writing while keeping the requested voice and every fact, number, condition, caveat, file or command name and link. Method: mark what must survive, cut, then check nothing marked was lost (scripts/prose_check.py compares before and after, and flags filler, hedges, long sentences and passive voice in Markdown, skipping code). Covers word targets by form, lead with the answer, active voice, one idea per sentence, lists only for parallel items, acronyms defined once. Use when the user says make this shorter, tighten this, too wordy, cut the fluff, rewrite this clearly, edit my README, or when drafting any reply, update or doc that a busy reader must act on. Not for code comments (comment-insight), the structure of a pull request or review (pr-review-and-description), or changelog entries and release notes (release-and-changelog)."
---

# Plain technical writing

Busy readers skim. A short, plain text gets read to the end, so the one line that matters is not missed. Cutting is only safe when nothing the reader needs goes with it: a shorter update that drops "not tested on Windows" is worse than the long one. This skill therefore edits in three passes: mark what must survive, cut, then prove the marked items are still there.

## When to use

- "Make this shorter", "tighten this", "too wordy", "cut the fluff", "rewrite this so a manager can read it".
- Editing a status update, chat reply, issue, pull request body, commit body, README section or how-to page.
- Drafting any of those yourself, especially a reply that reports results.
- Checking a Markdown file for filler, very long sentences or hidden actors before it ships.

## When not to use

- How many code comments to write, and what they say: use [comment-insight](../comment-insight/SKILL.md). This skill does not set comment rules.
- The sections and sizing of a pull request, or reviewing one: use [pr-review-and-description](../pr-review-and-description/SKILL.md). This skill can tighten the prose inside it afterwards.
- Changelog entries, version bumps and release notes: use [release-and-changelog](../release-and-changelog/SKILL.md).
- Interface copy, labels and empty states: use [frontend-skill](../frontend-skill/SKILL.md).
- Commit subject format and attribution trailers: use [git-commit-hygiene](../git-commit-hygiene/SKILL.md). This skill covers the body's prose only.

## Method

1. **Know the reader and the voice.** Who reads it, what they must do after, and what voice was asked for (formal, friendly, the user's own). Keep intentional humour or informality; it is voice, not filler.
2. **Mark what must survive** before changing a word. List it, at least mentally, and in writing for anything longer than a paragraph:
   - claims and results ("tests pass", "deployed to staging");
   - numbers with their units, dates, versions, counts and percentages;
   - conditions and caveats ("unless", "only on", "not tested", "irreversible", "known issue");
   - names of files, commands, flags, functions, tickets and people;
   - links, and quoted text such as error messages, which stay word for word;
   - uncertainty that is real ("we think the cache is the cause; not confirmed").
3. **Cut and restructure.**
   - Lead with the answer, result or decision. Context comes after, if at all.
   - One idea per sentence. Split any sentence the reader must read twice.
   - Active voice with a named actor ("the job deletes old rows", not "old rows are deleted"), unless the actor is unknown or irrelevant.
   - Remove filler, hedges, restated questions, stacked adjectives, vague intensifiers and marketing tone; replace each with the fact it was hiding or nothing. Patterns and replacements: [references/patterns.md](references/patterns.md).
   - Lists only for parallel items (steps, options, findings). Reasoning stays in sentences.
   - Define each acronym once, at first use, unless every reader already knows it.
   - Keep one name for one thing. A new word makes the reader think it is a new thing.
4. **Check nothing marked was lost.** Compare the edit with the list from step 2. For files, run `python3 <skill-folder>/scripts/prose_check.py --before <original.md> --after <edited.md>`: it reports numbers, links, code spans, file names and caveat words that disappeared. Put back anything missing, even if the text grows.
5. **Read the result once, whole, for meaning.** Word count and a clean script run do not prove clarity. Check the first line answers the reader's question.
6. **Return the edit.** If the target length could not be met without dropping a fact, say so in one line and keep the fact.

`<skill-folder>` is the folder this SKILL.md is in.

## Word targets

Targets, not caps. Exceed one when the reader needs more to decide (a migration's rollback plan); never drop a marked item to meet it. Shapes for each form are in [references/forms.md](references/forms.md).

| Form | Target |
| --- | --- |
| Chat reply with a result | under 100 words |
| Status update | 50 to 150 words |
| Issue | under 150 words, plus steps to reproduce |
| Pull request body, outside required template fields | under 200 words |
| Commit body | 0 to 5 short lines, wrapped at 72 characters |
| README section | 100 to 300 words, plus code blocks |

## Worked example

Before (80 words): "Hi team! Just wanted to give a quick update. It's important to note that we've been working really hard on the checkout performance issue, and I'm happy to say that it has been significantly improved. The p95 went from 820 ms to 310 ms after the cache change was deployed. However, it should be noted that this hasn't been tested in the EU region yet. More details can be found here: https://status.example/inc/4411. Let me know if you have any questions!"

Marked: 820 ms, 310 ms, p95, the cache change, not tested in the EU region, the link.

After (24 words): "Checkout p95 dropped from 820 ms to 310 ms after we deployed the cache change. Not yet tested in the EU region. Details: https://status.example/inc/4411."

Every marked item survived; the greeting, "it's important to note", "really hard", "significantly" and the closer went. "Significantly" was replaced by the numbers already there, not by a new adjective.

## Script

```sh
# Flag filler, hedges, intensifiers, marketing words, long sentences and passive voice
python3 <skill-folder>/scripts/prose_check.py <file.md> [--max-words 30] [--json]

# Check an edit kept every number, link, code span, file name and caveat word
python3 <skill-folder>/scripts/prose_check.py --before <original.md> --after <edited.md>
```

It skips front matter, fenced code, inline code, URLs and block quotes (quoted text stays as written). Exit 0 means no findings, 1 findings, 2 bad input. Findings are prompts to look, not verdicts: a passive sentence with an unknown actor is fine.

## Rules

- **Never drop a marked item to save words.** Reason: the caveat or number is usually the reason the text exists, and its absence reads as a stronger claim than the evidence supports.
- **Never add a number, result or claim that was not in the source.** Replace "significantly faster" with the measured figure if it exists, otherwise cut the adverb. Reason: an invented figure is worse than a vague one.
- **Keep quoted text, error messages, commands and API names exactly as written.** Reason: readers search for them and copy them.
- **Keep the requested voice.** Reason: the user owns the tone; this skill removes padding, not personality.
- **Lead with the answer.** Reason: many readers stop after the first line.

## References

- [references/patterns.md](references/patterns.md): read while cutting, for the sentence-level patterns to remove and what to put in their place.
- [references/forms.md](references/forms.md): read when writing a specific form (status update, chat reply, issue, pull request body, commit body, README section, how-to page) for its shape and target.
- [references/sources.md](references/sources.md): read to see which style guides back a rule before citing it.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
