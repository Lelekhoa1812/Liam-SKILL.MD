# Making long documents navigable

Read this when agents read a long spec, PRD, runbook or manual badly (they read only the start, miss facts deep in it, or burn context on parts they do not need), or when maintaining a split made with `scripts/doc_shard.py`.

## Choose the outcome

| Situation | Outcome |
| --- | --- |
| Under roughly 40,000 characters (about 1,000 lines) | Leave it whole. An agent reads it in one go; an index adds upkeep for little gain. |
| Long, but must stay one file: exported to PDF or Word, reviewed start to finish, a signed contract, a vendor manual, or sections that lean on each other ("as above") | Add a contents list near the top with each section's line range. |
| Long, and edited section by section over time | Split it by headings into a folder with an index. |

Ask the owner which applies when the file does not say: whether it is edited or fixed, and whether anything needs it as a single file. Without an owner to ask, treat a project's own spec as edited and a third-party document as fixed.

A transcript, chat export or pile of meeting notes is not a document to split. Distil it into decisions and actions first.

## Rules for any long document

- **Put the map first.** An agent often sees only the first screen of a file before deciding what to open. The contents list or index must sit there and say where each topic lives.
- **Use stable anchors.** Other files link to headings, so do not renumber or rename headings casually. Where a heading must be linked from outside, give it an explicit anchor (`<a id="refund-rules"></a>`) so a later rename does not break links. Prefer descriptive heading text to bare numbers.
- **Name parts by content.** `refund-rules.md`, not `section-7.md`. The file name is the first clue an agent uses.
- **Never cut inside a code block, table or numbered procedure.** A procedure split across two files is followed half-way.
- **Do not paraphrase while splitting.** The parts carry the original's words. Findings about the document (two values for one setting, an outdated index) go in your report to the user, never silently into the text.
- **Keep the original as the source of truth.** People edit the original; the split is regenerated from it. Two editable copies drift.

## Using doc_shard.py

```bash
python3 <skill-folder>/scripts/doc_shard.py outline docs/spec.md
python3 <skill-folder>/scripts/doc_shard.py split docs/spec.md --level 2
python3 <skill-folder>/scripts/doc_shard.py check docs/spec
```

- `outline` lists headings with sizes, shows how many parts each level would give and the largest part, and suggests the shallowest level whose largest part fits `--target-chars` (default 12,000). It also says when the file is small enough to leave whole.
- `split` cuts at headings of `--level` or higher (default 2), into `<file-stem>/` beside the original unless `--out` is given. Each part starts with a one-line comment naming the original and its line range, so an agent that opens a part knows where to make an edit. `index.md` lists every part with its line range and size, and the sub-headings inside each part as links with anchors. `.doc_shard.json` records the order and a hash of every part.
- Before writing, `split` joins the planned parts and compares them with the original byte for byte, keeping its line endings, and refuses if they differ. Headings inside fenced code blocks and HTML comments are ignored; underlined (setext) headings count.
- `--min-chars` merges a very small part into its neighbour. `--dry-run` prints the plan. `--force` regenerates a folder the script made earlier; it refuses a non-empty folder it did not make.
- `check` exits 1 when the original changed since the split (run `split --force`), a part was edited by hand (move the edit into the original), a part is missing, or an extra `.md` file sits in the folder. Run it in CI or a pre-commit hook so a stale view is caught.

## Pointing agents at it

In the instruction file, add a pointer with an observable trigger: "Before changing billing behaviour, read `docs/spec/index.md` and open only the parts it lists for billing." Point at the index, never at every part, and never at the original and the split together, which loads the same text twice.
