# Tools, deterministic checks and sources

Read this when you need a check beyond the scanner, want to cite a framework, or must know how well a claim is supported. Items marked **check with --help** were not confirmed against the tool's own reference when this skill was written; run the tool's help output before you quote its flags.

## Contents

- Running tools safely
- The scanner's checks and their limits
- Manual git and grep checks
- Dependency tools (check with --help)
- Framework sources
- Claims that are not standards

## Running tools safely

- The scanner is the default. It needs only Python 3.8+ and, for history checks, git.
- Do not install a tool into the audited repo, and do not run a tool's `--init` or setup command there. Those write files into the repo, which breaks the read-only rule. Ask the user before installing any tool, and run it against a copy of the repo when the tool must be set up.
- Many dependency tools load the repo's own configuration. A JavaScript or Python configuration file is code, so running the tool executes that code. Run such a tool only after the user approves, and only in a copy. The same applies to any Python tool that imports the project's packages to check them.
- Record the tool name, version and exact command in the report's "Deterministic checks run" table.

## The scanner's checks and their limits

`scripts/arch_scan.py` runs six checks. Each one is evidence for a reviewer to read, not a verdict:

| Check | What it reports | Limit to state in the report |
|---|---|---|
| Import cycles | Groups of modules that reach each other, for Python (parsed with `ast`) and JS/TS (regular expressions) | Dynamic imports and config-driven wiring are invisible; alias imports (for example `@/` paths) are counted, not resolved |
| Largest files | Files ranked by line count | Size is a rough complexity proxy, not a measure of design quality |
| Hotspots | Commits in the window times lines, per source file | Hotspots are probabilistic; a high score is a candidate for review, not a finding |
| Single-author files | Files with one author in the window and at least `--min-commits` commits | Clone history may be truncated; mailmap is applied when present |
| ADR hygiene | Candidate ADR folders, Status sections, superseded records without a link, accepted ADRs with several commits | Status and link checks are text heuristics; several commits on an accepted ADR can be a normal proposed-to-accepted change, so read the history |
| Network and retry heuristics | Outbound HTTP calls (requests, urlopen, fetch, axios) with no timeout or signal nearby; retry code with no backoff nearby | Text search within the call's parentheses; a timeout set in a wrapper elsewhere is missed |

Run it as shown in [procedure.md](procedure.md). Exit code 1 appears only with `--fail-on-cycles`; treat exit code 2 as a usage error and fix the arguments.

## Manual git and grep checks

Use these when the scanner cannot run (for example, no Python). Run them from the repo root, and keep any output file outside the repo.

Churn in the last twelve months:

```bash
git log --since="12 months ago" --name-only --pretty=format: -- . | grep -v '^$' | sort | uniq -c | sort -rn | head -30
```

Authors of one path, recent:

```bash
git shortlog -sn --no-merges --since="12 months ago" -- <path>
```

Check for `.mailmap` before trusting author counts, because aliases split one person across several names. Print only counts, never email addresses, in the report.

ADR folder and Status section:

```bash
ls docs/adr docs/decisions doc/adr 2>/dev/null | head
grep -L -i '^## Status' docs/adr/*.md
```

Layering signal (weak; it misses dynamic imports and re-exports). Replace the placeholder names with the project's layers:

```bash
grep -rnE "from (infrastructure|adapters)[.a-zA-Z_]* import|import (infrastructure|adapters)" src/domain
```

A hit is a lead; an empty result is not proof of a clean layer.

## Dependency tools (check with --help)

The table lists tools a project may already use. Confirm the command name and exit-code behaviour with each tool's help output before you cite them.

| Ecosystem | Tool | What it does | Status |
|---|---|---|---|
| JS/TS | dependency-cruiser | Forbidden-dependency rules, including a circular-dependency rule added by its init command | Install and init documented; exit-code and validate flags **check with --help** |
| Python | import-linter | Contracts such as forbidden, layers, independence and acyclic siblings, defined in config | Contract types documented; the command name **check with --help** (believed to be `lint-imports`) |
| Java | ArchUnit | Architecture rules written as tests, covering packages, classes, layers and cycles | Documented |
| PHP | deptrac | Layers defined by collectors in config | Invocation **check with --help** |
| JS (generic) | madge | File-level circular check | **check with --help** |
| Python (generic) | pydeps | Dependency graph | **check with --help** |

The rule that matters more than any tool: a layer rule is enforced only when a check runs in CI. A diagram or a README is documentation. Ask whether the project's CI runs the check, and cite the CI file.

## Framework sources

Cite these by name and version or fetch date. Frameworks change, so an old citation can be wrong.

- **ATAM** (architecture tradeoff analysis) from the Software Engineering Institute: the method evaluates an architecture against competing quality attributes. Its full step list was not confirmed; do not quote its steps.
- **Quality attribute scenarios**: six parts (source, stimulus, environment, artifact, response, response measure), as in the general scenario structure of the SEI-style architecture material.
- **arc42**: section 10 (quality requirements, keep to the top three, at most five) and section 11 (risks and technical debt, ordered by priority).
- **C4 model**: context, container, component and code levels. Components should map to real code groupings; dynamic and deployment views are supplementary.
- **MADR and lightweight ADR templates**: an ADR has context, decision, alternatives, consequences and a status. Accepted ADRs are not edited; a change is recorded in a new superseding ADR.
- **AWS Well-Architected**: six pillars with high-risk and medium-risk item tiers. Security and operational excellence are generally not traded off against other pillars.
- **Azure Well-Architected**: five pillars with a five-level maturity model. The reliability checklist has items RE:01 to RE:10; this skill cites RE:02, RE:03, RE:05, RE:06, RE:09 and RE:10. The checklist was last updated 2026-05-29 per the fetched page; re-fetch before quoting it.
- **Google Cloud Architecture Framework**: six pillars including sustainability, and five core principles. A secondary snippet said five pillars; the fetched page said six. Quote the page, not the snippet.
- **Google SRE book**: the cascading-failures chapter is the fetched source for the retry-stacking and overload points in this skill. Check the exact wording before quoting.
- **STRIDE**: the six threat categories, as listed in Microsoft's threat modelling guidance.
- **Threat Modeling Manifesto**: threat modelling should be continuous and early.
- **OWASP Threat Dragon**: a threat modelling tool covering STRIDE, LINDDUN and other models.
- **Transactional outbox** (microservices patterns): write the business change and the event in one local transaction, and publish from the outbox.

## Claims that are not standards

Do not present these as established standards. State them as the team's target, or as a heuristic, and ask for the team's own figure:

- Headroom percentages (figures from 20 to 50 percent appear in vendor and blog material).
- Autoscaling lag figures (minutes-scale figures appear in blog material; measure the team's own lag).
- Hotspot ranking as a precise predictor of defects.
- Personal-data retention periods. These come from the organisation's obligations, which the reviewer must not assume.
- The data-contract practices in cloud-analytics guidance: cite only after reading the page.

## Not confirmed when this skill was written

- The nine-step ATAM procedure and its participant roles.
- Fitness-function categories and pipeline examples beyond the basic definition.
- The original 2011 ADR article (cite the template you are using instead).
- The adr-tools project location and commands.
- The AWS per-pillar question text.
- The full AWS timeouts-and-retries article, beyond its summary points.
- The Google SRE design-review checklist contents, beyond its category names.
- The saga pattern's compensation rules, beyond the basic statement that compensations should be idempotent.
- Hotspot method details beyond the change-frequency-times-complexity idea.
