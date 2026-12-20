# Consistency pass (SKILL.md step 10)

Run it after every build and every change. Report each check as a hit list or "none", and say "not searched" for any check you did not run.

## Contents

1. Prepare the files
2. The command
3. The never list
4. What the script covers, and what you search by hand
5. In a restyle
6. Render and report

## 1. Prepare the files

- Export the doc copy to a docx or text file (revisions.md, "Reading tracked suggestions") so it is checked too.
- Save the cover email as a `.txt` file. A pack with no cover email skips the email parts here and in the hand-over.
- In a follow-up, check only the changed pages, but still run every search below on every file (revisions.md section 5).

## 2. The command

```
python3 scripts/pack_check.py <document> <doc copy> <decks> <email.txt> \
  --banned <words> --never <terms> --required <words> --no-rates [--status-words] [--no-em-dash]
```

| Flag | Value comes from |
| --- | --- |
| `--banned` | the `banned:` part of the brief's `style` field. With no house list, ask for one in the first grilling round; the gate does not pass without a `banned:` entry, and `banned: none` is the person's answer. In a restyle run it on the new text only (section 5). |
| `--never` | the literal terms in the brief's `never-send` field (see section 3). |
| `--required` | the `required:` part of the `style` field (words the house never drops). |
| `--no-rates` | always: hours and rates never reach the client, whatever the never-send field says. |
| `--status-words` | in every mode except a restyle of a signed file: flags a pill, cell or label such as "In progress" or "Information gathering" that is not a word from the status table. In a restyle the signed words stand, so leave it off. |
| `--no-em-dash` | when the house rules forbid em dashes. Not in a restyle (section 5). |

## 3. The never list

- **Internal name.** A person, code name or tool name in the brief's `never-send` field. The supplier's own signatory is named in the signature table by necessity. If a house rule bans that name from client files, ask in the first grilling round which wins; by default the name stays in the signature table only, and you read every other place by eye, because the script cannot tell the table from the body.
- It is every literal term in the brief's `never-send` field: names, not categories. The overlay's flags only seed that field; the person extends it (for example with colleagues named in reviewer-only notes). Add the names of any other client or project in a reference file.
- **Client-facing files** (document, doc copy, deck, a cover email to the client): run the full list minus the supplier's signers named in the brief's `signers` field, because the signature table names them (see the first bullet for a house rule that bans the name).
- **A reviewer-facing email:** run it as its own call with the list minus the sender, the reviewer, the person who decides the release and any colleague the person copies. The sender's first name in the sign-off is allowed.
- Other never-send categories (internal notes, margins) are checked by reading the render.

## 4. What the script covers, and what you search by hand

The script searches the never list in body text, speaker notes, headers, footers, footnotes, tracked deletions, slide masters and layouts, Word and PowerPoint comments with their authors, document properties and file names. It checks banned words, placeholders and punctuation in body text, headers, footers and masters. It compares counts that say what is open ("to finish", "left") or name a project ("in 1A").

By hand, because the script does not:

- **Status words and tracker words.** Search every file for the status words in status-and-symbols.md and for other trackers' words (done, in progress, blocked, complete). Leave out "Done when" and "done-when", which every confirm table uses.
- **Deck comments.** Whenever a deck has comment parts, open its comments in PowerPoint and check them against the never list. The script reads them but says nothing when it cannot parse one.
- **Word comment authors.** The script reads them; still glance at the comments pane.
- **Counts the script does not read.** Check any other count by hand.
- **Version labels.** When a label changes, search every client-facing file for the old one. It may remain only in What changed or the signature history.
- **Titles and properties.** The document title and every file's properties name the right programme and no internal person. A property that names the wrong one is fixed in the new file only, and asked first.
- **Dropped question IDs.** A deck may show fewer IDs than the document, so a dropped ID is found by diffing `--dump` output in step 2, not by the script.
- **Template placeholders.** Search for every placeholder word in the template (list them in the hand-over) as well as the script's own list.

## 5. In a restyle

- Run `pack_check.py` without `--no-em-dash` and `--banned` on the whole file (they would flag signed text); run them on a file holding only the new text.
- Compare with the signed file: `pack_check.py --compare <signed> <new> [--ignore <summary text>]` over body, tables, headers, footers, excluding a new summary. List every difference in the hand-over.
- A restyle passes when `--compare` shows only the permitted additions (an approved summary, the "v1 restyled" line, moved footer text, cleared internal document properties, a "(history)" label on a past date) and everything else the same.
- In a signed file, headers and footers are signed content: the signed footer text moves into the template's footer slot, and the template's own footer text is not added unless the person approves it.
- Delete the template's sample text, placeholders and example tables.
- Check in the render that bold-italic decision markers and status colours survived. Status colours (green, amber, red, grey) keep their meaning; the template's colours govern everything else, and a clash is asked.

## 6. Render and report

- Render the document and deck to images (for example LibreOffice to PDF, then PDF to PNG) and look at every page (in a follow-up, only the changed pages). With no renderer, say which pages you could not check.
- Report the page and word count against the brief's length. The render's page count governs; words are an estimate.
