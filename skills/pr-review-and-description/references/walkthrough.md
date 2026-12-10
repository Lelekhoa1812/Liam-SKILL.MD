# Walking a reviewer through a change

Read this when someone asks to be walked through a commit, a pull request, a branch or a folder so that they can review it themselves: "walk me through this PR", "explain this change in the order I should read it", "I have to approve this and I don't know the code". The goal is a reviewer who understands the change well enough to judge it. It is not your review, so give your opinion only where they ask for it, and mark it as yours.

## 1. Fix the scope before reading

Name the exact range: the pull request's base and head, a commit range, or a folder. Use the merge base, not the tip of main, so that work landed on main since the branch was cut does not show up as part of the change:

```bash
git diff --numstat $(git merge-base origin/main HEAD)...HEAD
```

Then say what is not covered: files you skipped, generated output, or anything too large to read in one sitting.

## 2. Order the files for understanding

Feed the numstat into the reading-order script:

```bash
git diff --numstat $(git merge-base origin/main HEAD)...HEAD | python3 <skill-dir>/scripts/reading_order.py -
```

It groups the files as contract (schemas, migrations, types), core logic, wiring, UI, tests, docs and skim (lockfiles, generated or vendored code), with the larger changes first inside each group. Reading the shapes before the code that uses them is what makes the rest quick. Adjust the order when the change has one obvious entry point, such as a bug fix that starts at the failing test. Say why you moved it.

## 3. Open with the map, not the details

Start the walkthrough with five lines or fewer: what the change does for a user or caller, why it was needed (link the ticket or issue), the two or three places where the risk sits, and how many sittings it will take. A reviewer who knows where the risk is reads the rest differently.

## 4. Walk in steps the reviewer can stop at

For each step: the file and line range, what it does in one or two sentences, and what to check there, such as "is the lock taken before the read?" or "does this handle the empty list?". Quote only the lines that matter, with `path:line`. Keep each step small enough to read in a couple of minutes, and pause after each group so the reviewer can ask questions before the next.

- Point at the risky lines: concurrency, money, authorisation, migrations, deletes, error handling and anything without a test.
- Tie the tests back to the behaviour: "this test pins the refund path from step 3; nothing pins the partial refund".
- For skim files, say how they were produced (`npm install` after the version bump, the code generator rerun) instead of walking them.

## 5. Close with the questions only the reviewer can answer

End with what you could not verify (behaviour you did not run, files you skimmed) and a short list of decisions that are theirs, such as whether the missing test blocks approval. Do not approve, request changes or comment on the pull request on their behalf unless they ask. A walkthrough informs a decision; it does not make it.
