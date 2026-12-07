# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/) for the collection as a whole.

## [Unreleased]

### Added

- `auto-learning` skill: a gated loop for learning user style, project conventions and strategic decisions, with decision-record templates, safeguards and an evidence page.

## [0.1.0] - 2026-12-07

### Added

- Initial public release of the skill library.
- Skills: `ai-dev-skills`, `ask-before-deciding`, `code-review-fix-discipline`, `comment-insight`, `concurrent-agent-safety`, `db-egress`, `git-commit-hygiene`, `handoff`, `keepalive-ping`, `lean-engineering`, `no-polling-loops`, `prd-html`, `python-module-naming`, `redeploy-after-rate-limit`.
- `scripts/validate.py` to check frontmatter, links, hygiene and the required `## Git attribution` section.
- `scripts/install.sh` to install skills into Claude Code, Codex, Cursor and OpenCode skill folders.
- `.githooks/commit-msg` to reject agent attribution in commit messages.
- Continuous integration, issue and pull request templates, and project governance documents.
