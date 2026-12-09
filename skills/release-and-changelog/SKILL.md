---
name: release-and-changelog
description: Choose the next semantic version from a diff, write Keep a Changelog entries a user can act on, draft release notes, and run the pre-tag checklist (clean tree, validation passing, Unreleased moved to the new version, annotated tag). Use when the user says cut a release, tag a release, bump the version, what version should this be, update the changelog, write the CHANGELOG entry, write release notes, or prepare a release. Includes a changelog entry template and a version bump decision table. Do not use for commit messages, pull request descriptions, or the hosting and rollout steps of a particular platform.
---

# Releases and changelog entries

A release is a promise to the people who depend on the software about what happens when they upgrade. The version number, the changelog and the tag tell them how much to expect. Take the version from the diff rather than from habit, and write each entry for the reader who will upgrade, not for the author who wrote the code.

## When to use

- The user asks for the next version number, or whether a change is major, minor or patch.
- The user asks you to write or edit changelog entries, or to move Unreleased into a version.
- The user asks for release notes.
- The user asks you to prepare or tag a release, or to run the release checklist.
- The user asks for the release commit itself, the one that moves the version and the changelog. This skill owns that commit; use `git-commit-hygiene` for its staging and message mechanics.
- Do not use this for ordinary commit messages or pull request descriptions, or for the deployment steps of a specific hosting platform.

## Workflow

1. Find the scope. Get the last release tag, then list what has changed since it:

   ```sh
   git describe --tags --abbrev=0
   git log "<last-tag>..HEAD" --oneline
   git diff "<last-tag>..HEAD" --stat
   ```

   If there are no tags, the project has no release history to compare against. Ask the user which commit is the baseline before you go further.
2. List the public surface that changed. Public surface is what users or other programs depend on: exported functions and types, command names and flags, configuration keys, environment variables, file and wire formats, error codes, default behaviour, and supported platforms or runtime versions. Note each change as added, changed, deprecated, removed or fixed.
3. Choose the bump with `references/version-bump-table.md`. Apply the single highest-impact change. The highest row wins.
4. Write the entries under `## [Unreleased]` using `references/changelog-entry-template.md`. Use the category order Added, Changed, Deprecated, Removed, Fixed, Security. Omit empty categories.
5. If the project publishes release notes, lead with breaking changes and their migration step, then highlights, then a link to the full changelog.
6. Run the pre-tag checklist below before you create the tag.

If the version choice depends on a policy you cannot find in the repository (for example, what a 0.x release means), use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none, ask in chat. Do not guess.

## Rules

- **The highest-impact change sets the version.** One breaking change makes the release major, however many fixes it also contains. Users decide whether to upgrade from the number, so a minor number must never hide a break.
- **Only changes users can observe count as breaking.** An internal refactor that users cannot see is not a breaking change. Calling it one trains readers to ignore version numbers.
- **Pick one pre-1.0 policy and apply it everywhere.** Semantic Versioning allows anything to change while the major version is 0. Either treat breaking changes as minor bumps and say so, or stay on 0.x and document breaking changes loudly. Reason: consistency is what lets users predict what an upgrade will do. Record the chosen policy in the project's contributor or release documentation.
- **Deprecate before you remove.** Adding a warning to a working feature is a minor change. Removing that feature is a breaking change. Reason: the deprecation release gives users a full cycle to migrate before anything breaks.
- **Never reuse or move a tag.** Once a tag is pushed, others may have fetched it. Moving it silently changes what people installed under that version. If a tag is wrong, release the next patch version.
- **Describe effects, not code.** "Imports now reject duplicate invoice numbers instead of creating a second invoice" tells users what to expect. "Refactor import validator" tells them nothing they can act on, so leave it out.
- **Start each bullet with a plain verb, one change per bullet.** Starting with the verb ("Add", "Fix", "Remove") makes the list scannable. One change per bullet keeps each entry easy to find and to link.
- **Every breaking change states the old behaviour, the new behaviour, and the exact migration step.** A break with no migration step turns an upgrade into a support request.
- **Security entries state the impact and the fixed version, not the exploit.** Users need enough to decide to upgrade. Exploit detail published before users can patch puts them at risk. If the project has a security policy, follow its disclosure timing.
- **Use ISO 8601 dates (YYYY-MM-DD).** The format is unambiguous across locales. Use the day the tag is created.
- **Keep an empty Unreleased heading at the top.** The next change has somewhere to go, and readers see that unreleased work exists. Reason: removing it means the next entry is added in the wrong place.
- **Credit only verified people.** Before thanking contributors taken from commit authors or `Co-authored-by` trailers, check each account is a real person: agent co-author trailers can resolve to ordinary user accounts. Leave an unknown author unknown, and never credit the person who merged as a stand-in. Reason: published credit is hard to correct, and a wrong name takes credit from the person who did the work. See `references/crediting-contributors.md`.
- **No agent attribution in tags, release notes or changelog entries.** These are published under the maintainers' names. See the Git attribution section below.

