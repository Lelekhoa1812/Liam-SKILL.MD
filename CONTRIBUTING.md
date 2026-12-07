# Contributing

Thanks for helping improve this skill library. Small, focused changes are easiest to review.

## Ground rules

- **One skill, one purpose.** If a skill needs two unrelated descriptions, split it.
- **Portable and brand-neutral.** Skills must work in Claude Code, Codex, OpenCode and Cursor, and must not contain company, client, product or personal names, internal URLs, local absolute paths, email addresses or secrets. Use placeholders.
- **No agent attribution.** Commits, pull requests and release notes never carry `Co-authored-by` trailers or "Generated with" footers. See [AGENTS.md](AGENTS.md).
- **Evidence over opinion.** If a rule exists because of a failure mode, say what the failure mode is.

## Adding a skill

1. Copy [`templates/SKILL.md`](templates/SKILL.md) to `skills/<name>/SKILL.md`. The folder name must equal the `name` field (lowercase letters, digits and single hyphens, at most 64 characters).
2. Write a description that says what the skill does and when to use it (at most 1024 characters). Skills under-trigger, so name concrete phrases and situations.
3. Keep `SKILL.md` under 500 lines. Put detail in `references/` and link each file with a line saying when to read it.
4. Keep the `## Git attribution` section last, unchanged.
5. Test it. Run the same realistic prompt with the skill and without it, and check the output against what you expect. Note what you tested in the pull request.
6. Add the skill to the catalog table in [README.md](README.md) and a line to [CHANGELOG.md](CHANGELOG.md).
7. Run the checks:

   ```bash
   python3 scripts/validate.py --strict
   ```

See [docs/authoring.md](docs/authoring.md) for writing guidance.

## Changing a skill

Explain the failure the change fixes or the behaviour it improves. If you tighten or loosen a rule, say why in the pull request.

## Commits and pull requests

- Enable the repository hook once: `git config core.hooksPath .githooks`.
- Stage files by name. Do not use `git add -A` or `git add .`.
- Write a subject line, then a paragraph on why and a paragraph on what changed.
- Open the pull request against `main` and fill in the template.

## Reporting problems

Use the issue templates for bugs and skill requests. For anything security related, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
