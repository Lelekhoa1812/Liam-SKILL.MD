# Engineering Principles

Generalization over hardcoding. Applies to all AI/LLM pipeline work in any project.

## Zero hardcoding (semantic layer)

Never use these to pass tests or route behavior:

- Regex-derived task intent or keyword→channel maps
- Static path-priority tables or file-extension relevance heuristics
- Stopword-based semantic fallback
- Identical-label merging for concepts/terms
- Deterministic winner selection between conflicting factual sources
- Post-generation regex paraphrasing to substitute preferred wording

**NEVER** apply fixed keywords or regex to pattern language-processing paths.

If a test fails, fix schema, prompt, or model workflow — not a guardrail.

## Schema- & prompt-first architecture

Ground all fixes in:

1. **Structural schemas** — JSON Schema / OpenAPI / Protobuf / Pydantic / Zod as single authority
2. **System prompts** — role, constraints, output shape, degradation disclosure (see `prompt-releases.md`)
3. **Model-driven correction cycles** — one schema-repair attempt, then explicit degrade

Fix order: schema → prompt → orchestration → code glue. Not the reverse.

## Semantic vs deterministic split

| Deterministic (mandatory) | Model-driven (typed outputs) |
|---|---|
| AuthN/AuthZ, tenant/ACL | Intent decomposition |
| Scope boundaries, containment, ignore policies | Claim/obligation generation |
| Cryptographic hashes, version compare | Semantic source selection |
| Schema/enum validation | Candidate reranking |
| DB constraints, transactions | Coverage / conflict analysis |
| Token/time/cost budgets | Concept discovery & sense disambiguation |
| Immutable ledger enforcement | Inclusion reasoning |
| Retry/circuit mechanics | Residual uncertainty explanation |
| User-supplied exact paths/IDs | Wording adaptation via structured context |

Deterministic code **narrows** when models fail. It never **expands** via heuristics.

See `system-invariants.md` for authority boundaries and scope tiers.

## Multi-dimensional reusability

Pipeline logic must not be constrained to a few scenarios:

- Enforce maximum flexibility and reusability
- Prioritize full LLM generation quality over rigid workflow forcing
- Over-determinism produces awkward, brittle behavior in natural language domains
- Design for unseen edge cases — not test-suite overfitting
- Preserve native reasoning capacity of models

## Reproducibility

When strict replay matters:

- Pin model checkpoints and capability release IDs
- Fix generation seeds; zero temperature for eval gate runs
- Enforce structured output modes (JSON schema, tool calls)
- Persist release IDs on stored outputs for attribution

## Quality ordering

When trade-offs conflict, prioritize:

1. Quality, context-relevance, diligence, evidence sufficiency (board-coverage)
2. Flexibility and anti-rigid design
3. Recursive/continuous learning, engagement, collaboration at top quality
4. UX metrics, runtime performance, reusability, solid architecture
