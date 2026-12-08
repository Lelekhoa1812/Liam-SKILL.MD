# Sources

Read this when you need the basis for a claim in the skill, or want to check one. Each entry says what the source supported. Wording in the skill is the author's own; nothing here is copied.

Retrieved 2026-12-09. Content was read through a summarising fetch, so check the page itself before quoting it.

## Supported by a source

| Source | What it supported in the skill |
| --- | --- |
| https://en.wikipedia.org/wiki/Test-driven_development | The red-green-refactor sequence: list the scenarios, write a test for one, confirm it fails for the expected reason, write minimal code, refactor with tests re-run, repeat until the list is covered. Test-first ordering as the core of the technique. The article's main warning about writing tests after code is that testing is often neglected, not that the tests are worse. |
| https://martinfowler.com/bliki/TestDouble.html | The terms for test doubles: dummy, fake, stub, spy and mock, with the note that a fake is unsuitable for production. Used to define "test double" in the mocking rule. The page does not say when to use each kind. |
| https://martinfowler.com/articles/mocksArentStubs.html | The two schools. Classicist tests use real objects where practical, substitute a double only when the real collaborator is awkward, and check the outcome. Mockist tests mock collaborators with meaningful behaviour and check the calls. Classicist tests stay with the public interface and leave implementation choices open; mockist tests are coupled to calls and break when those change. Supports the "public interface" and "mock only at boundaries" rules. |

## Author's reasoning, not from a source

These rules are the skill author's judgement. No source above states them in this form.

- **Vertical slices over horizontal layers.** The reasoning is that bulk tests describe imagined code and that layer-first work gives no working result until the end. It is a common practice in TDD writing, but no source above states it.
- **Mock only at system boundaries.** The list of what counts as a boundary (network services, payment and email providers, clock, randomness, external filesystem or database) is the author's choice. The classicist article supports the general preference for real internal collaborators.
- **Red for the right reason, with the stub-first rule.** Creating an empty stub so the failure is an assertion is a practical rule from the author's experience, not from a source.
- **Rationalisation table.** The rebuttals are the author's.

## Not used

- Other public agent-skill repositories surveyed in the research notes were used only to confirm that a TDD skill is common. No text or structure was copied from them.
