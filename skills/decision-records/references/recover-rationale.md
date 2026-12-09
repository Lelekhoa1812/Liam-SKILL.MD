# Recovering the rationale for an old decision

Read this when the user wants a record for a decision that was made in the past and never written down ("why do we use a lease here?", "backfill an ADR for the event queue"), or when a new record must cite why the old approach was chosen.

Code shows what the system does. It rarely shows why. Git history can usually find the change that introduced a decision, and sometimes the discussion around it, but the reason the author chose it is only known if someone wrote it down. A backfilled record must keep those two apart, or it presents a guess as history.

## Contents

- Start from the question
- Find the introducing change
- Moves and syncs are not the origin
- Read the discussion to its end
- Confirmed mechanism, inferred motivation
- State the scope of the search
- Writing the backfilled record

## Start from the question

Write down the specific behaviour or structure in question: a file, a symbol, a configuration key, a dependency. Treat any explanation the user offers as a hypothesis to check, not as the answer. Search only as far as the question needs; a backfill is not a reason to read the whole history.

## Find the introducing change

`git blame` shows the last commit to touch each line, which is often a reformat, a rename or a move. Go further back with:

```sh
# history of one file, following renames
git log --follow --format='%h %ad %an %s' --date=short -- '<path>'

# commits that added or removed a string (the pickaxe)
git log -S'<symbol or string>' --format='%h %ad %s' --date=short

# commits whose diff lines match a regular expression
git log -G'<regex>' --format='%h %ad %s' --date=short -- '<path>'

# read the change itself, not just its message
git show '<commit>'
```

`-S` finds commits that changed how many times the string occurs, which is usually where it first appeared or was removed. `-G` finds commits whose added or removed lines match, which also catches edits that moved the string around. Read the introducing diff and the code around it before drawing conclusions; a commit message summarises intent, and it can be wrong.

## Moves and syncs are not the origin

A commit that moves files, vendors a copy from another repository, merges a large branch, squashes history or runs a formatter can look like the introduction, because the lines first appear there in this repository. Treat such a commit as a carrier. Follow the trail back: the moved file's earlier path (`--follow`), the source repository the copy came from, or the branch that was merged. If the trail ends at a carrier you cannot see past, say so; do not record the carrier's date and author as the decision.

## Read the discussion to its end

Linked pull requests, issues, design notes and review comments can state the reason. Read them through to the outcome. A proposal in the opening post may have been changed or reversed in later comments, and a title or preview is not the rationale. Read only what bears on the question, and do not search private messages or unrelated accounts unless the user asks.

## Confirmed mechanism, inferred motivation

Report findings in two parts:

- **Mechanism, confirmed**: what the code does and when it was introduced, with the commit and the lines as evidence.
- **Motivation**: confirmed only when a record, a review comment, a design note or the commit message states it, and the record cites that source. Otherwise label it `inferred`, give the reasoning, and list any evidence that points the other way.

Example: the orders table stores amounts as whole cents in an integer column rather than as decimals. The migration that created the column and the conversion helper added in the same commit confirm the mechanism and its date. If the linked pull request discusses a rounding error in refunds, the motivation is confirmed by that discussion. If nothing links to one, write "Motivation (inferred): likely to avoid rounding error in sums, based on the conversion helper in the same change; no written rationale found."

## State the scope of the search

An empty search is a result about the places searched, not about the world. Record what you searched: the paths, the symbols, the commit range, and the issue tracker or documents you could read. Distinguish "searched and found nothing" from "could not search" (history truncated by a shallow clone, a repository you have no access to, records past their retention). Never write "there was no reason" from an empty search.

## Writing the backfilled record

- Date the record today and say in the Context that it was written after the fact, citing the introducing commit and its date.
- Put the confirmed mechanism in the Context and the Decision; put inferred motivation in the Context, labelled as inferred.
- Leave the Deciders as `unknown` unless a source names them. Do not take the commit author as the decider; the person who typed the change is not always the person who chose it.
- Set the status with the user. A backfilled record usually goes in as `accepted` because the decision is already in force, but only the user or the team can confirm that it still stands.
