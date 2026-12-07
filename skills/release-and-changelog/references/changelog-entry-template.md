# Changelog entry template

Format follows [Keep a Changelog 1.1.0](https://keepachangelog.com/en/1.1.0/). Replace the angle-bracket placeholders. Keep the Unreleased heading at the top even when it is empty. Omit empty categories inside a version.

## Whole-file skeleton

```markdown
# Changelog

All notable changes to this project are documented in this file. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [<version>] - <YYYY-MM-DD>

### Added
- Add <user-visible capability>, available as <command, flag, setting or endpoint>. (#<number>)

### Changed
- Change <behaviour>. Previously <old behaviour>; now <new behaviour>.

### Deprecated
- Deprecate <thing>. Use <replacement> instead. It will be removed in <version>.

### Removed
- Remove <thing>. To migrate, <exact step>.

### Fixed
- Fix <symptom the user saw>. Affected <who, when, or which versions>.

### Security
- Fix <impact in plain words>, affecting <versions>. Upgrade to <fixed version>.

[Unreleased]: <repo-url>/compare/v<version>...HEAD
[<version>]: <repo-url>/compare/v<previous-version>...v<version>
```

The two link lines at the bottom are optional. Include them only if the project already uses comparison links.

## Entry rules

Each rule below has a reason. Keep them when you edit an entry.

1. **One change per bullet.** A reader scanning the list can find and link a single change. Two changes in one bullet get half-read.
2. **Start with a plain verb.** "Add", "Change", "Deprecate", "Remove", "Fix". The list reads as a set of actions, and the category heading already says which kind of action.
3. **Describe the effect for the user.** Write what the user will see, not the internal mechanism. "Fix a crash when the input file is empty" beats "Null-check the row iterator".
4. **Name the thing the user types or configures.** Use the exact flag, command, key or setting name, in code formatting. Readers search for these names.
5. **Say what was true before, when behaviour changed.** "Previously X; now Y" lets the reader confirm whether it affects them.
6. **Give a migration step for every removal and breaking change.** The step must be something the user can do, such as renaming a key or replacing a flag, and it must be exact.
7. **Name the release that will remove a deprecated item.** Users plan around a known date or version. "Will be removed in 3.0.0" is enough.
8. **Keep issue or pull request numbers optional, but consistent.** Include them when the project uses them, so readers can find the discussion. Do not mix styles within one version.
9. **Keep security entries free of exploit detail.** State the impact and the version to upgrade to. If the project has a security policy, follow its disclosure timing.
10. **Never include agent attribution or internal names, hostnames, ticket IDs that only staff can open, or customer names.** The changelog is public or shared with customers, and these details would leak or mean nothing to readers.

## Worked entries

Good:

```markdown
### Changed
- Change `export` to skip rows marked as archived. Previously it included them; now pass `--include-archived` to keep the old behaviour.

### Removed
- Remove the `--legacy-csv` flag. To migrate, replace `--legacy-csv` with `--format csv`.
```

Weak, and why:

```markdown
- Updated export logic.                     # no effect stated; reader cannot tell if it matters
- Refactor import validator and rename helpers.   # internal; no user effect
- Fixed bugs and improved performance.      # uninformative; list each one, or leave it out
- Removed legacy stuff.                     # no migration step; reader cannot act
```

## Breaking change format

Put breaking changes first in the version section, or mark them with a bold **Breaking** prefix when the project uses one. A reader should not have to read the whole list to learn that an upgrade will change something.

```markdown
### Changed
- **Breaking:** Change the default output of `report` from text to JSON. Previously text; now JSON. To keep text output, add `--format text` to your scripts.
```

## Release notes (optional, separate from the changelog)

Use release notes when the project publishes them. Lead with what the reader must do, then what they will notice, then where to find the rest.

```markdown
## <version>: <one-line summary of the most important change>

**Action required:** <migration step for each breaking change, or "None">

**Highlights**
- <the two or three changes most users will care about>

Full list of changes: see the changelog section for <version>.
```

Do not include agent attribution, footers or "generated" notes in release notes.
