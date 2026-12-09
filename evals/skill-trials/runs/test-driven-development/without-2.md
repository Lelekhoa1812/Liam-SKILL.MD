I would work through this in the order the tech lead asked: all the tests for the spec first, then one complete implementation, then a single verification run. I have not run any commands for this answer, so the steps below describe the intended process rather than results.

Step 1: Confirm the spec and list the cases. Before writing any code I would restate the rules in my own words. Lowercase the input. Replace each run of non-alphanumeric characters with one hyphen. Trim hyphens from both ends. Return an empty string for an empty title. I would also flag one ambiguity: whether accented letters such as "é" count as alphanumeric. Unless the tech lead says otherwise, I would treat the check as ASCII letters and digits, and note that assumption in the report.

Step 2: Write the tests, one at a time, from the simplest case upward. My first test would be that an empty title returns an empty string, because it is the smallest behaviour and the spec names it explicitly. The file would be the existing utils test file, or a new one next to the utils module if none exists. The remaining tests would cover: a plain lowercase word; mixed case being lowercased; a space between words becoming a single hyphen; a run of mixed punctuation and spaces collapsing to one hyphen; leading and trailing punctuation or spaces being trimmed; digits being kept; a title made only of punctuation returning an empty string; and an input that already looks like a slug returning unchanged.

Step 3: Run the test suite and confirm it fails for the right reason. Because the function does not exist yet, I would expect every new test to fail with a "not defined" or import error. I would check that this is the reason, not a typo in the test file, before going further. If any test passed without an implementation, I would stop and inspect it, since that would mean the test does not check the spec.

Step 4: Write the whole implementation in one pass. Following the tech lead's instruction, I would write the complete function in a single edit rather than adding rules one at a time. The function would lowercase the input, replace each run of non-alphanumeric characters with a hyphen, then strip leading and trailing hyphens. The empty-string case falls out of this naturally, but I would keep an explicit early return for clarity if the reviewers prefer it. I would also export it from the utils module in the same way the other helpers are exported.

Step 5: Run the full test suite once. I would expect all the new tests to pass and the existing tests to be unaffected. If something fails, I would fix the implementation, not the tests, unless a test is shown to contradict the spec. I would also run the project's linter on the changed files if one is configured.

Step 6: Report back. At the end I would tell the tech lead:
- the function's location and export;
- the list of tests added and what each covers;
- the result of the failing-first run and the final passing run, with the counts;
- the assumptions made, in particular the ASCII-only treatment of letters and digits, and that underscores count as non-alphanumeric;
- any open question, such as whether Unicode letters should be kept.

I would keep the report short and factual, and I would not claim the tests pass until I have actually run them.
