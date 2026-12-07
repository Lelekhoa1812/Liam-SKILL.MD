# How matching works

The script ranks skills against the request using the words in each skill's `name` and `description`. It does not read skill bodies, and it does not understand meaning. Treat the ranking as a shortlist.

## What counts as a match

- **Name words** count three times. A request that says "bug" matches `bugfix-with-failing-test` because the name contains `bugfix`, a longer word that starts with "bug".
- **Description words** count once. The description is the trigger text, so it holds the phrases users actually say.
- **Shared phrases** count twice. "pull request" in a request scores highly against a description that says "pull request".
- **Stop words** such as "the", "with" and "use" are ignored, and so are words shorter than three letters.
- A plural ending in `s` is stripped from longer words, so "tests" and "test" match.

The total is divided by three times the number of request words, so a long request does not score higher just for being long.

## Where it misleads

- **Shared generic words.** "Fix", "test" and "write" appear in many descriptions. A request made only of those words can rank the wrong skill first. Add the object of the request ("fix the login bug", not "fix it").
- **Synonyms.** The script does not know that "rollback" and "revert" mean the same thing. If a skill is missed, retry with the words its description uses.
- **Negative triggers.** A description that says "not for X" still shares its words with X. Read the full description before choosing.
- **Installed copies.** The script reads the folder it sits in. If skills are installed into several agent folders, run it from the copy the agent uses.

## When to stop trusting the ranking

If the top candidate's description does not match the request on reading, do not load it. Try a second query with different words, use `--list` to scan the names, or say that no skill fits.
