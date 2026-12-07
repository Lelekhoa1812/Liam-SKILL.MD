# Contract-First Development

Schemas and prompts are authority. Code is glue and enforcement at trust boundaries.

## Before adding behavior

1. **Inventory** — schemas, validators (all languages), prompts, fixtures, tests for every touched contract
2. **Select canonical source** — one structural authority (typically JSON Schema or OpenAPI); not parallel divergent copies
3. **Repair drift first** — stale enums, allow-lists, prompt refs to missing releases align before new features
4. **Version writes** — new behavior → new schema version; historical readers stay compatible
5. **Release IDs** — attach capability/schema release IDs to model routes and persisted outputs

## Compatibility policy

```yaml
readers: accept historical vN records
writers: emit only current vN+1
unknown_fields: reject or preserve per explicit per-schema policy
prompts: reference existing schema and capability releases only
fixtures: all language validators produce identical accept/reject
```

## Validator parity checklist

- [ ] Schema examples pass production validators in CI
- [ ] Malformed typed objects rejected with typed errors — not silent coercion
- [ ] Complete structured objects survive token budgeting without mid-object truncation
- [ ] No implicit codegen into tracked files during tests
- [ ] Contract census / schema lint stays clean (project-specific checker if exists)

## Model output repair cycle

```text
model output → schema validate
  → [fail] one repair attempt (same release, correction prompt)
  → [fail again] explicit degraded state + disclosure — never heuristic expansion
```

## Version and baseline hygiene

When establishing first baseline or pre-release:

- Structural artifacts (schemas, migrations): plain names or one consistent baseline label
- Prompts: label current baseline consistently across the repo
- If a newer version replaces dead unwired predecessor: retire predecessor, promote successor to baseline — do not carry both
- If two versions must coexist: rename with meaningful context labels, not opaque version numbers alone
- Merge duplicates into one baseline file when appropriate
- After any rename: **grep entire repo** for legacy references — update imports, prompts, tests, docs

## Contract change checklist

- [ ] Canonical schema updated
- [ ] All validators aligned
- [ ] Prompts reference new release ID
- [ ] Fixtures and golden tests updated
- [ ] Migration if persistence shape changed
- [ ] vN read compat test still passes
