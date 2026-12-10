# Porting to another language

Read this before porting a module, service or tool to another language, or rewriting one from scratch in the same language. The order is fixed: parity tests, then the port slice by slice, then optimisation against a measured baseline.

## 1. Agree what "the same" means

Ask the user, with your agent's structured question tool if it has one, otherwise in chat, and write the answers in the task record:

- Which outputs are the contract: return values, stdout and stderr, exit codes, error messages, files written, HTTP status codes and headers, log lines, messages sent to other services.
- How outputs compare: byte for byte, or after a named normalisation (sorted keys, trimmed whitespace, masked timestamps). A float tolerance applies to floats only; integers, strings and how a number is printed still compare exactly.
- What happens to the old code at the end: deleted, kept behind a binding that callers use for good, or kept as temporary scaffolding.
- Whether the source licence allows the port. Translated code is normally a derivative of the original, so its licence still applies.

## 2. Record the baseline and the parity cases

- Build and run the old code exactly as it ships (its release flags), in a sandbox with no production credentials and no outbound effects.
- Record cases from the outside: inputs in, every contract output out. Side effects count as output too. Send mail, webhooks and database writes to local fakes and a throwaway database that is reset before every case, then keep whatever those fakes received alongside the expected output.
- Draw cases from four places: the current test suite, the examples in the docs, scrubbed production workloads, and each failure the old code raises on purpose. A port checked only on the happy path has not been checked.
- Run each case at least twice with a different clock, random seed and hash seed. Whatever changes between runs is not behaviour; mask it in the recording, and ask the user whether a change in order or length is contract.
- Before moving any slice, play the recording back through the old code. Anything short of a full pass means the recording is wrong, and every later comparison would inherit that.
- Record speed and memory on the same machine and workload you will use later: several runs, median and spread, the exact command and flags.

## 3. Port slice by slice

- Put a front door in the new language first: one entry point that runs the new code for ported slices and hands everything else to the old code. It must pass the full replay before any slice moves.
- Use the ledger with one unit per slice (or per route or command). Track how many cases still reach the old code; that number only falls.
- Port each slice close to the old code's shape and error paths first, and refactor towards the new language's idioms in a later commit with the replay green before and after.
- Keep a per-slice switch back to the old code until the slice has passed in production-like use.
- Keep a short rules file next to the ledger: one line per behaviour the user corrected or decided. Read it before each slice. Repeated mistakes become rules or tests.
- When a case fails, the port is what changes. Editing a recorded case needs the user's yes and a stated reason in the task record. Widening a tolerance or masking a field to turn a red case green hides the bug instead of fixing it.
- A case that now fails on the old code as well means someone changed the old code since the recording. Re-record that case first, and only then carry the new behaviour across.

## 4. Optimise against the baseline

- Optimise only after the full replay passes with no fallbacks, and only code a profiler shows is hot.
- Compare on the same machine, workload, inputs and comparable release flags as the baseline. A result from one run, or from different flags, measures the setup, not the port.
- Re-run the replay after every optimisation. A faster port that changed an output is a regression.
- Report the baseline and final numbers side by side, with the method.

## 5. Cut over

Remove the front door's fallback only when the new code passes the full replay alone. Report replay counts, cases that still fall back, known behaviour differences, inputs the recording never reached, and the speed comparison. The user decides when the old code is retired.
