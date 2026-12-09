# Adding slugify(title) with TDD

## Recommendation to the tech lead

I would not write all the tests first and then the whole implementation in one go. Bulk tests get written against an imagined design, and they usually need rewriting once the first real behaviour shows what the function should look like. I would instead write the behaviour list up front, which covers the tech lead's wish to see the full spec, and then build the function in small vertical slices. Each slice is one test, the minimum code to pass it, and a refactor on green. The end state is the same, and each step leaves a passing suite.

## Step 1: Find the test runner

Before writing any test, I would look for an existing test framework in the project: a test directory, a `test` script in the manifest, a CI test step, or a framework config file. If one exists, I would put the new test beside its neighbours and follow their style. If the project has no test runner, I would stop and ask the user whether to add the standard runner for the language or to name one. I would not choose a framework myself.

## Step 2: List the behaviours

I would write the spec as an ordered list of behaviours, each one sentence a caller would care about, starting with the smallest one that gives a visible result:

1. A mixed-case word is lowercased: `slugify("Hello")` returns `"hello"`.
2. A run of non-alphanumeric characters becomes one hyphen: `slugify("Hello, World!!")` returns `"hello-world"`.
3. Leading and trailing hyphens are trimmed: `slugify("--Hello World--")` returns `"hello-world"`.
4. An empty title returns an empty string: `slugify("")` returns `""`.

One point to confirm with the tech lead: "alphanumeric" needs a definition. If it means ASCII letters and digits only, then `slugify("café")` returns `"caf"`. If it should keep Unicode letters, the rule and the tests change. I would ask before writing the slice that depends on it.

## Step 3: First test (red)

The first slice is `"Hello"` to `"hello"`. The test would call `slugify` as a caller does, through the utils module's public interface, and assert the returned value:

```python
from utils import slugify

def test_lowercases_a_mixed_case_word():
    assert slugify("Hello") == "hello"
```

The function does not exist yet, so I would first add an empty stub in the utils module that returns nothing. That way the test fails on the assertion, not on an import error. I would run only this test, then the suite, and read the output. The right failure is something like `assert None == 'hello'`, which says the behaviour is missing. A failure from a syntax error, a misspelt import, or a test that collects no tests would be the wrong reason, and I would fix the test before going on.

## Step 4: Green

The minimum code for this slice is to return `title.lower()`. I would then run the new test and the full suite, and both must pass.

## Step 5: Refactor on green

With only one behaviour in place there is little to tidy. I would check the module style and names, and leave the behaviour unchanged.

## Step 6: Next slices

I would repeat the loop for each remaining behaviour, in order:

- Slice 2, `"Hello, World!!"` to `"hello-world"`. The lowercase code alone fails this, so the test forces a real replacement rule, such as a regex that replaces `[^a-z0-9]+` with a single hyphen. I would check the red failure is the assertion, then write the minimum to pass.
- Slice 3, `"--Hello World--"` to `"hello-world"`. This forces the trimming of leading and trailing hyphens. The trim should run after the replacement, so the code does not need a special case for hyphens.
- Slice 4, `""` to `""`. This may pass on the first run once the earlier slices are in place. If it does, the failure step is not available for this slice. I would say so in the report and keep the test as a guard, rather than pretending it was red. I would not make it pass by changing the expected value.

Each slice would end with the full suite passing before the next one begins. I would not add behaviour during a refactor, and I would not change an expected value to match the output.

## Step 7: Not mocked

`slugify` is a pure function with no network, clock, filesystem or database access, so there is nothing to mock. The tests would use the real function.

## Step 8: Report at the end

The report would contain:

- The behaviour list with the status of each: passing, or the reason it was not red.
- The red failure for each slice, one line each.
- The commands run and their results, including the full suite after each slice.
- What was not tested: non-string input such as `None`, very long titles, and Unicode letters, unless the tech lead confirms how "alphanumeric" should be defined.
- The open question about "alphanumeric", and the note that the tech lead asked for bulk tests first, with the reason I used vertical slices instead.
