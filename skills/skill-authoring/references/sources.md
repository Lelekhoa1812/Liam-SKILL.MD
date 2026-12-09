# Sources

Read this when you need the basis for a rule in SKILL.md, or when you re-check a claim about the portable format. Each entry gives the URL and what it supported. Ideas from public skill collections were re-expressed in this skill's own words; no text was copied.

## Portable format (checked 2026-12-09)

- https://agentskills.io/specification : frontmatter fields and limits. Supported: `name` 1-64 characters, lowercase letters, digits and hyphens, no leading or trailing hyphen, no consecutive hyphens, equal to the folder name; `description` 1-1024 characters; optional `license`, `compatibility` (1-500 characters), `metadata` (string-to-string map) and `allowed-tools` (experimental, space-separated); SKILL.md under 500 lines; optional `scripts/`, `references/` and `assets/`; file references one level deep from SKILL.md; the body loads only after the skill activates, so progressive disclosure keeps metadata cheap.
- https://agentskills.io/skill-creation/best-practices : supported the advice to extract skills from real tasks and corrections, to add what the agent lacks and cut what it knows, to keep gotchas in SKILL.md, to use validation loops and plan-validate-execute for fragile operations, to give defaults not menus, and to tell the agent when to load each reference ("read this when ...").
- https://agentskills.io/skill-creation/optimizing-descriptions : supported the imperative and user-intent wording of descriptions, the advice to be pushy about contexts, the near-miss approach to should-not queries, about 20 queries split 60/40 into train and validation, three runs per query, a 0.5 trigger-rate threshold, and the rule to keep validation results out of the edit loop.
- https://agentskills.io/skill-creation/evaluating-skills : supported the test-case structure, with-skill against without-skill or previous-version runs in clean contexts, assertions that are checkable, grading with evidence, reading transcripts, and the rule to remove assertions that pass in both configurations.

## Re-expressed from public skill collections

- Retire a skill when the bare model does as well: a skill eval method in a public, permissively licensed methodology repository (URL held in the builder's research notes, not in this folder, to keep the folder brand-neutral). Supported the retire-or-cut rule in SKILL.md and evaluation.md section 6.
- Prefer a hook, lint or CI check over prose where a rule is checkable: the same methodology repository's project-context guidance. Supported the "turn checkable rules into checks" step.

## Repository rules (not external)

- `docs/authoring.md` in this repository: anatomy, the description rules, the required attribution ending, the test-before-publish steps. This skill summarises it because a skill cannot link to a file outside its folder.
- `templates/SKILL.md` in this repository: the canonical attribution wording.
- `scripts/validate.py` in this repository: the repository-level checks that `scripts/skill_lint.py` does not repeat (attribution, README, CHANGELOG).

## Not used

- Vendor skill-authoring tools and collections were surveyed for ideas only. Their text was not copied, and their licences were not relied on for any rule. One collection is share-alike licensed and was not used at all.