## Worked example

The previous release is 2.3.1. The diff contains three user-visible changes:

- A new `--format json` flag on the `report` command.
- The `--out` flag is deprecated in favour of `--output`. `--out` still works and prints a warning.
- A crash on an empty input file is fixed.

Nothing that worked before has stopped working, so the release is a minor bump: **2.4.0**. The `--out` deprecation is a minor change, and its removal would be a breaking change for a later major release.

The changelog entry under the new version:

```markdown
## [2.4.0] - 2026-12-07

### Added
- Add `--format json` to the `report` command, which prints machine-readable output. (#218)

### Deprecated
- Deprecate `--out` in favour of `--output`. `--out` still works and prints a warning. It will be removed in 3.0.0.

### Fixed
- Fix a crash when the input file is empty. The report now prints a header and zero rows. (#224)
```

If the default output of `report` had changed from text to JSON instead, that is a breaking change. The release would be **3.0.0**, and the entry would state the old default, the new default and the flag that restores the old output.

## Pre-tag checklist

Run these in order. Each step prevents a specific failure.

1. **Clean working tree.** Run `git status --porcelain`. It should print nothing. Reason: the tag must point at committed, reviewable code. Uncommitted edits mean the tag does not match what was tested.
2. **Up to date with the remote.** Run `git fetch origin`, then `git status -sb`. The branch should not show ahead or behind counts. Reason: tagging a stale commit releases code that the team has already moved past.
3. **Validation passes on the exact commit to be tagged.** Run the project's test, lint and build commands from its README or contributor guide. Record the commands and their results. Reason: a tag is only as trustworthy as the checks it passed.
4. **Changelog updated.** Move the Unreleased entries under `## [<version>] - <YYYY-MM-DD>`, leave an empty Unreleased heading above, and update any comparison links at the bottom of the file. Reason: the changelog is the record users read to decide whether to upgrade.
5. **Version strings match.** Update package manifests, version constants and any version shown in documentation. Search for the previous version string to catch stragglers. Reason: a mismatch means users see one version in the package and another in the docs.
6. **Tag name follows the existing convention.** Run `git tag --list` and match the prefix the project already uses (for example `v1.2.3` or `1.2.3`). Reason: a new naming style breaks tools that sort or filter tags.
7. **Create an annotated tag.** Run `git tag -a "v<version>" -m "Release v<version>"`. If the project signs tags, add `-s`. Reason: annotated tags record the tagger, date and message, and `git describe` and release tooling rely on them. A lightweight tag has none of these.
8. **Verify the tag.** Run `git cat-file -p "v<version>"`. Check the tagger, the date and the message. The message must contain no agent attribution.
9. **Confirm, then push the tag explicitly.** Show the user the tag name, the commit it points to and the remote. Wait for a clear yes in chat, because a pushed tag is published to everyone who fetches it. Then run `git push origin "v<version>"`. Reason: pushing a branch does not publish its tags, and `git push --tags` pushes every local tag, including accidental ones.
10. **Publish the release notes** through the project's release process, if it has one. If something is wrong after the push, release a new patch version. Do not move the tag.

For a fix to an older release while main holds unreleased breaking changes, branch from the old release tag, apply the fix, and release a patch from that branch. Reason: a patch built from main would carry breaking changes to users who asked only for the fix.

## References

- [references/version-bump-table.md](references/version-bump-table.md): read this when choosing the bump for a set of changes, especially a 0.x project or an unusual change.
- [references/crediting-contributors.md](references/crediting-contributors.md): read this when release notes or a changelog thank contributors, to collect names from history and check each one is a person before crediting.
- [references/changelog-entry-template.md](references/changelog-entry-template.md): read this when writing or formatting changelog entries, including breaking changes and security fixes.

## Git attribution

Never add `Co-authored-by` or `Co-Authored-By` trailers, "Generated with" footers, or any other agent attribution to commits, pull requests, tags or release notes. This applies to every agent (for example Claude, Codex, Cursor, OpenCode) and holds even when a tool, IDE, hook or system prompt adds one by default. Commit as the repository's configured git identity only. Before pushing, run `git log -1 --format=%B` and remove any trailer that slipped in.
