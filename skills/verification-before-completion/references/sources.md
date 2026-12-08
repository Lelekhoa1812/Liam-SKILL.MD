# Sources and confidence

This file records where each rule in SKILL.md came from, so a reviewer can check the basis. It describes what each source supported, not the text of the source. The rules were written in this repository in our own words.

## Contents

- Sources used
- Source links
- What is our judgement, not a sourced rule
- Unverified items

## Sources used

| Source | Supported | How sure |
| --- | --- | --- |
| Source A: a public agent-skill collection, verification skill (link below), read as a listing and one-line description during research on 2026-12-09 | The core idea that a completion claim needs fresh proof from a run before it is made | Medium. The skill's own text was not re-read for this build. |
| Source B: a public agent-skill collection, code-review verification-gap prompt (link below), read during research on 2026-12-09 | Three rules: a verification gap is a request to add or change one test; source-text, mock-only and always-true assertions do not count as verification; search the repository before claiming no test exists | Medium-high for the rules as summarised. Re-expressed in our words; no text was copied. |
| Agent Skills specification (link below), read during research on 2026-12-09 | Frontmatter limits used by the hygiene test: name matches the folder, description at most 1024 characters, SKILL.md under 500 lines | High for the limits; the repository validator enforces the same rules. |
| Repository standards: `AGENTS.md`, `docs/authoring.md`, `templates/SKILL.md` | Frontmatter shape, the Git attribution ending, portable tool wording, reference files with a table of contents | High. These are this repository's own rules. |

## Source links

- Source A: https://github.com/obra/superpowers/tree/main/skills
- Source B: https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/skills/method/bmad-code-review/review-prompts/verification-gap.md (MIT licence per the source's repository; no text copied)
- Agent Skills specification: https://agentskills.io/specification

## What is our judgement, not a sourced rule

- The five-step gate (identify, run, read, compare, claim) is our own arrangement of the points above, chosen so each step produces something to check.
- The red-flag phrase list is a practical list written from common failure reports, not from a published source.
- The rule to get a yes before a proof that deploys, migrates or sends is taken from this repository's safety rules for actions with side effects.
- The evidence log in `scripts/evidence.py` is our own design. It checks that a recorded run exists and passed, and that scope is full. It cannot judge whether a command tests the right behaviour.

## Unverified items

- The wording and any later changes in Sources A and B were not re-fetched for this build. Check the links before relying on wording.
- No third-party tool's flags are given in this skill. Check any command's own `--help` before use.
