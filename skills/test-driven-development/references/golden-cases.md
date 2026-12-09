# Golden cases for program output

Read this when the behaviour you are building is what a command-line program, script or job prints, returns or writes, and the clearest test is "run it on this input and compare with the output it should give". These are also called approval or snapshot tests. They suit new behaviour in a CLI, a report generator, a formatter, a converter or a code generator.

A golden case checks only what a caller sees: the output streams, the exit code and any files written. Because it never reaches inside the program, it survives refactoring, which is what the red-green-refactor loop needs from its tests.

## One folder per behaviour

```text
tests/golden/
  totals-for-two-invoices/
    args          # one argument per line, passed without a shell
    stdin         # optional input
    want.stdout
    want.stderr   # often empty, but present, so new warnings are caught
    want.exit     # the exit code, for example 0
  rejects-negative-quantity/
    args
    stdin
    want.stdout
    want.stderr
    want.exit     # for example 2
```

- Name the folder after the behaviour, in words a caller would use. A failing run then tells you which promise broke.
- Write failure behaviour as cases too: bad input, a missing file, a refused write. Callers script against error messages and exit codes as much as against success.
- When the program writes files, add a `want.files/` folder and compare the written tree with it.

## In the red-green loop

1. **Red.** Create the case folder and write the expected files by hand, from the requirement or a worked example. Run the runner and read the failure: it must be a difference in output or exit code, not a crash of the runner itself.
2. **Green.** Change the program until the case matches.
3. **Refactor.** The case stays as it is. If refactoring changes the output, that is a behaviour change, not a refactor.

Write the expected files before the program can produce them. Copying the program's first output into `want.stdout` turns the case into a record of whatever the code happened to do.

## The runner

Use the project's runner if it already compares output files. Otherwise a small script is enough. For each case folder it should:

1. read `args` and start the built program with those arguments and no shell;
2. feed `stdin` if present, otherwise empty input;
3. capture stdout, stderr and the exit code;
4. apply the mask rules (below) to the captured output;
5. compare each stream and the exit code with the `want.*` files, and print a unified diff for any mismatch;
6. exit non-zero if any case differed or if no case ran at all.

The last check matters: a runner that finds no cases and exits 0 looks green.

## Values that change on their own

Timestamps, generated identifiers, temporary paths, durations and process IDs differ from run to run. Handle them in the test, never in the program:

- Keep a mask file of pattern and placeholder pairs, for example a timestamp pattern replaced by `<time>` and a UUID pattern replaced by `<id>`. The runner applies it to the actual output; the `want.*` files contain the placeholders.
- Do not add a flag, an environment switch or a code path to the program just to make its output stable for tests. That code is then tested instead of the real path.
- **Run every new case twice before trusting it.** Anything that differs between the two runs needs a mask. A case that passes once and fails the second time is not evidence of anything yet.
- Keep masks narrow. A mask that matches any number hides a wrong total.

## Changing expected files

- Update `want.*` files only when the behaviour is meant to change, and show the diff of those files in the change so a reviewer reads it.
- **Never regenerate expected files to turn a red case green.** A red golden case is the test doing its job; regenerating it deletes the evidence. If you believe the expected output was wrong, say so in the report with the reason, as for any other test.
- A tool's "update snapshots" mode is for deliberate behaviour changes only, run on the cases that change, and followed by reading every changed line.

## Keep cases readable

An expected file nobody can read in a minute will be regenerated rather than checked. Keep each case to one behaviour and a short output. Split a case whose expected output runs to pages.

## When a golden case is the wrong tool

- The output has no stable form even after masking, such as rendered images or free-form generated text.
- The behaviour is a calculation with many edge cases that are slow to reach through the whole program. A table-driven test at the function's public interface is clearer there.
- Speed: if the suite becomes slow, start the program once and feed it many cases, or run case folders in parallel. Do not replace the cases with tests of internal helpers.
