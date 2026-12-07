# Version bump decision table

Use this table after you have listed the user-visible changes in the diff. Apply the highest row that matches any change. For example, one breaking change in a release that also has ten fixes is a major bump.

Semantic Versioning: MAJOR.MINOR.PATCH. Increment MAJOR for incompatible changes, MINOR for backward-compatible additions, and PATCH for backward-compatible fixes. Lower numbers reset to zero when a higher one increases.

## Decision table

| Change in the diff | Example | Bump from 1.x or later | Bump while on 0.x (adjust to your policy) | Why |
|---|---|---|---|---|
| Breaking change to public API, CLI, configuration, file or wire format, or default behaviour | Removed a flag; renamed a config key with no fallback; changed the default output format | MAJOR | MINOR, with the break stated first in the entry | Existing usage stops working without a change by the user. |
| Removal of something that was deprecated in an earlier release | Removed `--out` after one release of warnings | MAJOR | MINOR, with the break stated first | The user had a release to migrate. The removal is still a break. |
| Raising the minimum supported runtime, operating system or dependency version | Dropped support for an older runtime version | MAJOR | MINOR, with the break stated first | Users on the old runtime cannot upgrade without changing their environment. |
| New backward-compatible feature | A new flag, command, optional field or setting | MINOR | MINOR | Existing usage still works; new capability is available. |
| Deprecation of something that still works | A warning is added to `--out`; the flag still functions | MINOR | MINOR | Users are warned and keep working until removal. |
| Security fix with no change to intended behaviour | Input is escaped correctly where it was not before | PATCH | PATCH | Users should upgrade, and the fix is backward compatible. |
| Security fix that also adds a feature or breaks behaviour | A fix that changes how an option is parsed | MINOR or MAJOR, by the feature or break | MINOR or MINOR with break stated | Apply the feature or break rule as well. |
| Bug fix that restores intended behaviour | A crash on empty input is fixed | PATCH | PATCH | Fixes existing behaviour; nothing new is promised. |
| Performance improvement with no API change | A sort is faster; output is identical | PATCH | PATCH | Behaviour is the same; users benefit without action. |
| Dependency update with no user-visible change | A library is updated; behaviour is unchanged | PATCH, or none if the release has no other changes | PATCH, or none | Users see no difference, so the changelog normally omits it. |
| Internal refactor that users cannot observe | A private function is renamed | None on its own | None on its own | Internal change is not a promise. Omit from the changelog unless a user will notice. |
| Documentation only | A README correction | None on its own | None on its own | No change to behaviour. |

## Questions to settle the row

Work through these before choosing. If you cannot answer one from the diff, check the tests, the documentation and the issue, then ask the user.

1. Can a user who does nothing after upgrading still do everything they did before? If not, it is breaking.
2. Does the change add something a user can now use? If yes, it is at least a minor change.
3. Does the change only correct behaviour that was already promised? If yes, it is a patch.
4. Does the change only warn about something that still works? It is a minor change, not a break.
5. Is the change visible to anyone outside the codebase? If not, it probably does not need a bump or an entry.

## Pre-1.0 policy

While the major version is 0, Semantic Versioning allows anything to change. Choose one of these policies and write it in the project's contributor or release documentation:

- **Breaking changes bump MINOR.** Users reading 0.x.y to 0.(x+1).0 should expect possible breaks. Each such entry must lead with the word "Breaking" or an equivalent marker.
- **Stay on 0.x, but document every break.** Use PATCH for fixes and MINOR for features, and never let a break hide inside a patch.

Reason for writing it down: a contributor who does not know the policy will guess, and two contributors will guess differently.

## Common mistakes

- **Calling a break a patch because "it's only a bug fix".** If users depended on the buggy behaviour and it changes, it is still a break. Describe the change in the entry so they can see it.
- **Calling a feature a patch because it is small.** Size does not matter; any new capability is at least MINOR.
- **Bumping for every merge.** A version is a release decision. Accumulate changes under Unreleased and bump when the release is cut.
