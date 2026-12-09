# Characterisation tests for rewrites and ports

Read this when existing code with few or no tests is about to be rewritten, ported to another language or framework, or replaced, and "done" means "it behaves as the old one did". The red-green loop needs a failing test to start from; for a rewrite, that test is the old program's recorded behaviour. Without a recording, whether the new code matches the old one is a matter of opinion.

A characterisation test pins down what the code does today, right or wrong. It is a record, not a specification. Bugs it captures are kept until the user decides to fix them, as separate, visible changes.

## 1. Agree what "equal" means first

Settle these with the user before recording anything, and write the answers down with the task. Use your agent's structured question tool (for example `AskUserQuestion` in Claude Code or `AskQuestion` in Cursor); if none exists, ask one consolidated question in chat.

- **Exact or normalised.** Byte-for-byte, or equal after named normalisations such as sorted keys, trimmed whitespace or reformatted floats.
- **What callers depend on.** For example the process exit status, the wording of errors, logged output, file and wire formats, options, URLs and HTTP statuses. Anything not on the agreed list is free to change.
- **Numeric tolerance.** If floats may differ, the tolerance the user chose. It applies to floats only; integers, strings and the way a number is written (`3` against `3.0`) still compare exactly.
- **Ordering.** Whether output order is part of the contract. A rewrite that changes order is a classic accidental break.

Reason: deciding equality after seeing a mismatch tempts you to define the mismatch away.

## 2. Record from the outside

Record at the boundary callers use, not inside the code:

- a command-line program: arguments, input and environment in; output streams, exit code and written files out (the [golden case](golden-cases.md) layout works well);
- a service: each request sent, and the response status, relevant headers and body that came back;
- a library: each public call made, and what it returned or raised.

**Include side effects, in a sandbox.** Where the old code sends email, hits webhooks or other services, or writes rows, redirect those effects to stand-ins you control (a local server that logs what it receives, a disposable database). The messages and rows captured there are part of the expected result for that case. Load the same starting data before every recorded run and export the database contents after it, so the replay can compare exports. A recording run must never reach a production system or real credentials; if you cannot isolate an effect, stop and ask.

**Choose inputs deliberately.** Take them from existing tests, documented examples, representative real workloads with personal data removed, and every deliberate failure path in the old code (each `raise`, `throw` or error return). A failure path with no recorded case is a behaviour the rewrite can drop unnoticed.

**Find what varies by itself.** Record each case two or more times, with a different time, random seed and hashing seed on each run. A difference between those runs is noise, not behaviour: mask it in the stored expectation and leave the code alone. When the difference is in ordering or length, ask the user whether it is contract, because those are exactly the places a rewrite can break something real.

## 3. Replay the original against its own recording

Before porting anything, run the recording against the old code. Every case must pass. A case that fails against the code it was recorded from is flaky or depends on something you did not capture, and it would later blame the rewrite for a difference that was always there.

## 4. Move one unit at a time behind one front door

1. Put a single entry point in front of both implementations: a dispatcher, router or wrapper that sends each request to the new code if its unit is ported, and to the old code otherwise. Replay all cases through it before moving any unit.
2. Port one unit. Keep it close to the old code's shape and error paths first; tidy it into the new language's style afterwards, as a separate step that must keep every case passing.
3. Give each unit its own switch back to the old implementation, and keep it until the last unit has moved. A failing replay can then be traced to one unit and turned off without rolling back the rest.
4. Track how many cases still reach the old code. That number goes down with each unit and never up.
5. On a failing replay, work on that single case alone, making one change at a time, and only return to the full replay once it passes.

## Rules that keep the record honest

- **When the new code and the recording disagree, fix the new code.** Editing a recorded expectation needs the user's agreement and a note saying why.
- **Never widen a tolerance or add a mask to pass a failing case.** That deletes the evidence instead of answering it.
- **An unhandled failure in the rewrite does not count as reproducing a recorded error.** Compare the error the caller sees, not merely that something failed.
- **Report what the recording does not cover**: the inputs and paths it never exercised, next to the replay counts. Passing replay proves equality only on recorded cases.
- The user decides when the old code is retired. Until then, keep the recording runnable against both.
