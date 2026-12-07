# Security policy

## What counts as a security issue here

Skills are instructions that agents follow with the user's permissions. A skill can therefore cause harm if it:

- tells an agent to run destructive or irreversible commands without a confirmation step;
- encourages exposing secrets (printing tokens, writing credentials into files, sending them to a third party);
- lets untrusted content (web pages, issue text, pasted briefs, tool output) override the user's instructions;
- weakens a safety control (skipping hooks, forcing pushes, disabling checks) without being explicit about it and without a narrow justification;
- contains a real credential, private key or personal data by mistake.

## Reporting

Please report privately. Use the repository's **Security** tab and choose **Report a vulnerability** to open a private advisory. If that option is not available, open an issue titled "Security contact request" without any exploit details and a maintainer will arrange a private channel.

Include the skill name, the file and line, what could go wrong, and a suggested fix if you have one.

## What to expect

We aim to acknowledge a report within seven days and to ship a fix or a clear decision within thirty. Credit is given in the changelog unless you ask us not to.

## Supported versions

Only the latest commit on `main` is supported. Skills are plain text; update by pulling the repository.

## Hardening already in place

- `scripts/validate.py` rejects secret-shaped strings, absolute home paths and personal email addresses.
- Skills that touch git state use named staging, never force-push, and never add agent attribution.
- Workflow skills that call external services are read-only by default and say so.
