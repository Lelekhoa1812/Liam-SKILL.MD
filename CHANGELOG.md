# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/) for the collection as a whole.

## [Unreleased]

### Added

- `auto-learning` skill: a gated loop for learning user style, project conventions and strategic decisions, with decision-record templates, safeguards and an evidence page.
- `frontend-skill`: a brand-neutral, Apache-2.0 port of a design-skill playbook set (critique, audit, polish, animate, onboard and more, with a craft floor). Removed the engine-only parts: the bundled launcher, binaries and downloader, browser and screenshot scripts, font data, hooks, shipped subagent definitions, live browser overlay, comp and image-generation pipeline, persistence to hidden project folders, and the pin and doctor commands. Setup now reads the project's own PRODUCT.md and DESIGN.md.
- `pdf-design` skill: a brand-neutral standard for top-tier PDFs (strategy papers, briefs, scorecards), a token-driven component library, and a Chrome render script that checks fonts, text size, footer clearance and margins.
- `dataviz` skill: chart selection, accessible palettes (with a stdlib contrast checker), labels and number formats, and dashboard layout, with a sources page.
- `pr-review-and-description` skill: writing a reviewable pull-request description, sizing PRs, and reviewing in a fixed order, with a template.
- `release-and-changelog` skill: version selection, Keep a Changelog entries, and a pre-tag checklist, with an entry template and a bump table.
- `bugfix-with-failing-test` skill: reproduce first, a failing test for the reported reason, root-cause fixing, and verified closure.
- `dependency-upgrade-safety` skill: one-at-a-time upgrades, lockfile discipline, checks before and after, and rollback, with a worked example.
- `qa-tester` skill: risk-based QA with an observe-only tester swarm (sequential fallback), safety classes and a written authorisation record, a seven-point verification gate, angle references (functional, web and UX, performance and resilience, security, network and protocol), human bug-bash kit, tool recipes, and stdlib helper scripts (finding validation, dedupe, redaction, ceilings, report build).
- `evals/qa-tester/`: a loopback-only practice shop with 18 seeded defects behind a `BUGS` flag, one probe per defect, a scorer and aggregator, a planted-secret redaction test, and 40 trigger queries.
- `build_report.py` now redacts the finished report, so secrets in free-text finding fields cannot reach `report.md`.

## [0.1.0] - 2026-12-07

### Added

- Initial public release of the skill library.
- Skills: `ai-dev-skills`, `ask-before-deciding`, `code-review-fix-discipline`, `comment-insight`, `concurrent-agent-safety`, `db-egress`, `git-commit-hygiene`, `handoff`, `keepalive-ping`, `lean-engineering`, `no-polling-loops`, `prd-html`, `python-module-naming`, `redeploy-after-rate-limit`.
- `scripts/validate.py` to check frontmatter, links, hygiene and the required `## Git attribution` section.
- `scripts/install.sh` to install skills into Claude Code, Codex, Cursor and OpenCode skill folders.
- `.githooks/commit-msg` to reject agent attribution in commit messages.
- Continuous integration, issue and pull request templates, and project governance documents.
