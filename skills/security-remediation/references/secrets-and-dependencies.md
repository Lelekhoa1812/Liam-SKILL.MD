# Leaked secrets and vulnerable dependencies

Read this for a credential found in code, history, logs or a ticket, or for a dependency advisory.

## Leaked secrets

Treat any secret that reached a shared place (a pushed commit, a CI log, a ticket, a chat, a container image) as compromised. You cannot know who copied it.

### Order of work

1. **Identify it without printing it.** Record the file, line, commit and the kind of credential (cloud key, database password, signing key, API token). Do not echo the value, a prefix, its length or a hash into chat, the ledger, tests or commit messages; each copy is another leak.
2. **Ask before rotating.** Rotation can break running services. Tell the user which credential, who issues it, what uses it, and what will break until consumers pick up the new value. Get a yes.
3. **Revoke and replace with the issuer.** Create the new credential with the least access the consumer needs, deploy it to the secret store, move consumers over, then revoke the old one. For a signing or encryption key, plan how existing tokens or data signed with the old key are handled.
4. **Look for use.** Check the issuer's access logs for activity with the old credential since the leak. Unexpected use turns this into an incident; switch to the [incident-response](../../incident-response/SKILL.md) skill.
5. **Remove it from the code.** Load it from the environment or the secret store. Add a placeholder in example configuration, never the real value.
6. **Decide about history.** Rewriting history removes the value from new clones but not from forks, caches, mirrors or anyone who already pulled. It also forces every collaborator to re-clone. Do it only with the user's yes, after rotation, and say what it does not fix.
7. **Prevent the next one.** Secret scanning on push or in CI (for example the hosting platform's push protection or an open-source scanner such as `gitleaks`; a `grep` for known key prefixes in a pre-commit hook if neither is available), and `.gitignore` entries for local environment files.
8. **Record it.** In the ledger, `rotation` holds where the rotation is recorded (a change ticket, the date and the issuer), never the value.

### Things that are not rotation

- Deleting the line and committing.
- Making the repository private.
- Rewriting history.
- Encrypting the old value in place.

## Vulnerable dependencies

### Decide what the advisory means here

1. **Which versions are affected, and which do you ship?** Read the lockfile, not the manifest; the resolved version decides. Include transitive copies.
2. **Is the vulnerable code reachable?** Find whether your code, or a dependency you call, uses the affected function or feature. Some advisories need a specific option or input type to apply.
3. **Is there a fixed release?** Note the first fixed version and whether it is a patch, minor or major step.

### Act

- **Upgrade** to the first fixed version the project's tests accept, in its own change. Follow the [dependency-upgrade-safety](../../dependency-upgrade-safety/SKILL.md) skill for the changelog and lockfile review. For a transitive dependency, upgrade the direct parent if a release pulls in the fix; otherwise use the package manager's override or resolution feature.
- **Pin with a reason** when you cannot upgrade yet: a comment beside the pin or override naming the advisory id, why the upgrade is blocked, the mitigation in place and the date to revisit. A pin without a reason is forgotten and blocks future security fixes.
- **Mitigate** at the call site when the upgrade is blocked: validate the input type the advisory needs, disable the affected option, or wrap the call.
- **Record not-affected** as `false-positive` only with evidence: the import graph, the build flag that excludes the feature, or the reason the input cannot reach it. Many ecosystems have a machine-readable statement for this (for example a VEX document); use it when the project publishes one. Recheck on the next upgrade, since a new call can make it reachable.

### Preventive controls for dependencies

- An SCA check in CI that fails on new critical or high advisories for reachable packages.
- Automated update pull requests, so fixes arrive as small, reviewable changes.
- A lockfile committed and verified in CI, so the version you checked is the version you ship.
