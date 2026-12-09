# Crediting contributors in release notes

Read this when release notes or a changelog thank contributors by name or handle, and the names come from commit authors, `Co-authored-by` trailers or pull request metadata.

Credit is a public statement that a person did the work. Getting it wrong in either direction hurts: crediting a tool as a person misleads readers, and crediting the wrong person takes credit away from the one who earned it. Release notes are hard to correct once published, so check before writing.

## Follow the project's own rules first

Look for the project's credit policy in its contributing guide, release documentation or past release notes. It may thank only first-time contributors, list everyone, exclude maintainers, or never name anyone. Apply that policy; the steps below only make sure the names it uses are right.

## Collect the candidates

List authors and co-authors for the release range:

```sh
git log "<last-tag>..HEAD" --format='%h %an%n%(trailers:key=Co-authored-by,valueonly)'
```

Add pull request authors and issue reporters if the project credits them. Keep this list as a working inventory for the release, not as published text. Do not publish email addresses from it.

## Check each one is a person

- **Agent and bot identities.** Coding agents and automation add `Co-authored-by` trailers and author commits. Some of those identities resolve to an ordinary user account on the hosting platform, so an account type of "user" does not prove a human is behind it. Check the account itself: its profile, what it is used for, and whether the address in the trailer belongs to a tool's no-reply domain. On a GitHub-hosted project, for example, `gh api users/<login>` shows the profile; elsewhere, use the platform's user page. Keep a short list of the project's known automation identities in its release documentation so the next release does not repeat the check.
- **What to do with them.** Keep agent and bot entries in the inventory, marked as automation, and leave them out of the thanks. This also follows the rule that release notes carry no agent attribution.

## Never guess an identity

- **An unknown author stays unknown.** If a commit's author cannot be matched to an account, credit the name exactly as it appears in the commit, or leave the credit out and say so in the inventory. Do not guess a handle from an email address or a similar name.
- **Never credit the person who merged as a stand-in.** The merger reviewed or landed the change; that is not authorship. Using them to fill a gap gives credit to the wrong person and hides that the real author is unknown.
- **Squashed and grouped changes.** A squash merge can drop the original authors and keep only the merger. Read the pull request's commits or its co-author trailers to find who did the work. When several changes are grouped into one changelog bullet, keep every known contributor's credit on that bullet.

## Before publishing

List any identity still unresolved, and show it to the user with the draft. Publishing the notes, and choosing whether to credit an unresolved name, is the user's decision.
